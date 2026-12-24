---
type: Architecture View
status: Proposed
---
# 35. Deterministic inference pipeline (R2)

**[user requirement, 2026-12-08 UTC]** Recomputing the same post on the same
device with the same model, filter and execution configuration must return
the same probabilities and cover decision. Different devices may differ,
including because they use different models. Implementation belongs to R2,
after R1 and before the June 2027 talk **[user requirement, 2026-12-17]**
([ADR-0075](adr/0075-r2-before-the-talk-and-one-rust-engine.md)); this is not a new R1
release gate ([ADR-0061](adr/0061-deterministic-inference-in-r2.md),
[ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md),
REQ-DETERMINISTIC-INFERENCE), alongside the R2 Core ML / ANE (`MLState`)
fallback backend ([ANE-01](r2-delivery/tasks/ANE-01-coreml-ane-mlstate-backend.md))
as R2 `InferencePort` / `DecisionEngine` milestones. No
repeatability qualification has run yet.

## 35.1 Equality and its scope

**[design choice, amended by ADR-0064]** Successful inference returns
bit-identical finite option probabilities and the same `FilterGate.covers`
result for the same semantic input across repeated executions of the
**canonical production path** (fixed state-split and chunking boundaries) in
one qualified execution environment. Equality holds after cache eviction,
interleaved posts, cancellation recovery and a handler restart. Because
M-2026-11-24 measured `3.59e-03` between whole-prompt cold decode and
`llama_memory_seq_cp` on iPad, `DEC-03` requires every production invocation
to take the same canonical split/reuse path rather than demanding cross-path
bit identity with an unsplit whole-prompt decode unless chunk boundaries
explicitly align.

| Fixed input or environment | Identity to record |
|---|---|
| Post | Exact bounded extracted text, site/context and normalization revision; a post ID alone is insufficient |
| Filter | Question and answer bytes in order, hiding set, threshold and policy revision |
| Model | GGUF, tokenizer, template and calibration digests, including option order and calibration temperatures |
| Execution | Runtime binary, build/compiler options, backend, arithmetic precision, threads, batch/micro-batch settings and canonical chunking/reuse policy |
| Device | Device/chip and OS build; qualification is local, with no equality claim across devices or software updates |

The [cache identity](09-data-architecture.md#cache-identity-and-lifetime)
remains authoritative: thresholds and hiding sets are applied to cached
probabilities, rather than entering their key. R2 binds execution-policy
changes into that identity and the preparation stamp. Session history,
cache warmth and request arrival order are never extra semantic inputs.

Example: the same tuple and question give `[0.2, 0.3, 0.5]`; hiding the first
two answers with threshold `0.5` leaves the post visible because the rule is
strictly greater. Repeating after a restart must give the same vector and
decision. A changed filter, calibration, runtime or model is a new case.
Another device's `pico-t` need not match a Mac's stock pico.

## 35.2 Why a forward pass needs an execution contract

The [research snapshot](research/0001-inference-nondeterminism.md) separates
numerical differences between configurations from run-to-run variation.
It covers batch/chunk boundaries and prefix reuse, floating-point reduction
order, backend/compiler choices, residual session state, and changed inputs.
It also explains why a fixed seed alone does not establish repeatability.

**[verified, source inspection]** The existing pipeline reads option-code
logits and generates no text ([section 30.5](30-inference-placement.md#305-filters-at-inference)).
**[assumption]** Whether the shipped CPU and Metal paths repeat exactly is
unmeasured. Existing MODEL-05 agreement within `0.01` establishes neither
zero repeated-run drift nor a nondeterministic defect.

## 35.3 Pipeline responsibilities

**[design choice, R2]** These responsibilities stay in the existing owners;
no alternate inference service or training dependency is introduced.

```text
Legend: --> data flow; [owner] existing responsibility. [engine] is
BasalRuntime in R1 and the Rust core from ENG-05 (ADR-0075).

[site adapter] exact bounded text and context
  --> [DecisionKit] stable tokens, format-2 prompt, option order
  --> [engine] canonical decode; clean per-item recurrent/KV state
  --> [DecisionKit] option logits, fixed calibration and stable softmax
  --> [FilterGate] hiding sum in answer order; existing strict threshold
  --> [presentation] current generations and reveal precedence

[probability cache] hit or recomputation --> same probability vector
```

1. The input owner renders the same bytes and token IDs. Do not shuffle
   options, use a clock or random ID in prompts, or select a different
   window because the device is busy. Changed content is a changed input.
2. The runtime owner keeps decision readout free of sampling, stochastic
   inference operations and training mode. Calibration temperatures remain:
   they scale probabilities and are not generation temperature controls.
3. The runtime owner qualifies one canonical execution policy per profile.
   Pin chunk boundaries, thread/backend choices and reduction behavior that
   affect results so every production invocation follows the same arithmetic.
   A serial session alone does not prove that its kernels are deterministic.
4. The runtime owner isolates each item's recurrent and KV state, including
   after interruption; synchronize asynchronous work before reusing buffers.
   Reuse is allowed only when it preserves the canonical result exactly.
5. The policy owner accumulates hiding probabilities in answer order with
   a fixed numeric representation, not unordered-set iteration or rounded
   display values. Do not add a threshold dead band to hide numeric drift.
6. The presentation owner preserves fail-open and reveal precedence.
   A timeout or interrupted request is `unavailable`, never a sampled answer.
   Availability and latency can vary; every successfully completed decision
   for the fixed case must remain identical.

## 35.4 Verification and rollout

**[design choice]** DEC-03 in the [gate catalog](20-enforcement.md#203-gate-catalog)
owns the commands and failure behavior. The proposed R2 suite compares
numeric bit patterns before JSON/display rounding, bypasses the result cache
for recomputation, and includes a separate cache-hit comparison.

Use the synthetic English/Polish DEC-01 fixtures and boundary cases: NFD,
special-token text, state-window edges, answer reordering as a new input,
and thresholds below, equal to and above a hiding sum. Run each case in at
least three fresh handler processes and 100 warm recomputations per process
**[design choice: regression sample, not a proof over all posts]**. Include
`A, B, A`, different question orders (`<= 3` on mobile, `<= 9` on Mac,
[ADR-0066](adr/0066-three-ios-nine-macos-questions.md)), canonical prefix reuse
repeated cold and warm, eviction and cancellation/restart recovery.

Every fixed case requires zero changed probability bits and zero changed
cover decisions, including near a threshold. MODEL-05 keeps its separate
`0.01` comparison between implementations; that tolerance never applies to
repetitions within the qualified path. Requalify after a model, runtime,
compiler, OS or execution-policy change. Record repeatability separately
from latency/memory and from cross-model or cross-device drift.

Delivery: [DTI-01](r2-delivery/tasks/DTI-01-characterize-inference-repeatability.md)
locates the first difference; [DTI-02](r2-delivery/tasks/DTI-02-deterministic-engine.md)
fixes and gates the engine (supported by `0 B` hot-path allocation in
`TrackingSystemAlloc` and the `EngineSessionIsolation.tla` `FORM-01` model in
[FV-03](r2-delivery/tasks/FV-03-uvocab-kani-fuzz-dti-tla-tcb01-and-engine-skill.md),
[ADR-0080](adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md));
[DTI-03](r2-delivery/tasks/DTI-03-qualify-deterministic-pipeline.md)
qualifies the product handler and updates the performance page with evidence.
These are free inference work, independent of the project's open model
tuning in R3
([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).

**Acceptance:** all supported production paths pass DEC-03 on each floor
device separately, the product uses the qualified engine tag, and records
identify every fixed input above. A failed or unavailable check blocks the
R2 determinism claim/release, not R1; no wider tolerance, cached-only test or
automatic cross-device equality assertion can turn it into a pass.
