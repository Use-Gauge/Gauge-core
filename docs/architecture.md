# Architecture

Gauge is four layers. A layer is never more certain than the one beneath it.

| Layer | What it is | Where it lives | Status |
|---|---|---|---|
| 1. Observed fact | What Horizon returned, stored verbatim | `pkg/horizon`, `pkg/census`, `data/runs/` | built |
| 2. Deterministic calculation | IL, fee yield, HHI, drawdown, P&L from layer 1 | `pkg/metrics/gauge_metrics` | built |
| 3. Probabilistic inference | Distributions over future P&L | `gauge-ai` (not created) | not started |
| 4. Verifiable output | Read API, metric value + status + reason | [`api/openapi.yaml`](api/openapi.yaml) | spec only |

## Data flow

```
Horizon  ──►  pkg/horizon (client, decimal parsing)
              ──►  pkg/census (writes a run: manifest + NDJSON)
                   ──►  data/runs/<UTC>/            (layer 1, immutable)
                        ──►  pkg/metrics (Python, decimal)   (layer 2)
                             ──►  CLI table / future API      (layer 4)
```

Go does ingestion because it needs retry, pagination and exact decimals with a
small dependency set. Python does metrics because the formulas are the
reviewable artefact and the statistical layer will need Python's ecosystem.
The boundary between them is files on disk, not a library call.

## Rules the structure enforces

- **Exact money.** `shopspring/decimal` in Go, `decimal` in Python. CI greps both
  accounting paths for floats. `series.py` is the one declared exemption.
- **UNKNOWN is a value.** Metric functions return `None` with a reason at the
  call boundary; nothing substitutes zero.
- **Recorded inputs only.** The Go suite runs under a no-network namespace in CI.
  Fixtures are recorded Horizon responses.

## Tracked risk: Horizon is deprecated

Horizon is deprecated, and as far as the maintainer has established there is no
RPC successor for listing pools, trades-by-pool or holders-by-pool (this was
not re-verified against current Stellar RPC documentation when written).
Gauge currently depends on Horizon for all three. Consequences, none of them hypothetical:

1. Retention is fixed at about 365 days (measured: `history_elder_ledger`),
   which already makes the entry basis unrecoverable for most positions.
2. If public Horizon endpoints go away, ingestion stops. Recorded runs remain
   valid; new ones need a self-hosted Horizon or a different source.
3. **There is no provider interface yet.** `pkg/horizon.Client` is called
   directly by `cmd/ingest`. Introducing a `Provider` interface is in
   [backlog-proposal.md](backlog-proposal.md) rather than done speculatively;
   with one implementation, an interface would be a guess at the second.

## Known divergences from the founding layout

See [adr/0001-keep-pkg-layout.md](adr/0001-keep-pkg-layout.md).
