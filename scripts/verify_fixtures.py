"""Check the recorded responses against their manifest.

uv run python scripts/verify_fixtures.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from gauge.horizon.recorded import verify

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures"


def main() -> int:
    problems = verify(FIXTURES)
    for problem in problems:
        print(problem)
    print(f"{len(problems)} problem(s) in {FIXTURES.name}/")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
