"""The survey over an archive built from recorded responses."""

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest
from test_ingest import POOL, FromFixtures, load

from gauge.ingest.pools import census
from gauge.ingest.snapshot import Plan, snapshot

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("survey", ROOT / "scripts/survey.py")
assert spec and spec.loader
survey = importlib.util.module_from_spec(spec)
# dataclass looks the module up by name while the class is being built.
sys.modules["survey"] = survey
spec.loader.exec_module(survey)

WINDOW = {
    "first_ledger": 65_000_000,
    "first_closed_at": "2026-12-06T20:00:00Z",
    "last_ledger": 66_000_000,
    "last_closed_at": "2026-12-07T20:00:00Z",
}


class Listing(FromFixtures):
    def pools(self, cursor: str | None = None) -> Any:
        from gauge.horizon.provider import Page

        records = load("pools_page")["_embedded"]["records"]
        if cursor is None:
            return Page(records, records[-1]["paging_token"])
        return Page([], None)


class WithStats(Listing):
    class stats:
        requests = 7
        retries = 0
        bytes = 0
        retry_causes: dict[str, int] = {}


@pytest.fixture
def inputs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    census(WithStats(), tmp_path / "census", horizon_url="recorded")
    snapshot(
        WithStats(),
        tmp_path / "archive" / POOL,
        [POOL],
        horizon_url="recorded",
        plan=Plan(order="asc", window=None, max_pages=50),
    )
    pools = {
        "pools": [{"id": POOL, "assets": ["native", "LDEX:G"], "rationale": "test"}]
    }
    (tmp_path / "pools.json").write_text(json.dumps(pools))
    monkeypatch.setattr(survey, "POOLS", tmp_path / "pools.json")
    return tmp_path / "census", tmp_path / "archive"


def test_the_same_inputs_give_the_same_tables(inputs: tuple[Path, Path]) -> None:
    first = survey.tables(*inputs, WINDOW)
    assert survey.tables(*inputs, WINDOW) == first
    assert "constant_product | 30 | 20" in first["types"]
    assert "| 3 |" in first["holders"]


def test_only_the_marked_spans_are_rewritten() -> None:
    document = "keep\n<!-- begin:a -->\nold\n<!-- end:a -->\nkeep too\n"
    assert survey.splice(document, {"a": "new \\1"}) == (
        "keep\n<!-- begin:a -->\nnew \\1\n<!-- end:a -->\nkeep too\n"
    )
    with pytest.raises(ValueError, match="exactly one span"):
        survey.splice("no spans", {"a": "x"})


def test_a_missing_record_shows_as_a_break_in_the_state_series() -> None:
    def row(token: str, reserve: int, delta: int) -> dict[str, Any]:
        return {
            "paging_token": token,
            "reserve_a": reserve,
            "reserve_b": 0,
            "total_shares": 0,
            "delta_a": delta,
            "delta_b": 0,
            "shares_delta": 0,
        }

    series = [row("1-1", 10, 10), row("2-1", 15, 5), row("3-1", 22, 7)]
    assert survey.continuity(series) == 0
    assert survey.continuity([series[0], series[2]]) == 1

    # Two effects of one operation carry the state after both of them.
    both = [row("1-1", 10, 10), row("2-1", 22, 5), row("2-2", 22, 7)]
    assert survey.continuity(both) == 0
    assert survey.twice(both) == 1


def test_a_changed_archive_file_is_refused(inputs: tuple[Path, Path]) -> None:
    with (inputs[1] / POOL / "trades.parquet").open("ab") as handle:
        handle.write(b"x")
    with pytest.raises(ValueError, match="sha256"):
        survey.tables(*inputs, WINDOW)


@pytest.mark.parametrize(
    ("values", "expected"),
    [([5], [5] * 8), (list(range(1, 101)), [1, 10, 25, 50, 75, 90, 99, 100])],
)
def test_quantiles_are_nearest_rank(values: list[int], expected: list[int]) -> None:
    assert survey.quantiles(values) == expected
