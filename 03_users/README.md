# CSV user ingestion

Use PowerShell in this folder with Python 3.12. Each exercise has its own environment.
For a fresh setup run

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
```

Keep the servers on loopback with one worker. Use Ctrl+C to stop them.
The apps assume a single trusted operator and have no authentication.

## Import without a server

```powershell
.\.venv\Scripts\python.exe -m app.cli import fixtures/users.csv
.\.venv\Scripts\python.exe -m app.cli import fixtures/users.csv
```

The first run on an empty database prints `{"received":3,"inserted":3,"skipped":0}`.
Repeating it prints `{"received":3,"inserted":0,"skipped":3}`.
The private database lives at var/users.sqlite3. Keep it between runs.

## Import over HTTP

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8003
```

Open [interactive docs](http://127.0.0.1:8003/docs) and send one multipart field called `file` to POST `/users/import`. From another terminal you can also run

```powershell
curl.exe -F "file=@fixtures/users.csv" http://127.0.0.1:8003/users/import
```

## Contract and decisions

Use UTF-8 with an optional BOM and the exact header `name,email` after trimming cells. Quote fields containing commas. Empty physical lines are skipped. Limit the file to 1 MiB and 5,000 data rows. The full HTTP request has 16 KiB extra for multipart framing.
Names must be printable and 1–120 characters after trimming. Email validation checks syntax only. Casefolding the validated address treats case variants as the same account, including potentially distinct case-sensitive local parts. Dots and plus tags remain significant.

Both entry points validate the entire batch before inserting. Repeated keys in a file reject the batch. Existing keys in SQLite leave names unchanged. Bound SQL values preserve apostrophes. A failed transaction rolls back the whole import.

## Verification and troubleshooting

26 offline tests passed with Python 3.12.4 and SQLite 3.45.3. A separate CLI import and two repeat runs (CLI and HTTP) left three distinct rows. SQLite integrity check passed. Dependencies are pinned, including python-multipart 0.0.36 and email-validator 2.4.0. Starlette warns about its HTTPX TestClient adapter.

HTTP 413 means an input limit was exceeded. HTTP 422 covers validation, for example `{"code":"invalid_csv","total_errors":1,"errors":[{"line":2,"code":"invalid_email"}]}`. Fix the listed issues and retry the entire file. At most 20 issues are displayed. Line numbers refer to the final physical line of a parsed record. Line zero denotes a file size error. A fatal parse error can stop the scan early.
For 503, release any SQLite writer and retry. For 500, check storage permissions and free space. CLI exits 0 on success, 1 on file, validation or storage failure and 2 for usage errors. Keep real data outside fixtures.
