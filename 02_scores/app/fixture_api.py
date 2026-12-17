from fastapi import FastAPI
from fastapi.responses import Response

from .config import FIXTURE
from .local import protect

app = FastAPI(title="Synthetic score source")
protect(app, 8012)


@app.get("/scores")
def scores() -> Response:
    return Response(FIXTURE.read_bytes(), media_type="application/json")
