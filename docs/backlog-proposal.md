# Backlog proposal

Proposed first-month issues for the maintainer to open. **None has been opened.** One pool or one metric per issue; sizes are S (< 1 day), M (1-3 days), L (> 3 days).
Items marked *maintainer* touch [maintainer-owned areas](maintainer-owned-areas.md) and are not for first-time contributors; they are listed so the dependency chain is visible.

## 1. ~~Reason codes: define the UNKNOWN result type~~ — done 2026-12-02

**Size:** M · **Note:** maintainer

- **Context:** Metrics return `None` for UNKNOWN with no reason. The API spec requires one.
- **Acceptance:** A small `Unknown(reason)` type and the reason enum from docs/metrics.md exist in one new module; nothing else changes.
- **Touch:** pkg/metrics/gauge_metrics/unknown.py (new), pkg/metrics/tests/test_unknown.py
- **Do not touch:** all existing metric modules
- **Test command:** `make py-test`

## 2. ~~Reason codes: adopt in position.py (fee_yield, net_pnl)~~ — done 2026-12-02

**Size:** M · **Note:** after #1

- **Context:** net_pnl and fee_yield return None for entry_basis_unrecoverable, pool_drained.
- **Acceptance:** Each None path returns Unknown with the documented code; a test per path; verification doc unchanged.
- **Touch:** position.py, tests/test_position.py
- **Do not touch:** impermanent_loss.py, docs/metrics-verification.md
- **Test command:** `make py-test py-lint`

## 3. ~~Reason codes: adopt in concentration.py~~ — done 2026-12-02

**Size:** S · **Note:** after #1

- **Context:** holder_hhi / top_holder_share return None for incomplete or single-holder.
- **Acceptance:** holder_set_incomplete and single_holder returned; tests per path.
- **Touch:** concentration.py, tests/test_concentration.py
- **Do not touch:** run.py
- **Test command:** `make py-test py-lint`

## 4. ~~Reason codes: adopt in series.py (drawdown, volatility)~~ — done 2026-12-02

**Size:** S · **Note:** after #1

- **Context:** Fewer than 2/3 observations returns None.
- **Acceptance:** insufficient_observations returned; flat-series real zero remains a number.
- **Touch:** series.py, tests/test_series.py
- **Do not touch:** the float boundary in CI
- **Test command:** `make py-test py-lint`

## 5. Add SHA-256 content hashes to run manifests

**Size:** M · **Note:** maintainer-owned format

- **Context:** Runs carry no content hash, so 'every number traces to a recorded snapshot with a hash' is not yet true.
- **Acceptance:** Writer.Close records sha256 of each .jsonl in manifest.json; a `-verify` mode on cmd/survey (or new cmd) fails on mismatch; test on a tiny written run.
- **Touch:** pkg/census/run.go, run_test.go, cmd/survey/main.go
- **Do not touch:** pkg/horizon, metrics
- **Test command:** `make race`

## 6. Commit one small recorded fixture run (real data)

**Size:** S

- **Context:** No step of first-15-minutes works offline.
- **Acceptance:** A run of <= 5 real pools from mainnet, with the manifest and sha256s, under pkg/metrics/tests/fixtures; one CLI test reads it. Note which command produced it.
- **Touch:** pkg/metrics/tests/fixtures/*, tests/test_cli.py
- **Do not touch:** data/runs (stays ignored)
- **Test command:** `make py-test`

## 7. ~~Pin Python with .python-version~~ — done

**Size:** S

- **Context:** Python version lives in two places; the brief asks for one.
- **Acceptance:** .python-version at root; CI setup-python reads it; pyproject requires-python agrees.
- **Touch:** .python-version, .github/workflows/ci.yml (maintainer review)
- **Do not touch:** anything else
- **Test command:** `make py-test`

## 8. ~~Docs link-check CI job~~ — done

**Size:** S · **Note:** maintainer-owned CI

- **Context:** Docs cross-reference each other heavily; broken links go unnoticed.
- **Acceptance:** A CI job that fails on a broken relative link in *.md; passes today.
- **Touch:** .github/workflows/ci.yml, scripts/check-links.py
- **Do not touch:** docs content
- **Test command:** `python3 scripts/check-links.py`

## 9. OpenAPI validation in CI

**Size:** S · **Note:** maintainer-owned CI

- **Context:** docs/api/openapi.yaml is only parse-checked by hand.
- **Acceptance:** CI validates the spec with a pinned validator; fails on invalid.
- **Touch:** .github/workflows/ci.yml
- **Do not touch:** docs/api/openapi.yaml semantics
- **Test command:** `validator command in the job`

## 10. Record the remaining pool effect types

**Size:** M

- **Context:** `liquidity_pool_created`, `_removed` and `_revoked` effects have no fixture, so ingestion lists them as unrecognised and does not read them.
- **Acceptance:** A recorded mainnet response for at least one of the three, added to the fixture manifest; a decoder for exactly the recorded shape, with a test. A type with no recording stays unrecognised.
- **Touch:** scripts/record_fixtures.py, tests/fixtures/, src/gauge/horizon/models.py, tests/unit/test_models.py
- **Do not touch:** existing fixtures
- **Test command:** `uv run --no-sync pytest -q`

## 11. Go fuzz test: amount parsing

**Size:** S

- **Context:** parseAmount is the money decoder; it has table tests, no fuzzing.
- **Acceptance:** A FuzzParseAmount that asserts no panic and that accepted values round-trip to a 7-dp string.
- **Touch:** pkg/horizon/client_test.go
- **Do not touch:** client.go (report bugs, do not fix silently)
- **Test command:** `go test -fuzz=FuzzParseAmount -fuzztime=30s ./pkg/horizon`

## 12. Go fuzz test: trade decoding

**Size:** S

- **Context:** rawTrade.toTrade normalises direction and price.
- **Acceptance:** A fuzz test over JSON bodies: no panic; price_a_in_b is positive or an error.
- **Touch:** pkg/horizon/trades_test.go
- **Do not touch:** trades.go
- **Test command:** `go test -fuzz=FuzzTrade -fuzztime=30s ./pkg/horizon`

## 13. Property test: HHI bounds

**Size:** S

- **Context:** HHI must lie in [1/n, 1] for n live holders.
- **Acceptance:** A property test (hypothesis allowed as a dev dependency, justified in the PR) for the bounds and for permutation invariance.
- **Touch:** pkg/metrics/tests/test_concentration.py, pyproject.toml dev deps
- **Do not touch:** concentration.py
- **Test command:** `make py-test`

## 14. Property test: drawdown

**Size:** S

- **Context:** Drawdown must be <= 0, equal 0 for non-decreasing series, and invariant under positive scaling.
- **Acceptance:** Property tests for the three; failing cases are reported as bugs.
- **Touch:** pkg/metrics/tests/test_series.py
- **Do not touch:** series.py
- **Test command:** `make py-test`

## 15. Verification: three worked examples for top_holder_share

**Size:** S

- **Context:** top_holder_share has no section in metrics-verification.md.
- **Acceptance:** Section 4 gains three independently computed examples incl. one holder and an incomplete set.
- **Touch:** docs/metrics-verification.md
- **Do not touch:** code
- **Test command:** `make py-test`

## 16. Dust threshold sensitivity table

**Size:** S

- **Context:** DUST_THRESHOLD = 0.00001 is a judgement (verification section 8).
- **Acceptance:** A table of trades and pools excluded at 1e-4, 1e-5, 1e-6, produced by a committed script from a named run.
- **Touch:** scripts/dust-sensitivity.py, docs/metrics-verification.md (appendix)
- **Do not touch:** run.py
- **Test command:** `python3 scripts/dust-sensitivity.py <run>`

## 17. Re-ingest trades with deeper paging for the 13 deepest pools

**Size:** S

- **Context:** The history spike is capped by max_pages_per_pool=3.
- **Acceptance:** A run with deeper paging for pools named in the spike; manifest committed under docs/runs; spike table re-computed and updated.
- **Touch:** docs/runs/*, docs/spikes/spike-min-history.md
- **Do not touch:** ingest code
- **Test command:** `python3 scripts/min-history-spike.py <run> 7`

## 18. Pool profile: the largest pool by XLM leg

**Size:** S

- **Context:** The 2026-09-06 survey says one pool holds 54.37% of pooled XLM; it has no profile page.
- **Acceptance:** docs/pools/<id>.md: reserves, holders, trade span, UNKNOWNs with reasons, command to reproduce. One pool only.
- **Touch:** docs/pools/*
- **Do not touch:** docs/data-survey.md
- **Test command:** `reproduction command in the file`

## 19. Pool profile: one stale pool

**Size:** S

- **Context:** The survey describes inactivity in aggregate.
- **Acceptance:** docs/pools/<id>.md for one pool whose last_modified_ledger is oldest among in-scope pools; what history exists.
- **Touch:** docs/pools/*
- **Do not touch:** docs/data-survey.md
- **Test command:** `reproduction command in the file`

## 20. Pool profile: one thin pool

**Size:** S

- **Context:** Thin pools dominate by count and are unprofiled.
- **Acceptance:** docs/pools/<id>.md for one pool near the 1,000 XLM threshold; metrics table with UNKNOWNs explained.
- **Touch:** docs/pools/*
- **Do not touch:** docs/data-survey.md
- **Test command:** `reproduction command in the file`

## 21. Ingest deposit/withdraw effects for one pool

**Size:** L · **Note:** maintainer-reviewed

- **Context:** Entry basis needs liquidity_pool_deposited effects; recoverable for about 8.7% of in-scope positions.
- **Acceptance:** A client method returning an account's pool effects within retention, decimal amounts, with a recorded fixture and tests; no metric changes.
- **Touch:** pkg/horizon/effects.go, effects_test.go, testdata/
- **Do not touch:** pkg/metrics
- **Test command:** `make race`

## 22. Compute metrics over the positions with a recoverable entry basis

**Size:** L · **Note:** maintainer-owned

- **Context:** The named next step in verification: formulas are verified, but never run over real positions with a basis.
- **Acceptance:** A script and a docs section reporting IL, fee yield, net P&L distribution over those positions, with n and UNKNOWN counts; depends on the effects issue.
- **Touch:** scripts/, docs/
- **Do not touch:** formulas
- **Test command:** `make py-test`

## 23. Per-trade volatility: add a daily-bucketed variant proposal

**Size:** M · **Note:** maintainer-owned; design doc only

- **Context:** Volatility is per observation on irregular trades (metrics.md).
- **Acceptance:** docs/spikes/ proposal: bucket definition, treatment of empty buckets as missing, annualisation. No code.
- **Touch:** docs/spikes/spike-vol-buckets.md
- **Do not touch:** series.py
- **Test command:** `none (doc)`

## 24. Tests for cmd/survey figures

**Size:** M

- **Context:** cmd/survey has no tests; the README's headline figures come from it.
- **Acceptance:** Table tests over a tiny recorded fixture run for the population counts.
- **Touch:** cmd/survey/*_test.go, testdata/
- **Do not touch:** survey docs
- **Test command:** `make race`

## 25. Count a duplicated record once

**Size:** S

- **Context:** Ingestion stores whatever a page returns. A record repeated across two pages is stored twice and would be counted twice.
- **Acceptance:** A repeated paging token in one stream is stored once and counted in the manifest; two different records with the same token fail the stream.
- **Touch:** src/gauge/ingest/, tests/unit/test_ingest.py
- **Do not touch:** the Parquet columns
- **Test command:** `uv run --no-sync pytest -q`

## 26. Reject a page that is out of order

**Size:** S

- **Context:** Ingestion sorts rows before writing, which would hide a server returning records out of order, and the resume cursor assumes order.
- **Acceptance:** A stream whose paging tokens do not move strictly in the requested order fails and is listed under `failures`. Holder streams, whose tokens are account ids, are covered or explicitly excluded with a reason.
- **Touch:** src/gauge/ingest/cursor.py, tests/unit/test_ingest.py
- **Do not touch:** the client's retry and budget logic
- **Test command:** `uv run --no-sync pytest -q`
