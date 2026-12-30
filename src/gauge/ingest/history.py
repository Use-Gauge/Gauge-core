"""The state of each pool at the end of every week Horizon still remembers.

    python -m gauge.ingest.history --out data/runs/NAME --weeks 52

Every pool effect carries the pool's reserves and shares after it, and effects
can be read backwards from any ledger. So the state a pool was in at a past
moment is the one carried by the last effect before it: one request, and an
observation rather than a reconstruction.

A state that cannot be read is written as UNKNOWN with a reason. The pools come
from a list made at one moment, so pools that were already gone by then are
missing from every week before it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from gauge import amounts
from gauge.horizon import models
from gauge.horizon.client import (
    DEFAULT_URL,
    BudgetExceeded,
    HorizonClient,
    HorizonError,
)
from gauge.horizon.provider import Page, PoolSource, Record
from gauge.ingest.cursor import ledger_of
from gauge.store import manifest

WEEK = timedelta(days=7)
NAME = "states.jsonl"

# Reasons a state is UNKNOWN.
BEFORE_HISTORY = "unchanged_since_before_history"
NOT_REACHED = "too_many_other_effects"
UNREAD_EFFECT = "unrecognised_effect"
NOT_ANSWERED = "horizon_did_not_answer"


@dataclass(frozen=True)
class Moment:
    at: datetime
    ledger: int  # the last ledger closed at or before ``at``


def last_ledger_by(
    at: datetime, first: int, last: int, closed_at: Callable[[int], datetime]
) -> int:
    """The last ledger in [first, last] that closed at or before ``at``."""
    if closed_at(first) > at:
        raise ValueError(f"{at.isoformat()} is before ledger {first}")
    if closed_at(last) <= at:
        return last
    low, high = first, last  # low closed by ``at``, high did not
    while high - low > 1:
        middle = (low + high) // 2
        if closed_at(middle) <= at:
            low = middle
        else:
            high = middle
    return low


def state_at(
    pages: Callable[[str | None], Page], pool_id: str, ledger: int, max_pages: int
) -> models.PoolEffect | str:
    """The last effect on the pool up to the end of ``ledger``, or why not.

    ``pages`` reads the pool's effects newest first. The feed also holds other
    pools' effects, so the first record is not always this pool's.
    """
    cursor = f"{(ledger + 1) << 32}-0"
    for _ in range(max_pages):
        try:
            page = pages(cursor)
        except BudgetExceeded:
            raise
        except HorizonError:
            # Horizon times out searching some quiet pools, every time. One such
            # state is not a reason to lose the run.
            return NOT_ANSWERED
        for record in page.records:
            effect = models.decode_effect(record)
            if isinstance(effect, models.UnrecognisedPoolEffect):
                # It may have changed this pool, and its content is not read.
                return UNREAD_EFFECT
            if effect is not None and effect.pool.pool_id == pool_id:
                if ledger_of(effect.paging_token) > ledger:
                    raise models.DecodeError(f"{effect.paging_token} is too recent")
                return effect
        if page.next_cursor is None:
            return BEFORE_HISTORY
        cursor = page.next_cursor
    return NOT_REACHED


def row(pool_id: str, moment: Moment, found: models.PoolEffect | str) -> Record:
    base = {
        "pool_id": pool_id,
        "at": moment.at.isoformat(),
        "ledger": moment.ledger,
    }
    if isinstance(found, str):
        return {**base, "status": "UNKNOWN", "reason": found}
    a, b = found.pool.reserves
    return {
        **base,
        "status": "OK",
        "effect": found.paging_token,
        "effect_at": found.created_at.isoformat(),
        "asset_a": a.asset,
        "reserve_a": amounts.format_stroops(a.stroops),
        "asset_b": b.asset,
        "reserve_b": amounts.format_stroops(b.stroops),
        "total_shares": amounts.format_stroops(found.pool.total_shares),
    }


def moments(
    source: PoolSource, closed_at: Callable[[int], datetime], weeks: int
) -> tuple[models.ServerInfo, list[Moment]]:
    """Up to ``weeks + 1`` moments a week apart, the last at 00:00 UTC today."""
    info = models.decode_server_info(source.server_info())
    end = info.history_latest_ledger_closed_at.replace(hour=0, minute=0, second=0)
    # Leave the oldest day alone: Horizon is deleting from that end.
    first, last = info.history_elder_ledger, info.history_latest_ledger
    oldest = closed_at(first) + timedelta(days=1)
    found = []
    for back in range(weeks, -1, -1):
        at = end - back * WEEK
        if at >= oldest:
            found.append(Moment(at, last_ledger_by(at, first, last, closed_at)))
    return info, found


def rows(
    source: PoolSource, pool_ids: list[str], when: list[Moment], max_pages: int
) -> Iterator[Record]:
    for number, pool_id in enumerate(pool_ids, 1):
        print(f"{number}/{len(pool_ids)} {pool_id[:8]}", file=sys.stderr, flush=True)
        for moment in when:

            def pages(cursor: str | None, pool_id: str = pool_id) -> Page:
                return source.effects(pool_id, cursor, "desc")

            yield row(
                pool_id, moment, state_at(pages, pool_id, moment.ledger, max_pages)
            )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m gauge.ingest.history")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--pools", type=Path, default=Path("data/pools.json"))
    parser.add_argument("--weeks", type=int, default=52)
    parser.add_argument("--max-pages", type=int, default=20, help="per state")
    parser.add_argument("--budget", type=int, default=5000, help="total requests")
    parser.add_argument("--horizon", default=DEFAULT_URL)
    args = parser.parse_args(argv)

    listing = args.pools.read_bytes()
    pool_ids = [pool["id"] for pool in json.loads(listing)["pools"]]
    client = HorizonClient(
        args.horizon, budget=args.budget, page_limit=10, max_attempts=3
    )
    seen: dict[int, datetime] = {}

    def closed_at(ledger: int) -> datetime:
        if ledger not in seen:
            text = client.get_object(f"/ledgers/{ledger}")["closed_at"]
            seen[ledger] = datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(
                tzinfo=UTC
            )
        return seen[ledger]

    started = datetime.now(UTC)
    try:
        args.out.mkdir(parents=True)
        info, when = moments(client, closed_at, args.weeks)
        found = list(rows(client, pool_ids, when, args.max_pages))
    except (HorizonError, models.DecodeError, FileExistsError, ValueError) as error:
        print(f"run failed, no manifest written: {error}", file=sys.stderr)
        return 1
    finally:
        client.close()

    text = "".join(json.dumps(r, sort_keys=True) + "\n" for r in found).encode()
    (args.out / NAME).write_bytes(text)
    reasons: dict[str, int] = {}
    for r in found:
        key = r.get("reason", "OK")
        reasons[key] = reasons.get(key, 0) + 1
    record: dict[str, Any] = {
        "source": args.horizon,
        "horizon_version": info.horizon_version,
        "started_at": started.isoformat(timespec="seconds"),
        "finished_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "history_elder_ledger": info.history_elder_ledger,
        "pools_sha256": hashlib.sha256(listing).hexdigest(),
        "pools": len(pool_ids),
        "moments": [{"at": m.at.isoformat(), "ledger": m.ledger} for m in when],
        "states": reasons,
        "requests": client.stats.requests,
        "retry_causes": client.stats.retry_causes,
        "files": {
            NAME: {"rows": len(found), "sha256": hashlib.sha256(text).hexdigest()}
        },
    }
    manifest.write(args.out, record)
    print(f"{len(pool_ids)} pools at {len(when)} moments")
    for reason, count in sorted(reasons.items()):
        print(f"  {reason}: {count}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
