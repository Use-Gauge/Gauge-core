import json
from pathlib import Path
from typing import Any

from gauge.horizon.provider import Page, Record
from gauge.ingest.pools import census
from gauge.store import manifest, parquet

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


def load(name: str) -> Any:
    return json.loads((FIXTURES / f"{name}.json").read_text())


class OnePage:
    def __init__(self, records: list[Record]) -> None:
        self.listed = records

    def server_info(self) -> Record:
        return dict(load("root"))

    def pools(self, cursor: str | None = None) -> Page:
        if cursor is None:
            return Page(self.listed, self.listed[-1]["paging_token"])
        return Page([], None)


def test_a_rejected_pool_is_still_counted_and_named(tmp_path: Path) -> None:
    records = load("pools_page")["_embedded"]["records"]
    odd = {**records[0], "id": "f" * 64, "type": "stable_swap"}
    result = census(OnePage([*records, odd]), tmp_path, horizon_url="recorded")  # type: ignore[arg-type]
    assert result["complete"]
    assert result["records_listed"] == 21
    assert result["types_and_fees"] == {"constant_product/30": 20, "stable_swap/30": 1}
    assert [r["id"] for r in result["rejected"]] == ["f" * 64]
    assert len(parquet.read(tmp_path, "pools")) == 20
    assert manifest.verify(tmp_path) == []


def test_a_pool_listed_twice_is_stored_once_and_counted(tmp_path: Path) -> None:
    records = load("pools_page")["_embedded"]["records"]
    result = census(
        OnePage([records[0], *records]),  # type: ignore[arg-type]
        tmp_path,
        horizon_url="recorded",
    )
    assert result["records_repeated"] == 1
    assert result["files"]["pools.parquet"]["rows"] == 20


def test_a_listing_cut_short_is_marked_incomplete(tmp_path: Path) -> None:
    records = load("pools_page")["_embedded"]["records"]
    result = census(
        OnePage(records),  # type: ignore[arg-type]
        tmp_path,
        horizon_url="recorded",
        max_pages=1,
    )
    assert result["complete"] is False
