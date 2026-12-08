"""``python -m gauge.ingest --out data/runs/NAME --pool ID [--pool ID ...]``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from gauge.horizon.client import DEFAULT_URL, HorizonClient, HorizonError
from gauge.horizon.models import DecodeError
from gauge.ingest.snapshot import Plan, snapshot


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m gauge.ingest")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--pool", action="append", required=True, dest="pools")
    parser.add_argument("--max-pages", type=int, default=1, help="per stream")
    parser.add_argument("--order", choices=("asc", "desc"), default="desc")
    parser.add_argument(
        "--window",
        type=int,
        nargs=2,
        metavar=("FIRST_LEDGER", "LAST_LEDGER"),
        help="read exactly these ledgers; overrides --order",
    )
    parser.add_argument("--budget", type=int, default=200, help="total requests")
    parser.add_argument("--horizon", default=DEFAULT_URL)
    args = parser.parse_args(argv)

    client = HorizonClient(args.horizon, budget=args.budget)
    try:
        record = snapshot(
            client,
            args.out,
            args.pools,
            horizon_url=args.horizon,
            plan=Plan(
                order=args.order,
                window=tuple(args.window) if args.window else None,
                max_pages=args.max_pages,
            ),
        )
    except (HorizonError, DecodeError, FileExistsError, ValueError) as error:
        print(f"run failed, no manifest written: {error}", file=sys.stderr)
        return 1
    finally:
        client.close()

    for name, entry in record["files"].items():
        print(f"{name}: {entry['rows']} rows")
    truncated = sum(not s["complete"] for s in record["streams"].values())
    print(f"streams stopped by --max-pages: {truncated}")
    print(f"other pools' effects discarded: {record['foreign_pool_effects_discarded']}")
    for failure in record["failures"]:
        print(
            f"FAILED {failure['stream']} {failure['pool_id'][:8]}: {failure['error']}"
        )
    return 2 if record["failures"] else 0


if __name__ == "__main__":
    sys.exit(main())
