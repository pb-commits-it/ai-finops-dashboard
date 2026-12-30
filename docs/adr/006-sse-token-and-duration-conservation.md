# ADR 006 (`D6`) — Sub-step SSE token and monotonic duration conservation (`finops.ledger.v1`)

## Context

In multi-step tool-calling support agents, step 2+ context re-prefills dominate total prompt token consumption (`71.5%–77.7%` across Project 10's 300-ticket runs). Summary-only token totals hide why raw `$/1M` rates underpredict agent cost and risk dropping retry/failed step tokens.

## Decision

1. Parse all `3,006` content-addressed SSE response bodies (`bodies/<sha256>.sse`) referenced by `traces/` across all `900` traces (`3` models × `300` tickets), separating step `s = 1` initial prefill from step `s >= 2` tool-loop re-prefill tokens.
2. Enforce exact token conservation (`sum(prompt + completion) == payload.tokens.engine.value`) and exact monotonic nanosecond duration conservation (`sum(delivered_ns - received_ns) / 1e9 == payload.timing.attempt.model_seconds.value`) during both `ai-finops compile` and `ai-finops verify`.

## Consequences

- Zero dropped retry or malformed-step tokens; any discrepancy between raw SSE usage chunks and bundle attempt totals fails compilation and offline verification (`ai-finops verify --strict`) immediately.
