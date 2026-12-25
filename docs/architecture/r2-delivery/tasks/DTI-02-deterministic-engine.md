---
type: Issue
id: "DTI-02"
trail: Determinism
repository: github.com/bajor/unpolar-inference
depends_on: ["DTI-01"]
status: Withdrawn
release: R2
---
# DTI-02. Make the engine repeat exactly and gate it

**Withdrawn, 2026-12-24** ([ADR-0083](../../adr/0083-withdraw-deterministic-inference.md)): the deterministic-inference requirement (`REQ-DETERMINISTIC-INFERENCE`, `DEC-03`) is withdrawn from the architecture, so this card does not run. Cross-item KV/GDN state isolation remains enforced in [FV-03](FV-03-uvocab-kani-fuzz-dti-tla-tcb01-and-engine-skill.md) (`EngineSessionIsolation.tla`). The following material records the earlier design.

**[design choice]** Implements REQ-DETERMINISTIC-INFERENCE in the Rust core
of ENG-04, behind DecisionKit, using DTI-01's first-difference evidence;
llama.cpp, which ENG-05 removes, gets no fix ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)). No product or training checkout is
required by the engine's checks.

## Read first

- [ADR-0061](../../adr/0061-deterministic-inference-in-r2.md)
- [Pipeline responsibilities and matrix](../../35-deterministic-inference.md)
- [DTI-01](DTI-01-characterize-inference-repeatability.md) and its handoff
- DEC-03, MODEL-05 and PERF-08 in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. The inference owner implements the smallest measured fix: canonical
   prompt/chunking and arithmetic, clean recurrent/KV state and safe Static
   Arena buffer reuse (`0 B` Rust heap alloc during `eval_item` via
   `TrackingSystemAlloc`, aligned with `EngineSessionIsolation.tla` in
   [FV-03](FV-03-uvocab-kani-fuzz-dti-tla-tcb01-and-engine-skill.md),
   [ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md)).
   Retain prefix/sequence reuse only when it preserves probability
   bits across every production path. No sampling or stochastic operation
   enters readout; calibration stays attached to the model.
2. Record the execution policy in the versioned contract and
   `build-envelope.json` ([ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md),
   `BUILD-01`) and include its identity in preparation and result reuse.
   Reject settings outside the qualified policy. Preserve stable answer-order
   summation in pure policy.
3. Implement the proposed `make check-determinism` and DEC-03 cases of
   `decisions check`, selected for R2. Run host fixtures and the physical
   suite on every floor device; record exact mismatches separately from
   MODEL-05 drift, latency and footprint. Release a qualified engine tag
   through REL-02 with the appropriate contract version change.

## Verification and acceptance

Given one fixed case, when all production cold/warm/reuse paths recompute,
then every probability bit and cover decision matches, even at the threshold.
Given interrupted work or `A, B, A`, then A's answer is unchanged. Given
different repeated readouts inside `0.01`, then DEC-03 fails while MODEL-05
can pass. Seed a state leak or alternate chunk boundary that changes bits;
the gate must fail, even if the cover decision happens to stay equal.

Accept only a tag with passing DEC-03 and existing model, memory and latency
gates on each floor device. Missing determinism or an exceeded budget blocks
the R2 engine release; neither single-thread execution nor disabled fast
math is assumed sufficient. Write and pass DTI-02-bdd before DTI-03 starts.
