# Local books · Phase 1 practice

Import a single page of Open Library works and read the saved catalogue offline.
Use one process and one worker on loopback. The CLI needs the local server for both commands.

## Run in Windows PowerShell

From `01_books` with Python 3.12 installed, set up once and start the server.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

In another PowerShell window, also in `01_books`, run

```powershell
.\.venv\Scripts\python.exe -m app.cli import --query "the hobbit" --limit 10
.\.venv\Scripts\python.exe -m app.cli list
.\.venv\Scripts\python.exe -m app.cli list --limit 5 --offset 5
```

Stop with Ctrl+C. Restart with the same Uvicorn command and repeat list without internet.
The database is created automatically in `var/books.sqlite3`. Keep it between runs.
Use [interactive docs](http://127.0.0.1:8001/docs) while online.
An optional `BOOKS_CONTACT` environment variable adds your contact to the upstream User-Agent.

## HTTP contract

POST `/books/import` accepts JSON such as `{"query":"the hobbit","limit":10}`.
Query is printable and 1–100 characters after trimming. Limit is an integer 1–25, default 10.
A successful mixed batch can return HTTP 200 with
`{"received":3,"accepted":1,"invalid":1,"duplicate_in_batch":1}`.
Accepted counts unique valid works processed on this call, including refreshes.
Empty matches give four zeros. A wholly unusable nonempty batch fails with 502.

GET `/books?limit=25&offset=0` reads all saved imports ordered by title then work ID.
Limit ranges from 1 to 100 and offset starts at zero. Both default to the values shown.
An example response is

```json
{
  "items": [{"work_id":"OL1W","title":"Atlas","authors":[],"first_publish_year":null}],
  "total":1, "limit":25, "offset":0
}
```

## Decisions and verification

- [Open Library search](https://openlibrary.org/dev/docs/api/search) supplies work IDs across editions. Two IDs can share a title. The first valid occurrence wins within each batch.
- Missing authors or year cannot erase known metadata. Years must be integers from 1 through this year when known. JSON preserves ordered names containing commas.
- Fetch and validate before opening a write transaction. Bound parameters preserve punctuation. A failed second write rolls back the first.
- One reusable client serializes searches with a one-second gap and a 12-second budget. Follow the [provider usage guidelines](https://openlibrary.org/developers/api). There are no automatic retries.
- Tested on Python 3.12.4 and SQLite 3.45.3. All 45 offline tests passed, including a repeated fixture import, fresh connection, restart without provider access, rollback and contention. Starlette warns that its HTTPX TestClient adapter is deprecated. Versions are pinned in requirements.txt.
- Separate live run for the commands above yielded 10 received, 10 accepted and zero invalid or duplicate. A fresh connection counted 10 rows and a restricted-network restart listed them again. Search results can change.

## Troubleshooting

Errors use JSON such as `{"code":"busy","message":"Database busy. Try again."}`.
CLI exit codes are 0 for success, 1 for connection or service failure and 2 for usage.

| Status | Action |
|---|---|
| 400 / 403 | Use the local address and same browser origin. |
| 413 / 422 | Keep JSON within 1 MiB and check fields, types and bounds. |
| 502 / 504 | Check network and provider availability. Try listing saved works. |
| 503 | Release any SQLite writer or wait for provider throttling to expire. |
| 500 | Check local disk space, permissions and database integrity. |

If startup fails, verify the account owns the data directory and SQLite supports STRICT and JSON. Use a writable temporary directory for pytest. This single-user app has no authentication. Keep it on loopback.
