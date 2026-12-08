"""The tables a snapshot writes.

Amounts are int64 stroops, as the ledger holds them. No column is a float.
Change SCHEMA_VERSION whenever a column is added, removed or changes meaning.
"""

from __future__ import annotations

import pyarrow as pa

SCHEMA_VERSION = "2"

_TIME = pa.timestamp("s", tz="UTC")


def _schema(
    *columns: tuple[str, pa.DataType], nullable: tuple[str, ...] = ()
) -> object:
    return pa.schema(
        [pa.field(name, kind, nullable=name in nullable) for name, kind in columns],
        metadata={"gauge_schema_version": SCHEMA_VERSION},
    )


_RESERVES = (
    ("asset_a", pa.string()),
    ("reserve_a", pa.int64()),
    ("asset_b", pa.string()),
    ("reserve_b", pa.int64()),
)

SCHEMAS = {
    "pools": _schema(
        ("pool_id", pa.string()),
        ("fee_bp", pa.int64()),
        ("total_trustlines", pa.int64()),
        ("total_shares", pa.int64()),
        *_RESERVES,
        ("last_modified_ledger", pa.int64()),
        ("last_modified_time", _TIME),
        nullable=("last_modified_time",),
    ),
    "trades": _schema(
        ("pool_id", pa.string()),
        ("paging_token", pa.string()),
        ("closed_at", _TIME),
        ("pool_side", pa.string()),
        ("fee_bp", pa.int64()),
        ("base_asset", pa.string()),
        ("base_amount", pa.int64()),
        ("counter_asset", pa.string()),
        ("counter_amount", pa.int64()),
        ("price_n", pa.int64()),
        ("price_d", pa.int64()),
    ),
    # One row per pool effect, carrying the pool state after it.
    "effects": _schema(
        ("pool_id", pa.string()),
        ("paging_token", pa.string()),
        ("created_at", _TIME),
        ("kind", pa.string()),
        ("account", pa.string()),
        ("shares_delta", pa.int64()),
        ("delta_a", pa.int64()),  # positive into the pool
        ("delta_b", pa.int64()),
        ("total_shares", pa.int64()),
        ("total_trustlines", pa.int64()),
        *_RESERVES,
    ),
    # Successful operations that touched the pool, for the operation-type mix.
    "operations": _schema(
        ("pool_id", pa.string()),
        ("paging_token", pa.string()),
        ("created_at", _TIME),
        ("type", pa.string()),
    ),
    "holders": _schema(
        ("pool_id", pa.string()),
        ("account", pa.string()),
        ("shares", pa.int64()),
    ),
}
