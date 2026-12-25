---
type: ADR
status: Superseded
superseded_by: "0083"
amended_by: "0064 (DEC-03 enforces bit-exactness on repeated executions of the canonical production path)"
---
# ADR-0061: Deterministic inference on each device in R2

**Superseded on 2026-12-24 UTC by [ADR-0083](0083-withdraw-deterministic-inference.md):** the deterministic-inference requirement (`REQ-DETERMINISTIC-INFERENCE`, `DEC-03`, section 35, and track `DTI`) is withdrawn from the entire architecture. The text below is kept as a historical record.

**Amended on 2026-12-09 by [ADR-0064](0064-architecture-review-hardening.md):** `DEC-03` enforces bit-exact repeatability across repeated runs of the canonical production path (fixed split/chunk boundaries) rather than cross-path equality between unsplit whole-prompt decode and `llama_memory_seq_cp`. The text below is kept as decided then.

## Context

**[user requirement, 2026-12-08 UTC]** The same post must calculate the same
way each time. The owner permits differences between devices, which can
run different models, and places implementation in R2. The
[research](../research/0001-inference-nondeterminism.md) identifies execution
order and prefix reuse as risks even without sampled text. It finds no
completed repeatability qualification for unpolar.

## Decision

1. R2 free inference implements REQ-DETERMINISTIC-INFERENCE under the
   [pipeline contract](../35-deterministic-inference.md): exact successful
   readouts and decisions for fixed inputs on one qualified device/runtime,
   independent of cache warmth and session history.
2. R1 stays under its existing gates. R2 DEC-03 is additional to MODEL-05:
   its agreement tolerance is not a repeated-run error budget. Cross-device
   and cross-model equality is not required.
3. Implement through [DTI-01](../r2-delivery/tasks/DTI-01-characterize-inference-repeatability.md),
   [DTI-02](../r2-delivery/tasks/DTI-02-deterministic-engine.md) and
   [DTI-03](../r2-delivery/tasks/DTI-03-qualify-deterministic-pipeline.md).
   Choose runtime changes from measured first differences; this record
   selects no replacement engine or speculative kernel patch.

## Consequences

**[design choice]** Stable execution and state isolation may cost latency
or prefix reuse; existing memory and performance budgets still apply.
Caching alone cannot establish determinism after eviction or restart.
Seed-only configuration is insufficient for the identified arithmetic
risks, and forcing all devices/models to match exceeds the owner's scope.
Unsuccessful inference remains fail-open and reveal precedence still holds.

**Verification:** DEC-03's host and device checks, defined in
[section 20](../20-enforcement.md#203-gate-catalog), must pass before the
R2 claim/release. These checks are planned, not implemented in this
documentation repository.
