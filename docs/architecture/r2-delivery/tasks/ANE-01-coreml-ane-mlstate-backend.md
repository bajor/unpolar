---
id: "ANE-01"
trail: R2
release: R2
repository: github.com/bajor/unpolar-inference
depends_on: ["BYOM-01"]
owner_gate: true
status: Deferred
---
# ANE-01. Core ML / ANE (`MLState`) fallback backend behind `DecisionEngine` (R2)

**[design choice, Deferred to R2 — post-June 2027]** Keep R1 strictly on
`llama.cpp` (`BasalRuntime`) and scope Core ML / Apple Neural Engine
(`MLState`) fallback execution to R2 as a future `DecisionEngine` /
`InferencePort` milestone
([ADR-0037](../../adr/0037-inference-repository.md),
[ADR-0055](../../adr/0055-inference-only-until-dss-2027.md),
[ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md),
[ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)).

## Read first

- [R2 delivery README](../README.md)
- [BYOM-01](BYOM-01-custom-model-verification-architecture.md) (hard R2 pre-implementation blocker)
- [ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)
- [Section 30.2 & 30.3](../../30-inference-placement.md#302-shared-design)
- [Section 36](../../36-custom-model-verification-and-import.md)

## Deliver (R2 only, after `BYOM-01`)

1. Design and qualify a Core ML / ANE (`MLState` stateful KV/recurrent state)
   fallback backend implementing `DecisionEngine` inside `DecisionKit`, keeping
   product `InferencePort`, `FilterGate`, and pure domain contracts completely
   unchanged (`DEP-01`).
2. Validate numerical parity against the reference engine (`MODEL-05` within
   `0.01`), `phys_footprint` peak in binary **MiB** (`<= 124 MiB` iOS `.appex`
   and `< 115 MiB` real-load gate; `<= 730 MiB` macOS XPC service), stateful
   prefix reuse via `MLState`, and `DEC-03` repeatability alongside track `DTI`.
3. Record an engine envelope, binary/model digests, and dated floor-device
   measurement record (`BUDGET-03`, `PERF-08`, `PERF-11`) before admitting it as
   an optional R2 backend.

## Stop conditions

Do not start before R1 completes, the June 2027 DSS talk concludes, and owner
approval closes `BYOM-01`. Never link Metal into iOS `.appex` slices (`PERF-08`)
or break `InferencePort` / `DecisionEngine`.

## Acceptance

Core ML / ANE (`MLState`) runs as a pluggable R2 `DecisionEngine` backend with
zero changes to `InferencePort` or product filtering policy, passing `MODEL-05`,
`PERF-01` (MiB caps), and `DEC-03` on required floor devices.
