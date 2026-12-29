---
type: Architecture View
status: Draft — R5 Pre-Implementation Blocker (BYOM-01)
---
# 36. Custom model verification and import (R5 BYOM)

**[user requirement, 2026-12-11 UTC; amended 2026-12-24 by ADR-0084; design choice where marked]**
**Hard R5 pre-implementation blocker:** this document defines the high-level
architecture, qualification criteria and open design work for plugging
**arbitrary non-basal models** into `unpolar` in R5
([ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md),
[ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)).
It is intentionally incomplete at the detailed-protocol level and **must be
finished and approved by the owner in
[BYOM-01](r2-delivery/tasks/BYOM-01-custom-model-verification-architecture.md)
before any R5 BYOM/ANE/imported-sites card begins** (R2 engine-first cards
`ENG-01`..`ENG-06`, `ENG-02a`, `FV-01`..`FV-03`, and `PERF-R2-01/02` start
immediately after R1 releases per `ADR-0084`).

R1 is unaffected ([ADR-0055](adr/0055-inference-only-until-dss-2027.md)): R1
runs only its bundled `basal` defaults (`basal-omni-pico` on macOS, `pico-t`
on iOS/iPadOS) and has no model import. R2 ships the project's own Rust engine
before the June 2027 talk ([ADR-0075](adr/0075-r2-before-the-talk-and-one-rust-engine.md)),
and R5 adds BYOM model import after `BYOM-01` and `ENG-05`
([ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)).

## 36.1 Goal and platform independence

In R5, `unpolar` becomes an open on-device filtering tool: any user can import
a custom or third-party dense model — not limited to `basal` or basal-derived
lineage — independently for **iOS/iPadOS** (`ios-decision`) and **macOS**
(`macos-decision`), without payment, a project account or developer approval
(`REQ-USER-MODELS`). A model file reaches the app only when the user imports
it (file picker, AirDrop or the iCloud Drive file picker); the app downloads
no model, and from R6 the project's own releases arrive the same way
(`REQ-MODEL-CHOICE`,
[ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).

Admission is governed jointly by **three authorities** whose constraints an
imported model must satisfy simultaneously — and **the R2 Rust inference engine
(`github.com/bajor/unpolar-inference`) is extended in R5** to execute compliant
non-basal dense models while also determining which architectures,
quantizations, tensor operators and prompt/readout contracts can run:

| Authority | What it determines for custom models | Canonical home |
|---|---|---|
| **`unpolar-performance`** (platform & hardware budgets) | Floor-device kernel memory caps (`<= 124 MiB` iOS / `<= 730 MiB` macOS XPC service; `< 115 MiB` iOS real-load gate, [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)), artifact file caps (`<= 572 MiB` / `<= 858 MiB`), p95 latency (`<= 5,000 ms`), cold load (`< 15,000 ms`), post-free fragmentation (`<= 20 MiB` `[design choice]`), and measured device baselines | [`unpolar-performance`](https://bajor.github.io/unpolar-performance/), [section 29](29-device-performance.md) |
| **`unpolar-inference`** (inference engine capabilities & ABI) | Engine-determined model requirements: R2 shared Rust core (`unpolar-core`, `unpolar-admission` as `#![no_std]` + `alloc` under `PURE-01`, `unpolar-tokenizer`, `unpolar-ffi` with flat `extern "C"` `try/catch` + OOM boundary, dedicated `crates/unpolar-ggml-runtime` behind `ModelExecutor`, plus one shared `crates/ggml-sys` crate parameterized by Cargo features to prevent `ggml_*` symbol collisions across co-enabled backends) with compile-time-selectable pluggable backend adapters (`backend-ggml-cpu`, `backend-ggml-metal`, `backend-ggml-cuda`, `backend-coreml-ane`; existing kernels only, none of the project's own, and [ENG-05](r2-delivery/tasks/ENG-05-replace-llama-cpp-with-the-rust-engine.md) removes llama.cpp's model layer, [ADR-0075](adr/0075-r2-before-the-talk-and-one-rust-engine.md)), declarative build configurator (`BUILD-01`, [engine-build-config.example.yaml](specs/engine-build-config.example.yaml)) producing `UnpolarEngine.xcframework` via `cargo xtask assemble-xcframework` + SwiftPM `linkerSettings` ([ADR-0085](adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)), independent selectable tokenizer engines with Single Vocab Ownership, `.uvocab` v1 read-only `mmap` binary format + bounded-RAM (`<= 16 MiB`) streaming compiler in `ModelPreparation`/`decisions qualify`, and 3-tier deterministic verification (`TOK-02`), compiled GGUF architectures and GGML tensor operators, allowed quantizations compatible with read-only `mmap` (no ggml `CPU_REPACK` buffer type, zero `mlock`), single-sequence decode KV-cache & context limits, generalized `DecisionEngine` / `DecisionContract` / `ModelAdmission` adapter beyond `BasalRuntime` format-2, `decisions qualify` CLI and on-device qualification probe ([ADR-0074](adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md)) | `github.com/bajor/unpolar-inference` (`docs/r2-model-requirements.md` and `contract/`), [section 30](30-inference-placement.md) |
| **`unpolar`** (app, Safari extension, privacy & App Review) | App Group / Safari extension boundaries, zero-executable-code App Review 2.5.2 enforcement, provenance tiers (*Project-signed* vs *User-imported*), atomic `ModelTuple` swap and rollback, filter `PromptFitPort` UX and fail-open governor behavior | `github.com/bajor/unpolar`, [section 32](32-secure-training-model-delivery.md) |

A candidate that violates any hard criterion from any of the three authorities
is refused with a concrete, user-readable reason and never replaces the active
working tuple (`REQ-MODEL-ATOMIC`).

**[user requirement, 2026-12-26 UTC; [ADR-0086](adr/0086-in-app-ai-authoring-prompts-and-url-freshness.md)]**
On the **Models / Custom Model Import** screen (`BYOM-04`; no data-collection
UI exists in R1–R6 per
[ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md); R7
adds a separate opt-in local Data Collection UI per
[ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)),
the app offers a local **"Copy AI instructions to create your own model"**
button ([BYOM-07](r2-delivery/tasks/BYOM-07-models-ui-copy-ai-instructions-and-url-check.md))
copying a self-contained external-authoring prompt with zero network requests
(`SEC-01`); in R6, [D-03](r2-delivery/tasks/D-03-models-ui-r6-training-ai-instructions.md)
extends the prompt with `unpolar-post-training` open-training URLs and public
model links. Gate `URL-01` checks every referenced URL.

## 36.2 Hard qualification criteria (`unpolar-performance`, `unpolar-inference`, `unpolar`)

Every imported model (whether `basal`-derived or another architecture) must
satisfy eight constraint classes before a device may activate it:

| # | Criterion class | iOS / iPadOS (`ios-decision`) | macOS (`macos-decision`) | Authoritative source / gate |
|---|---|---|---|---|
| 1 | **Handler / service peak memory (Jetsam / dirty footprint, MiB)** | `peak_handler_footprint_mib <= 124 MiB` (`68.9%` of measured `180.00 MiB` kernel Jetsam limit **[verified, M-2026-11-11]**; ~31% margin **[design choice, ADR-0023, ADR-0072]** protects sampling lag and untested admitted devices such as iPhone 15 Pro and M1/M2 iPads; `< 115 MiB` real-load gate `078p`). Total dirty memory (vocabulary in RAM + KV cache + recurrent/SSM state + compute buffer + BLAS scratch + allocator overhead + `2.0 MiB` `result-cache` + handler) must fit, leaving governor headroom (`os_proc_available_memory() >= 34 MiB` cache threshold / `>= 20 MiB` unload threshold **[design choice, 29.9 / ADR-0064 / ADR-0072]**) | `peak_service_footprint_mib <= 730 MiB` enforced on the persistent macOS XPC service (`73%` of reported `1,000.00 MiB` limit **[verified, M-2026-11-11, ADR-0072]**); Metal wired pages / residency set bounded so admitted 8 GB Macs stay healthy **[design choice, M-2026-12-09]** | [29.3](29-device-performance.md#293-budgets-and-hard-caps), [decision-profiles](specs/decision-profiles.example.yaml), `PERF-01`, `PERF-03`, `PERF-11` |
| 2 | **Artifact file size and read-only weight mapping (`mmap`)** | Artifact bytes `<= 572 MiB` (`599,785,472 B`). Weights must load via read-only `mmap` with `mlock` **forbidden** and CPU weight repacking **forbidden** (no ggml `CPU_REPACK` buffer type; R1 sets `use_extra_bufts = false`; no `CPU_REPACK` heap copy, which raised `pico-t` post-load footprint to `562.7 MiB` vs `16.8 MiB` without repacking in M-2026-11-26 and copied `761.88 MiB` on Mac in M-2026-11-11 **[verified]**) | Artifact bytes `<= 858 MiB` (`899,678,208 B`). Same read-only `mmap`, no `mlock`, no `CPU_REPACK` rule, and no-copy Metal host buffers **[verified]** | [29.3](29-device-performance.md#293-budgets-and-hard-caps), [30.2](30-inference-placement.md#302-shared-design), `MODEL-01/02/03`, `PERF-08` |
| 3 | **Runtime envelope and App Review 2.5.2 sandbox safety** | Must run on an already-reviewed runtime bundled inside the app (R2: the Rust engine over ggml's CPU backend with Apple Accelerate BLAS, built without Metal, [ADR-0075](adr/0075-r2-before-the-talk-and-one-rust-engine.md); R1: `llama.cpp` built with `GGML_METAL=OFF`; linking Metal in `.appex` adds `70.6–72.5 MiB` even at `n_gpu_layers = 0` **[verified, M-2026-11-24]**). **Zero executable code** in imported bundles (no scripts, `.dylib`, `.metallib`, custom operators or runtime downloads; App Review 2.5.2 / 2.4.5). Supporting additional bundled runtimes (e.g., Core ML / ANE `MLState` in R5 [`ANE-01`](r2-delivery/tasks/ANE-01-coreml-ane-mlstate-backend.md)) requires explicit design and qualification in `BYOM-01` | Bundled runtime (R2: the Rust engine over ggml's Metal backend in the persistent XPC service; R1: `llama.cpp` with `GGML_METAL=ON`), verified against CPU reference. Zero executable code in imported bundles. `sequences_per_decode = 1`, `n_outputs_max >= n_seq_max`, bounded `n_ubatch` **[verified]** | [30.2](30-inference-placement.md#302-shared-design), [32.1](32-secure-training-model-delivery.md#321-apple-constraints-and-evidence), `PERF-08` |
| 4 | **Context (`n_ctx`), state window, tokenizer & Single Vocab Ownership** | Context rule: `rendered template + filter + prefill <= n_ctx - 600` (`min_post_token_allowance >= 600` active-tokenizer tokens; R1 envelope uses `n_ctx = 1,024`) so the model holds the model-independent state window (`storage_char_limit: 1,200` chars / `item_text_byte_cap: 2,400 B` UTF-8) plus a user filter (`<= 300`-char question, 2–5 answers `<= 60` chars each) without shortening posts or questions for speed (`REQ-RUNTIME-PROMPTS`). Independent Rust tokenizer engines (`tok-bpe-bytelevel`, `tok-unigram-spm`, `tok-wordpiece`) must pass 3-tier deterministic model-tokenizer verification (`TOK-02`: structural/embedding shape/pre-tokenizer/single-token codes, canonical SHA-256 binding, golden + semantic sanity probe); a model whose tokenizer variant is not on the closed list of `TOK-02` clause 6 is refused at import. They also enforce **Single Vocab Ownership** (no duplicate `llama_vocab` beside `unpolar-tokenizer`, `mmap` binary index, zero JSON DOM parse; R1 `llama.cpp` vocab cost ~`0.28 KB/token`, `68.7 MiB` for 248k **[verified, M-2026-11-24]**) inside the `124 MiB` cap | Same context rule (`rendered template + filter + prefill <= n_ctx - 600`; R1 envelope uses `n_ctx = 2,048`), same state window, `PromptFitPort` check, Single Vocab Ownership, and 3-tier deterministic tokenizer check (`TOK-01`, `TOK-02`, [ADR-0074](adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md)). Supported scripts/languages declared explicitly in manifest and surfaced in UI | [30.5](30-inference-placement.md#305-filters-at-inference), [budgets](specs/budgets.example.yaml), `BUDGET-04`, `DEC-02`, `TOK-01`, `TOK-02` |
| 5 | **Decision semantics, numerical validity and calibration** | No free-text generation and no baked-in questions or category heads (`DEC-02`). Model must satisfy a **declarative decision contract** (`basal-format-2` or a generalized declarative prompt + option-probability readout adapter specified in `BYOM-01`) returning a finite probability distribution over 2–5 answers summing to `1.0` (zero `NaN`/`Inf`, valid softmax; `MODEL-05`) so threshold/dim-selection changes still reuse cached probabilities without re-running inference. Optional temperature calibration file (when absent: `T = 1.0` with an explicit *Uncalibrated* UI badge) | Same declarative decision contract, numerical checks and calibration rules so `FilterGate` policy remains identical across platforms | [8.3](08-ml-architecture.md#83-filters-and-the-cover-decision), [8.5](08-ml-architecture.md#85-device-checks), [30.4](30-inference-placement.md#decision-contract-and-user-imported-models), `DEC-01`, `DEC-02`, `MODEL-05` |
| 6 | **Latency budget, cold load, state reuse and governor** | Per-item latency budget `<= 5,000 ms` p95 at up to 3 questions ([ADR-0057](adr/0057-five-seconds-per-post.md), [ADR-0066](adr/0066-three-ios-nine-macos-questions.md)), cold load `< load_warmup_timeout_ms` (`15,000 ms`), declared state-reuse capability (`sequence_copy` / KV prefix reuse / none, accounting for full cost), clean context unload (`<= 20 MiB` post-free fragmentation gate **[design choice, ADR-0064 / ADR-0072 / 29.4]** vs `5.70 MiB` baseline **[verified, M-2026-12-09]**) and full compliance with governor thermal/low-power pause and fail-open rules | Per-item latency budget `<= 5,000 ms` p95 at up to 9 questions, cold load `< 15,000 ms` (accounting for first-run Metal shader compile), clean unload and fail-open governor behavior | [29.9](29-device-performance.md#299-runtime-governor), [budgets](specs/budgets.example.yaml), `PERF-02`, `PERF-10` |
| 7 | **Integrity, trust and atomic rollback** | SHA-256 manifest verification, bounded archive extraction (anti-traversal, anti-zip-bomb), explicit provenance tier (*Project-signed* vs *User-imported unverified*), iOS `CompleteFileProtection`, atomic `ModelTuple` swap and automatic fallback/rollback on failure (`REQ-MODEL-ATOMIC`) | Same integrity, archive, provenance, atomic activation and per-platform independence (importing a Mac model never alters or breaks iOS, and vice versa) | [32](32-secure-training-model-delivery.md), `MODEL-03`, `MODEL-06` |
| 8 | **Dense architecture only (no mixture of experts) [user requirement, 2026-12-24]** | Refused when any one MoE signal of [ADR-0082](adr/0082-dense-models-only-no-moe.md) decision 2 is present: a known MoE family name (for example `qwen35moe`), a metadata key `<arch>.*expert*count` greater than 0, or a tensor base name starting with `ffn_gate_inp` or ending with `_exps` or `_chexps` **[verified, llama.cpp `b12110`]**; `GGML_OP_MUL_MAT_ID` is outside the operator allowlist. Checked from the GGUF header and tensor index before any weight is mapped. Why: the prefills of a browsing session touch nearly every expert, so `mmap` keeps the whole file resident while the caps count all experts; routing also scatters page faults under memory pressure and complicates the Static Arena plan **[design choice; expert coverage and page-fault cost are assumptions, unmeasured]** ([ADR-0082](adr/0082-dense-models-only-no-moe.md#why)) | Same rule | [ADR-0082](adr/0082-dense-models-only-no-moe.md), `MODEL-03`, [BYOM-06](r2-delivery/tasks/BYOM-06-dense-only-admission.md) |

## 36.3 High-level 4-layer verification and import system

**[design choice — draft architecture to be finalized in `BYOM-01`]**

```text
Legend: --> artifact flow; [ ] fail-closed verification stage.

(1) Offline CLI (optional for model authors, macOS/Linux)
    [decisions qualify <bundle>]
      checks format, size, zero-exec, tokenizer, prompt/option contract,
      numerical fixtures, estimated memory ledger (never replaces on-device)
            |
            v  (user imports: file picker / AirDrop / iCloud Drive picker)
(2) Static pre-load admission & streaming .uvocab prep (in app, no weights)
    [StaticAdmissionValidator + ModelPreparation]
      SHA-256 & archive bounds -> file cap (572/858 MiB) -> profile & flags
      (mmap, no mlock/repack) -> dense architecture, no MoE (ADR-0082) ->
      tokenizer variant on TOK-02 list ->
      declarative decision schema & single-token option codes -> streaming
      compile GGUF/tokenizer.json -> .uvocab v1 (<= 16 MiB RAM, zero DOM)
      -> PromptFitPort check -> provenance tier
            |
            v
(3) Isolated on-device qualification probe (before touching active tuple)
    [OnDeviceQualificationProbe]  (writes probe_in_progress marker first)
      mmap load & context init -> measure kernel ledger_phys_footprint_peak
      (<= 124/730 MiB + governor headroom) -> fixture numerical & NaN check ->
      load time (< 15 s) & 1-post + N-question latency -> session isolation
      check -> unload & verify clean memory release (<= 20 MiB)
            |
            v  (all hard gates green + explicit user confirmation)
(4) Atomic activation & runtime safety net
    [ModelActivation + RuntimeGovernor]
      atomic ModelTuple swap keeping prior working tuple; Jetsam/crash loop
      or sustained budget breach fails open and offers/triggers rollback
```

Key architectural invariants of the 4-layer flow:

1. **No producer report substitutes for on-device checks.** Offline CLI output
   helps authors debug bundles before sharing, but the app always runs layers
   (2) and (3) on the actual device using its pinned `DecisionKit`
   ([ADR-0037](adr/0037-inference-repository.md)).
2. **Crash-safe probing against Jetsam kills.** Because iOS kills a process
   over `180 MiB` without signal, layer (3) writes an atomic
   `probe_in_progress` marker for the candidate digest before loading weights
   and clears it only after clean unload. If the process terminates mid-probe,
   the next launch sees the marker, records `InterruptedProbe` and refuses
   automatic resume (`NoAutoResumeCrashLoop` — zero crash loop, while allowing
   an explicit user-initiated retry after warning), leaving the active working
   model untouched **[design choice]**.
3. **Strict separation of provenance tiers.** Project-signed releases retain
   Ed25519 signature verification (`MODEL-06`). User-imported external models
   do not require a project signature, but require explicit user confirmation
   and carry a persistent *User-imported* badge (and *Uncalibrated* when no
   calibration file is supplied).

## 36.4 Open design questions blocking R5 implementation (`BYOM-01`)

Per [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md), R2
engine-first design decisions (Rust workspace boundaries, `BUILD-01`
configurator schema, `ENG-01` iPad spike criteria, `.uvocab` v1 /
`tok-bpe-bytelevel`, dual-threshold `verify_plan`, pragmatic Rust type-level
design `ENG-02a`, `formal/hardware-tcb.yaml` / `TCB-01`, and
correctness-first `FORM-01`/`FORM-02`) are owned directly by R2 cards
(`ENG-01`, `ENG-02`, `ENG-02a`, `ENG-03`, `FV-01`, `FV-02`, `FV-03`) and do
not block on `BYOM-01`.

The following **six** R5 BYOM-specific areas remain open and constitute the
hard design blocker
[BYOM-01](r2-delivery/tasks/BYOM-01-custom-model-verification-architecture.md)
(mirrored in `github.com/bajor/unpolar-inference/docs/r2-model-requirements.md`)
before any R5 BYOM, Core ML ANE, or imported-site implementation starts:

1. **Generalized declarative decision contract (non-basal prompt & readout
   adapter) and `contract/VERSION` v2+ / `PreparationStamp` schema.** How a
   manifest declares chat template, system framing, prompt-injection
   neutralization, option-code tokens (2 to 5 choices), and probability
   extraction for arbitrary instruction/base GGUF models (e.g., Qwen, Llama,
   Gemma, Phi) without executable code and without free-text generation, plus
   the machine-readable BYOM GGUF architecture/operator/quantization allowlist,
   the `contract/VERSION` MAJOR bump schema, and user-imported
   `PreparationStamp` semantics preserving R1's 5-field invariant (`MODEL-03`).
2. **Admitted R5 runtime scope and optional non-BPE tokenizers.** Which dense
   architecture families beyond `qwen35` the Rust engine implements for BYOM
   (since each needs a forward graph in `crates/unpolar-ggml-runtime` behind
   `ModelExecutor`, [ADR-0075](adr/0075-r2-before-the-talk-and-one-rust-engine.md)
   decision 3, [ADR-0085](adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)),
   whether a concrete BYOM model requires enabling `tok-unigram-spm` or
   `tok-wordpiece` beyond R2's `tok-bpe-bytelevel`
   ([ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)), the
   closed `TOK-02` clause 6 tokenizer list for BYOM variants, and whether R5
   admits user models through `backend-coreml-ane` (`ANE-01`). MoE families
   are refused ([ADR-0082](adr/0082-dense-models-only-no-moe.md), class 8 of
   section 36.2).
3. **On-device latency qualification policy.** Exact threshold split between
   hard rejection (e.g., unable to finish within timeout or worst-case cap)
   and user-acknowledged warning (models slower than `pico`/`pico-t` yet
   operable under the 5 s / configurable timeout budget), plus handling models
   whose state the Rust core cannot copy per question (e.g., pure attention
   vs hybrid SSM).
4. **iOS probe execution context parity.** How layer (3) accounts for the
   measured memory delta between the containing app (UIKit overhead, ~5.5 MiB
   heavier on iPad M-2026-12-09) and `SafariWebExtensionHandler` so valid
   models near the `124 MiB` cap (`real_load_gate_mib: 115.00 MiB` warning for
   imported models) are neither falsely rejected nor allowed to crash Safari.
5. **Existing user filters across tokenizer changes.** Exact UX and domain
   behavior when a user activates an imported model whose tokenizer makes an
   already-saved domain filter exceed `n_ctx` (`PromptFitPort` mismatch) or
   changes language support beyond EN/PL.
6. **Archive format and trust enrollment.**
   Canonical bundle layout (single `.unpolar-model` archive vs directory
   manifest) and maximum decompressed/tensor bounds (`MODEL-06` unsafe
   archives).

## 36.5 Blocker exit criteria (`BYOM-01` acceptance)

`BYOM-01` closes — unblocking R5 implementation — only when:

1. Every open question in section 36.4 has a concrete, owner-approved design
   recorded in this document, mirrored in a versioned schema under
   `docs/specs/`, and finalized in `github.com/bajor/unpolar-inference`
   (`docs/r2-model-requirements.md` and the planned `contract/` v2+ layout).
2. The `unpolar-inference` engine adaptation and `contract/` extension
   (`BYOM-02`) and on-device probe protocol (`BYOM-03`) have unambiguous
   failure codes, engine-capability admission rules, seeded negative test cases
   for all eight criterion classes of section 36.2, and explicit enforcement
   gates in [section 20](20-enforcement.md).
3. No requirement in R1 (`ADR-0055`) is weakened, and `verify_architecture.py`
   plus `verify_performance_sync.py` pass with zero errors.
