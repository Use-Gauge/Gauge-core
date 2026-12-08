# Steps for the maintainer

These touch GitHub settings or are decisions only the maintainer can make.

## Now

1. **Review [the data survey](data-survey.md).** Metric work (M3) waits for it.
   Three things in it need your decision:
   - the dust treatment it proposes;
   - the backfill window in [ADR 0003](adr/0003-backfill.md);
   - whether the 29 pools are the right set.
2. **Back up `data/archive/` and `data/census/`.** They are on one machine and
   git ignores them. Horizon will eventually drop the ledgers they came from.
3. **Review `python-first` and merge it into `main`.** `main` is at `4718774`.
   Then remove `python-first` from the push trigger in `ci.yml`.

## Repository settings

4. Branch protection on `main`: require the `ci-ok` check, require review for
   CODEOWNERS paths, forbid force-push.
5. Enable GitHub private vulnerability reporting, which SECURITY.md assumes, or
   publish an email address instead. A conduct contact is also needed.

## Decisions waiting

6. Where recorded runs are published (release assets with checksums) and who may
   publish them. Horizon drops history older than about a year, so a run that
   exists on one laptop is not durable.
7. Whether ingestion runs on a schedule. A missed week is a permanent gap.
8. Whether the other Gauge repositories stay private or are removed until their
   starting conditions in [handoff/](handoff/) are met. Create the organisation
   `.github` repository only when a second repository has real work.
9. Thirteen commits made on 2026-09-06 and already on `main` carry a
   `Co-Authored-By` line. Removing it means rewriting published history, which
   the project's rules forbid; leaving it is the recommendation.

## Later

10. Open issues from [backlog-proposal.md](backlog-proposal.md) at the pace they
    can be merged.
11. Tag `v0.1.0` once the data survey is reviewed.
12. Apply to Drips Wave with this repository only after at least three weeks of
    real commits, a merged survey and verification document, green CI and about
    fifteen open, scoped issues.
