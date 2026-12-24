---
type: Issue
id: "BYOM-01"
trail: BYOM
repository: github.com/bajor/unpolar-architecture
depends_on: ["065-bdd"]
owner_gate: true
status: Deferred
release: R2
---
# BYOM-01. Complete and approve the custom-model (non-basal) verification and import architecture

**[user requirement, 2026-12-11 UTC]** **HARD PRE-IMPLEMENTATION BLOCKER FOR R2.**
No R2 implementation card (`BYOM-02`+, `DTI-01`+, `ENG-01`+) and no R3 card
(`L0-01`+)
may start until this design card is completed and explicitly approved by the
owner ([ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md),
[section 36](../../36-custom-model-verification-and-import.md)).

## Read first

- [ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md),
  [ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md), and
  [ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md)
- [Research 2026-12-18: R2 modular Rust engine, pluggable backends, tokenizer and iOS overhead](../../research/2026-12-18-r2-modular-rust-engine-and-configurator.md)
- [Section 36: Custom model verification and import](../../36-custom-model-verification-and-import.md)
- [Section 29: Device performance](../../29-device-performance.md) and
  [Section 30: Inference placement](../../30-inference-placement.md)
- [Section 32: Secure delivery](../../32-secure-training-model-delivery.md) and
  [Section 35: Deterministic inference](../../35-deterministic-inference.md)
- [`unpolar-performance`](https://bajor.github.io/unpolar-performance/) limit
  explanations and measured baselines
- `github.com/bajor/unpolar-inference` R2 engine prerequisite document
  (`docs/r2-model-requirements.md`)

## Deliver

1. Complete [section 36](../../36-custom-model-verification-and-import.md) and
   the mirrored `github.com/bajor/unpolar-inference/docs/r2-model-requirements.md`
   engine specification by closing every open design question in
   [section 36.4](../../36-custom-model-verification-and-import.md#364-open-design-questions-blocking-r2-implementation-byom-01):
   - **Generalized declarative decision contract:** exact manifest/adapter
     schema mapping `Question + 2..5 Answers + Post State` to single-token
     option probabilities on arbitrary non-basal models without executable code
     or free-text generation (App Review 2.5.2).
   - **Modular Rust core, single `crates/ggml-sys`, `PURE-01` (`#![no_std]` + `alloc`),
     `extern "C"` FFI & engine capability matrix (`unpolar-inference`, `ADR-0074`):**
     exact workspace boundary between shared Rust crates (`unpolar-core` and
     `unpolar-admission` as `#![no_std]` + `alloc` enforced by
     `verify_inference_contract.py` / `source_checks.py` under `PURE-01`,
     `unpolar-tokenizer`, `unpolar-ffi` with flat `extern "C"` `try/catch` +
     fallible OOM boundary, plus one shared `crates/ggml-sys` crate parameterized
     by Cargo features to prevent `ggml_*` symbol collisions), pluggable backend
     adapter crates (`backend-ggml-cpu`, `backend-ggml-metal`,
     `backend-ggml-cuda`, `backend-coreml-ane` — existing kernels only, none of
     the project's own, with llama.cpp's model layer removed by `ENG-05`,
     [ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), thin
     Swift `DecisionKit` wrapper over `UnpolarEngine.xcframework` (`libtool -static`
     + `libc++`), the machine-readable GGUF architecture, GGML operator and
     quantization allowlist (read-only `mmap`, no ggml `CPU_REPACK` buffer type,
     zero `mlock`, single-sequence decode), the declarative build configurator
     schema ([`engine-build-config.example.yaml`](../../specs/engine-build-config.example.yaml),
     `BUILD-01`), the mandatory `ENG-01` physical `floor-ipad` Rust memory spike
     exit criteria, the `contract/VERSION` v2+ MAJOR bump schema, and
     custom-model `PreparationStamp` semantics preserving R1's 5-field invariant
     (`MODEL-03`).
   - **Independent selectable tokenizer, `.uvocab` v1 streaming compiler, Single
     Vocab Ownership & 3-tier deterministic check (`TOK-02`, `ADR-0074`):**
     exact separation of compile-time tokenizer engines (`tok-bpe-bytelevel`,
     `tok-unigram-spm`, `tok-wordpiece`) from runtime vocabulary data, canonical
     `.uvocab` v1 read-only `mmap` format and `<= 16 MiB` bounded-RAM streaming
     compiler running offline in `decisions qualify` and in containing-app
     `ModelPreparation` (never in `.appex`), Single Vocab Ownership preventing
     duplicate `llama_vocab` RAM on iOS, and exact Tier 1 (structural/tensor/
     pre-tokenizer/single-token codes), Tier 2 (canonical SHA-256 binding) and
     Tier 3 (golden-vector + semantic sanity probe) rejection rules.
   - **Admitted runtime scope:** explicit owner decision on admitted pluggable
     backend adapters per target profile (`ios-decision`: CPU+Accelerate and
     optional Core ML/ANE; `macos-decision`: Metal; `windows-cuda`/`linux-cuda`:
     CUDA/CPU).
   - **Latency qualification policy:** exact hard-reject vs user-acknowledged
     warning thresholds under the 5,000 ms p95 budget and handling of models
     whose state the Rust core cannot copy per question.
   - **On-device probe execution parity:** exact iOS/iPadOS protocol accounting
     for app-vs-handler footprint delta and Jetsam-kill `probe_in_progress`
     marker semantics.
   - **Filter compatibility across tokenizer swaps:** exact `PromptFitPort`
     behavior when an imported model's tokenizer overflows an existing saved
     filter or changes supported scripts beyond EN/PL.
   - **Bundle format, archive bounds, trust tiers and DTI reporting:** canonical
     bundle schema, archive limits (`MODEL-06`), separation of *Project-signed* vs
     *User-imported* provenance, and determinism status rules (`DEC-03`).
   - **Static Arena execution, TCB residual contract (`TCB-01`), and pragmatic
     formal verification (`FORM-01`, `FORM-02`, [ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md)):**
     lock the `ExecutionPlan` / `verify_plan` schema in pure `#![no_std]` Rust,
     `BoundedArenaBackend` and `TrackingSystemAlloc` (`0 B` Rust heap alloc in
     `eval_item`), protected `contract/hardware-tcb.yaml`
     ([`hardware-tcb.example.yaml`](../../specs/hardware-tcb.example.yaml))
     gated by blocking `TCB-01`, `FORM-02` (`Kani` + `Miri` + `cargo-fuzz`)
     harness scope, and 3-model `FORM-01` (`TLA+` via `/statechart`) invariants.
2. Add the versioned custom-model bundle JSON schema under `docs/specs/` (and
   the corresponding engine-capability contract draft in `unpolar-inference`)
   and update the [gate catalog](../../20-enforcement.md#203-gate-catalog) with
   exact failure codes and seeded negative tests covering all seven criterion
   classes of [section 36.2](../../36-custom-model-verification-and-import.md#362-hard-qualification-criteria-unpolar-performance-unpolar-inference-unpolar).
3. Record explicit owner approval on every decision in `docs/36` and
   `unpolar-inference/docs/r2-model-requirements.md`, and refresh
   `unpolar-performance` via `refresh-limits`.

## Verification and acceptance

- `verify_architecture.py all`, `next_ticket.py --check` and strict
  `verify_performance_sync.py all` pass with zero errors.
- Every open question in section 36.4 has a written, owner-approved decision
  and a corresponding enforcement gate in section 20.
- R1 constraints (`ADR-0055`) remain untouched.

## Stop conditions

Do not begin implementing `BYOM-02`+, `DTI-01`+, `ENG-01`+ or `L0-01`+ while
any section 36.4 decision remains open or unapproved by the owner.
