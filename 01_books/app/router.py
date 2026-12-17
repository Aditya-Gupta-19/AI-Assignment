from typing import Annotated

from fastapi import APIRouter, Query, Request

from .config import PAGE_LIMIT
from .schemas import BookPage, ErrorResponse, ImportRequest, ImportSummary

router = APIRouter(prefix="/books", responses={
    status: {"model": ErrorResponse} for status in (400, 403, 413, 422, 500, 502, 503, 504)
})


@router.post("/import", status_code=200)
def import_books(body: ImportRequest, request: Request) -> ImportSummary:
    result = request.app.state.books.import_books(body)
    request.state.counts = result.model_dump()
    return result


@router.get("")
def list_books(request: Request, limit: Annotated[int, Query(ge=1, le=PAGE_LIMIT)] = 25,
               offset: Annotated[int, Query(ge=0)] = 0) -> BookPage:
    page = request.app.state.books.list_books(limit, offset)
    request.state.counts = {"total": page.total, "returned": len(page.items)}
    return page
