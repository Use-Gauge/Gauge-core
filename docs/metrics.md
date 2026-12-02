# Metrics

The definition of every metric Gauge computes: formula, units, inputs, and when
the answer is UNKNOWN. These are **maintainer-owned**. The worked checks are in
[metrics-verification.md](metrics-verification.md); the code is in
[`pkg/metrics/gauge_metrics/`](../pkg/metrics/gauge_metrics/).

All metrics are layer 2 (deterministic calculation). Inputs are layer 1 (a
recorded run). Amounts are `decimal.Decimal`; the one exception is stated below.

> UNKNOWN is returned as `Unknown(reason)` from
> [`unknown.py`](../pkg/metrics/gauge_metrics/unknown.py). It has no truth
> value (`bool()` raises), so it cannot be mistaken for zero or false. The
> reason codes are listed at the end of this file and in the API spec.
> All six codes are returned somewhere in the code. The CLI table still prints a
> dash rather than the reason.

| ID | Metric | Unit | Type |
|---|---|---|---|
| `il` | Impermanent loss | fraction ≤ 0 | Decimal |
| `fee_yield` | Fee yield since entry | fraction | Decimal |
| `net_pnl` | Net P&L vs holding | asset B units, and fraction | Decimal |
| `hhi` | Holder concentration | 1/n … 1 | Decimal |
| `top_holder_share` | Largest holder's share | 0 … 1 | Decimal |
| `max_drawdown` | Peak-to-trough fall of pool price | fraction ≤ 0 | Decimal |
| `realised_vol` | Volatility of log returns | per observation | **float** (statistic) |

## `il` — impermanent loss

`IL(r) = 2·√r / (1 + r) − 1`, where `r = P_now / P_entry` and `P` is the pool's
own price of A in B (`reserve_b / reserve_a`).

- **Inputs:** reserves of A and B at entry and now.
- **Properties (tested):** IL ≤ 0; IL(r) = IL(1/r); monotone in |ln r|; IL(1) = 0.
- **UNKNOWN when:** any reserve is zero (`pool_drained`); no entry reserves
  (`entry_basis_unrecoverable`). `r ≤ 0` is an error, not UNKNOWN.

## `fee_yield`

`(√k / shares)_now / (√k / shares)_entry − 1`. Fees stay in the reserves and
raise `k` for a fixed share supply; a pure price move leaves it unchanged.

- **Caveat:** also moves when liquidity is deposited or withdrawn at an uneven
  ratio; shares are proportional so a proportional deposit does not move it.
- **UNKNOWN when:** no entry basis (`entry_basis_unrecoverable`); zero shares
  (`pool_drained`).

## `net_pnl`

`value_now − value_if_held`, in asset B, where `value_now` is the position's
claim `(shares / total_shares) × reserves` priced at the current pool price, and
`value_if_held` is the entry claim priced at the same price. It is net of IL and
includes fees, because fees are in the reserves.

- It compares against **holding**, not against zero. A position can lose money
  in absolute terms and still show non-negative net P&L.
- **UNKNOWN when:** no entry basis → only `value_now` is returned and the rest
  is UNKNOWN (`entry_basis_unrecoverable`). Measured: this is the case for about
  91% of in-scope positions (see the survey).
- **Not modelled:** gas, price of B in any external currency, tax.

## `hhi`, `top_holder_share`

`HHI = Σ (balance_i / Σ balance)²` over holders with a positive balance;
`top = max balance / Σ balance`.

- **UNKNOWN when:** the holder set is not known complete
  (`holder_set_incomplete`); fewer than two holders with a positive balance
  (`single_holder`). Zero-balance trustlines are excluded, not counted.

## `max_drawdown`

`min over t of (price_t / running_peak_t − 1)`, running peak tracked forward.
Exact decimal.

- **Input:** the pool's trade-price series, with dust trades removed
  (either amount ≤ 0.00001; see verification §8).
- **UNKNOWN when:** fewer than two observations (`insufficient_observations`).
  A monotonic series is a real `0`, not UNKNOWN.
- **Window:** the trades ingested (at most 3 pages per pool in the current
  runs). The window is the observed series, not a calendar period.

## `realised_vol`

Bessel-corrected standard deviation of `ln(p_i / p_{i-1})`.

- **Float by exception.** A logarithm has no decimal form and the input is a
  sample. It is the only float in the Python package and must never be
  formatted as money.
- **Window and annualisation:** the series is trade-indexed, not time-spaced.
  The CLI reports it **per observation, unannualised**. The function can
  annualise given a fixed ledger spacing between observations, which trades do
  not have; treat any annualised figure from irregular trades as unsupported.
- **UNKNOWN when:** fewer than three positive observations
  (`insufficient_observations`).

## Reason codes

`entry_basis_unrecoverable`, `pool_drained`, `holder_set_incomplete`,
`single_holder`, `insufficient_observations`, `input_not_recorded`.
