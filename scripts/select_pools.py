"""Choose the survey's pools from a census, by rule.

    uv run python scripts/select_pools.py data/census/NAME

Writes data/pools.json. Reserves of different assets cannot be compared, so
"largest" and the thin bands are measured in XLM and cover pools with an XLM
leg. Where a rule has more candidates than places, the lowest pool ids are
taken: an id is a hash, so that is an arbitrary pick nobody chose.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from gauge.amounts import STROOPS_PER_UNIT
from gauge.store import manifest, parquet

OUT = Path(__file__).resolve().parent.parent / "data" / "pools.json"

LARGEST = 12
NO_XLM = 4
THIN_BANDS = ((10, 100, 3), (100, 1_000, 3), (1_000, 10_000, 3))  # XLM, places
STALE = 4


def xlm(row: dict[str, Any]) -> int:
    for side in ("a", "b"):
        if row[f"asset_{side}"] == "native":
            return int(row[f"reserve_{side}"])
    return 0


def select(rows: list[dict[str, Any]], elder_ledger: int) -> list[dict[str, Any]]:
    # A pool with one holder has no one to compare outcomes across.
    shared = [r for r in rows if r["total_trustlines"] > 1]
    active = [r for r in shared if r["last_modified_ledger"] >= elder_ledger]
    chosen: dict[str, dict[str, Any]] = {}

    def take(candidates: list[dict[str, Any]], places: int, why: str) -> None:
        fresh = [r for r in candidates if r["pool_id"] not in chosen][:places]
        for row in fresh:
            chosen[row["pool_id"]] = {
                "id": row["pool_id"],
                "assets": [row["asset_a"], row["asset_b"]],
                "rationale": why,
            }

    def by_xlm(row: dict[str, Any]) -> tuple[int, str]:
        return -xlm(row), row["pool_id"]

    take(sorted(active, key=by_xlm), LARGEST, "among the largest by XLM reserve")
    take(
        sorted(
            (r for r in active if "native" not in (r["asset_a"], r["asset_b"])),
            key=lambda r: (-r["total_trustlines"], r["pool_id"]),
        ),
        NO_XLM,
        "no XLM leg: among the most trustlines",
    )
    for low, high, places in THIN_BANDS:
        band = [
            r
            for r in active
            if low * STROOPS_PER_UNIT <= xlm(r) < high * STROOPS_PER_UNIT
        ]
        take(
            sorted(band, key=lambda r: r["pool_id"]),
            places,
            f"thin: {low:,} to {high:,} XLM, lowest pool id",
        )
    stale = [r for r in shared if r["last_modified_ledger"] < elder_ledger]
    take(
        sorted(stale, key=by_xlm),
        STALE,
        "stale: unchanged since before retained history, most XLM",
    )
    return list(chosen.values())


def main() -> int:
    directory = Path(sys.argv[1])
    problems = manifest.verify(directory)
    if problems:
        print("; ".join(problems), file=sys.stderr)
        return 1
    record = manifest.read(directory)
    pools = select(
        parquet.read(directory, "pools"), record["history_elder_ledger"]["start"]
    )
    document = {
        "census_sha256": record["files"]["pools.parquet"]["sha256"],
        "census_started_at": record["started_at"],
        "pools": pools,
    }
    OUT.write_text(json.dumps(document, indent=2) + "\n")
    print(f"{len(pools)} pools written to data/{OUT.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
