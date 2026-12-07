# Horizon: the dependency and what it actually does

Everything Gauge observes comes from Horizon, which Stellar has deprecated. This
page says what depends on it, what limits the damage, and what has been checked
against the live service rather than assumed.

## What depends on it

Pool listing and state, trades by pool, effects by pool (the source of the
reserve series, deposits and withdrawals) and holders by pool. As far as the
maintainer has established there is no RPC replacement for these; that has not
been re-checked against current Stellar RPC documentation.

| Risk | Today | Not yet |
|---|---|---|
| The endpoint goes away | Code reads a `PoolSource` protocol (`src/gauge/horizon/provider.py`), not the client | No second implementation, so the protocol is untested against one |
| History rolls off | Every run records `history_elder_ledger` at its start and end | No off-machine archive; no backfill decision (M2) |
| A response changes shape | Strict decoding: a missing or malformed field fails and nothing is defaulted; extra fields are ignored | No scheduled check against live Horizon |
| Hostile or broken responses | No server-supplied link is followed, no redirect is followed, bodies are size-capped, requests are budgeted | Duplicate and out-of-order records are not detected |

## Checked behaviour

Observed on `horizon.stellar.org`, version 30.0.1, on 2026-12-06 and 2026-12-07.
These describe what was seen, not a documented contract. "Test" names a test
that runs offline over recorded responses (`tests/fixtures/`).

| What | Observed | Evidence |
|---|---|---|
| Which side of a trade the pool is on (G4) | Either: of 2,400 recent trades from the 12 busiest pools, 1,294 had `base_liquidity_pool_id` and 1,106 `counter_liquidity_pool_id` | `test_the_pool_can_be_on_either_side_of_a_trade`; the 2,400 figure is from a one-off probe that was not kept |
| Deposit and withdrawal records (G9) | Effects carry `reserves_deposited` and `shares_received`, or `reserves_received` and `shares_redeemed` | `test_a_recorded_deposit_and_withdrawal_decode` |
| Reserve series from effects (G10) | The embedded pool state is the state after the effect; consecutive states differ by exactly what the effect moved | `test_reserves_follow_from_the_effects`; also 136 of 136 consecutive pairs in a live run on 2026-12-07 |
| A pool's effect feed | Includes other pools' effects: 1,422 discarded against 880 kept in [a two-pool run](runs/20261207T220528Z-python-manifest.json) | `test_other_pools_effects_are_not_stored` |
| `last_modified_time` | `null` on a pool last modified before the retained history | `test_a_pool_untouched_since_before_retention_has_no_modified_time` |
| Holder pages | 200 accounts of native/USDC exceeded 10 MB, because each carries every balance; the client asks for fewer | `test_an_oversized_holder_page_is_asked_for_again_in_smaller_pieces` |
| Rate limit (G15) | No `X-Ratelimit-*` or `Retry-After` header seen. About 1,550 sequential requests in 1,675 s drew no observed limiting ([manifest](runs/20261206T205128Z-manifest.json)). **The limit itself is unknown** and was not probed by bursting | none |
| Errors under load | Intermittent HTTP 503, mostly on pool-scoped history | the run manifest's `retry_causes` |

## Not yet checked

- The shape of `liquidity_pool_created`, `_removed` and `_revoked` effects. No
  fixture has one, so they are listed in a run's `unrecognised_effects` and
  their content is not read. A reserve series over a window containing one is
  not known to be complete.
- Whether the effects feed is complete: the reconciliation above would show a
  missed change inside a page, not records missing from either end.
- `trade_aggregations` is recorded but nothing decodes it yet.
