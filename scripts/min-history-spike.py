"""Spike: how much history exists per pool, in units a backtest can use.

    python3 scripts/min-history-spike.py <run-directory> [horizon-days]

Reads trades.jsonl only. Reports, for pools with any trades: span in days,
distinct active UTC days, and how many non-overlapping horizons of the given
length fit inside the observed span. Counts only; no estimate of P&L.
"""

from __future__ import annotations

import json
import statistics
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

run = Path(sys.argv[1])
horizon = int(sys.argv[2]) if len(sys.argv) > 2 else 7

times: dict[str, list[datetime]] = defaultdict(list)
for line in (run / "trades.jsonl").open():
    row = json.loads(line)
    times[row["pool_id"]].append(
        datetime.strptime(row["close_time"], "%Y-%m-%dT%H:%M:%SZ")
    )

spans, days, horizons = [], [], []
for ts in times.values():
    span = (max(ts) - min(ts)).days
    spans.append(span)
    days.append(len({t.date() for t in ts}))
    horizons.append(span // horizon)

n = len(spans)
print(f"pools with trades: {n}  (horizon {horizon}d)")
for name, xs in (("span days", spans), ("active days", days), ("horizons", horizons)):
    q = statistics.quantiles(xs, n=4)
    print(
        f"{name:12s} min {min(xs)}  q1 {q[0]:.0f}  median {q[1]:.0f}  "
        f"q3 {q[2]:.0f}  max {max(xs)}"
    )
for k in (10, 30, 52, 100):
    n_pools = sum(h >= k for h in horizons)
    print(f"pools with >= {k} non-overlapping horizons: {n_pools}")
print(f"total non-overlapping horizons, summed over pools: {sum(horizons)}")
