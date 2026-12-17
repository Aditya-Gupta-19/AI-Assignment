# Score analysis

Use PowerShell in this folder with Python 3.12. Each exercise has its own environment.
For a fresh setup run

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
```

Keep the servers on loopback with one worker. Use Ctrl+C to stop them.
The apps assume a single trusted operator and have no authentication.

## Run

In three separate terminals in `02_scores`, run one command per terminal in order.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.fixture_api:app --host 127.0.0.1 --port 8012
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8002
.\.venv\Scripts\python.exe -m app.cli chart --output var/scores.png
```

[Source docs](http://127.0.0.1:8012/docs) and [analysis docs](http://127.0.0.1:8002/docs) are available while running.

## Contract and decisions

GET `/scores` serves synthetic data from fixtures/scores.json. GET `/scores/summary` on port 8002 fetches it once over HTTP. Neither accepts a URL or path. Example response

```json
{"count":3,"average":58.333333333333336,"items":[{"student_id":"S01","score":0},{"student_id":"S02","score":75},{"student_id":"S03","score":100}]}
```

One assessment, one equally weighted score per unique trimmed ID. Keep IDs printable and 1–32 characters. Scores must be finite JSON numbers from 0 to 100. Up to 30 observations fit the intended chart. A zero contributes to the denominator. Partial data could bias the mean, so any invalid observation rejects the whole snapshot. Empty items yield a null average, “No scores” and no new chart.

The CLI plots the ordered observations and full-precision mean from one response. It replaces the PNG only after a successful save. An earlier PNG may remain on disk after failure or an empty class. Only a new Saved message confirms a new chart.

## Verification and troubleshooting

26 offline tests passed on Python 3.12.4, including the mean, bar geometry, validation, provider failures and atomic output. The live loopback check printed 58.33 and saved var/scores.png. Matplotlib 3.11.2 uses Agg. See requirements.txt for exact pins. Starlette warns about its HTTPX TestClient adapter.

If the CLI fails, check both ports and the destination permissions. HTTP 502 covers unreachable or invalid sources, 503 throttling and 504 timeouts. Check the fixture size (1 MiB decoded maximum) and its JSON fields. CLI exits 0 on success, 1 on failure and 2 for usage errors.
