from fastapi import APIRouter, Request, UploadFile

from .schemas import ErrorResponse, ImportSummary, Rejected

router = APIRouter(prefix="/users")


@router.post("/import", responses={
    413: {"model": ErrorResponse | Rejected},
    422: {"model": ErrorResponse | Rejected},
    503: {"model": ErrorResponse},
})
def upload(request: Request, file: UploadFile) -> ImportSummary:
    summary = request.app.state.importer.import_users(file.file)
    request.state.counts = summary.model_dump()
    return summary
