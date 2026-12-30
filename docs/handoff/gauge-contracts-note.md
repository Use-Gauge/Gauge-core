# gauge-contracts: deferred

This is about an **on-chain** contract, and nothing here should start one. The
[Gauge-contracts](https://github.com/Use-Gauge/Gauge-contracts) repository holds
the data contract between the Gauge repositories instead: a schema and a checker
that has to agree with the [OpenAPI spec](../api/openapi.yaml).

## Why deferred

Everything Gauge computes is a deterministic function of public ledger data. An
on-chain contract that republished those numbers would add cost, a trust
surface and a second place for a wrong figure to live, without adding anything
a reader cannot already recompute.

## The question that must be answered first

> What would an on-chain risk attestation **enforce** that an off-chain API
> cannot?

Candidate answers, none of which is yet argued:
- A lending or vault contract that *refuses* an action based on an attested
  value (enforcement requires the value on-chain).
- Auditability: a hash of the snapshot an attestation derives from, anchored
  so a number cannot be silently changed afterwards.

If the answer is only "so that people can read it", the API is sufficient.
Also open: who signs, and what happens when a published number is wrong
([wrong-published-figure.md](../wrong-published-figure.md)); an immutable
wrong attestation is a worse failure than a wrong API response.
