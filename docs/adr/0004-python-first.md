# ADR 0004: gauge-core is Python-first

**Status:** accepted, 2026-12-06. Supersedes [ADR 0001](0001-keep-pkg-layout.md)
and [ADR 0002](0002-go-ingestion-needs-a-decision.md). Number 0003 is reserved
for the backfill decision.

## Decision

All of gauge-core is Python, in `src/gauge/`. The Go ingestion is replaced, not
kept alongside.

## Why

- The maintainer verifies the correctness paths by hand and works in Python.
- The data (tens of pools, millions of rows) fits one machine.
- A second language adds a build, a lockfile and a review burden for no measured
  gain. The Go census is bounded by Horizon request count, not by CPU, so there
  is no throughput argument for it.

Go returns only through a later ADR with measured evidence that Python cannot
meet a stated throughput or latency need, and then only for ingestion.

## How the change is made

Gradually, so that no published figure loses its reproduction path:

1. Python modules are added under `src/gauge/` with their tests.
2. The Go code stays, and stays green in CI, until the Python ingestion
   reproduces its counts from the same recorded responses.
3. Metrics move from `pkg/metrics/` to `src/gauge/metrics/` with their tests
   and the independent check.
4. Go is removed in its own commit, which also rewrites the reproduction
   commands in the documents that cite it.

## What this costs

- The fixes learned in Go must be carried over as tests, not remembered: link
  rebasing off a foreign host, trade price direction, dust prices, pool state
  re-read at attribution time.
- Until step 4 the repository holds two implementations of ingestion. The Go one
  produced every figure in `docs/data-survey-2026-09-06.md`.
