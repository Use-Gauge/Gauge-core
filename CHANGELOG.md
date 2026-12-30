# Changelog

Capability-based, not date-based. No release has been tagged; tags are cut by the maintainer.

## Unreleased (toward v0.1 Survey)

- `python -m gauge.ingest.history` reads each pool's state at the end of every week
  Horizon retains. `python -m gauge_metrics.export` turns that into the read API's
  responses, as files. API metrics can carry `since`, the start of their window.
- Python ingestion refuses trades, effects and operations that arrive out of order,
  and counts and drops repeated records. The manifest has `duplicates_dropped`.
- Python ingestion: a provider protocol, a bounded Horizon client, strict record
  decoding, Parquet runs with hashed manifests, and recorded fixtures.
- Python-first (ADR 0004): `src/gauge/` with a hash-locked toolchain and strict
  typing; exact amount parser with property tests. Go ingestion still in use.
- CI: actions pinned by commit, dependency audit, doc link check, workflow tests.
- UNKNOWN results carry a reason code; independent second computation of four
  metrics; fee retention checked against recorded trades.
- Ingestion of pools, holders and trades from Horizon (Go); census runs with manifests.
- Run manifests carry sha256 and row counts; `survey -verify` checks them.
- Data survey, six deterministic metrics and their verification document.
- Draft read API spec, threat model, ADRs, contributor docs, handoff briefs.

Known gaps are listed in `docs/threat-model.md` and `docs/backlog-proposal.md`.
