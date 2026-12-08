# Threat model

Status of this document: **draft (M2 stage)**. It describes the repository as
it is: two ingestion paths (Go, and Python replacing it, ADR 0004), Python
metrics that read only Go runs, a seven-day archive on one machine, and no API.
Last verified against commit e70a937 on 2026-12-08.

## 1. Scope and what is protected

Gauge publishes measured outcomes of Stellar liquidity-pool positions. Assets,
in priority order: (1) correctness of published metric values; (2) integrity
and provenance of recorded Horizon data, the only durable copy because public
Horizon drops history older than about a year; (3) the guarantee that UNKNOWN is
never shown as zero; (4) CI and release credentials (none exist yet); (5)
consumers' trust. A failure costs a believable wrong number published under
the project's name.

## 2. Actors

| Actor | Can |
|---|---|
| Anonymous reader | read the repo and any future API |
| Trader against a pool | move reserves, price and volume of a thin pool at the cost of fees |
| Dust bot | emit many sub-cent trades |
| Malicious or compromised Horizon | return any JSON, omit or reorder records |
| Contributor with PR rights | change code, tests, fixtures, workflows via fork PR |
| Malicious contributor | submit a metric or fixture that looks right and is wrong |
| Compromised maintainer token | push to main, alter history and releases (none published yet) |
| Passive network attacker | read, and (if TLS is broken) alter, traffic to Horizon |
| Consumer who misreads | treat a past figure as a forecast or as safe |

## 3. Data flow and trust boundaries

```
Horizon (UNTRUSTED) --TLS--> gauge.horizon client + strict models
   --> gauge.ingest writes Parquet + manifest.json (sha256, rows)
Horizon (UNTRUSTED) --TLS--> pkg/horizon decoders
   --> pkg/census writes data/runs/<id>/*.jsonl + manifest.json   [hashed since 2026-12-02]
   --> pkg/metrics (Python) reads those files [TRUSTED as written, not verified]
   --> CLI table / docs.   (future: API)
```
Assumed honest without verification: the run files on disk (the metrics reader does not check their hashes);
the pool-implied price (manipulable, no cross-check); that Horizon omits no
record; the host's clock.

## 4. Threats

Statuses: mitigated | partially-mitigated | accepted | open | out-of-scope.
"Evidence" is a test that exists today; none is claimed that I did not find.

| ID | Threat | Actor | Impact / likelihood | Mitigation today | Evidence | Status |
|---|---|---|---|---|---|---|
| T-G1 | Trade against a thin pool to move price/vol/IL for the window | Trader | High impact (wrong number, believable); likely on thin pools, cheap | None. No thin-pool flag. `/trade_aggregations` is not an independent price: it includes the pool's own trades ([survey](data-survey.md)) | none | open |
| T-G2 | Dust flood distorts price series and activity | Dust bot | Medium; observed in real data | Dust threshold 0.00001 in the old metrics, derived by inspection; the survey proposes a resolution-based rule or reserve-ratio prices, undecided | test_a_single_dust_trade_does_not_destroy_the_drawdown, test_the_thirteen_twelfths_family_is_excluded | partially-mitigated (volatility and volume not covered; threshold hard-coded) |
| T-G3 | Horizon deprecation, outage, retention loss | Upstream | High; certain over time | `PoolSource` protocol; manifests record the retention boundary; one seven-day archive; [horizon-risk.md](horizon-risk.md) | test_a_run_records_what_it_read_and_where_it_stopped | partially-mitigated (one implementation, archive on one machine, no schedule, no GAP_IN_SERIES) |
| T-G4 | Wrong formula / float in money path / overflow | Self, contributor | High | integer stroops in `src/gauge`, decimal elsewhere; float bans; int64 bounds on decode; hand-checked cases | test_no_floats.py, test_the_largest_amount_survives_a_round_trip, test_matches_published_values, test_four_x_is_exactly_minus_one_fifth, test_independent.py, test_known_wrong_il_variants_are_caught, test_reserves_follow_from_the_effects, test_an_operation_that_trades_twice_embeds_one_state_for_both | partially-mitigated (metrics not yet ported to stroops; fee retention checked on 9 trades of one pool) |
| T-G5 | UNKNOWN collapsed to zero | Self, consumer | High | metrics return Unknown(reason), which refuses a truth value; CLI prints a dash (the reason is not yet shown in the table) | test_no_entry_basis_yields_unknown_not_zero, test_unknown_cannot_be_used_as_a_truth_value, test_unavailable_prints_a_dash_not_zero, test_single_holder_is_unknown_not_one | partially-mitigated (typed Unknown with reason in the metrics layer; no API/Parquet layer yet to test the rest of the path) |
| T-G6a | Unparseable amount / wrong pool shape | Horizon | Medium | strict decoders in `gauge.horizon.models` and in Go; nothing defaulted | test_a_wrong_pool_field_is_refused, test_one_replaced_or_removed_field_never_escapes_as_another_error, test_refuses_anything_else, TestUnparseableAmountIsAnError, TestPoolShapeIsNotGuessed | mitigated for those cases only |
| T-G6b | Server-supplied link or redirect leaves the configured host | Horizon | High (SSRF-like) | Python builds every URL from a cursor and follows no link or redirect; Go rebases links; pool ids are validated before entering a path | test_client.py, TestNextLinksAreRebasedOntoConfiguredHost, TestPageWalkNeverLeavesTheConfiguredHost | mitigated |
| T-G6c | Oversized body, runaway paging, duplicate or out-of-order records, other-pool effects | Horizon | Medium | Python: response size cap, request budget, stuck-cursor check, other-pool effects discarded and counted. Go: none of these | test_an_oversized_holder_page_is_asked_for_again_in_smaller_pieces, test_a_single_oversized_holder_is_still_refused, test_other_pools_effects_are_not_stored, test_running_out_of_budget_leaves_no_manifest, test_client.py, test_a_missing_record_shows_as_a_break_in_the_state_series | partially-mitigated (ingestion checks neither duplicates nor order; the survey checks duplicates and continuity after the fact; records missing at either end go unnoticed; Go path unchanged) |
| T-G7 | Run files tampered, truncated or replaced | Contributor, host | High | sha256 and row count per file in both manifest formats; Go `survey -verify`, Python `manifest.verify`; a finished Python run is not overwritten | test_a_changed_file_fails_verification, test_a_finished_run_is_never_overwritten, TestVerifyRejectsATruncatedFile, TestVerifyRejectsAnEditedFileOfTheSameLength | partially-mitigated (manifests are unsigned; no reader verifies before use; the 2026-09-06 runs predate hashes) |
| T-G8 | API injection, leakage, DoS | Reader | n/a today | no API exists | none | out-of-scope until M4; must be revisited then |
| T-G9 | Past P&L read as forecast or as safe | Consumer | High | README and non-goals state it; no score field exists | docs only | partially-mitigated (no test possible for prose) |
| T-G10a | Fork PR gets secrets or an elevated token | Contributor | High | `.github/workflows/ci.yml` triggers on pull_request, `permissions: contents: read`, no secrets referenced | test_no_privileged_trigger_and_no_secrets, test_the_token_can_only_read | mitigated |
| T-G10b | Compromised or moved third-party action tag | Supply chain | High | every action in ci.yml is pinned to a 40-hex commit | test_every_action_is_pinned_to_a_commit, test_the_pin_check_notices | mitigated |
| T-G10c | Dependency poisoning | Supply chain | Medium | `uv.lock` with hashes and `uv sync --locked`; runtime dependencies are httpx and pyarrow, pinned; one Go dependency in go.sum | CI job `audit` (pip-audit over the locked set); `--locked` fails on a stale lock | partially-mitigated (Go dependencies and toolchain are not audited; govulncheck is not run) |
| T-G11 | Consumer misreads a changed schema | Consumer | Medium | Parquet files carry a schema version and the reader refuses another; rows with wrong columns are refused | test_a_file_from_another_schema_version_is_refused, test_a_row_with_the_wrong_columns_is_refused | partially-mitigated (no golden file catches a change made without bumping the version; Go NDJSON has no version) |
| T-G12 | Contributor metric looks right, is wrong | Contributor | High | docs/adding-a-metric.md contract; docs/maintainer-owned-areas.md | none; no CODEOWNERS | partially-mitigated |
| T-G13 | Overclaiming scope or misdescribing LedgerLens | Self | Medium | docs/non-goals.md, docs/positioning.md | none (prose) | partially-mitigated |
| T-G14 | Repudiation: a published figure silently edited | Maintainer, contributor | Medium | git history; docs/wrong-published-figure.md says to add dated corrections | none | partially-mitigated |
| T-G15 | Clone or CI runner reads a hostile run file (JSON/NDJSON bomb) | Contributor | Low | python json loads whole lines; none bounded | none | open |

## 5. Abuse cases as tests

Exist: those listed under Evidence. **Missing, to be written (backlog):**
thin-pool single-trade fixture; dust-flood bound on volume metrics; duplicate
trade id counted once; a reader that rejects a hash-mismatch run;
UNKNOWN-with-reason round trip; known-wrong IL variants rejected.

## 6. Non-threats and rejected

- *Key theft / funds loss*: Gauge holds no keys and signs nothing.
- *On-chain attestation forgery*: no contract exists.
- *Soroban pool spoofing*: Soroban is out of scope (non-goals).
- *Manipulation detection evasion*: Gauge does not claim detection.
- *Secrets in the repo*: none referenced by CI; not re-scanned with a tool (open check).

## 7. Assumptions

Horizon is honest about shape; TLS is intact; the maintainer account is not
compromised; the commits the actions are pinned to do not disappear.

## 8. Residual risk and misuse

Even after all mitigations: a pool price is whatever the last trades made it.
A figure describes a pool over a window, in pool-asset units. It is not a
forecast, not a rating, and not fiat.
Sentence for the README: *"Gauge reports what a position would have earned or
lost, compared with holding, over a window that has already happened. It does
not predict, and a missing number is reported as unknown, never as zero."*

## 9. Disclosure

SECURITY.md: private GitHub advisory; wrong figures follow
docs/wrong-published-figure.md. The private channel is a human decision.

## 10. Review triggers

New dependency, sink, network call, workflow permission, schema or reason-code
change, Horizon behaviour change. Re-stamp the commit hash at the top on each check.

## Counts

open: 2 (T-G1, T-G15)
partially-mitigated: 12 · mitigated: 4 (T-G6a, T-G6b, T-G10a, T-G10b) · out-of-scope: 1 (T-G8). Total 19 rows.
Three weakest points: the committed runs and manifests are unsigned; pool price has no
independent cross-check; pool-asset-only units with no fiat reference.
