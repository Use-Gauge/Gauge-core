"""Measure what archiving each survey pool costs, before choosing a window.

    uv run python scripts/measure_backfill.py OUT.json

For each pool and history stream it reads the newest page of 200 records, times
it, and notes how many ledgers the page spans. Pages per day follows from that.
One page is a small sample of a bursty stream, so the result sizes a budget and
nothing more.
"""

from __future__ import annotations

import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from gauge.horizon.client import HorizonClient, HorizonError
from gauge.ingest.cursor import ledger_of

POOLS = Path(__file__).resolve().parent.parent / "data" / "pools.json"


def main() -> int:
    client = HorizonClient(budget=600)
    latest = client.server_info()["history_latest_ledger"]
    results: list[dict[str, Any]] = []
    for pool in json.loads(POOLS.read_text())["pools"]:
        for stream, fetch in (
            ("trades", client.trades),
            ("effects", client.effects),
            ("operations", client.operations),
        ):
            started = time.monotonic()
            result: dict[str, Any] = {"pool_id": pool["id"], "stream": stream}
            try:
                page = fetch(pool["id"], None, "desc")
            except HorizonError as error:
                result["error"] = str(error)[:200]
            else:
                result["records"] = len(page.records)
                if page.records:
                    oldest = ledger_of(page.records[-1]["paging_token"])
                    result["ledgers_back"] = latest - oldest
            result["milliseconds"] = int((time.monotonic() - started) * 1000)
            results.append(result)
            print(result, flush=True)
    document = {
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "latest_ledger": latest,
        "requests": client.stats.requests,
        "retry_causes": client.stats.retry_causes,
        "results": results,
    }
    Path(sys.argv[1]).write_text(json.dumps(document, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
