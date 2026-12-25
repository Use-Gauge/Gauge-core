"""Walk a paged stream from a cursor, and say where it stopped."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from gauge.horizon.models import DecodeError
from gauge.horizon.provider import Order, Page, Record


@dataclass(frozen=True)
class Walk:
    records: list[Record]
    pages: int
    first: str | None  # paging token of the first record received
    last: str | None  # resume from here
    # True when the stream ended or passed the window; False when max_pages did.
    complete: bool
    # Records received again and dropped. Not in ``records``.
    duplicates: int


class _Sequence:
    """Lets each record through once, and refuses a stream that goes back.

    Rows are sorted before they are written, so without this a server that
    returned records twice or out of order would leave no trace.
    """

    def __init__(self, order: Order | None, start: str | None) -> None:
        self._order = order
        self._seen: dict[str, Record] = {}
        self._newest = token_key(start) if order and start is not None else None
        self.duplicates = 0

    def fresh(self, records: list[Record]) -> list[Record]:
        return [record for record in records if self._admit(record)]

    def _admit(self, record: Record) -> bool:
        token = record.get("paging_token")
        if not isinstance(token, str):
            raise DecodeError(f"a record has no paging token: {token!r}")
        if token in self._seen:
            if self._seen[token] != record:
                raise DecodeError(f"two different records share the token {token}")
            self.duplicates += 1
            return False
        if self._order is not None:
            key = token_key(token)
            if self._newest is not None and (
                key <= self._newest if self._order == "asc" else key >= self._newest
            ):
                raise DecodeError(f"record {token} is out of order ({self._order})")
            self._newest = key
        self._seen[token] = record
        return True


def token_key(paging_token: str) -> tuple[int, ...]:
    """A history token as numbers, since as text "9-1" sorts after "10-1".

    >>> token_key("282869612721782785-1")
    (282869612721782785, 1)
    """
    parts = paging_token.split("-")
    if not all(part.isascii() and part.isdigit() for part in parts):
        raise DecodeError(f"not a history paging token: {paging_token[:80]!r}")
    return tuple(int(part) for part in parts)


def ledger_of(paging_token: str) -> int:
    """The ledger a trade, effect or operation token belongs to.

    >>> ledger_of("282869612721782785-1")
    65860714
    """
    return token_key(paging_token)[0] >> 32


def walk(
    fetch: Callable[[str | None], Page],
    *,
    start: str | None = None,
    max_pages: int,
    through_ledger: int | None = None,
    order: Order | None = None,
) -> Walk:
    """``order`` is the order asked for; a record that breaks it raises.

    Leave it None for a stream whose tokens are not history tokens. A record
    received twice is dropped and counted either way.

    ``through_ledger`` ends an ascending walk after that ledger.

    The cursor returned is then the last record kept, so a later walk resumes
    with the first record beyond the window.
    """
    records: list[Record] = []
    cursor = start
    sequence = _Sequence(order, start)

    def walked(pages: int, last: str | None, *, complete: bool) -> Walk:
        first = str(records[0]["paging_token"]) if records else None
        return Walk(records, pages, first, last, complete, sequence.duplicates)

    for number in range(1, max_pages + 1):
        page = fetch(cursor)
        if page.next_cursor is None:
            return walked(number, cursor, complete=True)
        fresh = sequence.fresh(page.records)
        if through_ledger is not None:
            kept = [r for r in fresh if ledger_of(r["paging_token"]) <= through_ledger]
            if len(kept) < len(fresh):
                records.extend(kept)
                last = str(kept[-1]["paging_token"]) if kept else cursor
                return walked(number, last, complete=True)
        records.extend(fresh)
        cursor = page.next_cursor
    return walked(max_pages, cursor, complete=False)
