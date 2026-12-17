import json
import time
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
from typing import Never

import httpx
from pydantic import ValidationError

from .config import BUDGET, MAX_BYTES, SOURCE
from .schemas import ImportRequest, SearchEnvelope


class ProviderError(Exception):
    pass


class Throttled(ProviderError):
    pass


class DeadlineExceeded(ProviderError):
    pass


def invalid_constant(value: str) -> Never:
    raise ValueError("Non-finite JSON number")


def remaining(deadline: float) -> float:
    left = deadline - time.monotonic()
    if left <= 0:
        raise DeadlineExceeded
    return left


def retry_delay(header: str) -> float:
    if header.isascii() and header.isdigit():
        return float(header)
    try:
        return max(0, parsedate_to_datetime(header).timestamp() - time.time())
    except (ValueError, TypeError, OverflowError, OSError):
        return 1


class Library:
    def __init__(self, client: httpx.Client, worker: ThreadPoolExecutor):
        self.client = client
        self.worker = worker
        self.next_start = 0.0
        self.blocked_until = 0.0

    def search(self, request: ImportRequest) -> list[object]:
        # One worker owns both clocks. A stalled read cannot extend the caller's wait.
        deadline = time.monotonic() + BUDGET
        task = self.worker.submit(self._fetch, request, deadline)
        try:
            return task.result(timeout=remaining(deadline))
        except (TimeoutError, httpx.TimeoutException) as error:
            task.cancel()
            raise DeadlineExceeded from error
        except (httpx.HTTPError, ValidationError, ValueError, RecursionError) as error:
            raise ProviderError from error

    def _fetch(self, request: ImportRequest, deadline: float) -> list[object]:
        if time.monotonic() < self.blocked_until:
            raise Throttled
        delay = self.next_start - time.monotonic()
        if delay >= remaining(deadline):
            raise DeadlineExceeded
        if delay > 0:
            time.sleep(delay)
        left = remaining(deadline)
        timeout = httpx.Timeout(min(5, left), connect=min(3, left))
        params = dict(q=request.query, limit=request.limit,
                      fields="key,title,author_name,first_publish_year")
        self.next_start = time.monotonic() + 1
        with self.client.stream("GET", SOURCE, params=params, timeout=timeout,
                                follow_redirects=False, headers={"Accept-Encoding": "identity"}) as response:
            if response.status_code == 429:
                self.blocked_until = time.monotonic() + retry_delay(
                    response.headers.get("Retry-After", "1").strip()
                )
                raise Throttled
            if response.status_code != 200:
                raise ProviderError
            body = bytearray()
            for chunk in response.iter_bytes():
                remaining(deadline)
                if len(body) + len(chunk) > MAX_BYTES:
                    raise ProviderError
                body.extend(chunk)
        remaining(deadline)
        payload = json.loads(body.decode("utf-8"), parse_constant=invalid_constant)
        envelope = SearchEnvelope.model_validate(payload)
        if len(envelope.docs) > request.limit:
            raise ProviderError
        return envelope.docs
