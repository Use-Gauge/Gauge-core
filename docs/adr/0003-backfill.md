# 0003. What to backfill, and from where

Status: proposed, for the maintainer to accept with the data survey. 2026-12-08.

## Context

Public Horizon keeps a rolling window of history (oldest ledger 59,578,561 on
2026-12-08) and drops the far end as it goes. What is not archived is lost to
this project. Reading it is slow and the service is shared, so requests are
sequential.

## Measured

`scripts/measure_backfill.py`, 2026-12-08, one newest page per pool and stream
([results](../runs/20261208-backfill-measurement.json)):

- 95 requests. Successful pages took a median 1.3 s, a mean 2.8 s and a 90th
  percentile of 7.5 s.
- Extrapolated from how many ledgers one page spans, at about 17,100 ledgers a
  day, the 29 survey pools produce about 240 trade pages and 2,150 effect pages
  a day.
- One pool, native/ETH (`961aa6a2`), accounts for about 1,700 of the effect
  pages: its page of 200 effects spanned 10 ledgers.
- The four stale pools answered `404` for trades and operations and an empty
  page for effects.

One page is a small sample of a bursty stream. These size a budget; they are not
activity figures.

## Decision

- **Source:** Horizon, through the `PoolSource` protocol.
- **Pools:** 29, chosen by rule from a census (`scripts/select_pools.py`,
  [`data/pools.json`](../../data/pools.json)).
- **Window:** 120,000 ledgers, 65,766,401 to 65,886,400
  (2026-12-01T09:41:53Z to 2026-12-08T09:47:24Z), the same for every pool.
- **Limits:** 1,500 pages for trades and for effects, 25 for operations (a
  sample, for the type mix), 200 for holders. A stream that hits its limit is
  marked incomplete and covers less than the window; the survey says so.
- **Storage:** one run directory per pool under `data/archive/`, outside git.
  The manifests, with file hashes, are committed.

## Why not more

A longer window is affordable for most pools and is what volatility and drawdown
will want. Seven days is the shortest window the planned metrics name, it can be
fetched in one sitting, and it exercises the whole path before anything depends
on it. Extending it is a matter of running the same script over earlier ledgers,
**but only until they roll off**.

## Not considered further

Full-history sources outside Horizon (Stellar's Hubble dataset, ledger data
lakes) may reach further back. None was tried or verified here, so nothing is
claimed about them.

## Open, for the maintainer

1. **Where the archive lives.** It exists on one machine. A published snapshot
   (for example a release asset) would let others reproduce the survey; creating
   one is a maintainer step.
2. **A schedule.** Weekly runs of the same script would stop the record having
   holes. Without one, every unarchived week is eventually permanent.
