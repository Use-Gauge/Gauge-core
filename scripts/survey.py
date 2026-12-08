"""Regenerate every table in docs/data-survey.md from a census and an archive.

    uv run python scripts/survey.py data/census/NAME data/archive/NAME \\
        docs/runs/NAME-window.json docs/data-survey.md

Each table sits between ``<!-- begin:name -->`` and ``<!-- end:name -->`` in the
document; only those spans are rewritten. Inputs are verified against their
manifests first. Given the same inputs the output is byte for byte the same.

These are descriptions of the data, not Gauge's metrics.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_EVEN, Decimal
from itertools import groupby, pairwise
from pathlib import Path
from typing import Any

from gauge.amounts import STROOPS_PER_UNIT
from gauge.ingest.cursor import ledger_of
from gauge.store import manifest, parquet

POOLS = Path(__file__).resolve().parent.parent / "data" / "pools.json"
HISTORY = ("trades", "effects", "operations")

Row = dict[str, Any]


def table(header: Sequence[str], rows: Iterable[Sequence[object]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join(lines)


def percent(part: int, whole: int, places: str = "0.1") -> str:
    if whole == 0:
        return "UNKNOWN"
    value = Decimal(100) * Decimal(part) / Decimal(whole)
    return f"{value.quantize(Decimal(places), rounding=ROUND_HALF_EVEN)}%"


def units(stroops: int) -> str:
    whole, fraction = divmod(stroops, STROOPS_PER_UNIT)
    return f"{whole:,}" if whole >= 100 else f"{whole}.{fraction:07d}"


def quantiles(values: Sequence[int]) -> list[int]:
    """Nearest-rank minimum, p10, p25, median, p75, p90, p99 and maximum."""
    ordered = sorted(values)
    n = len(ordered)
    return [
        ordered[max((q * n + 99) // 100 - 1, 0)]
        for q in (0, 10, 25, 50, 75, 90, 99, 100)
    ]


QUANTILE_NAMES = ("min", "p10", "p25", "median", "p75", "p90", "p99", "max")


def short(pool_id: str) -> str:
    return f"`{pool_id[:8]}`"


def pair(assets: Sequence[str]) -> str:
    return "/".join("XLM" if a == "native" else a.split(":")[0] for a in assets)


# -- population ------------------------------------------------------------


def population(directory: Path) -> dict[str, str]:
    record = manifest.read(directory)
    pools = parquet.read(directory, "pools")
    total = len(pools)
    latest = record["history_latest_ledger"]["start"]
    elder = record["history_elder_ledger"]["start"]

    kinds = [
        (name.split("/")[0], name.split("/")[1], f"{count:,}")
        for name, count in record["types_and_fees"].items()
    ]
    native = [
        r["reserve_a"] if r["asset_a"] == "native" else r["reserve_b"]
        for r in pools
        if "native" in (r["asset_a"], r["asset_b"])
    ]
    spread = table(
        ("", *QUANTILE_NAMES),
        [
            ("trustlines", *quantiles([r["total_trustlines"] for r in pools])),
            ("pool shares", *map(units, quantiles([r["total_shares"] for r in pools]))),
            (f"XLM reserve ({len(native):,} pools)", *map(units, quantiles(native))),
        ],
    )

    def count(test: Any) -> tuple[str, str]:
        n = sum(1 for r in pools if test(r))
        return f"{n:,}", percent(n, total)

    reserves = table(
        ("pools where", "count", "share"),
        [
            (
                "a reserve is zero",
                *count(lambda r: 0 in (r["reserve_a"], r["reserve_b"])),
            ),
            (
                "a reserve is below 1 unit",
                *count(
                    lambda r: min(r["reserve_a"], r["reserve_b"]) < STROOPS_PER_UNIT
                ),
            ),
            ("exactly one trustline", *count(lambda r: r["total_trustlines"] == 1)),
            ("no trustline", *count(lambda r: r["total_trustlines"] == 0)),
        ],
    )

    # About 17,100 ledgers a day over this window; the ages are approximate.
    ages = (("under 1 day", 17_100), ("under 7 days", 119_700))
    ages += (("under 30 days", 513_000), ("under 90 days", 1_539_000))
    previous = 0
    activity = []
    for label, limit in ages:
        n = sum(
            1 for r in pools if previous <= latest - r["last_modified_ledger"] < limit
        )
        activity.append((label, f"{n:,}", percent(n, total)))
        previous = limit
    retained = sum(
        1
        for r in pools
        if latest - r["last_modified_ledger"] >= previous
        and r["last_modified_ledger"] >= elder
    )
    activity.append(
        ("90 days or more, still retained", f"{retained:,}", percent(retained, total))
    )
    gone = sum(1 for r in pools if r["last_modified_ledger"] < elder)
    activity.append(("before retained history", f"{gone:,}", percent(gone, total)))

    return {
        "census": table(
            ("census", ""),
            [
                ("started", record["started_at"]),
                ("finished", record["finished_at"]),
                ("pools listed", f"{record['records_listed']:,}"),
                ("rejected by the decoder", len(record["rejected"])),
                ("listed twice", record["records_repeated"]),
                ("oldest retained ledger", f"{elder:,}"),
                ("requests", record["http"]["requests"]),
            ],
        ),
        "types": table(("type", "fee_bp", "pools"), kinds),
        "spread": spread,
        "reserves": reserves,
        "last_activity": table(("last modified", "pools", "share"), activity),
    }


# -- archive ---------------------------------------------------------------


@dataclass
class Archived:
    pool_id: str
    assets: list[str]
    rationale: str
    manifest: dict[str, Any]
    tables: dict[str, list[Row]]

    def stream(self, name: str) -> dict[str, Any] | None:
        found: dict[str, Any] | None = self.manifest["streams"].get(
            f"{self.pool_id}/{name}"
        )
        return found

    def failure(self, name: str) -> str | None:
        for failure in self.manifest["failures"]:
            if failure["stream"] == name:
                found = re.search(r"HTTP [0-9]{3}", failure["error"])
                return found.group() if found else failure["error"][:60]
        return None


def load(root: Path) -> tuple[list[Archived], list[str]]:
    archived, missing = [], []
    for pool in json.loads(POOLS.read_text())["pools"]:
        directory = root / pool["id"]
        if not (directory / manifest.NAME).is_file():
            missing.append(pool["id"])
            continue
        problems = manifest.verify(directory)
        if problems:
            raise ValueError(f"{directory}: {'; '.join(problems)}")
        record = manifest.read(directory)
        tables = {
            name.split(".")[0]: parquet.read(directory, name.split(".")[0])
            for name in record["files"]
        }
        archived.append(
            Archived(pool["id"], pool["assets"], pool["rationale"], record, tables)
        )
    return archived, missing


def seconds_covered(pool: Archived, name: str, window: dict[str, Any]) -> int | None:
    """Window length, or less where a page limit stopped the stream early."""
    stream = pool.stream(name)
    if stream is None:
        return None
    first = datetime.fromisoformat(window["first_closed_at"])
    if stream["complete"]:
        end = datetime.fromisoformat(window["last_closed_at"])
    else:
        column = "closed_at" if name == "trades" else "created_at"
        end = max(r[column] for r in pool.tables[name])
    return int((end - first).total_seconds())


def status(pool: Archived, name: str, window: dict[str, Any]) -> str:
    failed = pool.failure(name)
    if failed:
        return f"failed: {failed}"
    stream = pool.stream(name)
    if stream is None:
        return "not read"
    rows = f"{stream['records']:,}"
    if stream["complete"]:
        return rows
    covered = seconds_covered(pool, name, window)
    assert covered is not None
    return f"{rows} (stopped at {covered // 3600} h)"


def per_day(count: int, seconds: int | None) -> str:
    if not seconds:
        return "UNKNOWN"
    value = Decimal(count * 86_400) / Decimal(seconds)
    return f"{value.quantize(Decimal('0.1'), rounding=ROUND_HALF_EVEN):,}"


def lp_events(pool: Archived, kind: str) -> str:
    if pool.failure("effects") or pool.stream("effects") is None:
        return "UNKNOWN"
    return f"{sum(1 for r in pool.tables['effects'] if r['kind'] == kind):,}"


def pools_table(archived: list[Archived]) -> str:
    return table(
        ("pool", "pair", "why it is here"),
        [(f"`{p.pool_id}`", pair(p.assets), p.rationale) for p in archived],
    )


def coverage(archived: list[Archived], window: dict[str, Any]) -> str:
    return table(
        (
            "pool",
            "pair",
            "trades",
            "effect records read",
            "operations (sample)",
        ),
        [
            (
                short(p.pool_id),
                pair(p.assets),
                *(status(p, name, window) for name in HISTORY),
            )
            for p in archived
        ],
    )


def activity(archived: list[Archived], window: dict[str, Any]) -> str:
    rows = []
    for p in archived:
        trades = (
            "UNKNOWN"
            if p.failure("trades")
            else per_day(len(p.tables["trades"]), seconds_covered(p, "trades", window))
        )
        rows.append(
            (
                short(p.pool_id),
                pair(p.assets),
                trades,
                lp_events(p, "deposited"),
                lp_events(p, "withdrew"),
            )
        )
    return table(("pool", "pair", "trades a day", "deposits", "withdrawals"), rows)


def operation_mix(archived: list[Archived]) -> str:
    counts: Counter[str] = Counter(
        r["type"] for p in archived for r in p.tables["operations"]
    )
    total = sum(counts.values())
    ordered = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return table(
        ("operation type", "count", "share of sample"),
        [(name, f"{n:,}", percent(n, total, "0.01")) for name, n in ordered],
    )


def xlm_legs(pool: Archived) -> list[int]:
    return [
        t["base_amount"] if t["base_asset"] == "native" else t["counter_amount"]
        for t in pool.tables["trades"]
        if "native" in (t["base_asset"], t["counter_asset"])
    ]


def decades(archived: list[Archived]) -> str:
    legs = [amount for p in archived for amount in xlm_legs(p)]
    counts: Counter[int] = Counter()
    volume: Counter[int] = Counter()
    for amount in legs:
        # Power of ten of the amount in XLM: 1 stroop is -7.
        decade = len(str(amount)) - 8 if amount else -8
        counts[decade] += 1
        volume[decade] += amount
    total, moved = len(legs), sum(legs)
    rows = []
    below = below_volume = 0
    for decade in sorted(counts):
        below += counts[decade]
        below_volume += volume[decade]
        name = "zero" if decade == -8 else f"1e{decade} to 1e{decade + 1}"
        rows.append(
            (
                name,
                f"{counts[decade]:,}",
                percent(counts[decade], total, "0.01"),
                percent(below, total, "0.01"),
                percent(volume[decade], moved, "0.0001"),
                percent(below_volume, moved, "0.0001"),
            )
        )
    return table(
        (
            "XLM leg",
            "trades",
            "of trades",
            "cumulative",
            "of XLM moved",
            "cumulative",
        ),
        rows,
    )


DUST_THRESHOLDS = (1_000, 100_000, 10_000_000)  # 0.0001, 0.01 and 1 XLM


def dust_by_pool(archived: list[Archived]) -> str:
    rows = []
    for p in archived:
        legs = xlm_legs(p)
        if not legs:
            continue
        cells = []
        for threshold in DUST_THRESHOLDS:
            small = [a for a in legs if a < threshold]
            by_count = percent(len(small), len(legs))
            by_amount = percent(sum(small), sum(legs), "0.001")
            cells.append(f"{by_count} / {by_amount}")
        rows.append((short(p.pool_id), pair(p.assets), f"{len(legs):,}", *cells))
    return table(
        (
            "pool",
            "pair",
            "trades",
            "below 0.0001 XLM (count / amount)",
            "below 0.01 XLM",
            "below 1 XLM",
        ),
        rows,
    )


# A leg of N stroops is a whole number, so the price a trade implies can be off
# by about one part in N whatever the pool is worth.
RESOLUTIONS = ((100, "1%"), (1_000, "0.1%"), (10_000, "0.01%"))


def resolution(archived: list[Archived]) -> str:
    rows = []
    everything: list[int] = []

    def cells(legs: list[int]) -> list[str]:
        return [
            percent(sum(1 for a in legs if a < limit), len(legs), "0.01")
            for limit, _ in RESOLUTIONS
        ]

    for p in archived:
        legs = [min(t["base_amount"], t["counter_amount"]) for t in p.tables["trades"]]
        if legs:
            everything += legs
            rows.append(
                (short(p.pool_id), pair(p.assets), f"{len(legs):,}", *cells(legs))
            )
    rows.append(("all", "", f"{len(everything):,}", *cells(everything)))
    header = [
        f"smaller leg under {limit:,} stroops (coarser than {name})"
        for limit, name in RESOLUTIONS
    ]
    return table(("pool", "pair", "trades", *header), rows)


def holders(archived: list[Archived]) -> str:
    rows = []
    for p in archived:
        if p.failure("holders") or p.stream("holders") is None:
            rows.append((short(p.pool_id), pair(p.assets), "UNKNOWN", "", "", ""))
            continue
        held = sorted((r["shares"] for r in p.tables["holders"]), reverse=True)
        state = p.tables["pools"][0] if p.tables["pools"] else None
        stream = p.stream("holders")
        assert stream is not None
        if state is None or not stream["complete"]:
            rows.append((short(p.pool_id), pair(p.assets), "UNKNOWN", "", "", ""))
            continue
        total = state["total_shares"]
        rows.append(
            (
                short(p.pool_id),
                pair(p.assets),
                f"{len(held):,}",
                percent(held[0] if held else 0, total),
                percent(sum(held[:5]), total),
                # Holder pages are read after the pool record, so a pool that
                # changed in between need not add up.
                "yes"
                if sum(held) == total
                else f"no ({percent(sum(held), total, '0.01')})",
            )
        )
    return table(
        ("pool", "pair", "holders", "top 1", "top 5", "holders sum to total shares"),
        rows,
    )


def _token(row: Row) -> tuple[int, ...]:
    return tuple(int(x) for x in row["paging_token"].split("-"))


def by_operation(effects: list[Row]) -> list[list[Row]]:
    ordered = sorted(effects, key=_token)
    return [list(group) for _, group in groupby(ordered, lambda r: _token(r)[0])]


def continuity(effects: list[Row]) -> int:
    """Operations whose state does not follow from the one before.

    Compared per operation: every effect of one operation carries the state
    after all of it.
    """
    breaks = 0
    for before, after in pairwise(by_operation(effects)):
        last, now = before[-1], after[-1]
        breaks += (
            now["reserve_a"] != last["reserve_a"] + sum(r["delta_a"] for r in after)
            or now["reserve_b"] != last["reserve_b"] + sum(r["delta_b"] for r in after)
            or now["total_shares"]
            != last["total_shares"] + sum(r["shares_delta"] for r in after)
        )
    return breaks


def twice(effects: list[Row]) -> int:
    """Operations with more than one effect on the pool."""
    return sum(1 for group in by_operation(effects) if len(group) > 1)


def final_state(pool: Archived, last_ledger: int) -> str:
    """Last archived effect against the pool record, where they must agree."""
    stream = pool.stream("effects")
    if not pool.tables["pools"] or stream is None or not stream["complete"]:
        return "not comparable"
    if not pool.tables["effects"]:
        return "no effects in window"
    state = pool.tables["pools"][0]
    last = max(pool.tables["effects"], key=_token)
    if state["last_modified_ledger"] > last_ledger:
        return "changed after window"
    keys = ("reserve_a", "reserve_b", "total_shares")
    return "agrees" if all(state[k] == last[k] for k in keys) else "DISAGREES"


def quality(archived: list[Archived], window: dict[str, Any]) -> str:
    rows = []
    for p in archived:
        duplicates = 0
        for name in HISTORY:
            tokens = [r["paging_token"] for r in p.tables[name]]
            duplicates += len(tokens) - len(set(tokens))
        effects_ok = p.stream("effects") is not None
        trades_ok = p.stream("trades") is not None
        if effects_ok and trades_ok:
            # Compare only the ledgers both streams reached.
            ends = [
                max((ledger_of(r["paging_token"]) for r in p.tables[n]), default=0)
                for n in ("trades", "effects")
                if not p.stream(n)["complete"]  # type: ignore[index]
            ]
            limit = min(ends, default=window["last_ledger"] + 1) - bool(ends)
            counted = [
                sum(
                    1
                    for r in p.tables["trades"]
                    if ledger_of(r["paging_token"]) <= limit
                ),
                sum(
                    1
                    for r in p.tables["effects"]
                    if r["kind"] == "trade" and ledger_of(r["paging_token"]) <= limit
                ),
            ]
            matched = (
                "equal"
                if counted[0] == counted[1]
                else f"{counted[0]:,} v {counted[1]:,}"
            )
        else:
            matched = "UNKNOWN"
        rows.append(
            (
                short(p.pool_id),
                pair(p.assets),
                continuity(p.tables["effects"]) if effects_ok else "UNKNOWN",
                twice(p.tables["effects"]) if effects_ok else "UNKNOWN",
                final_state(p, window["last_ledger"]),
                matched,
                duplicates,
                len(p.manifest["unrecognised_effects"]),
            )
        )
    return table(
        (
            "pool",
            "pair",
            "breaks in the state series",
            "operations hitting it twice",
            "final state v pool record",
            "trades v trade effects",
            "duplicate records",
            "unread effects",
        ),
        rows,
    )


def failures(archived: list[Archived]) -> str:
    rows = [
        (short(p.pool_id), pair(p.assets), f["stream"], p.failure(f["stream"]))
        for p in archived
        for f in p.manifest["failures"]
    ]
    return table(("pool", "pair", "stream", "what happened"), rows or [("none",) * 4])


def totals(archived: list[Archived], missing: list[str], window: dict[str, Any]) -> str:
    foreign = sum(p.manifest["foreign_pool_effects_discarded"] for p in archived)
    elder = [p.manifest["history_elder_ledger"]["end"] for p in archived]
    http = [p.manifest["http"] for p in archived]
    return table(
        ("archive", ""),
        [
            (
                "first ledger",
                f"{window['first_ledger']:,} ({window['first_closed_at']})",
            ),
            ("last ledger", f"{window['last_ledger']:,} ({window['last_closed_at']})"),
            ("pools archived", f"{len(archived)} of {len(archived) + len(missing)}"),
            ("oldest ledger Horizon held, at the end", f"{max(elder):,}"),
            *(
                (f"{name} rows", f"{sum(len(p.tables[name]) for p in archived):,}")
                for name in (*HISTORY, "holders")
            ),
            ("requests", f"{sum(h['requests'] for h in http):,}"),
            ("retries", f"{sum(h['retries'] for h in http):,}"),
            ("other pools' effects discarded", f"{foreign:,}"),
        ],
    )


def tables(census: Path, archive: Path, window: dict[str, Any]) -> dict[str, str]:
    problems = manifest.verify(census)
    if problems:
        raise ValueError("; ".join(problems))
    archived, missing = load(archive)
    return {
        **population(census),
        "pool_set": pools_table(archived),
        "totals": totals(archived, missing, window),
        "coverage": coverage(archived, window),
        "activity": activity(archived, window),
        "operation_mix": operation_mix(archived),
        "decades": decades(archived),
        "dust_by_pool": dust_by_pool(archived),
        "resolution": resolution(archived),
        "holders": holders(archived),
        "quality": quality(archived, window),
        "failures": failures(archived),
    }


def splice(document: str, generated: dict[str, str]) -> str:
    for name, content in generated.items():
        pattern = re.compile(
            rf"(<!-- begin:{name} -->\n).*?(<!-- end:{name} -->)", re.DOTALL
        )
        document, found = pattern.subn(
            lambda m, text=content: f"{m[1]}{text}\n{m[2]}", document
        )
        if found != 1:
            raise ValueError(f"document needs exactly one span for {name!r}")
    return document


def main(argv: list[str]) -> int:
    census, archive, window_file, document = map(Path, argv)
    window = json.loads(window_file.read_text())
    generated = tables(census, archive, window)
    document.write_text(splice(document.read_text(), generated))
    print(f"{len(generated)} tables written to {document}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
