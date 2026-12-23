# ADR 001 (`D1`) — Pure static browser app + offline Python `ai-finops` CLI; zero host daemon

## Context

`ai-finops-dashboard` computes token, GPU time, energy, human escalation, and unauthorized write-off unit economics over immutable 300-ticket replay records for fictional client Cotter & Key. Running a Python FastAPI/SQLite daemon behind a Unix socket solely to recalculate deterministic arithmetic for slider changes would consume host memory, introduce stateful session/cookie surface where zero visitor writes exist, and violate the `/support/ai-finops-dashboard/` static route contract (`/support/ai-finops-dashboard/api/` returns `404`).

## Decision

1. Serve `ai-finops-dashboard` strictly as immutable static HTML, CSS, JavaScript, WOFF2 subset fonts, and SHA-256-addressed JSON projections directly from nginx.
2. Perform all bundle validation, 3,006-step SSE parsing, conservation checks, negative accounting controls, and golden test-vector generation offline and in CI via the Python `ai-finops` CLI.
3. Run interactive ROI and volume scenario calculations in the visitor's browser via `web/src/accounting.ts`, proven identical to `src/ai_finops/accounting.py` across 50 shared golden test vectors in CI.

## Consequences

- Zero dedicated application RSS, zero systemd service/socket units, zero SQLite files, and zero session cookies on the host.
- Offline CLI users and CI pipelines verify every cent, token, and confidence interval without a browser or network.
