"""Gauge's metrics against scripts/verify_metrics.py, which shares no code with them.

The script computes each metric by a different route (pool simulation, brute
force over pairs, Fraction arithmetic). Agreement here is the check that matters
most: a formula tested only against itself is tested against nothing.
"""

from __future__ import annotations

import importlib.util
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

import pytest

from gauge_metrics.concentration import holder_hhi
from gauge_metrics.exact import PRECISION
from gauge_metrics.impermanent_loss import impermanent_loss
from gauge_metrics.position import fee_yield, sqrt_k_per_share
from gauge_metrics.series import max_drawdown
from gauge_metrics.unknown import Reason, Unknown

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "verify_metrics.py"
spec = importlib.util.spec_from_file_location("verify_metrics", SCRIPT)
assert spec and spec.loader
independent = importlib.util.module_from_spec(spec)
spec.loader.exec_module(independent)
RESULTS = independent.results()

TOLERANCE = Decimal("1e-40")


def as_decimal(s: str) -> Decimal:
    if "/" in s:
        f = Fraction(s)
        with localcontext() as ctx:
            ctx.prec = 60
            return Decimal(f.numerator) / Decimal(f.denominator)
    return Decimal(s)


@pytest.mark.parametrize("row", RESULTS["il"], ids=lambda r: f"r={r['r']}")
def test_il_agrees_with_pool_simulation(row):
    r = as_decimal(row["r"])
    got = impermanent_loss(r)
    want = as_decimal(row["value"])
    assert abs(got - want) <= TOLERANCE, (got, want)


@pytest.mark.parametrize("row", RESULTS["fee_yield"], ids=lambda r: r["case"])
def test_fee_yield_agrees_with_raw_reserves(row):
    (a0, b0), s0, (a1, b1), s1 = eval(row["case"])  # noqa: S307 - own literal tuple
    entry = sqrt_k_per_share(Decimal(a0), Decimal(b0), Decimal(s0))
    now = sqrt_k_per_share(Decimal(a1), Decimal(b1), Decimal(s1))
    got = fee_yield(entry, now)
    assert abs(got - as_decimal(row["value"])) <= TOLERANCE


@pytest.mark.parametrize(
    "row", RESULTS["drawdown"], ids=lambda r: ",".join(r["series"])
)
def test_drawdown_agrees_with_pairwise_bruteforce(row):
    got = max_drawdown([Decimal(x) for x in row["series"]]).max_drawdown
    if len(row["series"]) < 2:
        assert got == Unknown(
            Reason.INSUFFICIENT_OBSERVATIONS
        )  # not computable, not zero
        return
    assert abs(got - as_decimal(row["value"])) <= TOLERANCE


@pytest.mark.parametrize("row", RESULTS["hhi"], ids=lambda r: ",".join(r["balances"]))
def test_hhi_agrees_with_fractions(row):
    got = holder_hhi([Decimal(x) for x in row["balances"]], complete=True)
    assert abs(got - as_decimal(row["value"])) <= TOLERANCE


# --- known-wrong variants -------------------------------------------------
# Plausible mistakes. Each must disagree with the independent result at some r,
# which proves the checks above would notice if the production formula drifted
# toward it. If one of these ever agrees everywhere, the checks have no teeth.
def _sqrt(x: Decimal) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = PRECISION
        return x.sqrt()


WRONG_IL = {
    "sqrt(r)/(1+r) - 1": lambda r: _sqrt(r) / (1 + r) - 1,
    "2*sqrt(r)/(1+r)": lambda r: 2 * _sqrt(r) / (1 + r),
    "1 - 2*sqrt(r)/(1+r)": lambda r: 1 - 2 * _sqrt(r) / (1 + r),
    "2*r/(1+r) - 1": lambda r: 2 * r / (1 + r) - 1,
    "sqrt(r) - 1 (price change only)": lambda r: _sqrt(r) - 1,
    "2*sqrt(r)/(1+r^2) - 1": lambda r: 2 * _sqrt(r) / (1 + r * r) - 1,
}


@pytest.mark.parametrize("name", WRONG_IL)
def test_known_wrong_il_variants_are_caught(name):
    wrong = WRONG_IL[name]
    caught = any(
        abs(wrong(as_decimal(row["r"])) - as_decimal(row["value"])) > TOLERANCE
        for row in RESULTS["il"]
    )
    assert caught, f"{name} agrees with the independent check everywhere"
