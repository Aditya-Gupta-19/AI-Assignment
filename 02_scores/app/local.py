import logging
import time
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import Response

from .schemas import ErrorResponse


def error(status: int, code: str) -> JSONResponse:
    return JSONResponse(ErrorResponse(code=code).model_dump(), status)


def protect(app: FastAPI, port: int) -> None:
    logging.getLogger("uvicorn.access").disabled = True
    hosts = {f"{name}:{port}" for name in ("localhost", "127.0.0.1")}

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError) -> Response:
        return error(422, "invalid_request")

    @app.exception_handler(HTTPException)
    async def rejected(request: Request, exc: HTTPException) -> Response:
        return error(exc.status_code, "request_error")

    @app.middleware("http")
    async def guard(request: Request, call_next: RequestResponseEndpoint) -> Response:
        start = time.monotonic()
        hosts_sent = request.headers.getlist("host")
        origins = request.headers.getlist("origin")
        if len(hosts_sent) != 1 or hosts_sent[0] not in hosts:
            response = error(400, "invalid_host")
        elif request.method == "POST" and origins and origins != [f"http://{hosts_sent[0]}"]:
            response = error(403, "invalid_origin")
        else:
            try:
                response = await call_next(request)
            except Exception:
                # Final boundary. Never include request data or internal error details.
                response = error(500, "internal")
        logging.getLogger("uvicorn.error").info(
            "id=%s duration_ms=%.1f status=%d counts=%s", uuid4().hex,
            (time.monotonic() - start) * 1000, response.status_code,
            getattr(request.state, "counts", {}),
        )
        return response
