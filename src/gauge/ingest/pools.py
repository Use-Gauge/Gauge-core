"""The census: every pool Horizon lists, once.

``python -m gauge.ingest.pools --out data/census/NAME``

``type`` and ``fee_bp`` are counted from the raw records before decoding, so a
pool the decoder rejects is still part of the population figures. The listing is
read over many requests while the chain moves: it is not a single-ledger
snapshot, and the manifest records the ledgers at both ends.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from gauge.horizon import models
from gauge.horizon.client import DEFAULT_URL, HorizonClient, HorizonError
from gauge.horizon.provider import PoolSource
from gauge.ingest.snapshot import pool_row
from gauge.store import manifest, parquet
from gauge.store.schema import SCHEMA_VERSION


def census(
    source: PoolSource,
    directory: Path,
    *,
    horizon_url: str,
    max_pages: int = 2000,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> dict[str, Any]:
    directory.mkdir(parents=True, exist_ok=True)
    if (directory / manifest.NAME).exists():
        raise FileExistsError(f"{directory} already holds a run")
    started = now()
    before = models.decode_server_info(source.server_info())

    rows: dict[str, dict[str, Any]] = {}
    kinds: Counter[str] = Counter()
    rejected: list[dict[str, str]] = []
    cursor = None
    complete = False
    listed = repeated = 0
    pages = 0
    while pages < max_pages and not complete:
        page = source.pools(cursor)
        pages += 1
        complete = page.next_cursor is None
        cursor = page.next_cursor
        for record in page.records:
            listed += 1
            kinds[f"{record.get('type')}/{record.get('fee_bp')}"] += 1
            try:
                row = pool_row(models.decode_pool(record))
            except models.DecodeError as error:
                rejected.append(
                    {"id": str(record.get("id"))[:64], "error": str(error)[:300]}
                )
                continue
            repeated += row["pool_id"] in rows
            rows[row["pool_id"]] = row
    after = models.decode_server_info(source.server_info())

    digest, count = parquet.write(directory, "pools", [rows[k] for k in sorted(rows)])
    record_: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "horizon_url": horizon_url,
        "horizon_version": before.horizon_version,
        "started_at": started.isoformat(timespec="seconds"),
        "finished_at": now().isoformat(timespec="seconds"),
        "history_elder_ledger": {
            "start": before.history_elder_ledger,
            "end": after.history_elder_ledger,
        },
        "history_latest_ledger": {
            "start": before.history_latest_ledger,
            "end": after.history_latest_ledger,
        },
        "complete": complete,
        "pages": pages,
        "records_listed": listed,
        "records_repeated": repeated,
        "types_and_fees": dict(sorted(kinds.items())),
        "rejected": rejected,
        "files": {"pools.parquet": {"sha256": digest, "rows": count}},
    }
    stats = getattr(source, "stats", None)
    if stats is not None:
        record_["http"] = {
            "requests": stats.requests,
            "retries": stats.retries,
            "bytes": stats.bytes,
            "retry_causes": dict(stats.retry_causes),
        }
    manifest.write(directory, record_)
    return record_


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m gauge.ingest.pools")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--horizon", default=DEFAULT_URL)
    args = parser.parse_args(argv)
    client = HorizonClient(args.horizon, budget=3000, max_attempts=10)
    try:
        result = census(client, args.out, horizon_url=args.horizon)
    except (HorizonError, models.DecodeError, FileExistsError) as error:
        print(f"census failed, no manifest written: {error}", file=sys.stderr)
        return 1
    finally:
        client.close()
    print(f"{result['records_listed']} listed, {len(result['rejected'])} rejected")
    print(f"types and fees: {result['types_and_fees']}")
    return 0 if result["complete"] else 2


if __name__ == "__main__":
    sys.exit(main())
