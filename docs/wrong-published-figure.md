# Runbook: a published number is wrong

"Published" means anything in `docs/`, the README, a release, or (later) the API.

1. **Reproduce.** Identify the run (`data/runs/<id>`, manifest in `docs/runs/`)
   and the command. If it cannot be reproduced, say so in the issue; do not fix.
2. **Classify.** Wrong *input* (ingestion bug), wrong *formula* (metric code),
   wrong *presentation* (rounding, units), or wrong *claim* (prose over-reads data).
3. **Contain.** If the number is in the README or an API response, replace it
   with UNKNOWN or remove it before fixing. A missing number is safer than a
   wrong one.
4. **Fix with evidence.** Add the failing case to
   [metrics-verification.md](metrics-verification.md) first, as an independent
   calculation, then fix the code. One commit says what was wrong.
5. **Correct the record.** Do not rewrite history in docs. Add a dated
   correction note beside the original figure, naming old value, new value and cause.
6. **Find siblings.** Search for the same pattern in other metrics and runs.
   (The dust-trade bug, verification §8, was found as one pool and was several.)
7. **Notify.** If a downstream consumer (gauge-ai, gauge-frontend, API users)
   consumed the figure, open an issue there.

Report a suspected wrong number with the "A published number looks wrong"
issue template.
