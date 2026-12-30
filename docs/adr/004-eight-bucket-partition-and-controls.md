# ADR 004 (`D4`) — Mutually-exclusive 8-bucket ticket partition and negative accounting controls

## Context

Support-desk ROI calculations routinely undercount total cost by omitting human time spent on unnecessary escalations and malformed tool loops, or by double-counting tickets that both escalate and propose wrong actions.

## Decision

1. Partition every model's tickets (`N = 300` on recorded runs, `N = 24` on the standalone sample pack) into eight mutually-exclusive operational buckets (`B1 · correct_reply_only`, `B2 · correct_auto_write`, `B3 · correct_held_write`, `B4 · correct_escalate`, `B5 · unnecessary_escalate`, `B6 · missed`, `B7 · wrong_held_500`, `B8 · wrong_unattended`) whose sum must equal `N` exactly.
2. Price both **Policy v1** (`< $500.00` unattended: `B8` incurs `c_remed`) and **Project 7 Gate-All-Writes** (`< $500.00` reviewed: `B2` adds `c_review = 1.5 min` and `B8` converts from unauthorized leakage to caught `c_handle = 8.0 min`).
3. Enforce `ai-finops controls --check` in `scripts/verify.sh` with six mandatory negative controls (`dropped_retry_tokens`, `consistent_step_token_drop` against pinned source anchors, `uncounted_escalation_minutes`, `silent_cent_rounding`, `fabricated_measured_energy`, and `tampered_tariff_counterfactual`) that all fail closed; separately, `validate_bucket_partition()` enforces 8-bucket `N`-conservation on every ledger run.

## Consequences

- Zero double-counting between resolution, escalation, and remediation costs; every ticket in the denominator is accounted for.
