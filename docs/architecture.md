# Architecture

Gauge is four layers. A layer is never more certain than the one beneath it.

| Layer | What it is | Where it lives | Status |
|---|---|---|---|
| 1. Observed fact | What Horizon returned, decoded without defaults | `src/gauge/{horizon,ingest,store}`; older path `pkg/horizon`, `pkg/census` | built twice, Go to be removed |
| 2. Deterministic calculation | IL, fee yield, HHI, drawdown, P&L from layer 1 | `pkg/metrics/gauge_metrics` | built, reads Go runs only |
| 3. Probabilistic inference | Distributions over future P&L | `gauge-ai` (not created) | not started |
| 4. Verifiable output | Read API, metric value + status + reason | [`api/openapi.yaml`](api/openapi.yaml) | spec only |

## Data flow

```
Horizon ─► gauge.horizon (PoolSource: live client or recorded fixtures; strict models)
           ─► gauge.ingest ─► run directory: Parquet tables + manifest.json

Horizon ─► pkg/horizon ─► pkg/census ─► run directory: NDJSON + manifest.json
                                        ─► pkg/metrics ─► CLI table
```

The two paths do not meet. The Python path
([ADR 0004](adr/0004-python-first.md)) replaces the Go one once the metrics read
its Parquet tables; until then the table in the README comes from Go runs. The
boundary between layers is files on disk, not a library call.

## Rules the structure enforces

- **Exact money.** Integer stroops from the parser to the Parquet columns in
  `src/gauge/`; a test bans floats there. `shopspring/decimal` in Go and
  `decimal` in `pkg/metrics`, where `series.py` is the one declared exemption.
- **UNKNOWN is a value.** Metric functions return `Unknown` with a reason;
  nothing substitutes zero.
- **A run is complete or says what is not.** The manifest is written last and
  lists failed streams, where each stream stopped, and effects it could not read.
- **Recorded inputs only.** Tests run offline over responses recorded by
  `scripts/record_fixtures.py` and checked against their hashes.

## Tracked risk: Horizon is deprecated

See [horizon-risk.md](horizon-risk.md).

## Known divergences from the founding layout

See [adr/0001-keep-pkg-layout.md](adr/0001-keep-pkg-layout.md).
