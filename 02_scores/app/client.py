import json
from concurrent.futures import ThreadPoolExecutor
from time import monotonic

import httpx

from .config import BUDGET, MAX_BYTES, SOURCE
from .schemas import Snapshot


class SourceError(Exception):
    def __init__(self, status: int = 502, code: str = "invalid_source"):
        super().__init__(code)
        self.status = status
        self.code = code


def remaining(deadline: float) -> float:
    left = deadline - monotonic()
    if left <= 0:
        raise TimeoutError
    return left


class Source:
    def __init__(self, client: httpx.Client, worker: ThreadPoolExecutor):
        self.client = client
        self.worker = worker

    def fetch(self) -> Snapshot:
        deadline = monotonic() + BUDGET
        future = self.worker.submit(self._read, deadline)
        try:
            return future.result(timeout=remaining(deadline))
        except (TimeoutError, httpx.TimeoutException) as exc:
            future.cancel()
            raise SourceError(504, "source_timeout") from exc
        except (httpx.HTTPError, ValueError, RecursionError) as exc:
            raise SourceError from exc

    def _read(self, deadline: float) -> Snapshot:
        left = remaining(deadline)
        timeout = httpx.Timeout(min(5, left), connect=min(3, left))
        with self.client.stream("GET", SOURCE, timeout=timeout, follow_redirects=False,
                                headers={"Accept-Encoding": "identity"}) as response:
            if response.status_code == 429:
                raise SourceError(503, "throttled")
            if response.status_code != 200:
                raise SourceError
            body = bytearray()
            for chunk in response.iter_bytes():
                remaining(deadline)
                if len(body) + len(chunk) > MAX_BYTES:
                    raise SourceError
                body.extend(chunk)
        remaining(deadline)
        return Snapshot.model_validate(json.loads(body.decode("utf-8")))
