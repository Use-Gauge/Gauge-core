# Session note, 2026-12-06: M0 on the Python-first plan

Branch `python-first`. `main` is unchanged since `4718774`.

## Done

M0, adapted to a repository that already had ingestion, a survey and metrics:
the Python-first ADR; a root project with a hash-locked toolchain and strict
typing; the exact amount parser, test first; property tests; CI with the
required job names, actions pinned by commit and an audit; link, float and
workflow checks; README, CONTRIBUTING, CODEOWNERS and templates brought in line.

Also fixed: the metrics CLI used a retention boundary measured on 2026-09-06.

## Not done

- `.pre-commit-config.yaml` (M0 layout) and a coverage floor.
- The provider interface, recorded fixtures with URL and capture time, models,
  Parquet storage: all M1.
- `docs/backlog-proposal.md` is not yet in the template with type and
  prerequisites, and does not carry the twenty seed issues (M5).
- `docs/maintainer-guide.md` (M3).
- Go is still the only ingestion.

## What surprised me

- Horizon's retention boundary moved from ledger 57,993,841 to 59,553,361 in
  three months. In the run of 2026-12-06, 2,828 of 43,629 positions lie between
  the two, so a constant had quietly become wrong.
- The LedgerLens core repository, listed as public, returns 404.
- CI failed on a lint rule the local ruff did not have, because the dev tools
  were unpinned. They are pinned now.

## Could not verify

- The LedgerLens findings of 2026-09-06.
- First-time install timing (the package cache was warm), macOS, Windows.
- Why three pools' trade fetches failed in the 2026-12-06 run; the ids are in
  [the manifest](../runs/20261206T205128Z-manifest.json).

## Threat model

Moved: both workflow rows to mitigated, with tests; dependency row now cites the
audit job. Counts: 4 open, 10 partially mitigated, 4 mitigated, 1 out of scope.
Weakest points: no independent price cross-check; run manifests are unsigned and
the metrics reader does not check hashes; no response size limit or duplicate
handling.

## Next sitting: M1, ingestion and recorded fixtures

`PoolSource` protocol, `httpx` client with a request budget and a size limit,
recorded provider, `scripts/record_fixtures.py` including a deposit effect
(its field names are still unverified), strict models, Parquet with a manifest.
Settle whether a pool can be on the counter side of a trade, and measure rate
limits. Archiving is time-critical: history is dropping off the far end.

## Commits

- `4fcfdea` ci: run on the python-first branch so the port is checked before it is merged
- `7e85fc7` adr: gauge-core is Python-first; Go stays until Python reproduces its counts
- `4d8d9cb` scripts: apply ruff format (mechanical)
- `fd75a41` scripts: fix line lengths and an unclosed file; outputs unchanged on the recorded inputs
- `c0914d9` build: Python 3.13 project at the root with a hash-locked toolchain and strict mypy
- `aa15667` test: amounts.parse must turn Horizon decimal strings into exact stroops (red: no module yet)
- `16979f4` amounts: parse Horizon decimal strings to int stroops, refusing everything the ledger never writes
- `88a33af` test: property-check the amount parser on every ledger value and on near-miss strings
- `bfe06e6` docs: a link checker that fails on a relative link to nothing, with a test that it does
- `f844439` gitignore: hypothesis example database
- `14d0349` ci: pin actions by commit SHA and split into build-and-test, lint, offline-tests, docs and audit under ci-ok
- `3c1b1a3` test: fail on any float, float literal or math import in src/gauge outside the one statistical module
- `a38ea3d` github: bug, feature and research issue templates; the wrong-number template stays
- `bc6be69` make: setup, lint, type, test, docs and ci targets on the locked toolchain
- `2b809ff` readme: reorder around what it does, does not do and cannot yet show, and say the port is under way
- `d6dd946` docs: re-verify first-15-minutes from an empty directory at 2b809ff on the new toolchain
- `e86ab4a` contributing: set up with uv, put new code in src/gauge, and name the float exemptions as they are now
- `205256c` codeowners: cover amount parsing, fixtures, the lockfile and the paths the port will add
- `f30dfe3` positioning: record that the LedgerLens findings could not be re-verified — the core repo now returns 404
- `ce665d2` docs: state the one label this repo defines and leave the methodology to gauge-ai
- `4b9024a` non-goals: say what covering a Soroban pool would take, and why there is no fiat figure
- `2b341a9` test: fail on an unpinned action, a privileged trigger, a secret or a write permission in any workflow
- `ac8a79b` threat model: move the pipeline rows to what the new tests prove — 4 open, 10 partial, 4 mitigated
- `1ed4e68` docs: human steps for the branch merge, settings and open decisions
- `318054b` changelog: record the move to Python, the CI hardening and the reason codes
- `32c8fe0` ingest: record Horizon's elder ledger in the run manifest instead of assuming the 2026-09-06 value
- `c082a58` metrics: take the retention boundary from the run, and say unknown when a run did not record it
- `8b68778` docs: record the live run behind the quick start, with its manifest and its three failed pools
