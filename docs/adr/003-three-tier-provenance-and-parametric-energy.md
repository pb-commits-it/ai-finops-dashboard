# ADR 003 (`D3`) — Three-tier provenance and honest parametric energy (`payload.energy = []`)

## Context

Project 10's recorded bundles capture exact streamed SSE `usage` token counts and monotonic `client-monotonic` request/attempt durations on `one 12 GB RTX 5070`, while `payload.energy` is `[]` because hardware NVML joule counters were not sampled during the replay. Mixing measured replay evidence, public API list tariffs, and operator slider assumptions without explicit provenance misleads reviewers.

## Decision

1. Tag every metric in `finops.ledger.v1` and in the UI with one of three non-overlapping provenance classes: `measured`, `published_tariff`, or `scenario_parameter`.
2. Preserve `payload.energy = []` verbatim; never invent or label modeled watt-hours as measured GPU energy.
3. Compute parametric GPU energy transparently as `E_kWh = (model_seconds * P_TDP_watts) / 3_600_000` and `C_elec = E_kWh * r_kWh`, badged as parametric from recorded active GPU seconds × TDP watts. Support valid measured `payload.energy` windows (`valid: true`) automatically if a future bundle records NVML samples.

## Consequences

- Negative accounting controls fail `scripts/verify.sh` immediately if any code path labels parametric energy as `measured` when `payload.energy == []`.
