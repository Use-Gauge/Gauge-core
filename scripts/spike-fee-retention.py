r"""Spike: do fees stay in the reserves of a classic constant-product pool?

The fee-yield metric assumes fee_bp is taken from the input side and stays in
the pool, so that sqrt(x*y)/shares grows with every trade. This checks that
against recorded liquidity_pool_trade effects, whose embedded `liquidity_pool`
object is the pool state after the effect.

For consecutive trades of one pool with unchanged total_shares:

    reserve_in'  = reserve_in  + dx                     (pool receives all of dx)
    reserve_out' = reserve_out - dy
    dy = floor( y * dx*(10000-f) / (x*10000 + dx*(10000-f)) )   in stroops

and k' >= k. Any pair that fails either check is reported, not dropped.

    python3 scripts/spike-fee-retention.py \
        docs/spikes/data/effects-a468d41d.json <pool-id>

Integer stroop arithmetic only.
"""

from __future__ import annotations

import json
import sys
from decimal import Decimal


def stroops(s: str) -> int:
    d = Decimal(s)
    assert d == d.quantize(Decimal("0.0000001")), s
    return int(d * 10**7)


def main(path: str, pool_id: str) -> int:
    with open(path) as f:
        recs = json.load(f)["_embedded"]["records"]
    foreign = sum(
        1
        for r in recs
        if r["type"] == "liquidity_pool_trade" and r["liquidity_pool"]["id"] != pool_id
    )
    mine = [
        r
        for r in recs
        if r["type"] == "liquidity_pool_trade" and r["liquidity_pool"]["id"] == pool_id
    ]
    mine.sort(key=lambda r: tuple(int(p) for p in r["paging_token"].split("-")))
    print(
        f"effects: {len(recs)}; liquidity_pool_trade: {len(mine) + foreign}; "
        f"for this pool: {len(mine)}; belonging to other pools: {foreign}"
    )

    ok = bad = skipped = 0
    for a, b in zip(mine, mine[1:], strict=False):
        pa, pb = a["liquidity_pool"], b["liquidity_pool"]
        if pa["total_shares"] != pb["total_shares"]:
            skipped += 1
            continue
        res0 = {r["asset"]: stroops(r["amount"]) for r in pa["reserves"]}
        res1 = {r["asset"]: stroops(r["amount"]) for r in pb["reserves"]}
        # `sold` and `bought` are from the POOL's side: the pool sold `sold` (paid
        # it out) and bought `bought` (received it). Established from the reserves
        # themselves; a first version of this script had it backwards.
        asset_in, dx = b["bought"]["asset"], stroops(b["bought"]["amount"])
        asset_out, dy_reported = b["sold"]["asset"], stroops(b["sold"]["amount"])
        f = pb["fee_bp"]
        x, y = res0[asset_in], res0[asset_out]
        dy = (y * dx * (10000 - f)) // (x * 10000 + dx * (10000 - f))
        state_ok = res1[asset_in] == x + dx and res1[asset_out] == y - dy_reported
        formula_ok = dy == dy_reported
        k0 = res0[asset_in] * res0[asset_out]
        k1 = res1[asset_in] * res1[asset_out]
        grew = k1 >= k0
        growth = Decimal(k1 - k0) / Decimal(k0)
        flag = "ok " if (state_ok and formula_ok and grew) else "BAD"
        if flag == "ok ":
            ok += 1
        else:
            bad += 1
        print(
            f"{flag} {b['created_at']} dx={dx} "
            f"dy_reported={dy_reported} dy_formula={dy} "
            f"state_consistent={state_ok} k_growth={growth:.3e}"
        )
    print(
        f"pairs checked: {ok + bad}  consistent: {ok}  inconsistent: {bad}  "
        f"skipped (shares changed): {skipped}"
    )
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
