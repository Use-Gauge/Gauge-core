# First 15 minutes

Verified on 2026-12-06 at commit `2b809ff`, by cloning the repository into an
empty directory and running the commands (Linux/WSL2, Python 3.13.12,
uv 0.12.5, Go 1.22).

## 1. Set up and check (about a minute)

```sh
git clone https://github.com/Use-Gauge/Gauge-core && cd Gauge-core
make setup   # installs the locked toolchain into .venv
make ci      # lint, types, tests, doc links, Go build
```

On the verification machine both took 66 seconds together. The package cache was
already warm; a first-ever download takes longer and was not timed.

At that commit 46 and 101 Python tests passed, both Go packages were `ok` and
no link was broken. Later commits add tests.

## 2. Find your way

| You want to | Look at |
|---|---|
| change how an amount is read | `src/gauge/amounts.py`, `tests/unit/test_amounts.py` |
| read a metric formula | `pkg/metrics/gauge_metrics/`, [metrics.md](metrics.md) |
| check a number independently | `python3 scripts/verify_metrics.py` |
| see how Horizon is read | `pkg/horizon/` (Go, being replaced, [ADR 0004](adr/0004-python-first.md)) |

## 3. See real data (about half an hour, needs network)

```sh
./bin/ingest -out data/runs -holders -min-native 1000 -trades 3
make metrics RUN=data/runs/<the directory it printed>
```

Every IL, fee yield and P&L cell is `-`: entry costs are not ingested yet, and
for most positions they are older than Horizon keeps.

Verified in the same clone: 1,675 seconds, 39,651 pools, 43,629 positions,
115,281 trades, three pools whose trade fetch failed
([manifest](runs/20261206T205128Z-manifest.json)).

## Not covered by this verification

- macOS and native Windows.
- Installing `uv` and Go themselves.
- There is no committed recorded run, so step 3 cannot be done offline
  ([backlog](backlog-proposal.md)).

## Next

[CONTRIBUTING.md](../CONTRIBUTING.md), [adding-a-metric.md](adding-a-metric.md),
[maintainer-owned-areas.md](maintainer-owned-areas.md).
