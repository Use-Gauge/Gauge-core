# Maintainer-owned areas

Framed as blast radius: what breaks, and for whom, if this changes without
review. Everything else is ordinary open source.

| Area | Where | Blast radius if changed carelessly |
|---|---|---|
| Metric definitions | [metrics.md](metrics.md), `pkg/metrics/gauge_metrics/`, later `src/gauge/metrics/` | Every published number changes meaning; downstream (API, gauge-ai) silently disagrees with history. |
| IL / fee / P&L code | `impermanent_loss.py`, `position.py`, `exact.py` | Wrong money figures that look plausible. The hand-checked cases in [metrics-verification.md](metrics-verification.md) are the guard; they must change in the same commit. |
| Run / snapshot format | `pkg/census/run.go`, `data/runs/*` | Old runs stop loading; survey figures stop being reproducible. |
| Amount parsing | `src/gauge/amounts.py` | Every stored amount is wrong by the same mistake, and every metric inherits it. |
| Fixtures and their hashes | `pkg/horizon/testdata/` | Tests start passing on edited data. |
| Toolchain and lockfile | `pyproject.toml`, `uv.lock` | A dependency change runs in CI and on every contributor's machine. |
| UNKNOWN rules | `docs/metrics.md`, reason codes | A missing value starts looking like a number. |
| Layer rules | [architecture.md](architecture.md) | A layer-3 guess presented as layer-2 fact. |
| API contract | [api/openapi.yaml](api/openapi.yaml) | Breaks every client; frontend renders wrong. |
| CI workflows | `.github/workflows/` | The float ban and offline guarantees quietly stop being enforced. |
| Survey findings | [data-survey.md](data-survey.md) | Evidence base for scope decisions. Corrections with a reproducible run are welcome; softened findings are not. |

If your change touches one of these, say so in the PR; it will be reviewed by
a maintainer for meaning, not only for correctness.
