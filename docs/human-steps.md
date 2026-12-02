# Steps only the maintainer can take

Nothing here has been done. The agent does not push, open issues, or change
GitHub settings.

1. **Review and push** the local commits; confirm CI is green on `main`.
2. **Branch protection:** require the `ci-ok` check, require review for
   CODEOWNERS paths, forbid force-push to `main`.
3. **Security channel:** enable GitHub private vulnerability reporting
   (SECURITY.md assumes it) or give an email; also give a conduct contact.
4. **Decide ADR 0002** (Go ingestion vs the Python-first PRD).
5. **Open issues** from [backlog-proposal.md](backlog-proposal.md) at the pace
   you can merge them. Not all at once.
6. **Archive off-machine.** Horizon drops history older than about a year, so a
   run on one laptop is not durable. Decide where recorded runs live (release
   assets with checksums) and who may publish them.
7. **Repos:** gauge-ai, gauge-frontend, gauge-contracts and the umbrella repo
   stay private or empty until their triggers in `docs/handoff/` are met.
   Create the org `.github` repo only when a second repo has real work.
8. **Wave:** apply with gauge-core only, after several weeks of commits spread
   over separate days, CI green, and enough scoped issues open and mergeable.
9. **Tags** are cut by you (v0.1.0 after the survey is reviewed).
