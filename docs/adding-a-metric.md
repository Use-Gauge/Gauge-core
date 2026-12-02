# Adding a metric

A metric is a contract. A pull request that adds one must include all of the
following; a missing item is a reason to decline, not to ask later.

1. **ID.** Lower-snake, unique, added to the enum in
   [api/openapi.yaml](api/openapi.yaml).
2. **Formula**, written out longhand in code with its derivation in a comment.
   No library call hiding the arithmetic.
3. **Units** and type. Money and ratios of money are `Decimal`. A statistic that
   needs `log` is a float and goes only in `series.py`, labelled as a statistic.
4. **Inputs**, and which layer-1 fields supply them.
5. **UNKNOWN conditions**, each with a reason code. If an input is missing the
   function returns UNKNOWN. It never substitutes zero or a default.
6. **At least 3 independently computed worked examples** in
   [metrics-verification.md](metrics-verification.md), including an edge case
   (zero, single observation, extreme input). Independent means a hand
   calculation, a published table, or a separate script, never the code under
   test. State the source.
7. **Tests** in `pkg/metrics/tests/`, including a property test where an
   invariant exists, and a test that each UNKNOWN condition returns UNKNOWN.
8. **Docs entry** in [metrics.md](metrics.md): formula, unit, inputs, failure modes.
9. Passes `make all`.

New metrics are maintainer-reviewed for meaning
([maintainer-owned-areas.md](maintainer-owned-areas.md)).
