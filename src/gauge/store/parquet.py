"""Write and read one table. Rows are plain dicts keyed by column name."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from gauge.store.schema import SCHEMA_VERSION, SCHEMAS


class SchemaError(ValueError):
    """Rows or a file that do not fit the schema this version reads."""


def write(
    directory: Path, table: str, rows: Sequence[Mapping[str, Any]]
) -> tuple[str, int]:
    """Write ``<table>.parquet`` and return its sha256 and row count."""
    schema = SCHEMAS[table]
    names = set(schema.names)  # type: ignore[attr-defined]
    for row in rows:
        # pyarrow drops unknown keys and fills missing ones with null.
        if set(row) != names:
            raise SchemaError(f"{table}: columns {sorted(set(row) ^ names)} differ")
    path = directory / f"{table}.parquet"
    pq.write_table(pa.Table.from_pylist(list(rows), schema=schema), path)
    return hashlib.sha256(path.read_bytes()).hexdigest(), len(rows)


def read(directory: Path, table: str) -> list[dict[str, Any]]:
    stored = pq.read_table(directory / f"{table}.parquet")
    found = (stored.schema.metadata or {}).get(b"gauge_schema_version")
    if found != SCHEMA_VERSION.encode():
        raise SchemaError(f"{table}: schema version {found!r}, not {SCHEMA_VERSION}")
    return list(stored.to_pylist())
