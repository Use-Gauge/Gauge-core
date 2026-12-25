# Kickoff brief: gauge-frontend

**Started 2026-12-25** in [Gauge-frontend](https://github.com/Use-Gauge/Gauge-frontend),
on the maintainer's go. There is still no server. The site is built from files that
`python -m gauge_metrics.export` writes in the shape of the API.

## Trigger

All of:
1. gauge-core serves a documented read API (spec: [openapi.yaml](../api/openapi.yaml)).
2. At least 2 weeks of snapshots are served.
3. gauge-ai has a baseline.
4. The human says go.

## Inputs

The OpenAPI spec only. The frontend does not read run files, and does not
reimplement a formula.

## What it shows

Per pool: IL vs holding, fee yield, net P&L, HHI, drawdown, volatility, each
with a one-click link to its formula in `docs/metrics.md` (`formula_url`) and
the snapshot id and content hash it came from.

## Rules

- **UNKNOWN renders as unknown**: a labelled empty state with the `reason` in
  words. Never `0`, never a flat line, never a gap that looks like a trend. A
  chart with UNKNOWN points breaks the line.
- Amounts stay decimal strings until formatting; no `parseFloat` on money.
- Layer 3 values (when they exist) are visually distinct from layer 2 and show
  their interval and confidence statement.
- Design-system tokens and dark mode from the first commit. No framework beyond
  what the product needs; justify each dependency in its commit.

## Acceptance tests

1. A fixture with an UNKNOWN metric renders the reason, not a number (component test).
2. A fixture with value `"0"` renders as zero, distinct from UNKNOWN.
3. Every metric has a working formula link.
4. Light/dark snapshots both pass an automated contrast check.
5. Works against a mock server generated from the spec.
