"""Weekly pool states. Effects are recorded ones, moved to invented ledgers."""

import copy
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from gauge.horizon.client import BudgetExceeded, HorizonError
from gauge.horizon.models import DecodeError, PoolEffect
from gauge.horizon.provider import Page
from gauge.ingest import history

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
T0 = datetime(2026, 1, 1, tzinfo=UTC)


def recorded(kind):
    body = json.loads((FIXTURES / "effects_busy.json").read_text())
    return next(r for r in body["_embedded"]["records"] if r["type"] == kind)


TRADE = recorded("liquidity_pool_trade")
POOL = TRADE["liquidity_pool"]["id"]


def effect(ledger, pool_id=POOL, kind="liquidity_pool_trade", index=1):
    record = copy.deepcopy(TRADE)
    record["type"] = kind
    record["paging_token"] = f"{ledger << 32}-{index}"
    record["liquidity_pool"]["id"] = pool_id
    return record


def feed(*records, size=2):
    """A newest-first feed that honours its cursor, as Horizon's does."""

    def key(token):
        return tuple(int(part) for part in token.split("-"))

    ordered = sorted(records, key=lambda r: key(r["paging_token"]), reverse=True)

    def pages(cursor):
        after = [r for r in ordered if key(r["paging_token"]) < key(cursor)][:size]
        return Page(after, after[-1]["paging_token"] if after else None)

    return pages


def test_the_last_effect_of_the_ledger_is_the_state():
    pages = feed(effect(9), effect(10, index=1), effect(10, index=2), effect(11))
    found = history.state_at(pages, POOL, 10, 5)
    assert isinstance(found, PoolEffect)
    assert found.paging_token == f"{10 << 32}-2"


def test_another_pools_effects_are_passed_over():
    others = [effect(n, pool_id="f" * 64) for n in range(5, 10)]
    found = history.state_at(feed(effect(4), *others), POOL, 10, 5)
    assert isinstance(found, PoolEffect)
    assert found.paging_token == f"{4 << 32}-1"


@pytest.mark.parametrize(
    ("records", "max_pages", "reason"),
    [
        ([], 5, history.BEFORE_HISTORY),
        ([effect(11)], 5, history.BEFORE_HISTORY),
        ([effect(n, pool_id="f" * 64) for n in range(1, 9)], 2, history.NOT_REACHED),
        (
            [effect(4), effect(5, kind="liquidity_pool_revoked")],
            5,
            history.UNREAD_EFFECT,
        ),
    ],
)
def test_a_state_that_cannot_be_read_says_why(records, max_pages, reason):
    assert history.state_at(feed(*records), POOL, 10, max_pages) == reason


def test_a_feed_that_ignores_the_cursor_is_refused():
    with pytest.raises(DecodeError, match="too recent"):
        history.state_at(lambda _: Page([effect(11)], "1-1"), POOL, 10, 5)


def failing(error):
    def pages(_):
        raise error

    return pages


def test_a_state_horizon_will_not_serve_is_unknown_and_not_the_end_of_the_run():
    pages = failing(HorizonError("HTTP 503"))
    assert history.state_at(pages, POOL, 10, 5) == history.NOT_ANSWERED


def test_running_out_of_requests_is_not_mistaken_for_a_quiet_pool():
    with pytest.raises(BudgetExceeded):
        history.state_at(failing(BudgetExceeded("spent")), POOL, 10, 5)


def closed_at(ledger):
    return T0 + timedelta(seconds=5 * ledger)


@pytest.mark.parametrize(
    ("seconds", "ledger"), [(50, 10), (52, 10), (54, 10), (55, 11), (500, 100)]
)
def test_the_ledger_is_the_last_one_closed_by_then(seconds, ledger):
    at = T0 + timedelta(seconds=seconds)
    assert history.last_ledger_by(at, 1, 100, closed_at) == ledger


def test_a_moment_before_the_history_is_refused():
    with pytest.raises(ValueError, match="before ledger 20"):
        history.last_ledger_by(T0, 20, 100, closed_at)


class Server:
    def __init__(self, first, last):
        self.info = {
            "horizon_version": "test",
            "history_elder_ledger": first,
            "history_latest_ledger": last,
            "history_latest_ledger_closed_at": closed_at(last).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            ),
        }

    def server_info(self):
        return self.info


def test_moments_are_weekly_and_stay_inside_the_history():
    day = 86400 // 5
    _, found = history.moments(Server(day, 23 * day + 100), closed_at, 10)
    # The oldest usable day is the third, a day after the history begins.
    assert [m.at for m in found] == [T0 + timedelta(days=d) for d in (2, 9, 16, 23)]
    assert [closed_at(m.ledger) for m in found] == [m.at for m in found]


def test_a_row_is_a_state_or_a_reason_and_never_both():
    moment = history.Moment(T0, 10)
    known = history.row(POOL, moment, history.state_at(feed(effect(4)), POOL, 10, 5))
    state = TRADE["liquidity_pool"]
    assert known["status"] == "OK"
    assert "reason" not in known
    assert [known["asset_a"], known["asset_b"]] == [
        r["asset"] for r in state["reserves"]
    ]
    assert [known["reserve_a"], known["reserve_b"]] == [
        r["amount"] for r in state["reserves"]
    ]
    assert known["total_shares"] == state["total_shares"]
    unknown = history.row(POOL, moment, history.BEFORE_HISTORY)
    assert unknown == {
        "pool_id": POOL,
        "at": "2026-01-01T00:00:00+00:00",
        "ledger": 10,
        "status": "UNKNOWN",
        "reason": history.BEFORE_HISTORY,
    }
