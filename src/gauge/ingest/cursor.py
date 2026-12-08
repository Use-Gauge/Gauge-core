"""Walk a paged stream from a cursor, and say where it stopped."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from gauge.horizon.provider import Page, Record


@dataclass(frozen=True)
class Walk:
    records: list[Record]
    pages: int
    first: str | None  # paging token of the first record received
    last: str | None  # resume from here
    # True when the stream ended or passed the window; False when max_pages did.
    complete: bool


def ledger_of(paging_token: str) -> int:
    """The ledger a trade, effect or operation token belongs to.

    >>> ledger_of("282869612721782785-1")
    65860714
    """
    return int(paging_token.split("-")[0]) >> 32


def walk(
    fetch: Callable[[str | None], Page],
    *,
    start: str | None = None,
    max_pages: int,
    through_ledger: int | None = None,
) -> Walk:
    """``through_ledger`` ends an ascending walk after that ledger.

    The cursor returned is then the last record kept, so a later walk resumes
    with the first record beyond the window.
    """
    records: list[Record] = []
    cursor = start
    for number in range(1, max_pages + 1):
        page = fetch(cursor)
        if page.next_cursor is None:
            return _walked(records, number, cursor, complete=True)
        if through_ledger is not None:
            kept = [
                r
                for r in page.records
                if ledger_of(r["paging_token"]) <= through_ledger
            ]
            if len(kept) < len(page.records):
                records.extend(kept)
                last = str(kept[-1]["paging_token"]) if kept else cursor
                return _walked(records, number, last, complete=True)
        records.extend(page.records)
        cursor = page.next_cursor
    return _walked(records, max_pages, cursor, complete=False)


def _walked(
    records: list[Record], pages: int, last: str | None, *, complete: bool
) -> Walk:
    first = str(records[0]["paging_token"]) if records else None
    return Walk(records, pages, first, last, complete)
