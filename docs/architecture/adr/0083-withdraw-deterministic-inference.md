---
type: ADR
status: Accepted
supersedes: "0061"
amends: "0064, 0074, 0075, 0080, 0081, 0082"
---
# ADR-0083: Withdraw the deterministic inference requirement

## Context

**[user requirement, 2026-12-24 UTC]** The owner decided to remove the
deterministic-inference assumption (`REQ-DETERMINISTIC-INFERENCE`, gate
`DEC-03`, [section 35](../35-deterministic-inference.md), and R2 track `DTI`:
`DTI-01`..`DTI-03`) from the entire architecture, because bit-identical
repeatability across repeated runs of a model is not critical to the product
or to the R2 Rust engine.

Facts:

- **[verified, section 30.5 and ADR-0032]** unpolar generates no free text and
  runs no sampling; it reads calibrated option-code logits over 2–5 answers
  and applies a fixed sum-and-threshold `FilterGate`.
- **[verified, section 20.3]** Gate `MODEL-05` already enforces numerical
  validity (`<= 0.01` max absolute probability difference against the
  reference engine / frozen llama.cpp `b12110` fixtures, with finite readouts
  and unchanged gate decisions except within `0.01` of a threshold).
- **[verified, ADR-0080 and FV-03]** Cross-item state isolation (no KV or
  Gated DeltaNet state leaking from item `B` back into item `A`, and no
  canceled generation writing stale results) is enforced independently by
  `EngineSessionIsolation.tla` (`FORM-01`) and `PROP-01` without requiring
  bit-identical floating-point reductions inside upstream kernels such as
  Apple Accelerate `ggml-blas` or Metal.
- **[verified, M-2026-12-09]** Keeping `ggml-blas` (Apple Accelerate) enabled
  gives a ~`2x` CPU speedup on `floor-mobile` inside the `124 MiB` cap;
  enforcing bit-exact floating-point reductions across multi-threaded vendor
  BLAS/GPU kernels would add qualification cost and risk sacrificing speed
  for a property the user does not need.

## Decision

1. **Withdraw `REQ-DETERMINISTIC-INFERENCE` and gate `DEC-03` [user requirement,
   2026-12-24 UTC].** No release requires bit-identical floating-point
   probabilities across repeated runs of inference. `ADR-0061` is superseded
   and [section 35](../35-deterministic-inference.md) is withdrawn.
2. **Withdraw track `DTI` (`DTI-01`, `DTI-02`, `DTI-03`) [user requirement].**
   Cards `DTI-01`, `DTI-02` and `DTI-03` are marked `status: Withdrawn`. No
   active R2 card (`ENG-05`, `FV-03`, `BYOM-05`, `ANE-01`, `BYOM-01`,
   `BYOM-03`) and no optimization card (`O05`–`O12`, `O15`) depends on `DTI-*`
   or checks `DEC-03`.
3. **Requirements and gates tables [design choice].** Following the rule of
   [ADR-0081](0081-no-premium-no-collection-open-model-tuning-in-r3.md) decision 8,
   `REQ-DETERMINISTIC-INFERENCE` in
   [docs/02](../02-product-business-architecture.md#stable-requirement-references)
   and `DEC-03` in [docs/20](../20-enforcement.md#203-gate-catalog) keep their
   rows marked `Withdrawn` with this ADR so earlier records resolve, and no
   active module, spec, card or test may cite them as current.
4. **What stays unchanged [design choice].** Withdrawing bit-exact inference
   repeatability does **not** weaken:
   - **`MODEL-05`:** finite readouts within `0.01` of the reference engine /
     frozen `llama.cpp b12110` fixtures and no sampling;
   - **Session state isolation (`EngineSessionIsolation.tla`, `FORM-01`,
     `FV-03`):** KV and recurrent state must never leak across items (`A, B, A`)
     or let a canceled generation write results;
   - **Deterministic non-inference invariants:** 3-tier tokenizer compatibility
     (`TOK-02`), Static Arena `verify_plan` and `TrackingSystemAlloc` (`FORM-02`,
     `TCB-01`), deterministic `PromptFit` capping (`BUDGET-04`), and
     deterministic unit/property/fixture tests.

## Consequences

- **Removed scope:** [section 35](../35-deterministic-inference.md),
  `REQ-DETERMINISTIC-INFERENCE`, `DEC-03`, `DTI-01`..`DTI-03`, and
  `determinism_profile` in
  [`engine-build-config.example.yaml`](../specs/engine-build-config.example.yaml)
  are withdrawn. Single-sequence decode (`sequences_per_decode = 1`) remains
  enforced as a memory and envelope rule (`PERF-08`, `verify_plan`).
- **Simplified R2 critical path:** `ENG-05` and `FV-03` no longer wait on
  `DTI-02`, and `BYOM-05` no longer waits on `DTI-03`. `EngineSessionIsolation.tla`
  stays in `FV-03` over `ENG-04`'s Rust core.
- **No conflict with vendor BLAS/GPU speed:** keeping Apple Accelerate
  `ggml-blas` enabled on CPU profiles and Metal on macOS no longer faces a
  bit-identity trade-off against multi-threaded reduction order.
- **Reading earlier records:** earlier ADRs (`ADR-0061`, `ADR-0064`,
  `ADR-0072`, `ADR-0074`, `ADR-0075`, `ADR-0080`, `ADR-0081`, `ADR-0082`),
  Done/Merged/Withdrawn cards, measurements and research note
  [`0001-inference-nondeterminism.md`](../research/0001-inference-nondeterminism.md)
  keep their historical text; where they cite `REQ-DETERMINISTIC-INFERENCE`,
  `DEC-03`, section 35 or track `DTI`, that requirement no longer applies.

## Verification

`verify_architecture.py all`, `next_ticket.py --check`, and
`verify_performance_sync.py all` pass; no active document, spec, or card plans
`REQ-DETERMINISTIC-INFERENCE`, `DEC-03`, or `DTI-01`..`DTI-03`, and
`unpolar-performance` reflects the withdrawal.

Acceptance: no active card depends on `DTI-*`; `REQ-DETERMINISTIC-INFERENCE`
and `DEC-03` are marked `Withdrawn`; `MODEL-05`, `EngineSessionIsolation.tla`,
`TOK-02`, and `Static Arena` remain intact.
