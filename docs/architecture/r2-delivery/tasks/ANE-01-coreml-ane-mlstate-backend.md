---
id: "ANE-01"
trail: ANE
release: R5
repository: github.com/bajor/unpolar-inference
depends_on: ["BYOM-01", "ENG-03", "ENG-05", "R4-08"]
owner_gate: true
status: Deferred
---
# ANE-01. Core ML / ANE (`MLState`) fallback backend behind `DecisionEngine` (R5)

**[design choice, Deferred to R5 (after R2 and the June 2027 talk, or earlier if R2 finishes ahead of schedule, ADR-0084)
([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md))]** Keep R1 strictly on
`llama.cpp` (`BasalRuntime`) and scope Core ML / Apple Neural Engine
(`MLState`) fallback execution to R5 as a pluggable backend adapter crate
(`backend-coreml-ane`) selected in `engine-build-config.yaml` behind
`unpolar-core` / `DecisionEngine` / `InferencePort`
([ADR-0037](../../adr/0037-inference-repository.md),
[ADR-0055](../../adr/0055-inference-only-until-dss-2027.md),
[ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md),
[ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md),
[ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md)).

## Read first

- [R2 delivery README](../README.md)
- [BYOM-01](BYOM-01-custom-model-verification-architecture.md) (hard R5 pre-implementation blocker) and [ENG-03](ENG-03-independent-tokenizer-and-deterministic-checks.md)
- [ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md) and [ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md)
- [Section 30.2 & 30.3](../../30-inference-placement.md#302-shared-design)
- [Section 36](../../36-custom-model-verification-and-import.md)

## Deliver (R5 only, after `BYOM-01`, `ENG-03` and `ENG-05`)

1. Design and qualify a Core ML / ANE (`MLState` stateful KV/recurrent state)
   fallback backend adapter (`backend-coreml-ane`) selectable via the
   declarative build configurator (`BUILD-01`), sharing the independent
   `unpolar-tokenizer` (`TOK-02`, solving Core ML's lack of `llama_tokenize`)
   and keeping product `InferencePort`, `FilterGate`, and pure domain contracts
   completely unchanged (`DEP-01`).
2. Validate numerical parity against the reference engine (`MODEL-05` within
   `0.01`), `phys_footprint` peak in binary **MiB** (`<= 124 MiB` iOS `.appex`
   and `< 115 MiB` real-load gate; `<= 730 MiB` macOS XPC service), and stateful
   prefix reuse via `MLState`.
3. Record an engine envelope, binary/model digests, and dated floor-device
   measurement record (`BUDGET-03`, `PERF-08`, `PERF-11`) before admitting it as
   an optional R5 backend, and add its configurations on the floor devices
   to `engine-perf-matrix.yaml` so PERF-13 guards them
   ([ADR-0076](../../adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md)).

## Stop conditions

Do not start before R2 completes (`ENG-05`) and owner approval closes `BYOM-01` (R5 ships after the June 2027 DSS talk, or earlier if R2 finishes ahead of schedule; ADR-0084)
([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)). Never link Metal into iOS `.appex` slices (`PERF-08`)
or break `InferencePort` / `DecisionEngine`.

## Acceptance

Core ML / ANE (`MLState`) runs as a pluggable R5 `DecisionEngine` backend with
zero changes to `InferencePort` or product filtering policy, passing `MODEL-05`
and `PERF-01` (MiB caps) on required floor devices.
