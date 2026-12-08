"""Strict decoding of Horizon records.

Horizon is outside this project's control, so a record is either exactly the
shape that was recorded or it is an error. Nothing is defaulted: a missing or
odd field raises DecodeError, because a filled-in value would flow into a
published number looking like an observation.

Amounts become integer stroops. Asset and account strings are checked for shape
only; their checksums are not verified.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal

from gauge import amounts
from gauge.horizon.provider import Record

_POOL_ID = re.compile(r"[0-9a-f]{64}")
_ACCOUNT = re.compile(r"G[A-Z2-7]{55}")
_ASSET = re.compile(r"native|[A-Za-z0-9]{1,12}:G[A-Z2-7]{55}")
_UINT = re.compile(r"[1-9][0-9]{0,18}|0")
_TOKEN = re.compile(r"[0-9]+(-[0-9]+)?")
_OPERATION_TYPE = re.compile(r"[a-z_]{1,64}")


class DecodeError(ValueError):
    """A record that is not the shape this project has seen and understood."""


@dataclass(frozen=True)
class AssetAmount:
    asset: str
    stroops: int


@dataclass(frozen=True)
class PoolState:
    pool_id: str
    fee_bp: int
    total_trustlines: int
    total_shares: int
    reserves: tuple[AssetAmount, AssetAmount]


@dataclass(frozen=True)
class Pool:
    state: PoolState
    last_modified_ledger: int
    # None when Horizon sends null: seen on a pool last modified in a ledger
    # older than its retained history.
    last_modified_time: datetime | None


@dataclass(frozen=True)
class Trade:
    paging_token: str
    closed_at: datetime
    pool_id: str
    pool_side: Literal["base", "counter"]
    fee_bp: int
    base: AssetAmount
    counter: AssetAmount
    price_n: int  # counter per base, as the exact rational Horizon gives
    price_d: int


EffectKind = Literal["deposited", "withdrew", "trade"]


@dataclass(frozen=True)
class PoolEffect:
    paging_token: str
    created_at: datetime
    kind: EffectKind
    account: str
    # The state after the whole operation, not after this effect: an operation
    # that trades against a pool twice gives both effects the same state.
    pool: PoolState
    into_pool: tuple[AssetAmount, ...]
    out_of_pool: tuple[AssetAmount, ...]
    shares_delta: int  # positive when shares were issued


@dataclass(frozen=True)
class UnrecognisedPoolEffect:
    """A liquidity_pool_* effect of a type no fixture covers. Counted, not read."""

    paging_token: str
    type: str


@dataclass(frozen=True)
class Operation:
    paging_token: str
    created_at: datetime
    type: str


@dataclass(frozen=True)
class Holder:
    account: str
    shares: int


@dataclass(frozen=True)
class ServerInfo:
    horizon_version: str
    history_elder_ledger: int
    history_latest_ledger: int
    history_latest_ledger_closed_at: datetime


def _decode[T](what: str, record: Any, build: Callable[[Record], T]) -> T:
    if not isinstance(record, dict):
        raise DecodeError(f"{what}: not an object")
    where = f"{what} {str(record.get('paging_token') or record.get('id'))[:80]}"
    try:
        return build(record)
    except KeyError as missing:
        raise DecodeError(f"{where}: missing field {missing}") from missing
    except (amounts.AmountError, TypeError, DecodeError) as error:
        raise DecodeError(f"{where}: {error}") from error


def _text(value: Any, pattern: re.Pattern[str], name: str) -> str:
    if not isinstance(value, str) or pattern.fullmatch(value) is None:
        raise DecodeError(f"bad {name}: {value!r:.80}")
    return value


def _count(value: Any, name: str) -> int:
    """A non-negative JSON integer. bool is an int in Python; refuse it."""
    if type(value) is not int or not 0 <= value <= amounts.MAX_STROOPS:
        raise DecodeError(f"bad {name}: {value!r:.80}")
    return value


def _digits(value: Any, name: str) -> int:
    """A non-negative integer written as a string, within int64."""
    return _count(int(_text(value, _UINT, name)), name)


def _time(value: Any) -> datetime:
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    except (TypeError, ValueError) as error:
        raise DecodeError(f"bad timestamp: {value!r:.80}") from error


def _asset_amount(value: Any) -> AssetAmount:
    if not isinstance(value, dict):
        raise DecodeError(f"bad asset amount: {value!r:.80}")
    return AssetAmount(
        _text(value["asset"], _ASSET, "asset"), amounts.parse(value["amount"])
    )


def _pair(value: Any, name: str) -> tuple[AssetAmount, AssetAmount]:
    if not isinstance(value, list) or len(value) != 2:
        raise DecodeError(f"{name} is not a pair")
    first, second = _asset_amount(value[0]), _asset_amount(value[1])
    if first.asset == second.asset:
        raise DecodeError(f"{name} repeats an asset")
    return first, second


def _pool_state(record: Any) -> PoolState:
    if not isinstance(record, dict):
        raise DecodeError("pool state is not an object")
    if record["type"] != "constant_product":
        raise DecodeError(f"unknown pool type: {record['type']!r:.80}")
    return PoolState(
        pool_id=_text(record["id"], _POOL_ID, "pool id"),
        fee_bp=_count(record["fee_bp"], "fee_bp"),
        total_trustlines=_digits(record["total_trustlines"], "total_trustlines"),
        total_shares=amounts.parse(record["total_shares"]),
        reserves=_pair(record["reserves"], "reserves"),
    )


def decode_pool(record: Record) -> Pool:
    return _decode(
        "pool",
        record,
        lambda r: Pool(
            state=_pool_state(r),
            last_modified_ledger=_count(r["last_modified_ledger"], "ledger"),
            last_modified_time=(
                None
                if r["last_modified_time"] is None
                else _time(r["last_modified_time"])
            ),
        ),
    )


def _trade_asset(record: Record, side: str) -> AssetAmount:
    if record[f"{side}_asset_type"] == "native":
        asset = "native"
    else:
        asset = f"{record[f'{side}_asset_code']}:{record[f'{side}_asset_issuer']}"
    return AssetAmount(
        _text(asset, _ASSET, "asset"), amounts.parse(record[f"{side}_amount"])
    )


def _trade(record: Record) -> Trade:
    if record["trade_type"] != "liquidity_pool":
        raise DecodeError(f"not a pool trade: {record['trade_type']!r:.80}")
    base_pool = record.get("base_liquidity_pool_id")
    counter_pool = record.get("counter_liquidity_pool_id")
    if (base_pool is None) == (counter_pool is None):
        raise DecodeError("exactly one side of a pool trade must be a pool")
    price = record["price"]
    n = _digits(price["n"], "price.n")
    d = _digits(price["d"], "price.d")
    if n == 0 or d == 0:
        raise DecodeError("price has a zero term")
    return Trade(
        paging_token=_text(record["paging_token"], _TOKEN, "paging_token"),
        closed_at=_time(record["ledger_close_time"]),
        pool_id=_text(
            base_pool if base_pool is not None else counter_pool, _POOL_ID, "pool id"
        ),
        pool_side="base" if base_pool is not None else "counter",
        fee_bp=_count(record["liquidity_pool_fee_bp"], "fee"),
        base=_trade_asset(record, "base"),
        counter=_trade_asset(record, "counter"),
        price_n=n,
        price_d=d,
    )


def decode_trade(record: Record) -> Trade:
    return _decode("trade", record, _trade)


def _effect(record: Record) -> PoolEffect | UnrecognisedPoolEffect:
    kind = record["type"]
    token = _text(record["paging_token"], _TOKEN, "paging_token")
    into: tuple[AssetAmount, ...] = ()
    out: tuple[AssetAmount, ...] = ()
    shares = 0
    name: EffectKind
    if kind == "liquidity_pool_deposited":
        name = "deposited"
        into = _pair(record["reserves_deposited"], "reserves_deposited")
        shares = amounts.parse(record["shares_received"])
    elif kind == "liquidity_pool_withdrew":
        name = "withdrew"
        out = _pair(record["reserves_received"], "reserves_received")
        shares = -amounts.parse(record["shares_redeemed"])
    elif kind == "liquidity_pool_trade":
        # "sold" and "bought" are the pool's: sold leaves it, bought enters it.
        name = "trade"
        out = (_asset_amount(record["sold"]),)
        into = (_asset_amount(record["bought"]),)
    else:
        return UnrecognisedPoolEffect(token, str(kind)[:80])
    return PoolEffect(
        paging_token=token,
        created_at=_time(record["created_at"]),
        kind=name,
        account=_text(record["account"], _ACCOUNT, "account"),
        pool=_pool_state(record["liquidity_pool"]),
        into_pool=into,
        out_of_pool=out,
        shares_delta=shares,
    )


def decode_effect(record: Record) -> PoolEffect | UnrecognisedPoolEffect | None:
    """None for an effect that is not about a pool at all.

    A pool's effects feed includes every effect of every operation that touched
    it, so callers must also check ``pool.pool_id`` against the pool they asked
    about.
    """
    if not isinstance(record, dict):
        raise DecodeError("effect: not an object")
    if not str(record.get("type", "")).startswith("liquidity_pool_"):
        return None
    return _decode("effect", record, _effect)


def decode_operation(record: Record) -> Operation:
    def build(r: Record) -> Operation:
        if r["transaction_successful"] is not True:
            raise DecodeError("operation from a transaction not marked successful")
        return Operation(
            paging_token=_text(r["paging_token"], _TOKEN, "paging_token"),
            created_at=_time(r["created_at"]),
            type=_text(r["type"], _OPERATION_TYPE, "type"),
        )

    return _decode("operation", record, build)


def decode_holder(record: Record, pool_id: str) -> Holder:
    def build(r: Record) -> Holder:
        balances = r["balances"]
        if not isinstance(balances, list):
            raise DecodeError("balances is not a list")
        held = [
            b
            for b in balances
            if isinstance(b, dict) and b.get("liquidity_pool_id") == pool_id
        ]
        if len(held) != 1:
            raise DecodeError(f"{len(held)} share balances for the pool, expected 1")
        return Holder(
            account=_text(r["id"], _ACCOUNT, "account"),
            shares=amounts.parse(held[0]["balance"]),
        )

    return _decode("holder", record, build)


def decode_server_info(record: Record) -> ServerInfo:
    def build(r: Record) -> ServerInfo:
        version = r["horizon_version"]
        if not isinstance(version, str) or not version:
            raise DecodeError("bad horizon_version")
        return ServerInfo(
            horizon_version=version,
            history_elder_ledger=_count(r["history_elder_ledger"], "elder ledger"),
            history_latest_ledger=_count(r["history_latest_ledger"], "latest ledger"),
            history_latest_ledger_closed_at=_time(r["history_latest_ledger_closed_at"]),
        )

    return _decode("server root", record, build)
