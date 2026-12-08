"""The interface everything downstream reads through.

Horizon is deprecated (docs/horizon-risk.md). Ingestion depends on this
protocol, not on Horizon, so that a successor needs one new implementation.

Records are returned as the decoded JSON of the source. Turning them into typed,
validated values is the job of ``models``, so that a recorded response and a
live one go through exactly the same checks.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal, Protocol

Record = dict[str, Any]
Order = Literal["asc", "desc"]


@dataclass(frozen=True)
class Page:
    records: list[Record]
    # Pass this back to get the following page. None means there was nothing.
    next_cursor: str | None


class PoolSource(Protocol):
    def server_info(self) -> Record: ...

    def pools(self, cursor: str | None = None) -> Page: ...

    def pool(self, pool_id: str) -> Record: ...

    def trades(
        self, pool_id: str, cursor: str | None = None, order: Order = "asc"
    ) -> Page: ...

    def operations(
        self, pool_id: str, cursor: str | None = None, order: Order = "asc"
    ) -> Page: ...

    def effects(
        self, pool_id: str, cursor: str | None = None, order: Order = "asc"
    ) -> Page: ...

    def holders(self, pool_id: str, cursor: str | None = None) -> Page: ...
