from collections.abc import AsyncIterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .client import Source, SourceError
from .local import error, protect
from .router import router


def create_app(transport: httpx.BaseTransport | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        with httpx.Client(transport=transport, trust_env=False,
                          headers={"User-Agent": "LocalScores/1.0"}) as client, ThreadPoolExecutor(1) as worker:
            app.state.source = Source(client, worker)
            yield

    app = FastAPI(title="Score analysis", lifespan=lifespan)
    protect(app, 8002)
    app.include_router(router)

    @app.exception_handler(SourceError)
    async def unavailable(request: Request, exc: SourceError) -> JSONResponse:
        return error(exc.status, exc.code)

    return app


app = create_app()
