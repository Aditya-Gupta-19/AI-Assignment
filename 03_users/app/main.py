import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from starlette.datastructures import UploadFile
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .config import BODY_LIMIT, DATABASE
from .db import Busy
from .local import error, protect
from .parser import InvalidCSV
from .router import router
from .service import Importer


class UploadGuard:
    """Bound the complete body before parsing. Accept exactly one file part."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] != "POST":
            await self.app(scope, receive, send)
            return
        body = bytearray()
        request = Request(scope, receive)
        async for chunk in request.stream():
            if len(body) + len(chunk) > BODY_LIMIT:
                await error(413, "body_too_large")(scope, receive, send)
                return
            body.extend(chunk)

        delivered = False

        async def replay() -> Message:
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay, send)


async def check_parts(request: Request) -> None:
    # FastAPI has already parsed and cached the bounded form for UploadFile.
    form = await request.form()
    parts = form.multi_items()
    if len(parts) != 1 or parts[0][0] != "file" or not isinstance(parts[0][1], UploadFile):
        raise HTTPException(422)


def create_app(path: Path = DATABASE) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.importer = Importer(path)
        yield

    app = FastAPI(title="Local CSV import", lifespan=lifespan)
    app.include_router(router, dependencies=[Depends(check_parts)])
    app.add_middleware(UploadGuard)
    logging.getLogger("python_multipart.multipart").disabled = True
    protect(app, 8003)

    @app.exception_handler(InvalidCSV)
    async def invalid(request: Request, exc: InvalidCSV) -> JSONResponse:
        request.state.counts = {"errors": exc.report.total_errors}
        return JSONResponse(exc.report.model_dump(), exc.status)

    @app.exception_handler(Busy)
    async def busy(request: Request, exc: Busy) -> JSONResponse:
        return error(503, "busy")

    return app


app = create_app()
