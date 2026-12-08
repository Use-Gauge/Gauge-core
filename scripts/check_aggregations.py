"""Does /trade_aggregations count pool trades? Compare it hour by hour.

    uv run python scripts/check_aggregations.py data/archive/NAME OUT.json

For native/USDC, sets each aggregated hour beside the pool's trades in the
archive and the order-book trades Horizon lists for the same pair and hour.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from gauge.amounts import parse
from gauge.horizon.client import HorizonClient
from gauge.store import parquet

POOL = "a468d41d8e9b8f3c7209651608b74b7db7ac9952dcae0cdf24871d1d9c7b0088"
PAIR = {
    "base_asset_type": "native",
    "counter_asset_type": "credit_alphanum4",
    "counter_asset_code": "USDC",
    "counter_asset_issuer": "GA5ZSEJYB37JRC5AVCIA5MOP4RHTM335X2KGX3IHOJAPP5RE34K4KZVN",
}
HOURS = ("2026-12-02T12", "2026-12-04T00")


def orderbook(client: HorizonClient, start: datetime, end: datetime) -> list[int]:
    """XLM amounts of order-book trades in [start, end), newest first."""
    amounts: list[int] = []
    # The aggregation endpoint gives no ledger for an hour, so find the cursor
    # from a ledger known to be earlier and read forward.
    first = 65_766_401
    anchor = datetime(2026, 12, 1, 9, 41, 53, tzinfo=UTC)
    # About 5.05 s a ledger; start 3,000 ledgers early to be safe.
    ledger = first + int((start - anchor).total_seconds() * 100) // 505 - 3000
    cursor = f"{max(ledger, first) << 32}-0"
    while True:
        body = client.get_object(
            "/trades",
            {
                **PAIR,
                "trade_type": "orderbook",
                "order": "asc",
                "limit": "200",
                "cursor": cursor,
            },
        )
        records = body["_embedded"]["records"]
        if not records:
            return amounts
        for record in records:
            closed = datetime.fromisoformat(record["ledger_close_time"])
            if closed >= end:
                return amounts
            if closed >= start:
                amounts.append(parse(record["base_amount"]))
        cursor = records[-1]["paging_token"]


def main() -> int:
    archive, out = Path(sys.argv[1]), Path(sys.argv[2])
    trades = parquet.read(archive / POOL, "trades")
    client = HorizonClient(budget=200)
    hours: list[dict[str, Any]] = []
    for hour in HOURS:
        start = datetime.fromisoformat(f"{hour}:00:00+00:00")
        end = start + timedelta(hours=1)
        window = {
            "start_time": str(int(start.timestamp()) * 1000),
            "end_time": str(int(end.timestamp()) * 1000),
            "resolution": "3600000",
        }
        body = client.get_object("/trade_aggregations", {**PAIR, **window})
        [bucket] = body["_embedded"]["records"]
        pool = [
            t["base_amount"] if t["base_asset"] == "native" else t["counter_amount"]
            for t in trades
            if start <= t["closed_at"] < end
        ]
        book = orderbook(client, start, end)
        hours.append(
            {
                "hour": hour,
                "aggregation_trades": int(bucket["trade_count"]),
                "aggregation_xlm_stroops": parse(bucket["base_volume"]),
                "pool_trades": len(pool),
                "pool_xlm_stroops": sum(pool),
                "orderbook_trades": len(book),
                "orderbook_xlm_stroops": sum(book),
            }
        )
        print(hours[-1], flush=True)
    document = {
        "checked_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "requests": client.stats.requests,
        "hours": hours,
    }
    out.write_text(json.dumps(document, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
