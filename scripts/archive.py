"""Archive the survey pools over one ledger window.

    uv run python scripts/archive.py data/archive/NAME FIRST_LEDGER LAST_LEDGER

One run directory per pool under NAME. A pool that already has a manifest is
skipped, so an interrupted archive is continued by running the same command.
Pools are taken from the end of data/pools.json, which puts the quiet ones
first and the busiest last.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from gauge.horizon.client import DEFAULT_URL, HorizonClient, HorizonError
from gauge.horizon.models import DecodeError
from gauge.ingest.snapshot import Plan, snapshot
from gauge.store import manifest

POOLS = Path(__file__).resolve().parent.parent / "data" / "pools.json"

# Pages of 200 records (holder pages may be smaller). A stream stopped by its
# limit is marked incomplete in the manifest and listed as a gap by the survey.
LIMITS = {"trades": 1500, "effects": 1500, "operations": 25, "holders": 200}


def main() -> int:
    out = Path(sys.argv[1])
    window = (int(sys.argv[2]), int(sys.argv[3]))
    pools = [p["id"] for p in json.loads(POOLS.read_text())["pools"]]
    incomplete = 0
    for number, pool_id in enumerate(reversed(pools), start=1):
        directory = out / pool_id
        if (directory / manifest.NAME).exists():
            continue
        client = HorizonClient(budget=6000, max_attempts=10)
        try:
            record = snapshot(
                client,
                directory,
                [pool_id],
                horizon_url=DEFAULT_URL,
                plan=Plan(window=window, streams=LIMITS),
            )
        except (HorizonError, DecodeError) as error:
            incomplete += 1
            print(f"{number}/{len(pools)} {pool_id[:8]} FAILED {error}", flush=True)
            continue
        finally:
            client.close()
        rows = {k.split(".")[0]: v["rows"] for k, v in record["files"].items()}
        failed = [f["stream"] for f in record["failures"]]
        print(
            f"{number}/{len(pools)} {pool_id[:8]} {rows} "
            f"requests={record['http']['requests']} failed={failed}",
            flush=True,
        )
    return 2 if incomplete else 0


if __name__ == "__main__":
    sys.exit(main())
