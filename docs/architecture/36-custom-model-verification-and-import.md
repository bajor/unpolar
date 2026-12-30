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
before any R5 BYOM or Core ML ANE card begins** (imported site documents
moved to R1 per [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md);
R2 engine-first cards
`ENG-01`..`ENG-06`, `ENG-02a`, `FV-01`..`FV-03`, and `PERF-R2-01/02` start
immediately after R1 releases per `ADR-0084`).

R1 is unaffected ([ADR-0055](adr/0055-inference-only.md)): R1
runs only its bundled `basal` defaults (`basal-omni-pico` on macOS, `pico-t`
on iOS/iPadOS) and has no model import. R2 ships the project's own Rust engine
before the mid-2027 milestone ([ADR-0075](adr/0075-r2-rust-engine.md)),
and R5 adds BYOM model import after `BYOM-01` and `ENG-05`
([ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)).

## 36.1 Goal and platform independence

In R5, `unpolar` becomes an open on-device filtering tool: any user can import
a custom or third-party dense model — not limited to `basal` or basal-derived
lineage — independently per platform (**iOS/iPadOS** `ios-decision`, **macOS**
`macos-decision`, and the non-Apple profiles shipped in R4: `windows-decision`,
`linux-decision`, and `android-decision` when admitted in `R4-01`), without
payment, a project account or developer approval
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
| **`unpolar-inference`** (inference engine capabilities & ABI) | Engine-determined model requirements: R2 shared Rust core (`unpolar-core`, `unpolar-admission` as `#![no_std]` + `alloc` under `PURE-01`, `unpolar-tokenizer`, `unpolar-ffi` with flat `extern "C"` `try/catch` + OOM boundary, dedicated `crates/unpolar-ggml-runtime` behind `ModelExecutor`, plus one shared `crates/ggml-sys` crate parameterized by Cargo features to prevent `ggml_*` symbol collisions across co-enabled backends) with compile-time-selectable pluggable backend adapters (`backend-ggml-cpu`, `backend-ggml-metal`, `backend-ggml-cuda`, `backend-coreml-ane`; existing kernels only, none of the project's own, and [ENG-05](r2-delivery/tasks/ENG-05-replace-llama-cpp-with-the-rust-engine.md) removes llama.cpp's model layer, [ADR-0075](adr/0075-r2-rust-engine.md)), declarative build configurator (`BUILD-01`, [engine-build-config.example.yaml](specs/engine-build-config.example.yaml)) producing `UnpolarEngine.xcframework` via `cargo xtask assemble-xcframework` + SwiftPM `linkerSettings` ([ADR-0085](adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)), independent selectable tokenizer engines with Single Vocab Ownership, `.uvocab` v1 read-only `mmap` binary format + bounded-RAM (`<= 16 MiB`) streaming compiler in `ModelPreparation`/`decisions qualify`, and 3-tier deterministic verification (`TOK-02`), compiled GGUF architectures and GGML tensor operators, allowed quantizations compatible with read-only `mmap` (no ggml `CPU_REPACK` buffer type, zero `mlock`), single-sequence decode KV-cache & context limits, generalized `DecisionEngine` / `DecisionContract` / `ModelAdmission` adapter beyond `BasalRuntime` format-2, `decisions qualify` CLI and on-device qualification probe ([ADR-0074](adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md)) | `github.com/bajor/unpolar-inference` (`docs/r2-model-requirements.md` and `contract/`), [section 30](30-inference-placement.md) |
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
| 3 | **Runtime envelope and App Review 2.5.2 sandbox safety** | Must run on an already-reviewed runtime bundled inside the app (R2: the Rust engine over ggml's CPU backend with Apple Accelerate BLAS, built without Metal, [ADR-0075](adr/0075-r2-rust-engine.md); R1: `llama.cpp` built with `GGML_METAL=OFF`; linking Metal in `.appex` adds `70.6–72.5 MiB` even at `n_gpu_layers = 0` **[verified, M-2026-11-24]**). **Zero executable code** in imported bundles (no scripts, `.dylib`, `.metallib`, custom operators or runtime downloads; App Review 2.5.2 / 2.4.5). Supporting additional bundled runtimes (e.g., Core ML / ANE `MLState` in R5 [`ANE-01`](r2-delivery/tasks/ANE-01-coreml-ane-mlstate-backend.md)) requires explicit design and qualification in `BYOM-01` | Bundled runtime (R2: the Rust engine over ggml's Metal backend in the persistent XPC service; R1: `llama.cpp` with `GGML_METAL=ON`), verified against CPU reference. Zero executable code in imported bundles. `sequences_per_decode = 1`, `n_outputs_max >= n_seq_max`, bounded `n_ubatch` **[verified]** | [30.2](30-inference-placement.md#302-shared-design), [32.1](32-secure-training-model-delivery.md#321-apple-constraints-and-evidence), `PERF-08` |
| 4 | **Context (`n_ctx`), state window, tokenizer, vocabulary size & vocabulary trimming** | Context rule: `rendered template + filter + prefill <= n_ctx - 600` (`min_post_token_allowance >= 600` active-tokenizer tokens; R1 envelope uses `n_ctx = 1,024`) so the model holds the model-independent state window (`storage_char_limit: 1,200` chars / `item_text_byte_cap: 2,400 B` UTF-8) plus a user filter (`<= 300`-char question, 2–5 answers `<= 60` chars each) without shortening posts or questions for speed (`REQ-RUNTIME-PROMPTS`). Independent Rust tokenizer engines (`tok-bpe-bytelevel`, `tok-unigram-spm`, `tok-wordpiece`) must pass 3-tier deterministic model-tokenizer verification (`TOK-02`: structural/embedding shape/pre-tokenizer/single-token codes, canonical SHA-256 binding, and tokenizer-only golden-vector + `PromptFitPort` + standalone byte-fallback checks, with no model forward pass — weight forward-pass sanity runs separately under `MODEL-05`); a model whose tokenizer variant is not on the closed list of `TOK-02` clause 6 is refused at import. They also enforce **Single Vocab Ownership** (no duplicate `llama_vocab` beside `unpolar-tokenizer`, `mmap` binary `.uvocab` v1 index, zero JSON DOM parse; R1 `llama.cpp` vocab cost ~`0.28 KB/token`, `68.7 MiB` for 248k vs `14.02 MiB` for 40k `pico-t` **[verified, M-2026-11-24]**) inside the `124 MiB` cap. Large multilingual vocabularies (`150k–256k+` tokens) normally require offline **vocabulary trimming** on iOS/iPadOS to fit the `572 MiB` file cap and mobile memory/page-in envelope; trimmed imports must satisfy all structural and language-fit invariants of [section 36.2.1](#3621-vocabulary-size-constraints-and-vocabulary-trimming-ios-and-other-platforms) | Same context rule (`rendered template + filter + prefill <= n_ctx - 600`; R1 envelope uses `n_ctx = 2,048`), same state window, `PromptFitPort` check, Single Vocab Ownership, and 3-tier deterministic tokenizer check (`TOK-01`, `TOK-02`, [ADR-0074](adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md)). Supported scripts/languages declared explicitly in manifest and surfaced in UI. Offline vocabulary trimming is equally admissible on macOS (and R4 `windows-decision`, `linux-decision`, `android-decision`) whenever a large-vocab dense model needs smaller artifact size or lower `mmap` page-in footprint ([section 36.2.1](#3621-vocabulary-size-constraints-and-vocabulary-trimming-ios-and-other-platforms)) | [30.5](30-inference-placement.md#305-filters-at-inference), [budgets](specs/budgets.example.yaml), `BUDGET-04`, `DEC-02`, `TOK-01`, `TOK-02` |
| 5 | **Decision semantics, numerical validity and calibration** | No free-text generation and no baked-in questions or category heads (`DEC-02`). Model must satisfy a **declarative decision contract** (`basal-format-2` or a generalized declarative prompt + option-probability readout adapter specified in `BYOM-01`) returning a finite probability distribution over 2–5 answers summing to `1.0` (zero `NaN`/`Inf`, valid softmax; `MODEL-05`) so threshold/dim-selection changes still reuse cached probabilities without re-running inference. Optional temperature calibration file (when absent: `T = 1.0` with an explicit *Uncalibrated* UI badge) | Same declarative decision contract, numerical checks and calibration rules so `FilterGate` policy remains identical across platforms | [8.3](08-ml-architecture.md#83-filters-and-the-cover-decision), [8.5](08-ml-architecture.md#85-device-checks), [30.4](30-inference-placement.md#decision-contract-and-user-imported-models), `DEC-01`, `DEC-02`, `MODEL-05` |
| 6 | **Latency budget, cold load, state reuse and governor** | Per-item latency budget `<= 5,000 ms` p95 at up to 3 questions ([ADR-0057](adr/0057-five-seconds-per-post.md), [ADR-0066](adr/0066-three-ios-nine-macos-questions.md)), cold load `< load_warmup_timeout_ms` (`15,000 ms`), declared state-reuse capability (`sequence_copy` / KV prefix reuse / none, accounting for full cost), clean context unload (`<= 20 MiB` post-free fragmentation gate **[design choice, ADR-0064 / ADR-0072 / 29.4]** vs `5.70 MiB` baseline **[verified, M-2026-12-09]**) and full compliance with governor thermal/low-power pause and fail-open rules | Per-item latency budget `<= 5,000 ms` p95 at up to 9 questions, cold load `< 15,000 ms` (accounting for first-run Metal shader compile), clean unload and fail-open governor behavior | [29.9](29-device-performance.md#299-runtime-governor), [budgets](specs/budgets.example.yaml), `PERF-02`, `PERF-10` |
| 7 | **Integrity, trust and atomic rollback** | SHA-256 manifest verification, bounded archive extraction (anti-traversal, anti-zip-bomb), explicit provenance tier (*Project-signed* vs *User-imported unverified*), iOS `CompleteFileProtection`, atomic `ModelTuple` swap and automatic fallback/rollback on failure (`REQ-MODEL-ATOMIC`) | Same integrity, archive, provenance, atomic activation and per-platform independence (importing a Mac model never alters or breaks iOS, and vice versa) | [32](32-secure-training-model-delivery.md), `MODEL-03`, `MODEL-06` |
| 8 | **Dense architecture only (no mixture of experts) [user requirement, 2026-12-24]** | Refused when any one MoE signal of [ADR-0082](adr/0082-dense-models-only-no-moe.md) decision 2 is present: a known MoE family name (for example `qwen35moe`), a metadata key `<arch>.*expert*count` greater than 0, or a tensor base name starting with `ffn_gate_inp` or ending with `_exps` or `_chexps` **[verified, llama.cpp `b12110`]**; `GGML_OP_MUL_MAT_ID` is outside the operator allowlist. Checked from the GGUF header and tensor index before any weight is mapped. Why: the prefills of a browsing session touch nearly every expert, so `mmap` keeps the whole file resident while the caps count all experts; routing also scatters page faults under memory pressure and complicates the Static Arena plan **[design choice; expert coverage and page-fault cost are assumptions, unmeasured]** ([ADR-0082](adr/0082-dense-models-only-no-moe.md#why)) | Same rule | [ADR-0082](adr/0082-dense-models-only-no-moe.md), `MODEL-03`, [BYOM-06](r2-delivery/tasks/BYOM-06-dense-only-admission.md) |

### 36.2.1 Vocabulary size constraints and vocabulary trimming (iOS and other platforms)

**[user requirement, 2026-12-29 UTC; design choice for protocol details finalized in `BYOM-01`]**
Modern dense base models often ship with large multilingual vocabularies
(`150k–256k+` tokens; e.g., `basal-omni-pico` has `248,320` tokens). In R1
(`llama.cpp`), trimming `basal-omni-pico` to `40,000` EN+PL tokens (`pico-t`,
[section 8.10](08-ml-architecture.md#810-one-training-derived-ios-model))
cut tokenizer RAM from `68.7 MiB` to `14.02 MiB` and shrunk the `Q8_0` GGUF
from `774.23 MiB` to `548.95 MiB` without retraining **[verified, M-2026-11-24]**.
Even after R2 replaces `llama_vocab` with read-only `mmap` `.uvocab` v1
(`ENG-03`, removing `llama_vocab`'s heap charge) and slices `lm_head` to
option-code rows (`ENG-04b`), vocabulary size remains a first-class admission
constraint for imported models across platforms because untrimmed embedding
tables (`token_embd.weight`, plus untied `output.weight` when present) still
add hundreds of MiB to artifact file size, bundle/storage footprint, `.uvocab`
streaming compilation (`<= 16 MiB` RAM in-RAM up to `262,144` tokens;
external spill up to `1,048,576` in R5 per
[`uvocab-v1-format.md`](specs/uvocab-v1-format.md#1-file-layout-and-256-byte-header)),
and `mmap` page-in churn (`ru_majflt`) under mobile memory pressure.

- **Platform applicability:**
  - **iOS / iPadOS (`ios-decision`):** offline vocabulary trimming is the
    primary weight-preserving mechanism allowing large-vocab dense models to
    satisfy the `ios-decision` artifact and memory admission criteria of
    [section 36.2](#362-hard-qualification-criteria-unpolar-performance-unpolar-inference-unpolar)
    (and the R5 app-vs-handler parity rule in
    [section 36.4 item 4](#364-open-design-questions-blocking-r5-implementation-byom-01),
    leaving R1's `078p` gate unchanged) without retraining.
  - **Other platforms (`android-decision`, `macos-decision`, `windows-decision`,
    `linux-decision`):** vocabulary-trimmed imported models are **first-class
    and equally admissible on every platform**, not restricted to iOS. On
    Android (`android-decision`, [section 37.3](37-cross-platform-and-browser-limits.md#373-firefox-on-android-companion-app-loopback-security-and-store-limits)),
    trimmed vocabularies keep bundles within mobile storage, Play Asset
    Delivery, and LMK pressure budgets; on desktop profiles (`macos-decision`,
    `windows-decision`, `linux-decision`), trimming lets users fit larger dense
    models under the `858 MiB` (or profile-locked) artifact cap and reduce
    disk and `mmap` page-in footprint for their chosen language set (not
    limited to EN+PL for BYOM).
- **Hard admission invariants for vocabulary size and trimmed imports
  (`StaticAdmissionValidator`, `decisions qualify`, `TOK-02`, `MODEL-03`,
  `MODEL-05`, `BUDGET-04`):**
  1. **Unconditional per-profile vocabulary caps (every import, trimmed or
     not):** per-profile `vocab_size` and compiled `.uvocab` v1 byte caps
     (locked in `BYOM-01`) apply unconditionally to **every** imported model,
     whether or not trim provenance metadata is present (`MODEL-03`). The
     streaming `.uvocab` compiler rejects over-cap token counts and over-cap
     compiled byte sizes before writing over-cap `.uvocab` output.
  2. **Offline only (zero in-app trimming):** vocabulary trimming runs strictly
     offline outside the app. In R5, `BYOM-01` and `BYOM-02` define the
     generalized offline trimming contract and enforcement checks (with the
     late-R1 `071d` script in `github.com/bajor/unpolar-post-training` as the
     reference implementation); R6 card
     [`L0-09`](r2-delivery/tasks/L0-09-first-loop.md) (`local-training derive`,
     [section 8.11](08-ml-architecture.md#811-open-source-training-framework))
     ships and tests the generalized non-basal CLI trimmer. Neither the
     containing app nor any browser extension rewrites GGUF weights on-device
     (`REL-01`, Jetsam safety).
  3. **Exact tensor shape and token-to-weight row identity (`TOK-02` Tier 1 &
     `MODEL-05`):** `vocab_size` across GGUF metadata, `tokenizer.json` (when
     present), and `.uvocab` v1 MUST match `token_embd.weight.shape[0]` — and
     `output.weight.shape[0]` (`lm_head`) whenever input and output embeddings
     are untied — with zero out-of-range token IDs and no mismatched trailing
     rows beyond the explicit `[PAD{id}]` rule in
     [`uvocab-v1-format.md` §3](specs/uvocab-v1-format.md#3-canonical_vocab_sha256-framing-tok-02-tier-2).
     Because equal row counts alone do not prove row order, row-order
     preservation is guaranteed strictly by (a) every conforming offline
     trimmer applying **one shared old-to-new token-ID map** to vocabulary
     metadata, `token_embd.weight`, and untied `output.weight` (note: late-R1
     `071d` tests tied `basal-omni-pico` embeddings only, whereas R6 `L0-09`
     verifies the generalized shared remap on a fixture whose untied
     `output.weight` rows differ from `token_embd.weight`) and (b) direct
     mapped-row tensor comparison against `--parent <gguf>` when the untrimmed
     parent is supplied to `decisions qualify --parent`. In addition,
     `decisions qualify --parent` runs `MODEL-05` exact-piece equivalence as a
     behavioral parity check over fixture prompts (it checks queried tokens,
     not unqueried rows). For standalone parentless third-party imports,
     `TOK-02` Tier 3 checks tokenizer-only token-ID, `PromptFitPort`, and
     standalone byte-fallback conformance (with no model forward pass), while
     `OnDeviceQualificationProbe`'s standalone `MODEL-05` forward-pass probe
     verifies finite normalized option probabilities and `BYOM-01`-defined
     semantic sanity fixtures — catching severely corrupted weights without
     claiming exhaustive proof of parent row identity when no parent is
     present.
  4. **Tokenizer closure and protected tokens (`TOK-02` Tier 1/2):** for BPE
     (`tok-bpe-bytelevel`), every kept merge satisfies `left_id`, `right_id`,
     `merged_id < vocab_size` with a contiguous `0..merge_count` rank bijection
     (equivalent closure rules for `tok-unigram-spm` / `tok-wordpiece` are
     locked in `BYOM-01` if admitted). All required byte / byte-fallback tokens,
     chat-template / control / special tokens, and all 2–5 declarative
     option-code single tokens MUST remain present and consistently remapped
     across GGUF, `tokenizer.json`, `.uvocab` v1 (`canonical_vocab_sha256`),
     and `render_config_sha256`.
  5. **Standalone language-fit checks vs optional parent-relative diagnostics
     (`MODEL-03`, `BUDGET-04`, `TOK-02` Tier 3):**
     - *Standalone (mandatory for every import, no parent required):* the
       manifest MUST declare a non-empty `supported_languages` / scripts list
       (an omitted or empty list is refused so checks cannot pass vacuously);
       every declared language MUST pass `PromptFitPort`
       (`min_post_token_allowance >= 600` inside `n_ctx`) and the
       `BYOM-01`-locked standalone UTF-8 byte-fallback ceiling on the
       `BYOM-01` per-language fixture set (distinct from R1's `071b` Polish
       gates owned once in [section 8.10](08-ml-architecture.md#810-one-training-derived-ios-model)).
     - *Parent-relative (conditional on supplying `--parent <gguf>`):*
       token-inflation ratio against the untrimmed parent and `MODEL-05`
       exact-piece numerical equivalence run in `decisions qualify --parent`
       and project `local-training derive`; when no parent is supplied for a
       standalone third-party import, `decisions qualify` explicitly marks
       parent-relative checks `unavailable: no_parent` rather than passing
       them vacuously.
  6. **Provenance (`MODEL-04` vs BYOM):** project-shipped trimmed releases MUST
     carry `derivation: trim`, `derived_from`, and derivation-record digests
     (`MODEL-04`). Third-party BYOM trimmed models MAY optionally include trim
     provenance metadata (validated when present), while admission never
     requires a producer report (`REQ-USER-MODELS`).

### 36.2.2 Export-tailored vocabulary trimming in R7/R8 personal fine-tuning

**[user requirement, 2026-12-29 UTC; protocol constants finalized in `R7-01`]**
Whereas R1 and R6 public project releases derive `pico-t` via a corpus-free
EN+PL vocabulary subset ([section 8.10](08-ml-architecture.md#810-one-training-derived-ios-model)),
**R7** local personal fine-tuning (`local-training finetune-user`,
[R7-07](r2-delivery/tasks/R7-07-r7-end-to-end-user-finetuning-workflow-and-qualification.md))
and **R8** optional one-time paid automation of the identical pipeline
([R8-02](r2-delivery/tasks/R8-02-r8-headless-containerized-r7-pipeline-parity.md),
`PAID-01`) already operate on the user's exported dataset
(`r6-local-export.schema.json`). Whenever the user targets a platform that
requires or opts into vocabulary trimming — **iOS/iPadOS (`ios-decision`)** or
any other admitted platform needing a smaller vocabulary (such as
**`android-decision`** or a constrained desktop profile `macos-decision`,
`windows-decision`, `linux-decision`) — the pipeline derives that platform's
trimmed vocabulary **tailored to the tokens the user actually needs from their
exported data**:

1. **Scrub-first and training-split-only token selection (zero PII or eval
   leakage):**
   - Whenever `local-training scrub` runs (mandatory in R8 under
     `REQ-PII-REDACTION` / GDPR Art. 5(1)(c), optional defense-in-depth in
     local R7), vocabulary token extraction MUST read **strictly the
     post-`scrub` text**, so redacted third-party personal names, handles,
     emails, phone numbers, and URLs never enter the trimmed vocabulary table
     (gated by seeded pre-`scrub`-PII-into-vocab negative fixtures in
     `MEAS-04` and `PAID-01`).
   - Token selection MUST read **only the training split** of the user's
     exported posts and `active_filters_snapshot` (questions and answer
     choices) — **never** the held-out user evaluation split, **never** the
     calibration split (`R7-01` confirms exact split boundaries), and **never**
     the `MEAS-04` unseen-question EN+PL or HateCheck evaluation suites,
     preventing tokenizer-selection leakage into evaluation (`MEAS-04`).
2. **Priority inclusion + EN+PL-preserving generalization backfill (`R7-01`
   locks constants):**
   - **Mandatory protected tokens:** all required byte / byte-fallback tokens,
     control / chat-template special tokens, and all 2–5 declarative
     option-code single tokens.
   - **User-export priority tokens:** tokens observed in the user's
     training-split exported posts and `active_filters_snapshot`, ranked
     deterministically by training-split frequency/coverage up to the
     `R7-01`-locked user-token ceiling and closed under BPE merges (or the
     admitted tokenizer family's closure rules), preserving the user's own
     languages, domain terms, and filter phrasing as whole tokens.
   - **Generalization backfill (bounded by both `vocab_size` and `.uvocab`
     byte caps):** fill remaining slots within **both** the target profile's
     per-profile `vocab_size` cap **and** compiled `.uvocab` v1 byte cap
     (owned by `BYOM-01`, [section 36.2.1](#3621-vocabulary-size-constraints-and-vocabulary-trimming-ios-and-other-platforms)
     invariant 1) using the base model's general high-rank / balanced subwords
     (closed under merges), explicitly preserving EN+PL `PromptFitPort` and
     `MEAS-04` generalization headroom even when a user's export is
     single-language or non-EN/PL (`R7-01` locks the minimum backfill share).
3. **Shared remap, post-trim calibration refit, and full multi-profile gate
   enforcement (zero relaxed checks):**
   - Rewrites tokenizer metadata, `token_embd.weight`, and untied
     `output.weight` / `lm_head` through **one shared old-to-new token-ID map**
     (`section 36.2.1` invariant 3, `L0-09` generalized `derive`) with zero
     weight training on labels (`REQ-ONE-TRAINING`).
   - **Mandatory post-trim temperature calibration refit:** because vocabulary
     trimming changes tokenization segmentation and shifts probabilities
     ([section 8.10](08-ml-architecture.md#810-one-training-derived-ios-model)),
     every derived trimmed GGUF MUST refit its own temperature calibration file
     against that trimmed GGUF on the non-eval calibration split (never on the
     held-out user eval split or `MEAS-04` suites) **before** `MEAS-04`
     evaluates ECE/Brier.
   - **Per-profile `MEAS-04` baseline & fail-closed all-profile aggregation:**
     every emitted target profile (primary and every export-tailored trimmed
     profile) MUST pass **both** `local-training measure-generalization`
     (`MEAS-04` metric generalization/calibration guard + offline
     `verification_teacher` check, evaluated against its `R7-01`-locked
     profile starting baseline — either the pre-staged starting release tuple
     of that profile such as `pico-t` for `ios-decision`, or a deterministically
     derived corpus-free base-trimmed + calibrated baseline from the pre-staged
     starting primary per [section 8.9](08-ml-architecture.md#89-measurement-against-the-original)
     when no pre-shipped trimmed tuple exists — with all required starting
     tuples pre-staged by `local-training fetch-artifacts` in R7 and sealed in
     the R8 worker image) **and** `decisions qualify` (`TOOL-01`, `MODEL-03`,
     `TOK-02`, `MODEL-05`, `BUDGET-04`, including unconditional
     `vocab_size`/`.uvocab` byte caps, `PromptFitPort`, and accurate non-empty
     `supported_languages`). The report records per-profile `metric_verdict`
     and `teacher_verdict` plus a fail-closed aggregate run verdict: packaging
     refuses unless **every** emitted profile passes both.
4. **Sensitivity, content-free logs, non-inspection, local cleanup, and
   `EPH-01` purge:**
   - Because an export-tailored vocabulary table and intermediate frequency
     tables reflect the user's export content and filter terms, they are
     treated as sensitive (`REQ-SENSITIVE-BY-DEFAULT`, `PRIV-03`).
   - **R7:** runs strictly offline on-machine, cleans up temporary intermediate
     vocabulary-selection/frequency tables locally after derivation completes,
     forbids cloud AI assistants from opening, reading, or printing them or
     trimmed vocabulary dumps (`LCOL-01`, `R7-04`), writes **zero raw
     kept/dropped token strings or frequency tables** to stdout/stderr or logs
     (aggregate counts, `vocab_size`, `canonical_vocab_sha256`, and file paths
     only, enforced under `ATTR-01` and `MEAS-04` stdout-leak checks), is never
     published publicly, and resides in App Group `Sensitive/` once imported.
   - **R8 (`EPH-01`):** intermediate token-frequency and vocabulary-selection
     tables are purged immediately alongside all other job intermediates on
     completion, failure, or GDPR Art. 7(3) mid-run cancellation; the
     delivered personalized bundle stays encrypted in transit and is purged
     upon verified download or short TTL expiry.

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

The following **seven** R5 BYOM-specific areas remain open and constitute the
hard design blocker
[BYOM-01](r2-delivery/tasks/BYOM-01-custom-model-verification-architecture.md)
(mirrored in `github.com/bajor/unpolar-inference/docs/r2-model-requirements.md`)
before any R5 BYOM or Core ML ANE implementation starts (imported site
documents shipped in R1 per [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)):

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
   `ModelExecutor`, [ADR-0075](adr/0075-r2-rust-engine.md)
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
7. **Vocabulary size bounds and generalized offline vocabulary trimming (iOS
   and other platforms) [user requirement, 2026-12-29 UTC].** Unconditional
   per-profile `vocab_size` and compiled `.uvocab` v1 byte caps across
   `ios-decision`, `macos-decision`, and R4-shipped `windows-decision`,
   `linux-decision`, and `android-decision`; generalized offline
   vocabulary-trimming contract (specifying one shared old-to-new token-ID map
   across tokenizer metadata, `token_embd.weight`, and untied `output.weight`
   / `lm_head`, user-chosen target languages beyond EN+PL, BPE merge closure,
   and closure rules for any R5-admitted `tok-unigram-spm` / `tok-wordpiece`
   family; enforced in R5 by `BYOM-02` and delivered as a generalized CLI
   trimmer in R6 `L0-09` `local-training derive`); standalone per-language
   fixture set, non-empty `supported_languages` requirement, standalone
   byte-fallback rejection threshold, standalone `MODEL-05` semantic sanity
   probe fixtures (distinct from `TOK-02` Tier 3 tokenizer-only checks), and
   exact `MODEL-03`/`TOK-02` failure codes for over-cap vocabularies and
   malformed trims (distinct from parent-relative inflation / `MODEL-05`
   exact-piece checks marked `unavailable: no_parent` when no parent is
   supplied); and explicit confirmation that vocabulary trimming remains
   strictly offline outside the app ([section 36.2.1](#3621-vocabulary-size-constraints-and-vocabulary-trimming-ios-and-other-platforms)).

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
