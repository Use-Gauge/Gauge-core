"""Decoders run over recorded Horizon responses, then over broken copies."""

import copy
import json
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest

from gauge.horizon import models
from gauge.horizon.models import DecodeError, PoolEffect

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"
BUSY = "a468d41d8e9b8f3c7209651608b74b7db7ac9952dcae0cdf24871d1d9c7b0088"
DEPOSIT = "36009c163d095cc05a20f415f9ae2709993c1430506931075376005ada4696d2"
WITHDRAW = "665b70e69a43cc8cbcef49888a8eab8455f5ab8995e8800a55418f1a2340b8af"
TWICE = "4ed8d49dd64134a2a19e8e2f0f035df095dfe6443a487af5018e6974a2065059"


def load(name: str) -> Any:
    return json.loads((FIXTURES / f"{name}.json").read_text())


def records(name: str) -> list[dict[str, Any]]:
    return list(load(name)["_embedded"]["records"])


def effects(name: str, pool_id: str) -> list[PoolEffect]:
    decoded = (models.decode_effect(r) for r in records(name))
    return [
        e for e in decoded if isinstance(e, PoolEffect) and e.pool.pool_id == pool_id
    ]


def test_recorded_pools_decode() -> None:
    assert len([models.decode_pool(r) for r in records("pools_page")]) == 20
    pool = models.decode_pool(load("pool_busy"))
    assert pool.state.pool_id == BUSY
    assert pool.state.fee_bp == 30
    assert pool.state.reserves[0].asset == "native"


def test_a_pool_untouched_since_before_retention_has_no_modified_time() -> None:
    elder = models.decode_server_info(load("root")).history_elder_ledger
    pools = [models.decode_pool(r) for r in records("pools_page")]
    untimed = [p for p in pools if p.last_modified_time is None]
    assert len(untimed) == 1
    assert untimed[0].last_modified_ledger < elder


def test_the_pool_can_be_on_either_side_of_a_trade() -> None:
    trades = [models.decode_trade(r) for r in records("trades_busy")]
    assert {t.pool_id for t in trades} == {BUSY}
    assert {t.pool_side for t in trades} == {"base", "counter"}


def test_a_recorded_deposit_and_withdrawal_decode() -> None:
    deposit = effects("effects_deposit", DEPOSIT)[0]
    assert deposit.kind == "deposited"
    assert deposit.shares_delta == 57_590_051
    assert [a.stroops for a in deposit.into_pool] == [166_433, 27_322_310_668]
    withdraw = effects("effects_withdraw", WITHDRAW)[0]
    assert withdraw.kind == "withdrew"
    assert withdraw.shares_delta == -2_127_774_221
    assert withdraw.into_pool == ()


def test_a_pools_effect_feed_contains_other_pools() -> None:
    decoded = [models.decode_effect(r) for r in records("effects_busy")]
    pools = {e.pool.pool_id for e in decoded if isinstance(e, PoolEffect)}
    assert BUSY in pools
    assert len(pools) > 1


@pytest.mark.parametrize(
    ("name", "pool_id"),
    [("effects_deposit", DEPOSIT), ("effects_withdraw", WITHDRAW)],
)
def test_reserves_follow_from_the_effects(name: str, pool_id: str) -> None:
    """Each embedded state is the previous one plus what the effect moved.

    This is what lets a reserve series be rebuilt from effects. It holds here
    because no operation in these pages touched the pool twice.
    """
    series = effects(name, pool_id)
    assert len(series) > 1
    for before, after in pairwise(series):
        expected = {a.asset: a.stroops for a in before.pool.reserves}
        for moved in after.into_pool:
            expected[moved.asset] += moved.stroops
        for moved in after.out_of_pool:
            expected[moved.asset] -= moved.stroops
        assert {a.asset: a.stroops for a in after.pool.reserves} == expected
        assert after.pool.total_shares == (
            before.pool.total_shares + after.shares_delta
        )


def test_an_operation_that_trades_twice_embeds_one_state_for_both() -> None:
    """So reserves reconcile per operation, not per effect."""
    series = effects("effects_twice", TWICE)
    operation = series[0].paging_token.split("-")[0]
    first, second = (e for e in series if e.paging_token.startswith(operation))
    assert first.pool == second.pool

    after_operation = next(
        e for e in series if not e.paging_token.startswith(operation)
    )
    expected = {a.asset: a.stroops for a in second.pool.reserves}
    for moved in after_operation.into_pool:
        expected[moved.asset] += moved.stroops
    for moved in after_operation.out_of_pool:
        expected[moved.asset] -= moved.stroops
    assert {a.asset: a.stroops for a in after_operation.pool.reserves} == expected


def test_holders_and_server_info_decode() -> None:
    holders = [models.decode_holder(r, DEPOSIT) for r in records("holders_page")]
    assert len(holders) == 3
    assert all(h.shares >= 0 for h in holders)
    assert models.decode_server_info(load("root")).history_elder_ledger == 59_556_961


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("type", "stable_swap"),
        ("total_shares", "1e7"),
        ("total_shares", 12),
        ("fee_bp", True),
        ("fee_bp", "30"),
        ("fee_bp", 2**63),
        ("total_trustlines", "9999999999999999999"),
        ("total_trustlines", 828),
        ("reserves", []),
        ("id", "../accounts"),
    ],
)
def test_a_wrong_pool_field_is_refused(field: str, value: object) -> None:
    record = load("pool_busy")
    record[field] = value
    with pytest.raises(DecodeError):
        models.decode_pool(record)


def test_a_bad_asset_string_is_refused() -> None:
    record = load("pool_busy")
    record["reserves"][1]["asset"] = "USDC:not-an-issuer"
    with pytest.raises(DecodeError, match="bad asset"):
        models.decode_pool(record)


def test_a_trade_with_a_pool_on_both_sides_or_neither_is_refused() -> None:
    record = records("trades_busy")[0]
    both = copy.deepcopy(record)
    both["base_liquidity_pool_id"] = both["counter_liquidity_pool_id"] = BUSY
    neither = copy.deepcopy(record)
    neither.pop("base_liquidity_pool_id", None)
    neither.pop("counter_liquidity_pool_id", None)
    for broken in (both, neither):
        with pytest.raises(DecodeError, match="exactly one side"):
            models.decode_trade(broken)


def test_an_unrecorded_pool_effect_type_is_named_not_guessed() -> None:
    record = {"type": "liquidity_pool_revoked", "paging_token": "1-1"}
    assert models.decode_effect(record) == models.UnrecognisedPoolEffect(
        "1-1", "liquidity_pool_revoked"
    )
