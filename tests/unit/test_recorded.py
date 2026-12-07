import shutil
from pathlib import Path

import pytest

from gauge.horizon.recorded import FixtureError, recorded_client, verify

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"
BUSY = "a468d41d8e9b8f3c7209651608b74b7db7ac9952dcae0cdf24871d1d9c7b0088"


def test_every_fixture_matches_the_manifest() -> None:
    assert verify(FIXTURES) == []


def test_recorded_responses_come_back_through_the_client() -> None:
    client = recorded_client(FIXTURES)
    assert client.pool(BUSY)["id"] == BUSY
    assert len(client.pools().records) == 20
    assert len(client.trades(BUSY, order="desc").records) == 20


def test_an_unrecorded_request_is_an_error_not_an_empty_page() -> None:
    client = recorded_client(FIXTURES)
    with pytest.raises(FixtureError, match="nothing recorded"):
        client.trades(BUSY, order="asc")


def test_an_edited_fixture_is_refused(tmp_path: Path) -> None:
    copy = tmp_path / "fixtures"
    shutil.copytree(FIXTURES, copy)
    with (copy / "pool_busy.json").open("a") as handle:
        handle.write(" ")
    assert verify(copy) == ["pool_busy.json: sha256 differs from the manifest"]
    with pytest.raises(FixtureError):
        recorded_client(copy)


def test_missing_and_unlisted_files_are_reported(tmp_path: Path) -> None:
    copy = tmp_path / "fixtures"
    shutil.copytree(FIXTURES, copy)
    (copy / "root.json").rename(copy / "stray.json")
    assert verify(copy) == [
        "root.json: listed in the manifest but missing",
        "stray.json: not in the manifest",
    ]
