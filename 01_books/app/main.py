import logging
import os
import sqlite3
import time
from collections.abc import AsyncIterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from . import db
from .client import DeadlineExceeded, Library, ProviderError, Throttled
from .config import DATABASE, MAX_BYTES
from .router import router
from .schemas import ErrorResponse
from .service import Books

log = logging.getLogger("uvicorn.error")


def error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(ErrorResponse(code=code, message=message).model_dump(), status)


class BodyLimit:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        size = 0

        async def bounded() -> Message:
            nonlocal size
            message = await receive()
            size += len(message.get("body", b""))
            if size > MAX_BYTES:
                raise HTTPException(413)
            return message

        await self.app(scope, bounded if scope["type"] == "http" else receive, send)


def create_app(path: Path = DATABASE, transport: httpx.BaseTransport | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        logging.getLogger("uvicorn.access").disabled = True
        connect = db.factory(path)
        db.initialize(path, connect)
        contact = os.getenv("BOOKS_CONTACT", "").strip()
        agent = "LocalBooksPractice/1.0" + (f" ({contact})" if contact else "")
        with httpx.Client(transport=transport, trust_env=False,
                          headers={"User-Agent": agent}) as client, ThreadPoolExecutor(1) as worker:
            app.state.books = Books(connect, Library(client, worker))
            yield

    app = FastAPI(title="Local books", lifespan=lifespan)
    app.include_router(router)
    app.add_middleware(BodyLimit)

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError) -> JSONResponse:
        return error(422, "validation", "Check the request fields and limits.")

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        if exc.status_code == 413:
            return error(413, "too_large", "Request exceeds 1 MiB.")
        return error(exc.status_code, "request_error", "Request could not be processed.")

    @app.exception_handler(ProviderError)
    async def provider(request: Request, exc: ProviderError) -> JSONResponse:
        if isinstance(exc, Throttled):
            return error(503, "throttled", "Provider rate limit reached. Try later.")
        if isinstance(exc, DeadlineExceeded):
            return error(504, "timeout", "Provider timed out.")
        return error(502, "provider", "Unable to retrieve usable books.")

    @app.exception_handler(sqlite3.OperationalError)
    async def storage(request: Request, exc: sqlite3.OperationalError) -> JSONResponse:
        if getattr(exc, "sqlite_errorcode", 0) & 255 in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
            return error(503, "busy", "Database busy. Try again.")
        return error(500, "storage", "Storage unavailable.")

    @app.middleware("http")
    async def local_only(request: Request, call_next: RequestResponseEndpoint) -> Response:
        start = time.monotonic()
        host = request.headers.get("host", "")
        origin = request.headers.get("origin")
        name, separator, port = host.partition(":")
        if (len(request.headers.getlist("host")) != 1
                or name not in {"127.0.0.1", "localhost"}
                or (separator and (not port.isdigit() or len(port) > 5 or int(port) > 65535))):
            response = error(400, "host", "Use a local host.")
        elif request.method == "POST" and origin is not None and (
            len(request.headers.getlist("origin")) != 1 or origin != f"http://{host}"
        ):
            response = error(403, "origin", "Cross-origin import denied.")
        else:
            try:
                response = await call_next(request)
            except Exception:
                # Last boundary for unexpected failures. Never echo exceptions or input.
                response = error(500, "internal", "Unexpected service error.")
        log.info("id=%s duration_ms=%.1f status=%d counts=%s", uuid4().hex,
                 (time.monotonic() - start) * 1000, response.status_code,
                 getattr(request.state, "counts", {}))
        return response

    return app


app = create_app()
