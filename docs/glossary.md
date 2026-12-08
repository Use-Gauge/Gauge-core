# Glossary

| Term | Meaning in Gauge |
|---|---|
| **AMM pool** | A Stellar classic liquidity pool: two assets, constant-product (x·y=k), fee in basis points. |
| **Share / pool share** | The pool-share token an LP holds. A balance is a proportional claim on both reserves. |
| **Stroop** | 10⁻⁷ of a unit; Stellar's smallest amount. All accounting is exact to the stroop. |
| **Price ratio r** | Current price over entry price of asset A in terms of B. r = 1 means no move. |
| **Impermanent loss (IL)** | `2·√r/(1+r) − 1`. Always ≤ 0; the shortfall of an LP position against simply holding. Not a realised loss until withdrawal. |
| **Fee yield** | Growth of `√k / shares` since entry. Fees stay in the reserves, so they raise k for a fixed share supply. |
| **Net P&L** | Position value now minus what the deposit cost, in a stated numeraire. Needs an entry basis. |
| **Entry basis** | The deposit that established a position, recoverable only from `liquidity_pool_deposited` effects inside Horizon's retention window. |
| **HHI** | Herfindahl–Hirschman index: sum of squared holder shares. 1/n (evenly held) to 1 (one holder). |
| **Realised volatility** | Sample standard deviation of log returns of a pool's observed trade prices. A float, labelled as statistics. |
| **Max drawdown** | Largest peak-to-trough fall of a value series, tracking the running peak forward in time. |
| **Dust trade** | A trade whose amounts are so small the ledger cannot express its price at useful precision. Filtered before drawdown. |
| **In scope** | A pool with more than one holder and a native leg of at least 1,000 XLM. See the [survey of 2026-09-06](data-survey-2026-09-06.md). |
| **UNKNOWN** | The result when an input is missing or unrecoverable. Carries a reason code. Never zero, never a default. |
| **Layer** | 1 observed fact, 2 deterministic calculation, 3 probabilistic inference, 4 verifiable output. A layer is never more certain than the one beneath. |
| **Run** | One ingestion, written under `data/runs/<UTC timestamp>/` with a manifest. |
| **Horizon retention** | Horizon keeps one year of history. Older positions have no recoverable entry basis. |
| **Maintainer-owned** | Areas whose change alters what a published number means. See [maintainer-owned-areas.md](maintainer-owned-areas.md). |
