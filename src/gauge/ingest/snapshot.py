"""One run: a set of pools, each with its trades, effects, operations and holders.

A stream that fails contributes no rows and is listed under ``failures``, so a
short table is never mistaken for a quiet pool. Running out of the request
budget aborts the whole run, which then has no manifest.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from gauge.horizon import models
from gauge.horizon.client import BudgetExceeded, HorizonError
from gauge.horizon.provider import Order, Page, PoolSource, Record
from gauge.ingest.cursor import Walk, token_key, walk
from gauge.store import manifest, parquet
from gauge.store.schema import SCHEMA_VERSION, SCHEMAS

Row = dict[str, Any]


@dataclass
class _Run:
    tables: dict[str, list[Row]] = field(
        default_factory=lambda: {name: [] for name in SCHEMAS}
    )
    streams: dict[str, dict[str, Any]] = field(default_factory=dict)
    failures: list[dict[str, str]] = field(default_factory=list)
    foreign_effects: int = 0
    unrecognised_effects: list[dict[str, str]] = field(default_factory=list)


def pool_row(pool: models.Pool) -> Row:
    state = pool.state
    return {
        "pool_id": state.pool_id,
        "fee_bp": state.fee_bp,
        "total_trustlines": state.total_trustlines,
        "total_shares": state.total_shares,
        **_reserve_columns(state),
        "last_modified_ledger": pool.last_modified_ledger,
        "last_modified_time": pool.last_modified_time,
    }


def _reserve_columns(state: models.PoolState) -> Row:
    a, b = state.reserves
    return {
        "asset_a": a.asset,
        "reserve_a": a.stroops,
        "asset_b": b.asset,
        "reserve_b": b.stroops,
    }


def _trade_rows(run: _Run, pool_id: str, records: list[Record]) -> list[Row]:
    rows = []
    for trade in map(models.decode_trade, records):
        if trade.pool_id != pool_id:
            raise models.DecodeError(f"trade {trade.paging_token} is another pool's")
        rows.append(
            {
                "pool_id": pool_id,
                "paging_token": trade.paging_token,
                "closed_at": trade.closed_at,
                "pool_side": trade.pool_side,
                "fee_bp": trade.fee_bp,
                "base_asset": trade.base.asset,
                "base_amount": trade.base.stroops,
                "counter_asset": trade.counter.asset,
                "counter_amount": trade.counter.stroops,
                "price_n": trade.price_n,
                "price_d": trade.price_d,
            }
        )
    return rows


def _effect_rows(run: _Run, pool_id: str, records: list[Record]) -> list[Row]:
    rows = []
    foreign = 0
    unrecognised = []
    for effect in map(models.decode_effect, records):
        if effect is None:
            continue
        if isinstance(effect, models.UnrecognisedPoolEffect):
            unrecognised.append(
                {
                    "pool_id": pool_id,
                    "paging_token": effect.paging_token,
                    "type": effect.type,
                }
            )
            continue
        # The feed holds the effects of every pool the same operation touched.
        if effect.pool.pool_id != pool_id:
            foreign += 1
            continue
        deltas = {a.asset: 0 for a in effect.pool.reserves}
        for sign, moved in ((1, effect.into_pool), (-1, effect.out_of_pool)):
            for amount in moved:
                if amount.asset not in deltas:
                    raise models.DecodeError(
                        f"effect {effect.paging_token} moves an asset not in the pool"
                    )
                deltas[amount.asset] += sign * amount.stroops
        delta_a, delta_b = deltas.values()
        rows.append(
            {
                "pool_id": pool_id,
                "paging_token": effect.paging_token,
                "created_at": effect.created_at,
                "kind": effect.kind,
                "account": effect.account,
                "shares_delta": effect.shares_delta,
                "delta_a": delta_a,
                "delta_b": delta_b,
                "total_shares": effect.pool.total_shares,
                "total_trustlines": effect.pool.total_trustlines,
                **_reserve_columns(effect.pool),
            }
        )
    run.foreign_effects += foreign
    run.unrecognised_effects += unrecognised
    return rows


def _holder_rows(run: _Run, pool_id: str, records: list[Record]) -> list[Row]:
    holders = (models.decode_holder(record, pool_id) for record in records)
    return [
        {"pool_id": pool_id, "account": h.account, "shares": h.shares} for h in holders
    ]


def _operation_rows(run: _Run, pool_id: str, records: list[Record]) -> list[Row]:
    return [
        {
            "pool_id": pool_id,
            "paging_token": operation.paging_token,
            "created_at": operation.created_at,
            "type": operation.type,
        }
        for operation in map(models.decode_operation, records)
    ]


STREAMS = ("trades", "effects", "operations", "holders")


@dataclass(frozen=True)
class Plan:
    """What to read for each pool.

    With ``window`` (first and last ledger, inclusive) the history streams walk
    forward through exactly those ledgers; without it they read from one end in
    ``order``. Holders are always the current set.
    """

    order: Order = "desc"
    window: tuple[int, int] | None = None
    max_pages: int = 1
    # Streams to read, each with its own page limit where max_pages is wrong.
    streams: Mapping[str, int | None] = field(
        default_factory=lambda: dict.fromkeys(STREAMS)
    )


def _pool(run: _Run, source: PoolSource, pool_id: str, plan: Plan) -> None:
    def attempt(stream: str, work: Callable[[], None]) -> None:
        try:
            work()
        except BudgetExceeded:
            raise
        except (HorizonError, models.DecodeError) as error:
            run.failures.append(
                {"pool_id": pool_id, "stream": stream, "error": str(error)[:300]}
            )

    def pool_record() -> None:
        pool = models.decode_pool(source.pool(pool_id))
        if pool.state.pool_id != pool_id:
            raise models.DecodeError("asked for one pool and was given another")
        run.tables["pools"].append(pool_row(pool))

    def stream(
        name: str,
        fetch: Callable[[str | None, Order], Page],
        rows: Callable[[_Run, str, list[Record]], list[Row]],
    ) -> None:
        if name not in plan.streams:
            return

        def work() -> None:
            order: Order = "asc" if name == "holders" else plan.order
            start = through = None
            if plan.window is not None and name != "holders":
                order, (first, through) = "asc", plan.window
                # Operation cursors are a bare id; the others carry an index.
                suffix = "" if name == "operations" else "-0"
                start = f"{first << 32}{suffix}"
            walked: Walk = walk(
                lambda cursor: fetch(cursor, order),
                start=start,
                max_pages=plan.streams[name] or plan.max_pages,
                through_ledger=through,
                # Holder tokens are account ids. Horizon does not document how
                # it sorts those, so their order is not checked.
                order=None if name == "holders" else order,
            )
            run.tables[name] += rows(run, pool_id, walked.records)
            run.streams[f"{pool_id}/{name}"] = {
                "records": len(walked.records),
                "duplicates_dropped": walked.duplicates,
                "pages": walked.pages,
                "first": walked.first,
                "last": walked.last,
                "complete": walked.complete,
                "order": order,
            }

        attempt(name, work)

    attempt("pool", pool_record)
    stream("trades", lambda c, o: source.trades(pool_id, c, o), _trade_rows)
    stream("effects", lambda c, o: source.effects(pool_id, c, o), _effect_rows)
    stream("operations", lambda c, o: source.operations(pool_id, c, o), _operation_rows)
    stream("holders", lambda c, o: source.holders(pool_id, c), _holder_rows)


def _server(source: PoolSource) -> models.ServerInfo:
    return models.decode_server_info(source.server_info())


def snapshot(
    source: PoolSource,
    directory: Path,
    pool_ids: Sequence[str],
    *,
    horizon_url: str,
    plan: Plan | None = None,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> dict[str, Any]:
    """Write a run into ``directory``, which must not already hold one."""
    directory.mkdir(parents=True, exist_ok=True)
    if (directory / manifest.NAME).exists():
        raise FileExistsError(f"{directory} already holds a run")
    plan = plan or Plan()
    started = now()
    before = _server(source)
    run = _Run()
    for pool_id in pool_ids:
        _pool(run, source, pool_id, plan)
    after = _server(source)

    files = {}
    for name, rows in run.tables.items():
        if "paging_token" in SCHEMAS[name].names:  # type: ignore[attr-defined]
            rows.sort(key=lambda r: (r["pool_id"], token_key(r["paging_token"])))
        digest, count = parquet.write(directory, name, rows)
        files[f"{name}.parquet"] = {"sha256": digest, "rows": count}

    record: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "horizon_url": horizon_url,
        "horizon_version": before.horizon_version,
        "started_at": started.isoformat(timespec="seconds"),
        "finished_at": now().isoformat(timespec="seconds"),
        # Retention rolls forward during a run, so both ends are recorded.
        "history_elder_ledger": {
            "start": before.history_elder_ledger,
            "end": after.history_elder_ledger,
        },
        "history_latest_ledger": {
            "start": before.history_latest_ledger,
            "end": after.history_latest_ledger,
        },
        "pools_requested": list(pool_ids),
        "window_ledgers": list(plan.window) if plan.window else None,
        "max_pages_per_stream": {
            name: limit or plan.max_pages for name, limit in plan.streams.items()
        },
        "streams": run.streams,
        "failures": run.failures,
        "foreign_pool_effects_discarded": run.foreign_effects,
        "unrecognised_effects": run.unrecognised_effects,
        "files": files,
    }
    stats = getattr(source, "stats", None)
    if stats is not None:
        record["http"] = {
            "requests": stats.requests,
            "retries": stats.retries,
            "retry_causes": dict(stats.retry_causes),
            "bytes": stats.bytes,
        }
    manifest.write(directory, record)
    return record
