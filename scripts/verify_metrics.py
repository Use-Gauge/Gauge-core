"""Independent check of Gauge's metrics. Imports nothing from gauge_metrics.

Each result below is computed by a different route than the production code:

  IL         by simulating the pool: hold the deposit, let the pool rebalance
             to the new price along x*y=k, compare the two values. The closed
             form 2*sqrt(r)/(1+r)-1 is never used. Exact (Fraction) when r is a
             rational square, otherwise a 60-digit Decimal.
  fee yield  from raw reserves and shares, directly.
  drawdown   by brute force over every (earlier, later) pair, no running peak.
  HHI        in Fraction arithmetic.

    python3 scripts/verify_metrics.py            # print the table
    python3 scripts/verify_metrics.py --json     # machine-readable, used by the tests
"""

from __future__ import annotations

import json
import sys
from decimal import Decimal, getcontext
from fractions import Fraction

getcontext().prec = 60


def il_by_simulation(r: Fraction) -> Fraction | Decimal:
    """Deposit x0=1e6 A and y0=1e6 B at price 1; move the price to r."""
    x0 = Fraction(10**6)
    y0 = Fraction(10**6)
    k = x0 * y0
    hold = x0 * r + y0  # value of the deposit, in B, at the new price
    # After arbitrage the pool price is y/x = r with x*y = k, so
    # x = sqrt(k/r), y = sqrt(k*r). Exact when k/r is a rational square.
    kr = k / r
    num_root = _exact_sqrt(kr.numerator)
    den_root = _exact_sqrt(kr.denominator)
    if num_root is not None and den_root is not None:
        x = Fraction(num_root, den_root)
        y = k / x
        return (x * r + y) / hold - 1
    # not a rational square: high-precision decimal, same simulation
    xd = (Decimal(kr.numerator) / Decimal(kr.denominator)).sqrt()
    yd = Decimal(k.numerator) / xd
    rd = Decimal(r.numerator) / Decimal(r.denominator)
    return (xd * rd + yd) / (Decimal(hold.numerator) / Decimal(hold.denominator)) - 1


def _exact_sqrt(n: int) -> int | None:
    from math import isqrt

    s = isqrt(n)
    return s if s * s == n else None


def fee_yield(res0, shares0, res1, shares1) -> Fraction | Decimal:
    """(sqrt(x*y)/S) now over entry, minus one, from raw reserves."""
    k0, k1 = Fraction(res0[0] * res0[1]), Fraction(res1[0] * res1[1])
    a, b = _exact_sqrt_frac(k0), _exact_sqrt_frac(k1)
    if a is not None and b is not None:
        return (b / Fraction(shares1)) / (a / Fraction(shares0)) - 1
    d0 = Decimal(k0.numerator) / Decimal(k0.denominator)
    d1 = Decimal(k1.numerator) / Decimal(k1.denominator)
    return (d1.sqrt() / Decimal(shares1)) / (d0.sqrt() / Decimal(shares0)) - 1


def _exact_sqrt_frac(f: Fraction) -> Fraction | None:
    n, d = _exact_sqrt(f.numerator), _exact_sqrt(f.denominator)
    return None if n is None or d is None else Fraction(n, d)


def drawdown_bruteforce(series: list[Fraction]) -> Fraction:
    worst = Fraction(0)
    for i in range(len(series)):
        for j in range(i + 1, len(series)):
            worst = min(worst, series[j] / series[i] - 1)
    return worst


def hhi(balances: list[Fraction]) -> Fraction:
    total = sum(balances)
    return sum((b / total) ** 2 for b in balances)


def frac(s: str) -> Fraction:
    return Fraction(s)


def results() -> dict:
    out: dict = {"il": [], "fee_yield": [], "drawdown": [], "hhi": []}
    for r in ["1", "4", "9", "1/4", "1/9", "16/9", "100", "1000000", "1/1000000"]:
        v = il_by_simulation(frac(r))
        out["il"].append(
            {
                "r": r,
                "value": str(Fraction(v)) if isinstance(v, Fraction) else str(v),
                "exact": isinstance(v, Fraction),
            }
        )
    v = il_by_simulation(Fraction(2))
    out["il"].append({"r": "2", "value": str(v), "exact": False})

    # (entry reserves, entry shares, now reserves, now shares)
    for case in [
        ((1000, 1000), 1000, (1010, 1010), 1000),  # +1% sqrt(k): 1.0%
        ((1000, 1000), 1000, (2000, 2000), 2000),  # proportional deposit: 0
        ((1000, 4000), 100, (2000, 2000), 100),  # pure price move, k fixed: 0
        ((1000, 1000), 1000, (500, 500), 500),  # proportional withdraw: 0
    ]:
        v = fee_yield(*case)
        out["fee_yield"].append(
            {
                "case": str(case),
                "value": str(Fraction(v)) if isinstance(v, Fraction) else str(v),
                "exact": isinstance(v, Fraction),
            }
        )

    for s in [
        ["100", "120", "60", "80"],
        ["100", "50", "200"],
        ["1", "2", "3"],
        ["3", "1"],
        ["5"],
    ]:
        v = drawdown_bruteforce([Fraction(x) for x in s])
        out["drawdown"].append({"series": s, "value": str(v)})

    for b in [["1", "1"], ["3", "1"], ["1", "1", "1", "1"], ["97", "1", "1", "1"]]:
        out["hhi"].append({"balances": b, "value": str(hhi([Fraction(x) for x in b]))})
    return out


if __name__ == "__main__":
    res = results()
    if "--json" in sys.argv:
        print(json.dumps(res))
    else:
        for name, rows in res.items():
            print(f"\n{name}")
            for row in rows:
                print("  ", row)
