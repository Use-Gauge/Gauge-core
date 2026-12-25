"""The static export. The history is invented; expected values are by hand."""

import hashlib
import json
from datetime import UTC, datetime, timedelta

import pytest

from gauge_metrics.export import export, main

ISSUED = "TEST:G" + "A" * 55
A, B = "a" * 64, "b" * 64
T0 = datetime(2026, 1, 1, tzinfo=UTC)


def state(a, b, shares):
    return {
        "status": "OK",
        "asset_a": "native",
        "reserve_a": a,
        "asset_b": ISSUED,
        "reserve_b": b,
        "total_shares": shares,
    }


UNKNOWN = {"status": "UNKNOWN", "reason": "unchanged_since_before_history"}


@pytest.fixture
def write(tmp_path):
    def write(pools):
        weeks = len(next(iter(pools.values())))
        moments = [
            {"at": (T0 + timedelta(weeks=w)).isoformat(), "ledger": 100 + w}
            for w in range(weeks)
        ]
        lines = "".join(
            json.dumps({"pool_id": pool, **moment, **s}) + "\n"
            for pool, states in pools.items()
            for moment, s in zip(moments, states, strict=True)
        ).encode()
        listing = json.dumps(
            {"pools": [{"id": p, "assets": ["native", ISSUED]} for p in pools]}
        ).encode()
        (tmp_path / "pools.json").write_bytes(listing)
        (tmp_path / "states.jsonl").write_bytes(lines)
        manifest = {
            "source": "https://horizon.example",
            "moments": moments,
            "pools_sha256": hashlib.sha256(listing).hexdigest(),
            "files": {"states.jsonl": {"sha256": hashlib.sha256(lines).hexdigest()}},
        }
        (tmp_path / "manifest.json").write_text(json.dumps(manifest))
        return tmp_path, tmp_path / "pools.json"

    return write


def values(files, pool):
    return {
        (m["metric"], m["since"]["ledger"] if "since" in m else None): m.get(
            "value", m.get("reason")
        )
        for m in files[f"pools/{pool}/metrics.json"]["metrics"]
    }


def test_the_figures_are_the_ones_worked_by_hand(write):
    # 100 and 100 become 52 and 208: the price is 4, so IL is 2*2/5 - 1 = -0.2.
    # sqrt(52 * 208) = 104, so a share grew by 4%. Net is 0.8 * 1.04 - 1 = -0.168.
    series = [state("100", "100", "100")] * 4 + [state("52", "208", "100")]
    files = export(*write({A: series}))
    found = values(files, A)
    assert found[("il", 100)] == "-0.2000000"
    assert found[("fee_yield", 100)] == "0.0400000"
    assert found[("net_pnl", 100)] == "-0.1680000"


def test_only_periods_the_history_covers_are_reported(write):
    files = export(*write({A: [state("1", "1", "1")] * 14}))
    assert {since for _, since in values(files, A) if since} == {109, 100}


def test_nothing_changed_is_zero_without_a_sign(write):
    files = export(*write({A: [state("3", "0.1", "7")] * 5}))
    assert values(files, A)[("net_pnl", 100)] == "0.0000000"


def test_unknown_states_give_reasons(write):
    known = state("1", "1", "1")
    files = export(*write({A: [UNKNOWN] + [known] * 4, B: [known] * 4 + [UNKNOWN]}))
    assert values(files, A)[("net_pnl", 100)] == "entry_basis_unrecoverable"
    assert values(files, B)[("net_pnl", 100)] == "input_not_recorded"
    assert values(files, A)[("hhi", None)] == "input_not_recorded"
    first, second = files["pools.json"]["items"]
    assert first["reserve_a"] == "1"
    assert "reserve_a" not in second


def test_a_drained_pool_has_no_figures(write):
    empty = state("0", "0", "0")
    files = export(*write({A: [state("1", "1", "1")] * 4 + [empty]}))
    assert values(files, A)[("net_pnl", 100)] == "pool_drained"


@pytest.mark.parametrize("name", ["states.jsonl", "pools.json"])
def test_input_that_does_not_match_its_manifest_is_refused(write, name, capsys):
    history, pools = write({A: [state("1", "1", "1")] * 5})
    with (history / name).open("a") as file:
        file.write("\n")
    out = history / "out"
    assert main([str(history), "--pools", str(pools), "--out", str(out)]) == 1
    assert "nothing written" in capsys.readouterr().err
    assert not out.exists()
