# Gauge

A quantitative risk-measurement engine for Stellar liquidity positions.

Gauge answers one question about a liquidity position: **did this capital lose
money, and how badly.** It reads real mainnet AMM pool and liquidity-position
data from Horizon and computes deterministic metrics over it — impermanent loss,
realised volatility, concentration, drawdown, fee yield, net P&L.

It does not classify behaviour, and it does not predict. Where a number cannot
be computed from the ledger, Gauge reports it as missing rather than estimating
it. See [docs/positioning.md](docs/positioning.md) for how this differs from
fraud detection on the same pools, and why the difference matters.

## Status

**v0.1 Survey.** Ingestion, the data survey and six deterministic metrics
exist; nothing is served yet (the read API is a [draft spec](docs/api/openapi.yaml)),
there is no model layer, and most per-position metrics are UNKNOWN because the
ledger cannot support them. The [survey](docs/data-survey.md) came first because
a metric computed over a population nobody has described is decorative.

Layers: observed fact, deterministic calculation, probabilistic inference,
verifiable output; a layer is never more certain than the one beneath it
([architecture](docs/architecture.md)). Gauge does not predict prices and does
not detect manipulation ([non-goals](docs/non-goals.md)).

What the survey found, in three lines:

- There are **39,833** AMM pools on Stellar mainnet. One of them holds **54.37%**
  of all pooled XLM.
- Filtering to pools with enough value to matter *and* more than one holder
  leaves **208 pools** — 0.52% of the population.
- **3.86%** of the monetary values in the census do not survive a `float64`
  round trip, which is why the decimal rule below is enforced by CI rather than
  by good intentions.

## Invariants

- **`decimal.Decimal` for every monetary value**, from the first line of
  ingestion. Floats are confined to the eventual statistical layer and never
  appear in an accounting path. CI enforces this.
- **No fabricated data.** Every figure in this repository traces to a real
  ingested mainnet run, including the ones in the documentation.

## Building

```sh
make build   # binaries into bin/
make race    # the test suite as CI runs it
make help    # all targets
```

## Reproducing the survey

```sh
./bin/ingest -out data/runs                          # pool census: ~200 requests, ~60s
./bin/ingest -out data/runs -holders                 # full attribution: ~7 hours
./bin/ingest -out data/runs -holders -min-native 1000  # in-scope only: minutes
./bin/survey data/runs/<run>                         # the figures in the survey
```

Ingested runs are not committed by default — they are large and reproducible
from the commands above. The manifests are, under [docs/runs/](docs/runs/).

## Metrics

```sh
make metrics RUN=data/runs/<run>
```

Impermanent loss, concentration, fee yield, drawdown, realised volatility and
net P&L — each written out longhand in [pkg/metrics/](pkg/metrics/) with its
derivation, and verified against independently-known cases in
[docs/metrics-verification.md](docs/metrics-verification.md).

Quantities the ledger cannot support are printed as `-`, never estimated. That
is most of them: Horizon retains 365 days of history and **81.91% of in-scope
positions last moved before that boundary**, so their entry basis is
unrecoverable and their P&L is genuinely unknowable rather than zero.

## Documentation

| Document | What it is |
|---|---|
| [docs/data-survey.md](docs/data-survey.md) | What is actually in the data. The document everything else rests on |
| [docs/metrics-verification.md](docs/metrics-verification.md) | Every formula, checked against a case whose answer exists independently |
| [docs/positioning.md](docs/positioning.md) | What Gauge measures that adjacent projects do not, with the evidence |
| [docs/metrics.md](docs/metrics.md) | Definition of each metric: formula, units, UNKNOWN conditions |
| [docs/non-goals.md](docs/non-goals.md) | What Gauge will not do |
| [docs/backlog-proposal.md](docs/backlog-proposal.md) | Proposed first issues |
| [docs/threat-model.md](docs/threat-model.md) | What can go wrong, what is tested, what is open |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to contribute, and what is maintainer-owned |

## Licence

Apache-2.0. See [LICENSE](LICENSE).
