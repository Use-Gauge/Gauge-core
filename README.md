# Gauge

What would this liquidity position have earned or lost, compared with just
holding the assets, and how sure are we?

## What it does

Reads Stellar classic liquidity-pool data from Horizon and computes, with exact
arithmetic: impermanent loss, fee yield, net P&L against holding, drawdown,
realised volatility and holder concentration. A value the ledger cannot support
is returned as UNKNOWN with a reason, never as zero.
Definitions: [docs/metrics.md](docs/metrics.md).

## What it does not do

- It does not predict prices, and it does not detect manipulation
  ([positioning](docs/positioning.md)).
- It reports history in pool-asset units. It is not a forecast, a rating, advice
  or a fiat figure.
- It does not cover Soroban AMMs.

The full list is in [docs/non-goals.md](docs/non-goals.md).

## Status and limitations

**Pre-alpha, toward v0.1 Survey.** No release is tagged and nothing is served;
the API is a [draft spec](docs/api/openapi.yaml).

The code is moving from Go to Python ([ADR 0004](docs/adr/0004-python-first.md)).
`src/gauge/` now ingests pools, trades, effects and holders into Parquet. The
metrics, in `pkg/metrics/`, still read only the runs written by the Go ingestion.

The weakest points:

- **Most per-position figures are UNKNOWN.** An earlier survey found 81.91% of in-scope
  positions last changed before Horizon's retention boundary, so their entry
  cost cannot be recovered ([survey of 2026-09-06](docs/data-survey-2026-09-06.md)).
- **A pool's price is whatever its last trades made it.** There is no
  independent price cross-check yet.
- **One week.** The archive covers seven days of 29 pools; nothing in it shows
  how a figure varies over time.

What can go wrong and what is tested: [threat model](docs/threat-model.md).

## Quick start

Needs Python 3.13, [uv](https://docs.astral.sh/uv/) and, until the port is
finished, Go 1.22 or newer.

```sh
git clone https://github.com/Use-Gauge/Gauge-core && cd Gauge-core
make setup   # locked Python toolchain
make ci      # lint, types, every test, doc links, build
```

A real table from live mainnet data:

```sh
./bin/ingest -out data/runs -holders -min-native 1000 -trades 3
make metrics RUN=data/runs/<the directory it printed>
```

The new ingestion, for one pool (nothing computes metrics from it yet):

```sh
uv run --no-sync python -m gauge.ingest --out data/runs/mine \
  --pool a468d41d8e9b8f3c7209651608b74b7db7ac9952dcae0cdf24871d1d9c7b0088
```

It reads the newest page of trades and effects and one page of holders, so it
prints how many streams it stopped early. Raise `--max-pages` to read more.

## The survey

From [docs/data-survey.md](docs/data-survey.md), which is awaiting review:

- **39,683** classic pools on 2026-12-08, all constant-product with a 0.3% fee;
  **86.3%** have a single trustline.
- In **17 of 29** surveyed pools one account holds more than half the shares.
- An effect's pool state is the state after its whole operation, not after the
  effect.

## Other Gauge repositories

This is the core, and the only Gauge repository with work in it. A model layer,
a dashboard and an on-chain attestation are separate repositories that have not
started; their starting conditions are in [docs/handoff/](docs/handoff/).

## Contributing

Start with [docs/first-15-minutes.md](docs/first-15-minutes.md), then
[CONTRIBUTING.md](CONTRIBUTING.md). Proposed issues:
[docs/backlog-proposal.md](docs/backlog-proposal.md).

## Licence

Apache-2.0. See [LICENSE](LICENSE).
