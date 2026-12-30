"""Write the read API's responses as files, from a weekly history.

    python -m gauge_metrics.export HISTORY_DIRECTORY --out DIRECTORY

HISTORY_DIRECTORY is what ``python -m gauge.ingest.history`` wrote. The files
have the paths and shapes of docs/api/openapi.yaml, so a static file host can
stand in for a server:

    snapshots.json   pools.json   pools/<pool id>/metrics.json

Impermanent loss, fee yield and net P&L are reported for a deposit made a given
number of weeks before the newest state. Metrics that need holders or trades
are UNKNOWN here, because a weekly history does not record those.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

from .exact import ONE, dec, quantise
from .position import PnL, net_pnl
from .unknown import Reason, Unknown

WINDOWS = (4, 13, 26, 52)  # weeks
DOCS = "https://github.com/Use-Gauge/Gauge-core/blob/main/docs/metrics.md"
FORMULA = {
    "il": "#il--impermanent-loss",
    "fee_yield": "#fee_yield",
    "net_pnl": "#net_pnl",
    "hhi": "#hhi-top_holder_share",
    "top_holder_share": "#hhi-top_holder_share",
    "max_drawdown": "#max_drawdown",
    "realised_vol": "#realised_vol",
}
NOT_IN_A_HISTORY = ("hhi", "top_holder_share", "max_drawdown", "realised_vol")

State = dict[str, Any]


def text(value: Decimal) -> str:
    """Seven places, and no negative zero."""
    return format(quantise(value) + Decimal(0), "f")


def envelope(
    metric: str, value: Decimal | Unknown, since: State | None = None
) -> dict[str, Any]:
    out: dict[str, Any] = {"metric": metric, "layer": 2}
    if since is not None:
        out["since"] = {"at": since["at"], "ledger": since["ledger"]}
    if isinstance(value, Unknown):
        out |= {"status": "UNKNOWN", "reason": value.reason.value}
    else:
        out |= {"status": "OK", "value": text(value), "unit": "fraction"}
    return out | {"formula_url": DOCS + FORMULA[metric]}


def outcome(entry: State, now: State) -> PnL | Unknown:
    """One share, held from ``entry`` to ``now``."""
    if now["status"] != "OK":
        return Unknown(Reason.INPUT_NOT_RECORDED)
    basis: dict[str, Decimal] = {}
    if entry["status"] == "OK":
        basis = {
            "entry_reserve_a": dec(entry["reserve_a"]),
            "entry_reserve_b": dec(entry["reserve_b"]),
            "entry_shares": ONE,
            "entry_total_shares": dec(entry["total_shares"]),
        }
    return net_pnl(
        shares=ONE,
        total_shares=dec(now["total_shares"]),
        reserve_a=dec(now["reserve_a"]),
        reserve_b=dec(now["reserve_b"]),
        **basis,
    )


def pool_metrics(states: list[State]) -> list[dict[str, Any]]:
    """Envelopes for one pool, whose weekly states are in time order."""
    now = states[-1]
    out = []
    for weeks in WINDOWS:
        if weeks >= len(states):
            continue
        entry = states[-1 - weeks]
        pnl = outcome(entry, now)
        for metric, field in (
            ("net_pnl", "net_fraction"),
            ("il", "impermanent_loss"),
            ("fee_yield", "fee_yield"),
        ):
            value = pnl if isinstance(pnl, Unknown) else getattr(pnl, field)
            out.append(envelope(metric, value, entry))
    missing = Unknown(Reason.INPUT_NOT_RECORDED)
    return out + [envelope(metric, missing) for metric in NOT_IN_A_HISTORY]


def export(history: Path, pools_file: Path) -> dict[str, Any]:
    """Every response, by the path it is served at."""
    manifest = json.loads((history / "manifest.json").read_text())
    content = (history / "states.jsonl").read_bytes()
    digest = hashlib.sha256(content).hexdigest()
    if digest != manifest["files"]["states.jsonl"]["sha256"]:
        raise ValueError("states.jsonl does not match its manifest")
    listing = pools_file.read_bytes()
    if hashlib.sha256(listing).hexdigest() != manifest["pools_sha256"]:
        raise ValueError(f"{pools_file} is not the list this history was made from")

    moments = manifest["moments"]
    states: dict[str, list[State]] = {}
    for line in content.decode().splitlines():
        state = json.loads(line)
        states.setdefault(state["pool_id"], []).append(state)
    for pool_id, series in states.items():
        if [s["at"] for s in series] != [m["at"] for m in moments]:
            raise ValueError(f"{pool_id} does not have one state per moment")

    snapshot = {
        "id": moments[-1]["at"][:10],
        "taken_at": moments[-1]["at"],
        "source": manifest["source"].removeprefix("https://"),
        "content_sha256": digest,
        "ledger_low": moments[0]["ledger"],
        "ledger_high": moments[-1]["ledger"],
    }
    items = []
    files: dict[str, Any] = {"snapshots.json": [snapshot]}
    for pool in json.loads(listing)["pools"]:
        series = states[pool["id"]]
        now = series[-1]
        item = {
            "id": pool["id"],
            "asset_a": pool["assets"][0],
            "asset_b": pool["assets"][1],
            "fee_bp": 30,  # the only fee the protocol has (CAP-0038)
        }
        if now["status"] == "OK":
            if [now["asset_a"], now["asset_b"]] != pool["assets"]:
                raise ValueError(f"{pool['id']} changed its assets")
            item |= {k: now[k] for k in ("reserve_a", "reserve_b", "total_shares")}
        items.append(item)
        files[f"pools/{pool['id']}/metrics.json"] = {
            "pool_id": pool["id"],
            "snapshot": snapshot,
            "metrics": pool_metrics(series),
        }
    files["pools.json"] = {"items": items, "next_cursor": None}
    return files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m gauge_metrics.export")
    parser.add_argument("history", type=Path)
    parser.add_argument("--pools", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        files = export(args.history, args.pools)
    except (OSError, KeyError, ValueError) as error:
        print(f"nothing written: {error}", file=sys.stderr)
        return 1
    for name, body in files.items():
        path = args.out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(body, indent=1) + "\n")
    print(f"{len(files)} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
