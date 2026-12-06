# Threat model

Status of this document: **draft (M1 stage)**. It describes the repository as
it is: Go ingestion being replaced by Python (ADR 0004), Python metrics, no API,
and file hashes only on runs made since 2026-12-02. Last verified against
commit 2b341a9 on 2026-12-06.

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
Horizon (UNTRUSTED, assumed honest only for shape) --TLS--> pkg/horizon decoders
   --> pkg/census writes data/runs/<id>/*.jsonl + manifest.json   [hashed since 2026-12-02]
   --> pkg/metrics (Python) reads the run files [TRUSTED as written, not verified]
   --> CLI table / docs.   (future: API, Parquet snapshots)
```
Assumed honest without verification: the run files on disk (the metrics reader does not check their hashes);
the pool-implied price (manipulable, no cross-check); Horizon's `liquidity_pool`
semantics; the host's clock.

## 4. Threats

Statuses: mitigated | partially-mitigated | accepted | open | out-of-scope.
"Evidence" is a test that exists today; none is claimed that I did not find.

| ID | Threat | Actor | Impact / likelihood | Mitigation today | Evidence | Status |
|---|---|---|---|---|---|---|
| T-G1 | Trade against a thin pool to move price/vol/IL for the window | Trader | High impact (wrong number, believable); likely on thin pools, cheap | None. No thin-pool flag, no independent price cross-check | none | open |
| T-G2 | Dust flood distorts price series and activity | Dust bot | Medium; observed in real data | Dust threshold 0.00001 excludes dust from drawdown (a fixed constant, derived by inspection, not a documented method) | test_a_single_dust_trade_does_not_destroy_the_drawdown, test_the_thirteen_twelfths_family_is_excluded | partially-mitigated (volatility and volume not covered; threshold hard-coded) |
| T-G3 | Horizon deprecation, outage, retention loss | Upstream | High; certain over time | Manifests record ledger bounds; docs/architecture.md names the risk | none for gap statuses | partially-mitigated (no provider interface, no off-machine archive, no GAP_IN_SERIES) |
| T-G4 | Wrong formula / float in money path / overflow | Self, contributor | High | decimal throughout; float ban CI jobs (no-floats, python-float-boundary); hand-checked cases | test_matches_published_values, test_four_x_is_exactly_minus_one_fifth, test_dec_refuses_floats, TestAmountsRoundTripExactly, test_independent.py, test_known_wrong_il_variants_are_caught | partially-mitigated (fee retention checked on 9 trades of one pool, deposits and withdrawals untested) |
| T-G5 | UNKNOWN collapsed to zero | Self, consumer | High | metrics return Unknown(reason), which refuses a truth value; CLI prints a dash (the reason is not yet shown in the table) | test_no_entry_basis_yields_unknown_not_zero, test_unknown_cannot_be_used_as_a_truth_value, test_unavailable_prints_a_dash_not_zero, test_single_holder_is_unknown_not_one | partially-mitigated (typed Unknown with reason in the metrics layer; no API/Parquet layer yet to test the rest of the path) |
| T-G6a | Unparseable amount / wrong pool shape | Horizon | Medium | strict decode in Go; `src/gauge/amounts.py` refuses every non-plain form (not yet used by ingestion) | TestUnparseableAmountIsAnError, TestPoolShapeIsNotGuessed, test_refuses_anything_else, test_any_string_is_either_refused_or_exact | mitigated for those cases only |
| T-G6b | Followed pagination link leaves configured host | Horizon | High (SSRF-like) | Client.rebase | TestNextLinksAreRebasedOntoConfiguredHost, TestPageWalkNeverLeavesTheConfiguredHost | mitigated |
| T-G6c | Oversized or truncated body, duplicate or out-of-order records, other-pool effects | Horizon | Medium | Request timeout only (30 s); no body size limit found in client.go; no dedupe; effects not ingested yet. Measured: 10 of 20 trade effects returned for one pool belonged to other pools (spike-fee-retention) | none | open |
| T-G7 | Run files tampered, truncated or replaced | Contributor, host | High | census.Verify checks sha256 and row count per file against manifest.json; survey -verify exposes it; old runs report unverified (exit 3), not valid | TestVerifyRejectsATruncatedFile, TestVerifyRejectsAnEditedFileOfTheSameLength, TestVerifyRejectsAnUnlistedDataFile, TestVerifyReportsAnOldManifestAsUnhashedNotValid | partially-mitigated (the manifest itself is not signed; the committed 2026-09-06 runs predate hashes; no published head hash) |
| T-G8 | API injection, leakage, DoS | Reader | n/a today | no API exists | none | out-of-scope until M4; must be revisited then |
| T-G9 | Past P&L read as forecast or as safe | Consumer | High | README and non-goals state it; no score field exists | docs only | partially-mitigated (no test possible for prose) |
| T-G10a | Fork PR gets secrets or an elevated token | Contributor | High | `.github/workflows/ci.yml` triggers on pull_request, `permissions: contents: read`, no secrets referenced | test_no_privileged_trigger_and_no_secrets, test_the_token_can_only_read | mitigated |
| T-G10b | Compromised or moved third-party action tag | Supply chain | High | every action in ci.yml is pinned to a 40-hex commit | test_every_action_is_pinned_to_a_commit, test_the_pin_check_notices | mitigated |
| T-G10c | Dependency poisoning | Supply chain | Medium | `uv.lock` with hashes and `uv sync --locked`; no Python runtime dependencies yet; one Go dependency in go.sum | CI job `audit` (pip-audit over the locked set); `--locked` fails on a stale lock | partially-mitigated (Go dependencies and toolchain are not audited; govulncheck is not run) |
| T-G11 | Consumer misreads a changed schema | Consumer | Medium | none: no schema version, no golden | none | open |
| T-G12 | Contributor metric looks right, is wrong | Contributor | High | docs/adding-a-metric.md contract; docs/maintainer-owned-areas.md | none; no CODEOWNERS | partially-mitigated |
| T-G13 | Overclaiming scope or misdescribing LedgerLens | Self | Medium | docs/non-goals.md, docs/positioning.md | none (prose) | partially-mitigated |
| T-G14 | Repudiation: a published figure silently edited | Maintainer, contributor | Medium | git history; docs/wrong-published-figure.md says to add dated corrections | none | partially-mitigated |
| T-G15 | Clone or CI runner reads a hostile run file (JSON/NDJSON bomb) | Contributor | Low | python json loads whole lines; none bounded | none | open |

## 5. Abuse cases as tests

Exist: those listed under Evidence. **Missing, to be written (backlog):**
thin-pool single-trade fixture; dust-flood bound on volume metrics; oversized
body rejected; duplicate trade id counted once; hash-mismatch run rejected;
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

open: 4 (T-G1, T-G6c, T-G11, T-G15)
partially-mitigated: 10 · mitigated: 4 (T-G6a, T-G6b, T-G10a, T-G10b) · out-of-scope: 1 (T-G8). Total 19 rows.
Three weakest points: the committed runs and manifests are unsigned; pool price has no
independent cross-check; pool-asset-only units with no fiat reference.
