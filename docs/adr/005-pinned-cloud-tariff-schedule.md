# ADR 005 (`D5`) — Versioned, dated public cloud-API list-price tariff schedule (`finops.tariffs.v1`)

## Context

Live network fetches of cloud provider pricing inside a browser dashboard or CI build would break offline reproducibility and invite silent drift. Conversely, comparing local GPU inference cost against hosted APIs without clear counterfactual rules could imply that un-run cloud models achieved local resolution rates.

## Decision

1. Store public cloud-API list prices in git at `tariffs/cloud-pricing.v1.json` with exact provider/model slugs, prompt and completion `$/1M` rates, snapshot date (`2026-12-21`), and public catalog source URL (`https://openrouter.ai/api/v1/models`), validated by `finops.tariffs.v1.json` and SHA-256 receipt.
2. Label every hosted API figure strictly as a **list-price token equivalent** — pricing the measured multi-step prompt and completion token counts at published rates without claiming external model resolution accuracy on Cotter & Key's 300 held-out tickets.

## Consequences

- Deterministic offline builds and exact auditability of every tariff rate and snapshot date.
