"""Ingestion over recorded records, served through the PoolSource protocol."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from gauge.horizon.client import BudgetExceeded, HorizonError
from gauge.horizon.models import DecodeError
from gauge.horizon.provider import Order, Page, Record
from gauge.ingest.cursor import ledger_of, walk
from gauge.ingest.snapshot import Plan, snapshot
from gauge.store import manifest, parquet

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"
POOL = "36009c163d095cc05a20f415f9ae2709993c1430506931075376005ada4696d2"


def load(name: str) -> Any:
    return json.loads((FIXTURES / f"{name}.json").read_text())


def records(name: str) -> list[Record]:
    return list(load(name)["_embedded"]["records"])


def page_of(items: list[Record], cursor: str | None, size: int) -> Page:
    start = 0
    if cursor is not None:
        start = [r["paging_token"] for r in items].index(cursor) + 1
    found = items[start : start + size]
    return Page(found, found[-1]["paging_token"] if found else None)


class FromFixtures:
    """The deposit pool: its recorded effects and holders, and a derived record."""

    def __init__(self, size: int = 7) -> None:
        self.size = size
        self.effect_records = records("effects_deposit")

    def server_info(self) -> Record:
        return dict(load("root"))

    def pools(self, cursor: str | None = None) -> Page:
        raise NotImplementedError

    def pool(self, pool_id: str) -> Record:
        embedded = next(
            r["liquidity_pool"] for r in self.effect_records if "liquidity_pool" in r
        )
        return {**embedded, "last_modified_ledger": 1, "last_modified_time": None}

    def trades(
        self, pool_id: str, cursor: str | None = None, order: Order = "asc"
    ) -> Page:
        return Page([], None)

    def operations(
        self, pool_id: str, cursor: str | None = None, order: Order = "asc"
    ) -> Page:
        # Recorded newest first; serve it in the order asked for.
        newest_first = records("operations_busy")
        ordered = newest_first if order == "desc" else newest_first[::-1]
        return page_of(ordered, cursor, self.size)

    def effects(
        self, pool_id: str, cursor: str | None = None, order: Order = "asc"
    ) -> Page:
        return page_of(self.effect_records, cursor, self.size)

    def holders(self, pool_id: str, cursor: str | None = None) -> Page:
        return page_of(records("holders_page"), cursor, self.size)


def run(source: FromFixtures, out: Path, max_pages: int = 10) -> dict[str, Any]:
    return snapshot(
        source,
        out,
        [POOL],
        horizon_url="recorded",
        plan=Plan(order="asc", max_pages=max_pages),
    )


@pytest.mark.parametrize("stop_after", [1, 2])
def test_resuming_from_the_saved_cursor_equals_one_walk(stop_after: int) -> None:
    source = FromFixtures(size=7)

    def fetch(cursor: str | None) -> Page:
        return source.effects(POOL, cursor)

    whole = walk(fetch, max_pages=10)
    head = walk(fetch, max_pages=stop_after)
    tail = walk(fetch, start=head.last, max_pages=10)
    assert head.records + tail.records == whole.records
    assert tail.last == whole.last
    assert whole.complete and tail.complete and not head.complete


def test_a_run_records_what_it_read_and_where_it_stopped(tmp_path: Path) -> None:
    record = run(FromFixtures(), tmp_path)
    assert manifest.verify(tmp_path) == []
    assert record["failures"] == []
    assert record["history_elder_ledger"] == {"start": 59556961, "end": 59556961}
    effects = record["streams"][f"{POOL}/effects"]
    assert effects["records"] == 20
    assert effects["complete"] is True
    assert effects["last"] == records("effects_deposit")[-1]["paging_token"]
    assert parquet.read(tmp_path, "holders")[0]["pool_id"] == POOL


def test_other_pools_effects_are_not_stored(tmp_path: Path) -> None:
    record = run(FromFixtures(), tmp_path)
    stored = parquet.read(tmp_path, "effects")
    embedded = [
        r["liquidity_pool"]["id"]
        for r in records("effects_deposit")
        if "liquidity_pool" in r
    ]
    assert {r["pool_id"] for r in stored} == {POOL}
    assert len(stored) == embedded.count(POOL)
    assert record["foreign_pool_effects_discarded"] == len(embedded) - len(stored)
    assert record["foreign_pool_effects_discarded"] > 0


def test_stored_deltas_account_for_every_change_in_reserves(tmp_path: Path) -> None:
    run(FromFixtures(), tmp_path)
    stored = parquet.read(tmp_path, "effects")
    for before, after in zip(stored, stored[1:], strict=False):
        assert after["reserve_a"] == before["reserve_a"] + after["delta_a"]
        assert after["reserve_b"] == before["reserve_b"] + after["delta_b"]


def test_the_same_input_gives_the_same_table_hashes(tmp_path: Path) -> None:
    first = run(FromFixtures(), tmp_path / "one")
    second = run(FromFixtures(size=3), tmp_path / "two", max_pages=20)
    assert first["files"] == second["files"]


def test_a_failed_stream_is_listed_and_contributes_no_rows(tmp_path: Path) -> None:
    class Failing(FromFixtures):
        def effects(
            self, pool_id: str, cursor: str | None = None, order: Order = "asc"
        ) -> Page:
            if cursor is not None:
                raise HorizonError("503 after 6 attempts")
            return super().effects(pool_id, cursor, order)

    record = run(Failing(), tmp_path)
    assert [f["stream"] for f in record["failures"]] == ["effects"]
    assert record["files"]["effects.parquet"]["rows"] == 0
    assert record["foreign_pool_effects_discarded"] == 0
    assert f"{POOL}/effects" not in record["streams"]


def test_running_out_of_budget_leaves_no_manifest(tmp_path: Path) -> None:
    class Broke(FromFixtures):
        def holders(self, pool_id: str, cursor: str | None = None) -> Page:
            raise BudgetExceeded("budget")

    with pytest.raises(BudgetExceeded):
        run(Broke(), tmp_path)
    assert not (tmp_path / manifest.NAME).exists()


def test_a_finished_run_is_never_overwritten(tmp_path: Path) -> None:
    run(FromFixtures(), tmp_path)
    with pytest.raises(FileExistsError):
        run(FromFixtures(), tmp_path)


@pytest.mark.parametrize("size", [1, 3, 7, 50])
def test_a_walk_stops_exactly_at_the_last_ledger_of_the_window(size: int) -> None:
    source = FromFixtures(size=size)
    everything = source.effect_records
    through = ledger_of(everything[9]["paging_token"])
    walked = walk(
        lambda c: source.effects(POOL, c), max_pages=100, through_ledger=through
    )
    expected = [r for r in everything if ledger_of(r["paging_token"]) <= through]
    assert walked.records == expected
    assert walked.complete
    assert walked.last == expected[-1]["paging_token"]


def test_a_window_starts_at_its_first_ledger_and_reads_forward(tmp_path: Path) -> None:
    asked: list[tuple[str, str | None, Order]] = []

    class Spy(FromFixtures):
        def effects(
            self, pool_id: str, cursor: str | None = None, order: Order = "asc"
        ) -> Page:
            asked.append(("effects", cursor, order))
            return Page([], None)

        def operations(
            self, pool_id: str, cursor: str | None = None, order: Order = "asc"
        ) -> Page:
            asked.append(("operations", cursor, order))
            return Page([], None)

    record = snapshot(
        Spy(),
        tmp_path,
        [POOL],
        horizon_url="recorded",
        plan=Plan(order="desc", window=(10, 20)),
    )
    assert asked == [
        ("effects", f"{10 << 32}-0", "asc"),
        ("operations", f"{10 << 32}", "asc"),
    ]
    assert record["window_ledgers"] == [10, 20]


def test_operations_are_stored_with_their_type(tmp_path: Path) -> None:
    run(FromFixtures(), tmp_path)
    types = {r["type"] for r in parquet.read(tmp_path, "operations")}
    assert types == {"path_payment_strict_receive", "path_payment_strict_send"}


def test_streams_left_out_of_the_plan_are_not_read(tmp_path: Path) -> None:
    record = snapshot(
        FromFixtures(),
        tmp_path,
        [POOL],
        horizon_url="recorded",
        plan=Plan(streams={"holders": 5}),
    )
    assert list(record["streams"]) == [f"{POOL}/holders"]


def tokens(*numbers: int) -> list[Record]:
    return [{"paging_token": f"{n}-1"} for n in numbers]


def pages(*batches: list[Record]) -> Callable[[str | None], Page]:
    """A server that answers with these pages, whatever cursor it is given."""
    left = [Page(b, b[-1]["paging_token"]) for b in batches] + [Page([], None)]
    return lambda cursor: left.pop(0)


def test_a_record_repeated_on_the_next_page_is_kept_once() -> None:
    got = walk(pages(tokens(1, 2, 3), tokens(2, 3, 4)), max_pages=9, order="asc")
    assert got.records == tokens(1, 2, 3, 4)
    assert got.duplicates == 2


@pytest.mark.parametrize("order", ["asc", None])
def test_two_records_with_one_token_fail(order: Order | None) -> None:
    changed = [{"paging_token": "2-1", "amount": "5"}]
    with pytest.raises(DecodeError, match="share the token 2-1"):
        walk(pages(tokens(1, 2), changed), max_pages=9, order=order)


@pytest.mark.parametrize(
    ("order", "good", "bad"),
    [("asc", (9, 10, 11), (9, 11, 10)), ("desc", (11, 10, 9), (10, 11, 9))],
)
def test_a_stream_that_goes_back_fails(
    order: Order, good: tuple[int, ...], bad: tuple[int, ...]
) -> None:
    # 9 to 10 also shows tokens are compared as numbers, not as text.
    assert len(walk(pages(tokens(*good)), max_pages=9, order=order).records) == 3
    with pytest.raises(DecodeError, match="out of order"):
        walk(pages(tokens(*bad)), max_pages=9, order=order)


def test_order_is_checked_from_the_cursor_and_across_pages() -> None:
    with pytest.raises(DecodeError, match="out of order"):
        walk(pages(tokens(4)), start="5-0", max_pages=9, order="asc")
    with pytest.raises(DecodeError, match="out of order"):
        walk(pages(tokens(1, 5), tokens(3)), max_pages=9, order="asc")


@pytest.mark.parametrize("token", [7, "", "1-", "-1", "one", "\u0661-1"])
def test_a_token_that_is_not_one_fails_as_a_decode_error(token: Any) -> None:
    with pytest.raises(DecodeError):
        walk(pages([{"paging_token": token}]), max_pages=9, order="asc")


def test_a_run_lists_the_disorder_and_stores_none_of_the_stream(
    tmp_path: Path,
) -> None:
    source = FromFixtures()
    source.effect_records = [*source.effect_records[1:3], source.effect_records[0]]
    record = run(source, tmp_path)
    assert [f["stream"] for f in record["failures"]] == ["effects"]
    assert "out of order" in record["failures"][0]["error"]
    assert parquet.read(tmp_path, "effects") == []


def test_a_run_counts_what_it_dropped(tmp_path: Path) -> None:
    class Repeating(FromFixtures):
        """Starts each page with the last record of the one before."""

        def effects(
            self, pool_id: str, cursor: str | None = None, order: Order = "asc"
        ) -> Page:
            page = super().effects(pool_id, cursor, order)
            if cursor is None or not page.records:
                return page
            repeated = [r for r in self.effect_records if r["paging_token"] == cursor]
            return Page([*repeated, *page.records], page.next_cursor)

    plain = run(FromFixtures(), tmp_path / "plain")
    repeated = run(Repeating(), tmp_path / "repeated")
    assert repeated["streams"][f"{POOL}/effects"]["duplicates_dropped"] == 2
    assert plain["streams"][f"{POOL}/effects"]["duplicates_dropped"] == 0
    assert repeated["files"] == plain["files"]
