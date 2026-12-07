from datetime import UTC, datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from gauge.store import manifest, parquet
from gauge.store.schema import SCHEMAS

HOLDER = {"pool_id": "0" * 64, "account": "G" + "A" * 55, "shares": 2**63 - 1}


def test_the_largest_amount_survives_a_round_trip(tmp_path: Path) -> None:
    digest, rows = parquet.write(tmp_path, "holders", [HOLDER])
    assert rows == 1
    assert len(digest) == 64
    assert parquet.read(tmp_path, "holders") == [HOLDER]


def test_the_same_rows_write_the_same_bytes(tmp_path: Path) -> None:
    first = parquet.write(tmp_path, "holders", [HOLDER])
    assert parquet.write(tmp_path, "holders", [HOLDER]) == first


def test_no_column_is_a_float() -> None:
    for schema in SCHEMAS.values():
        assert not any(pa.types.is_floating(kind) for kind in schema.types)  # type: ignore[attr-defined]


@pytest.mark.parametrize(
    "row", [{**HOLDER, "extra": 1}, {"pool_id": "x", "account": "y"}]
)
def test_a_row_with_the_wrong_columns_is_refused(
    tmp_path: Path, row: dict[str, object]
) -> None:
    with pytest.raises(parquet.SchemaError):
        parquet.write(tmp_path, "holders", [row])


def test_a_file_from_another_schema_version_is_refused(tmp_path: Path) -> None:
    table = pa.table({"closed_at": [datetime(2026, 1, 1, tzinfo=UTC)]})
    pq.write_table(table, tmp_path / "trades.parquet")
    with pytest.raises(parquet.SchemaError, match="schema version"):
        parquet.read(tmp_path, "trades")


def test_a_changed_file_fails_verification(tmp_path: Path) -> None:
    digest, rows = parquet.write(tmp_path, "holders", [HOLDER])
    files = {"holders.parquet": {"sha256": digest, "rows": rows}}
    manifest.write(tmp_path, {"files": files})
    assert manifest.verify(tmp_path) == []
    parquet.write(tmp_path, "holders", [{**HOLDER, "shares": 1}])
    assert manifest.verify(tmp_path) == [
        "holders.parquet: sha256 differs from the manifest"
    ]
