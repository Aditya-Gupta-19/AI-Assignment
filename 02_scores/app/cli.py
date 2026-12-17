import argparse
import sys
from pathlib import Path

import httpx
from pydantic import ValidationError

from .chart import save
from .config import BUDGET, SUMMARY
from .schemas import Summary


def main(argv: list[str] | None = None, transport: httpx.BaseTransport | None = None) -> int:
    parser = argparse.ArgumentParser(description="Chart one classroom snapshot")
    parser.add_argument("command", choices=["chart"])
    parser.add_argument("--output", type=Path, default=Path("var/scores.png"))
    args = parser.parse_args(argv)
    if args.output.suffix.lower() != ".png":
        parser.error("Choose a .png output")
    try:
        with httpx.Client(transport=transport, trust_env=False, timeout=BUDGET + 2) as client:
            response = client.get(SUMMARY)
            response.raise_for_status()
            summary = Summary.model_validate_json(response.content)
        if summary.average is None:
            print("No scores")
            return 0
        save(summary, args.output)
    except (httpx.HTTPError, ValidationError, OSError, ValueError, RuntimeError):
        print("Could not fetch scores or save the chart.", file=sys.stderr)
        return 1
    print(f"Average: {summary.average:.2f}")
    print(f"Saved {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
