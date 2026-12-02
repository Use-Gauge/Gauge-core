# Spike: do fees stay in the reserves?

**Why it matters.** Gauge's fee-yield metric is `(√k/shares)_now / (√k/shares)_entry − 1`. It is
only a fee measure if the pool keeps the fee in its reserves. Until this spike
the assumption was unverified (see [metrics-verification.md](../metrics-verification.md) §9).

## Method

Input: `docs/spikes/data/effects-a468d41d.json`, the 50 most recent effects of
the native/USDC pool `a468d41d…0088` (30 bp), fetched from
`https://horizon.stellar.org/liquidity_pools/<id>/effects?order=desc&limit=50`
on 2026-12-02 (about 11:16 local). sha256
`3cb6704b16b793afa2d648185bdf930bbf8b923ce20949c87114fcdc90136a87`.

For each pair of consecutive `liquidity_pool_trade` effects of the pool with
unchanged `total_shares`, the embedded `liquidity_pool` object is the pool state
after the effect. Check, in integer stroops:

1. state: `reserve_in' = reserve_in + dx`, `reserve_out' = reserve_out − dy`;
2. formula: `dy = floor(y·dx·(10000−f) / (x·10000 + dx·(10000−f)))`, i.e. the
   fee is taken from the input but the whole `dx` enters the reserves;
3. `k' ≥ k`.

Reproduce: `python3 scripts/spike-fee-retention.py docs/spikes/data/effects-a468d41d.json a468d41d8e9b8f3c7209651608b74b7db7ac9952dcae0cdf24871d1d9c7b0088`

## Result

9 pairs checked, **9 consistent, 0 inconsistent**, 0 skipped. Every reported
output amount equals the formula's integer result exactly, including trades as
small as 34,221 stroops. `k` grew on every trade (relative growth 3e-12 to
1.1e-6).

So, for this sample: the fee stays in the pool and raises `k` for an unchanged
share count, which is what the fee-yield definition assumes.

## Other things this established

- **`sold`/`bought` are from the pool's side.** The pool *sold* `sold` (paid it
  out) and *bought* `bought` (received it). A first version of the script read
  them the other way and flagged all 9 pairs; the reserves settled it.
- **The embedded pool state is post-effect.** Reserves after one effect equal
  reserves before the next plus the trade, to the stroop (G10, for trades).
- **The pool effects endpoint returns other pools' effects.** 10 of the 20
  `liquidity_pool_trade` effects returned for this pool belonged to other pools
  (G7). Always filter by the effect's own `liquidity_pool.id`.

## Limitations

- One pool, one fee (30 bp), 9 consecutive pairs inside about 40 minutes.
- Trades only. **Deposits and withdrawals were not tested**, and the claim that
  they do not move `√k/shares` is currently an algebraic argument, not a
  recorded check.
- Assumes no hidden event between consecutive recorded trades; the exact state
  match is evidence for that, not proof.
- Does not show fees are *attributable* to a given LP, only that the pool's
  invariant per share grows by them.
