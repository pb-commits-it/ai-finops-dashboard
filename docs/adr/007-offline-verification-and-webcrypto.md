# ADR 007 (`D7`) — One-command offline verification (`ai-finops verify`) and browser WebCrypto digest check

## Context

Reviewers inspecting `ai-finops-dashboard` need a single deterministic command that verifies source digests, conservation laws, bucket partitions, tariff integrity, standalone sample bundles, and Python↔TypeScript parity without a GPU or network, while browser visitors need protection against tampered static JSON assets.

## Decision

1. Provide `ai-finops verify --strict`, which validates all schemas, SHA-256 receipts, `field-kit recorded verify` over `samples/finops-sample-v1/`, full bottom-up recomputation of `projections/srh-run2.finops.v1.json` from its 900-ticket / 3,006-step ledger, provenance invariants, and 50-scenario golden parity vectors offline.
2. Verify every loaded JSON artifact (`srh-run2.finops.v1.json`, `cloud-pricing.v1.json`, `p10-bundles.v1.json`, `samples/finops-sample-v1/finops.ledger.v1.json`, and co-hosted `#10` manifests) in the browser via `crypto.subtle.digest("SHA-256", ...)` before hydrating UI state.

## Consequences

- Tampered projections, tariffs, or upstream manifests are rejected deterministically in both CLI and browser contexts.
