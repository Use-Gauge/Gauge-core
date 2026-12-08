# Session note, 2026-12-07: M1, ingestion and recorded fixtures

Branch `python-first`. `main` is unchanged since `4718774`.

## Done

A `PoolSource` protocol; an `httpx` client with a request budget, a response size
cap, bounded retries and no followed links; ten recorded responses with URL,
capture time, status and hash, and an offline provider over them; strict record
decoding; Parquet tables with a schema version; a run manifest; ingestion with a
command line. Observed Horizon behaviour is in [horizon-risk.md](../horizon-risk.md).

Verified: `make ci` (134 root tests, 102 metrics tests, the Go suite, links,
build), and a live run over two pools with no failed stream, kept as
[a manifest](../runs/20261207T220528Z-python-manifest.json). Its tables are not
committed.

## Not done

- No pool census: the Python ingestion takes pool ids, and does not list all
  pools. The Go ingestion is still needed for that and for the metrics table.
- No resume from the command line. Walks can start from a cursor and each run
  records its cursors, but nothing reads them back.
- Operations are recorded as a fixture and exposed by the client, not ingested.
- `trade_aggregations` is recorded, not decoded.
- Duplicate and out-of-order records are not detected (backlog).

## What surprised me

- A page of 200 holders of the busiest pool is over 10 MB. The first live run
  could not read its holders at all; no offline test would have found it.
- A pool untouched since before the retained history has a `null`
  `last_modified_time`.
- A pool's effect feed can hold more of other pools' effects than its own.

## Could not verify

- Horizon's rate limit. None was hit and no header states one.
- The `liquidity_pool_created`, `_removed` and `_revoked` effect shapes.
- That the effects feed omits nothing.

## Threat model

Moved: oversized-body and schema-drift rows from open to partially mitigated.
Counts: 2 open, 12 partially mitigated, 4 mitigated, 1 out of scope. Weakest
points: no independent price cross-check; manifests are unsigned and no reader
verifies a run before using it; nothing would notice an omitted record.

## Next sitting: M2, the survey

Decide the backfill source and write it as ADR 0003, then survey on the Python
path. Needs a maintainer review before any metric code. It is time-critical:
history keeps dropping off the far end, and nothing is archived off this machine.

## Commits

- `5597517` horizon: a PoolSource protocol and a client that never follows a server-supplied link
- `a2b03b2` horizon: let the page size be reduced, so recorded fixtures can stay small
- `0f26560` horizon: record ten live responses and replay them offline, hash-checked
- `0ca35e0` horizon: decode records strictly, and rebuild reserves from effects in a test
- `4be48af` horizon: refuse integers the ledger could not hold
- `01021a8` store: write observations to Parquet with a schema version and a hashed manifest
- `cfa188f` ingest: write a run of pools, trades, effects and holders with a manifest
- `dc51af3` horizon: ask for fewer holders when a page passes the size limit
- `5fd02b3` horizon: record what each retry was for, and put it in the run manifest
- `f49ee2c` docs: what depends on Horizon and what was checked against it
- `de0842a` docs: re-verify the threat model against the Python ingestion
- `b541d3d` docs: describe the Python ingestion and how to run it
- `ebf04ff` docs: retire two finished backlog items and add three ingestion ones
