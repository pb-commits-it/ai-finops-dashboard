# ADR 002 (`D2`) — Standalone clone, SHA-verified Project 10 reader, and `field.example-run.v1` fallback

## Context

`ai-finops-dashboard` consumes Project 10 (`shadow-replay-harness`) recorded replay bundles (`236da7c0…`, `4762b6ed…`, `27f38100…`) when co-hosted under `/support/`, yet anyone cloning `pb-commits-it/ai-finops-dashboard` alone must be able to set up, test, recompute every FinOps metric, and run a local walkthrough with zero sibling repositories.

## Decision

1. Pin `field-kit` by exact commit and lockfile digest in `uv.lock` and vendor `@field-kit/design` with `.field/binaries.json`.
2. Ship both the SHA-verified FinOps projection (`projections/srh-run2.finops.v1.json`, containing the complete 900-ticket / 3,006-step token, nanosecond, and bucket ledger) and a deterministic 24-ticket `field.example-run.v1` sample pack (`samples/finops-sample-v1/`, seed `finops-sample-v1`, `recorded: false`, `example: true`) inside the repository.
3. When co-hosted on `/support/ai-finops-dashboard/`, cross-check `/support/shadow-replay-harness/bundles/<sha256>/manifest.json` via WebCrypto SHA-256; if unreachable or mismatched — or when toggled in the Simulator — automatically switch to `samples/finops-sample-v1/` with an explicit `Sample data · not a model run` provenance strip and amber fallback banner.

## Consequences

- Clean clones in isolated directories (`git clone --no-local`) pass `scripts/setup.sh fullstack`, `scripts/verify.sh`, and `./scripts/walkthrough.sh` with zero sibling repos.
- Upstream outages or digest mismatches degrade cleanly to labelled synthetic sample data rather than blank screens or fabricated recorded badges.
