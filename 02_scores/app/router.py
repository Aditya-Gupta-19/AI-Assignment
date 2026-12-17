from fastapi import APIRouter, Request

from .schemas import ErrorResponse, Summary
from .service import summarize

router = APIRouter(prefix="/scores")


@router.get("/summary", responses={
    status: {"model": ErrorResponse} for status in (502, 503, 504)
})
def summary(request: Request) -> Summary:
    result = summarize(request.app.state.source)
    request.state.counts = {"count": result.count}
    return result
