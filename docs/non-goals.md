# Non-goals

What Gauge will not do, stated so nobody builds it by accident.

| Not a goal | Why |
|---|---|
| **Price prediction.** | Gauge measures realised outcomes of liquidity positions. A forecast of where a price goes is a different claim with a different evidence standard. A later layer may estimate a *distribution* of P&L, labelled as inference; it never forecasts a price. |
| **Manipulation or fraud detection.** | That is a classification product with its own ground-truth problem. Gauge reports how much a position lost, not why. See [positioning.md](positioning.md). |
| **Trading or execution.** | Gauge is read-only. It holds no keys and submits no transactions. |
| **Investment advice.** | A metric is a measurement. Nothing Gauge publishes is a recommendation. |
| **A single "safety score" from unvalidated weights.** | Composition is a set of value judgements. It is maintainer-owned and absent until the metrics have been validated individually. |
| **Filling gaps with estimates.** | Where the ledger cannot support a number, the answer is UNKNOWN with a reason, never zero and never a plausible guess. |
| **Pools or positions Horizon cannot see.** | History older than Horizon's 365-day retention is unrecoverable by Gauge. It is reported as such, not reconstructed. |
| **Soroban / non-classic AMMs.** | v0.1 covers Stellar classic liquidity pools only. Soroswap, Aquarius and others need, per protocol: decoding its contract events through Soroban RPC, its own fee model, and its own LP share accounting. None of that is verified here. |
| **Fiat-denominated P&L.** | Figures are in units of a pool asset and as a ratio against holding. A fiat figure needs an external price series with its own trust and licensing questions; until one exists it is UNKNOWN. |
| **On-chain attestation contracts.** | Deferred until there is an answer to what one would enforce that an API cannot. See [handoff/gauge-contracts-note.md](handoff/gauge-contracts-note.md). |
