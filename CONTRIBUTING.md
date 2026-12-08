# Contributing to Gauge

Gauge measures economic risk to Stellar liquidity positions. It is a measurement
engine, which means its credibility rests entirely on whether its numbers are
right — not on how many features it has. That shapes what contributions are
wanted and, more unusually, what contributions are not.

## Getting set up

Python 3.13 and [uv](https://docs.astral.sh/uv/); Go 1.22 or newer while the
port is under way ([ADR 0004](docs/adr/0004-python-first.md)).

```sh
make setup   # locked toolchain
make ci      # everything CI runs except the audit and the no-network sandbox
make help    # all targets
```

New code goes in `src/gauge/`. The Go packages take fixes only. A third-party
dependency is added in the commit that first imports it, with the reason.

## What is maintainer-owned

Most of this repository is ordinary open source and contributions are welcome on
the usual terms. Four things are not, and this is stated up front so that nobody
spends a weekend on a pull request that was never going to be merged:

1. **The metric formulas.** Impermanent loss, realised volatility, concentration,
   drawdown, fee yield, net P&L. Each one is written out longhand in source with
   its derivation in a comment, verified by hand against known cases, and
   recorded in `docs/metrics-verification.md`. A pull request that replaces one
   with a library call, however equivalent, will be declined — the visibility of
   the arithmetic *is* the feature.
2. **The label methodology.** How a realised position outcome is defined, which
   effects establish entry basis, and what happens to positions whose history
   predates the ingested window. This determines what every downstream number
   means.
3. **The risk score composition.** How individual metrics combine into anything
   presented as a single score. A composition is a set of value judgements about
   what matters, and those are owned rather than delegated.
4. **The data survey's findings.** `docs/data-survey.md` reports what the
   population actually looks like. Corrections backed by a reproducible run are
   very welcome. Rewrites that soften a finding are not.

The metric formulas now exist as code. The list was written before them
deliberately, so the boundary is a stated policy rather than a reaction to a
specific PR. See [docs/maintainer-owned-areas.md](docs/maintainer-owned-areas.md).
The risk score composition and label methodology are still unwritten.

The [threat model](docs/threat-model.md) is maintainer-owned; propose threats by
issue, and only the maintainer edits statuses.

## What is wanted

- **Ingestion.** Endpoint coverage, pagination edge cases, retry behaviour,
  anything that makes fetching real data more honest or more reliable.
- **Test fixtures.** Recorded Horizon responses, captured from mainnet, in
  `testdata/`.
- **Bug reports with a reproduction.** Especially arithmetic that disagrees with
  a hand calculation. That is the most valuable issue this project can receive.
- **Documentation** that makes a number easier to check.

## Two hard rules

**Exact arithmetic in the accounting path.** Every monetary value, reserve,
share balance and position figure is `decimal.Decimal` (Go: `shopspring/decimal`;
Python: integer stroops or the stdlib `decimal`) from the first line of ingestion. This is not a
stylistic preference: the census of 2026-09-06 measured that **4,610 of 119,499
monetary values (3.86%) do not survive a `float64` round trip**.

The exemptions are named, not described: today
[`pkg/metrics/gauge_metrics/series.py`](pkg/metrics/gauge_metrics/series.py), and
after the port `src/gauge/metrics/volatility.py`, where a logarithm has no exact
decimal form. CI greps the Go and metrics code, and
`tests/unit/test_no_floats.py` parses everything in `src/gauge/`.

The rule has no other exemptions, and the reason is on the record. When the
no-floats job first fired it caught the maintainer's own display-percentage
helper in `cmd/survey`. The exemption would have been defensible — percentages
of pool counts, never money, only ever printed — and it was not taken, because
the first exemption is what turns "no floats in the accounting path" into "no
floats except where someone argued otherwise".

**No fabricated data, ever.** No synthetic positions, no illustrative figures, no
plausible-looking example numbers in documentation. Every figure in this
repository traces to real ingested mainnet data, and any figure that cannot be
computed is reported as missing rather than filled in. Test fixtures are
recorded real responses, not hand-written ones.

## Dependencies

Each third-party dependency must be justified, in the commit that adds it, with
a reason a reader can disagree with. Versions are locked in `uv.lock` with
hashes and audited in CI.

## Commit messages

Describe what happened and what was learned, not what was added. "discovered
Horizon returns 503 intermittently on the accounts-by-pool filter" is a good
commit message. "add ingestion layer" is not.
