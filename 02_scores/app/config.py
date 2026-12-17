from pathlib import Path

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "scores.json"
SOURCE = "http://127.0.0.1:8012/scores"
SUMMARY = "http://127.0.0.1:8002/scores/summary"
MAX_BYTES = 1024 * 1024
BUDGET = 12.0
