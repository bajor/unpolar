---
type: Issue
id: "ENG-05"
trail: ENG
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-04", "DTI-02", "ENG-06", "PERF-R2-02", "FV-03"]
owner_gate: true
status: Deferred
release: R2
---
# ENG-05. Replace llama.cpp with the project's own Rust engine on existing kernels

**[user requirement, 2026-12-18 UTC]** In R2 the project's own Rust engine
replaces llama.cpp, and the project writes no kernel
([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)). This
card freezes llama.cpp's readouts, qualifies the Rust core of ENG-04 on both
floor devices, then removes llama.cpp's model layer and `BasalRuntime` in
one change. R2 is not released before this card merges.

## Read first

- [ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md) and
  [ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md)
- [ENG-04](ENG-04-pluggable-backend-adapters-apple-and-cuda.md), which
  builds the forward graphs of both bundled defaults, and
  [DTI-02](DTI-02-deterministic-engine.md), which builds the DEC-03 check
- [ENG-06](ENG-06-r2-release-holds-no-llama-cpp.md), whose REL-01 fixture
  keeps R2 from shipping before this card
- [Section 34.6](../../34-inference-optimization.md#346-gate-g1-patch-llamacpp-or-write-an-engine),
  Gate G1, decided for this engine
- [PERF-R2-02](PERF-R2-02-engine-configuration-performance-matrix.md),
  which measures every engine configuration of the device pool (PERF-13)
- [FV-03](FV-03-uvocab-kani-fuzz-dti-tla-tcb01-and-engine-skill.md) and
  [ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md),
  which deliver Static Arena `verify_plan`, `FORM-01`, `FORM-02`, and blocking
  `TCB-01`
- MODEL-05, PERF-08, TOK-01, REL-01, BUILD-01, PERF-13, FORM-01, FORM-02, and
  TCB-01 in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Freeze the reference before anything is removed: readouts of llama.cpp
   `b12110` on `floor-mobile` and `floor-mac` for the MODEL-05 fixture
   set, with their build digests, committed under `contract/` in
   `github.com/bajor/unpolar-inference`.
2. Qualify `ios-decision` on `floor-mobile` and `macos-decision` on
   `floor-mac` with ENG-04's graphs: MODEL-05 against the frozen fixtures,
   DEC-03, PERF-01, PERF-08, PERF-11, TOK-02, BUILD-01, FORM-01, FORM-02, and
   blocking TCB-01 (`measured_residual_mib <= total_tcb_mib`, `0 B` Rust heap
   alloc in `eval_item`), with M1 to M3 recorded against B0, and PERF-13 over
   every configuration of the matrix, whose passing run becomes each
   configuration's first baseline on the Rust engine. This card builds the Rust
   core's PERF-08 settings check that section 20.3 states from ENG-05
   ([section 34.2](../../34-inference-optimization.md#342-metrics)).
3. After the owner approves the qualification record, one change removes
   llama.cpp's model layer, `BasalRuntime`, their XCFrameworks
   (`LlamaRuntime`, `LlamaReference`) and any choice of engine, and turns on
   the MODEL-05, PERF-08 and TOK-01 mechanisms that section 20.3 states from
   ENG-05. ENG-06's seeded REL-01 fixture passes for this DecisionKit
   release; the live R2 closure passes REL-01 once the product pins it
   (DTI-03). DecisionKit is then the Swift facade over the Rust core alone,
   with its public API unchanged.
4. BUILD-01 enforces the existing `llama` entry of every profile's
   `forbidden_links`.

## Verification and acceptance

- Both profiles pass MODEL-05 (at most 0.01 against the frozen fixtures),
  DEC-03, PERF-01, PERF-08 and PERF-11 before the removal, and every
  measured configuration of the matrix has a PERF-13 record.
- After the removal, BUILD-01 finds no `llama` link and no `llama_` symbol
  in any R2 artifact, ENG-06's seeded REL-01 fixture passes for this
  DecisionKit release, and no source file names `BasalRuntime`.
- A seeded build that links llama.cpp's model layer fails BUILD-01, and a
  seeded R2 closure holding `LlamaRuntime` fails REL-01.
- If either profile fails qualification, nothing is removed and the card
  is blocked; R2 is not released, and the R1 runtime stays until both pass.
