# ADR 0001: keep the `pkg/` layout; metrics stay in `pkg/metrics`

**Status:** superseded by [ADR 0004](0004-python-first.md), 2026-12-06. **Owner:** maintainer.

## Context

The founding brief prescribed `internal/{horizon,pool,snapshot,store}` and
Python under `analytics/`. The repository had by then 27 commits with
`pkg/horizon`, `pkg/census`, `pkg/metrics`, a CI that references those paths,
and documents that cite them by path.

## Decision

Keep the existing layout. Do not rename.

## Why

- Moving would rewrite the paths cited by `docs/data-survey-2026-09-06.md`,
  `docs/metrics-verification.md`, CI and the README, to gain no behaviour.
- Nothing is imported from outside this module, so `internal/` protects nothing
  yet. Revisit if a second Go consumer appears.
- The Go "run" format (`pkg/census`) already plays the role of `snapshot`;
  it lacks content hashes, which is tracked as a gap, not renamed away.

## Consequences

- `docs/` and the briefs say `pkg/metrics`, not `analytics/`.
- Python version is currently pinned in CI and `pyproject.toml` only;
  a `.python-version` file is a small follow-up.
