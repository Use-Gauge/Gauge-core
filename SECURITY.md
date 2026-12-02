# Security policy

Gauge is a read-only measurement engine: it holds no keys, signs nothing and
submits no transactions. The realistic security issues are therefore about
**integrity of published numbers** and **ingestion safety**, not fund loss.

## What to report privately

- A way to make Gauge emit a wrong number that looks right (for example input
  that bypasses an UNKNOWN condition or the dust-trade filter).
- Ingestion behaviour that follows untrusted URLs, writes outside the output
  directory, or can be made to exhaust memory from a hostile Horizon response.
- Any secret committed to the repository.

## How

Use GitHub's private vulnerability reporting on this repository
(Security tab → "Report a vulnerability"). Do not open a public issue.

Expect an acknowledgement within 7 days. Gauge is maintained by a small team
and has no bounty.

See the [threat model](docs/threat-model.md) for what is defended, what is
open, and what is out of scope.

## What is not a vulnerability

A *disagreement* with a metric definition is a normal issue; see
[docs/wrong-published-figure.md](docs/wrong-published-figure.md) for numbers you
believe are wrong.

## Supported versions

Only `main`. There are no releases yet.
