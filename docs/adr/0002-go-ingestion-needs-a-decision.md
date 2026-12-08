# ADR 0002: Go ingestion against the PRD's Python-only default

**Status:** superseded by [ADR 0004](0004-python-first.md), 2026-12-06: the maintainer chose Python.

## Context

The founding PRD (section 2) makes gauge-core Python-only for v0.1 and allows Go
"only by an ADR backed by measured throughput evidence", because correctness
paths must be hand-verifiable by the maintainer. The repository's ingestion
(`pkg/horizon`, `pkg/census`, `cmd/`) was written in Go before that rule was
applied. Metrics are already Python.

## Evidence available

From `docs/runs/*-manifest.json`: the full census is about 200 requests in
about 63 seconds; position attribution for 208 pools took 412 minutes in the
first run, bounded by request count against Horizon, not by CPU.

That is evidence that **Horizon latency, not language, is the bottleneck**. It
is not evidence that Go is needed: no Python implementation was built or timed,
so the PRD's "measured throughput" test is not met in favour of Go.

## Options

1. **Keep Go.** Cost: two languages and a file-format seam; the maintainer must
   review Go. Benefit: working, tested ingestion with a CI-enforced float ban
   already exists.
2. **Port ingestion to Python.** Cost: rewrite of about a dozen files and their
   tests; risk of losing the fixes in the commit history (e.g. pagination
   rebasing). Benefit: one language, as the PRD intends.

## Recommendation

Keep Go for v0.1 and record the divergence, because a port would not change a
single published number and the bottleneck is the network. Revisit if the
maintainer cannot review the Go code with confidence; that, not speed, was the
PRD's actual reason.
