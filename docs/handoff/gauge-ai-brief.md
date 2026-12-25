# Kickoff brief: gauge-ai

**Started 2026-12-25** in [Gauge-ai](https://github.com/Use-Gauge/Gauge-ai). The
history condition is met by reading past pool states from Horizon
([spike, corrected](../spikes/spike-min-history.md)), and the maintainer said go.

## Trigger

All of:
1. gauge-core has merged `docs/data-survey.md`, `docs/metrics-verification.md`
   and a stable v0.1 [API spec](../api/openapi.yaml) (all present as of this
   writing; "stable" is the human's call).
2. The history condition in [spike-min-history](../spikes/spike-min-history.md)
   holds.
3. The human says go.

## Goal

Estimate a **distribution or interval** for realised LP P&L over a defined
horizon (default 7 days) for a hypothetical deposit at t0. Never a point value.
Never a price forecast ([non-goals](../non-goals.md)).

## Inputs

- Recorded runs from gauge-core (layer 1) and metric values (layer 2) via the
  read API or run files. UNKNOWN stays UNKNOWN: rows with an UNKNOWN input are
  excluded and counted, never imputed.

## Outputs

Per (pool, t0, horizon): lower and upper bounds with a stated nominal coverage,
a `layer: 3` marker, and a confidence statement naming n, the training window
and the baseline's score. Output decimals as strings.

## Constraints

- Polars, NumPy, SciPy, statsmodels, scikit-learn. No deep learning.
- **Baseline before ensemble.** First deliverable: a naive baseline (e.g.
  empirical quantiles of past horizon P&L, pooled and per pool) and a walk-forward
  backtest. Nothing more elaborate merges until it beats the baseline on the
  same outcomes.
- Minimum observations for any published claim: **n ≥ 100 non-overlapping
  horizon outcomes across ≥ 20 pools and ≥ 26 weeks** (spike). Below that, the
  output must say "insufficient history", not a narrow interval.
- Floats are fine for statistics; money crossing back into layer 4 is decimal.

## Acceptance tests

1. Baseline backtest report: coverage of the nominal interval on held-out
   outcomes, with its standard error, and n.
2. A test that an UNKNOWN input produces no prediction and a reason.
3. A test that every output carries `layer: 3` and a confidence statement.
4. Reproducible from a pinned run with one command.

## Answered

No fee model is needed: fees stay in the reserves, so the change in what a share
can claim already includes them.
