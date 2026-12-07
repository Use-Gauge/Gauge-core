"""Each rule in the client's docstring, attacked.

These responses are written by hand because they imitate failures, which cannot
be recorded on demand. Everything about the shape of real data is tested against
recorded responses instead.
"""

from collections.abc import Callable
from decimal import Decimal

import httpx
import pytest

from gauge.horizon.client import (
    BudgetExceeded,
    HorizonClient,
    HorizonError,
    ResponseTooLarge,
)

POOL = "a" * 64


def make(
    handler: Callable[[httpx.Request], httpx.Response], **options: int
) -> tuple[HorizonClient, list[int], list[httpx.Request]]:
    seen: list[httpx.Request] = []
    slept: list[int] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    client = HorizonClient(
        "https://horizon.test",
        transport=httpx.MockTransport(record),
        sleep=slept.append,
        **options,
    )
    return client, slept, seen


def page(*tokens: str) -> httpx.Response:
    records = [{"paging_token": t} for t in tokens]
    link = {"href": "https://attacker.test/next"}
    return httpx.Response(
        200, json={"_links": {"next": link}, "_embedded": {"records": records}}
    )


def test_next_page_is_asked_of_the_configured_host_by_token() -> None:
    answers = iter([page("7", "9"), page()])
    client, _, seen = make(lambda r: next(answers))
    first = client.trades(POOL)
    assert first.next_cursor == "9"
    assert client.trades(POOL, first.next_cursor).records == []
    # The response offered a link to another host; it was not used.
    assert [r.url.host for r in seen] == ["horizon.test", "horizon.test"]
    assert seen[1].url.params["cursor"] == "9"
    assert seen[0].url.params["limit"] == "200"
    assert seen[0].headers["User-Agent"] == "gauge-core/0.1"


def test_the_page_size_can_be_reduced() -> None:
    client, _, seen = make(lambda r: page("1"), page_limit=5)
    client.pools()
    assert seen[0].url.params["limit"] == "5"


def test_an_oversized_holder_page_is_asked_for_again_in_smaller_pieces() -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        if int(request.url.params["limit"]) > 12:
            return httpx.Response(200, content=b" " * 2000)
        return page("1")

    client, _, seen = make(answer, max_bytes=1000)
    assert client.holders("a" * 64).next_cursor == "1"
    assert [r.url.params["limit"] for r in seen] == ["200", "50", "12"]


def test_a_single_oversized_holder_is_still_refused() -> None:
    client, _, seen = make(
        lambda r: httpx.Response(200, content=b" " * 2000), max_bytes=1000
    )
    with pytest.raises(ResponseTooLarge):
        client.holders("a" * 64)
    assert seen[-1].url.params["limit"] == "1"


def test_each_retry_records_what_it_was_for() -> None:
    answers = iter([httpx.Response(429), httpx.Response(503), page("1")])
    client, _, _ = make(lambda r: next(answers))
    client.pools()
    assert client.stats.retry_causes == {"HTTP 429": 1, "HTTP 503": 1}


def test_an_empty_page_ends_the_walk() -> None:
    client, _, _ = make(lambda r: page())
    assert client.pools().next_cursor is None


def test_a_cursor_that_does_not_advance_is_an_error() -> None:
    client, _, _ = make(lambda r: page("5"))
    with pytest.raises(HorizonError, match="did not advance"):
        client.pools(cursor="5")


def test_redirects_are_refused() -> None:
    away = {"Location": "https://attacker.test/"}
    client, _, seen = make(lambda r: httpx.Response(302, headers=away))
    with pytest.raises(HorizonError, match="302"):
        client.server_info()
    assert len(seen) == 1


def test_retry_after_is_honoured() -> None:
    answers = iter(
        [
            httpx.Response(429, headers={"Retry-After": "7"}),
            httpx.Response(200, json={"ok": True}),
        ]
    )
    client, slept, _ = make(lambda r: next(answers))
    assert client.server_info() == {"ok": True}
    assert slept == [7]
    assert (client.stats.requests, client.stats.retries) == (2, 1)


def test_server_errors_back_off_and_then_give_up() -> None:
    client, slept, seen = make(lambda r: httpx.Response(503), max_attempts=4)
    with pytest.raises(HorizonError, match="503"):
        client.server_info()
    assert len(seen) == 4
    # base 1, 2, 4 seconds, each plus up to the same again
    for waited, base in zip(slept, [1, 2, 4], strict=True):
        assert base <= waited <= 2 * base


def test_connection_failures_are_retried() -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("no route", request=request)

    client, slept, _ = make(fail, max_attempts=3)
    with pytest.raises(HorizonError, match="ConnectError"):
        client.server_info()
    assert len(slept) == 2


def test_client_errors_are_not_retried() -> None:
    client, slept, seen = make(lambda r: httpx.Response(404))
    with pytest.raises(HorizonError, match="404"):
        client.pool(POOL)
    assert (len(seen), slept) == (1, [])


def test_retries_count_against_the_budget() -> None:
    client, _, seen = make(lambda r: httpx.Response(503), budget=2)
    with pytest.raises(BudgetExceeded):
        client.server_info()
    assert len(seen) == 2


def test_an_oversized_body_is_abandoned() -> None:
    client, _, _ = make(
        lambda r: httpx.Response(200, content=b" " * 2000), max_bytes=1000
    )
    with pytest.raises(ResponseTooLarge):
        client.server_info()


@pytest.mark.parametrize("body", [b'{"a": ', b"[1, 2]", b"<html>"])
def test_truncated_or_wrong_bodies_are_errors(body: bytes) -> None:
    client, _, _ = make(lambda r: httpx.Response(200, content=body))
    with pytest.raises(HorizonError):
        client.server_info()


def test_json_fractions_are_never_floats() -> None:
    client, _, _ = make(lambda r: httpx.Response(200, content=b'{"x": 0.1}'))
    assert client.server_info()["x"] == Decimal("0.1")


@pytest.mark.parametrize(
    "pool_id",
    ["", "A" * 64, "a" * 63, "a" * 64 + "/..", "../accounts", "a" * 64 + "\n"],
)
def test_only_a_pool_id_can_reach_the_url(pool_id: str) -> None:
    client, _, seen = make(lambda r: page())
    with pytest.raises(ValueError, match="pool id"):
        client.trades(pool_id)
    assert seen == []
