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
    complete: bool  # an empty page was reached; False means max_pages stopped it


def walk(
    fetch: Callable[[str | None], Page],
    *,
    start: str | None = None,
    max_pages: int,
) -> Walk:
    records: list[Record] = []
    cursor = start
    for number in range(1, max_pages + 1):
        page = fetch(cursor)
        if page.next_cursor is None:
            return _walked(records, number, cursor, complete=True)
        records.extend(page.records)
        cursor = page.next_cursor
    return _walked(records, max_pages, cursor, complete=False)


def _walked(
    records: list[Record], pages: int, last: str | None, *, complete: bool
) -> Walk:
    first = str(records[0]["paging_token"]) if records else None
    return Walk(records, pages, first, last, complete)
