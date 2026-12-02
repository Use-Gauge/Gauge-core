# First 15 minutes

Verified by executing each step in a fresh `git clone` on 2026-12-02
(Linux/WSL2, Go 1.22+, Python 3.13).

## 1. Build and test (about 1 minute)

```sh
git clone https://github.com/Use-Gauge/Gauge-core && cd Gauge-core
make build      # 15 s on a cold cache
make race       # Go suite as CI runs it; no network needed
```

## 2. Metrics layer (seconds)

```sh
pip install -e "pkg/metrics[dev]"   # or have pytest and ruff on PATH
make py-test py-lint                # 68 passed; ruff clean
```

## 3. See a real number (about 1 minute, needs network)

```sh
./bin/ingest -out data/runs -max-pages 1 -holders -min-native 1000 -trades 1
make metrics RUN=data/runs/<the directory it printed>
```

`RUN` must be a path **relative to the repository root** (the Makefile prefixes
the current directory; an absolute path fails).

A one-page census yields 200 pools and zero in-scope positions, so the table is
empty. That is expected, and is the point of the survey: the population worth
measuring is about 200 of 39,833 pools. For a populated table:
`./bin/ingest -out data/runs -holders -min-native 1000 -trades 3` (minutes to an hour).

## What this verification did not cover

- `pip install` could not be executed in the verification environment (no route
  to PyPI); steps 2 relied on already-installed pytest and ruff. The install
  line is unverified.
- There is no committed recorded run, so no step works fully offline. Adding a
  small recorded fixture run is in [backlog-proposal.md](backlog-proposal.md).

## Next

[CONTRIBUTING.md](../CONTRIBUTING.md), [adding-a-metric.md](adding-a-metric.md),
[maintainer-owned-areas.md](maintainer-owned-areas.md).
