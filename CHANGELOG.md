# Changelog

Capability-based, not date-based. No release has been tagged; tags are cut by the maintainer.

## Unreleased (toward v0.1 Survey)

- Data survey of 2026-12-08: every pool, and 29 of them over seven days, with
  every table generated from hashed inputs. Replaces the survey of 2026-09-06.
- Corrected: an effect's pool state is the state after its operation, not after
  the effect.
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
