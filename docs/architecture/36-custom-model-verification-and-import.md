---
type: Architecture View
status: Draft — R2 Pre-Implementation Blocker (BYOM-01)
---
# 36. Custom model verification and import (R2 BYOM)

**[user requirement, 2026-12-11 UTC; design choice where marked]**
**Hard R2 pre-implementation blocker:** this document defines the high-level
architecture, qualification criteria and open design work for plugging
**arbitrary non-basal models** into `unpolar` in R2
([ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).
It is intentionally incomplete at the detailed-protocol level and **must be
finished and approved by the owner in
[BYOM-01](r2-delivery/tasks/BYOM-01-custom-model-verification-architecture.md)
before any R2 implementation card begins**.

R1 is unaffected ([ADR-0055](adr/0055-inference-only-until-dss-2027.md)): until
the June 2027 talk, R1 runs only its bundled `basal` defaults
(`basal-omni-pico` on macOS, `pico-t` on iOS/iPadOS) and has no model import.

## 36.1 Goal and platform independence

In R2, `unpolar` becomes an open on-device filtering tool: any user can import
a custom or third-party model — not limited to `basal` or basal-derived
lineage — independently for **iOS/iPadOS** (`ios-decision`) and **macOS**
(`macos-decision`), without payment, a project account or developer approval
(`REQ-USER-MODELS`).

Admission is governed jointly by **three authorities** whose constraints an
imported model must satisfy simultaneously — and **the inference engine itself
(`github.com/bajor/unpolar-inference`) must be adapted in R2** to execute
compliant non-basal models while also determining which architectures,
quantizations, tensor operators and prompt/readout contracts can run:

| Authority | What it determines for custom models | Canonical home |
|---|---|---|
| **`unpolar-performance`** (platform & hardware budgets) | Floor-device kernel memory caps (`<= 124 MiB` iOS / `<= 730 MiB` macOS XPC service; `< 115 MiB` iOS real-load gate, [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)), artifact file caps (`<= 572 MiB` / `<= 858 MiB`), p95 latency (`<= 5,000 ms`), cold load (`< 15,000 ms`), post-free fragmentation (`<= 20 MiB` `[design choice]`), and measured device baselines | [`unpolar-performance`](https://bajor.github.io/unpolar-performance/), [section 29](29-device-performance.md) |
| **`unpolar-inference`** (inference engine capabilities & ABI) | Engine-determined model requirements: compiled `llama.cpp` GGUF architectures and GGML tensor operators, allowed quantizations compatible with read-only `mmap` (`use_extra_bufts = false`, zero `CPU_REPACK`, zero `mlock`), backend envelopes (`GGML_METAL=OFF` + Accelerate BLAS on iOS/iPadOS; `GGML_METAL=ON` on macOS), single-sequence `llama_decode` KV-cache & context limits, generalized `DecisionEngine` / `DecisionContract` / `ModelAdmission` adapter beyond `BasalRuntime` format-2, `decisions qualify` CLI and on-device qualification probe | `github.com/bajor/unpolar-inference` (`docs/r2-model-requirements.md` and `contract/`), [section 30](30-inference-placement.md) |
| **`unpolar`** (app, Safari extension, privacy & App Review) | App Group / Safari extension boundaries, zero-executable-code App Review 2.5.2 enforcement, provenance tiers (*Project-signed* vs *User-imported*), atomic `ModelTuple` swap and rollback, filter `PromptFitPort` UX and fail-open governor behavior | `github.com/bajor/unpolar`, [section 32](32-secure-training-model-delivery.md), [section 35](35-deterministic-inference.md) |

A candidate that violates any hard criterion from any of the three authorities
is refused with a concrete, user-readable reason and never replaces the active
working tuple (`REQ-MODEL-ATOMIC`).

## 36.2 Hard qualification criteria (`unpolar-performance`, `unpolar-inference`, `unpolar`)

Every imported model (whether `basal`-derived or another architecture) must
satisfy seven constraint classes before a device may activate it:

| # | Criterion class | iOS / iPadOS (`ios-decision`) | macOS (`macos-decision`) | Authoritative source / gate |
|---|---|---|---|---|
| 1 | **Handler / service peak memory (Jetsam / dirty footprint, MiB)** | `peak_handler_footprint_mib <= 124 MiB` (`68.9%` of measured `180.00 MiB` kernel Jetsam limit **[verified, M-2026-11-11]**; ~31% margin **[design choice, ADR-0023, ADR-0072]** protects sampling lag and untested admitted devices such as iPhone 15 Pro and M1/M2 iPads; `< 115 MiB` real-load gate `078p`). Total dirty memory (vocabulary in RAM + KV cache + recurrent/SSM state + compute buffer + BLAS scratch + allocator overhead + `2.0 MiB` `result-cache` + handler) must fit, leaving governor headroom (`os_proc_available_memory() >= 34 MiB` cache threshold / `>= 20 MiB` unload threshold **[design choice, 29.9 / ADR-0064 / ADR-0072]**) | `peak_service_footprint_mib <= 730 MiB` enforced on the persistent macOS XPC service (`73%` of reported `1,000.00 MiB` limit **[verified, M-2026-11-11, ADR-0072]**); Metal wired pages / residency set bounded so admitted 8 GB Macs stay healthy **[design choice, M-2026-12-09]** | [29.3](29-device-performance.md#293-budgets-and-hard-caps), [decision-profiles](specs/decision-profiles.example.yaml), `PERF-01`, `PERF-03`, `PERF-11` |
| 2 | **Artifact file size and read-only weight mapping (`mmap`)** | Artifact bytes `<= 572 MiB` (`599,785,472 B`). Weights must load via read-only `mmap` (`LLAMA_LOAD_MODE_MMAP`) with `mlock` **forbidden** and CPU weight repacking **forbidden** (`use_extra_bufts = false`, no `CPU_REPACK` heap copy, which raised `pico-t` post-load footprint to `562.7 MiB` vs `16.8 MiB` without repacking in M-2026-11-26 and copied `761.88 MiB` on Mac in M-2026-11-11 **[verified]**) | Artifact bytes `<= 858 MiB` (`899,678,208 B`). Same read-only `mmap`, no `mlock`, no `CPU_REPACK` rule, and no-copy Metal host buffers **[verified]** | [29.3](29-device-performance.md#293-budgets-and-hard-caps), [30.2](30-inference-placement.md#302-shared-design), `MODEL-01/02/03`, `PERF-08` |
| 3 | **Runtime envelope and App Review 2.5.2 sandbox safety** | Must run on an already-reviewed runtime bundled inside the app (`llama.cpp` built with `GGML_METAL=OFF` + Apple Accelerate BLAS; linking Metal in `.appex` adds `70.6–72.5 MiB` even at `n_gpu_layers = 0` **[verified, M-2026-11-24]**). **Zero executable code** in imported bundles (no scripts, `.dylib`, `.metallib`, custom operators or runtime downloads; App Review 2.5.2 / 2.4.5). Supporting additional bundled runtimes (e.g., Core ML / ANE `MLState` in R2 [`ANE-01`](r2-delivery/tasks/ANE-01-coreml-ane-mlstate-backend.md)) requires explicit design and qualification in `BYOM-01` | Bundled runtime (`llama.cpp` with `GGML_METAL=ON` in the persistent XPC service, verified against CPU reference). Zero executable code in imported bundles. `sequences_per_decode = 1`, `n_outputs_max >= n_seq_max`, bounded `n_ubatch` **[verified]** | [30.2](30-inference-placement.md#302-shared-design), [32.1](32-secure-training-model-delivery.md#321-apple-constraints-and-evidence), `PERF-08` |
| 4 | **Context (`n_ctx`), state window and tokenizer** | Context rule: `rendered template + filter + prefill <= n_ctx - 600` (`min_post_token_allowance >= 600` active-tokenizer tokens; R1 envelope uses `n_ctx = 1,024`) so the model holds the model-independent state window (`storage_char_limit: 1,200` chars / `item_text_byte_cap: 2,400 B` UTF-8) plus a user filter (`<= 300`-char question, 2–5 answers `<= 60` chars each) without shortening posts or questions for speed (`REQ-RUNTIME-PROMPTS`). Vocabulary RAM cost (~`0.28 KB/token` in `llama.cpp`; full 248k vocabs cost `~68.7 MiB` **[verified, M-2026-11-24]**) must stay inside the `124 MiB` cap | Same context rule (`rendered template + filter + prefill <= n_ctx - 600`; R1 envelope uses `n_ctx = 2,048`), same state window and `PromptFitPort` check with consistent bundled tokenizer (`TOK-01`). Supported scripts/languages declared explicitly in manifest and surfaced in UI | [30.5](30-inference-placement.md#305-filters-at-inference), [budgets](specs/budgets.example.yaml), `BUDGET-04`, `DEC-02`, `TOK-01` |
| 5 | **Decision semantics, numerical validity and calibration** | No free-text generation and no baked-in questions or category heads (`DEC-02`). Model must satisfy a **declarative decision contract** (`basal-format-2` or a generalized declarative prompt + option-probability readout adapter specified in `BYOM-01`) returning a finite probability distribution over 2–5 answers summing to `1.0` (zero `NaN`/`Inf`, valid softmax; `MODEL-05`) so threshold/dim-selection changes still reuse cached probabilities without re-running inference. Optional temperature calibration file (when absent: `T = 1.0` with an explicit *Uncalibrated* UI badge) | Same declarative decision contract, numerical checks and calibration rules so `FilterGate` policy remains identical across platforms | [8.3](08-ml-architecture.md#83-filters-and-the-cover-decision), [8.5](08-ml-architecture.md#85-device-checks), [30.4](30-inference-placement.md#decision-contract-and-user-imported-models), `DEC-01`, `DEC-02`, `MODEL-05` |
| 6 | **Latency budget, cold load, state reuse and governor** | Per-item latency budget `<= 5,000 ms` p95 at up to 3 questions ([ADR-0057](adr/0057-five-seconds-per-post.md), [ADR-0066](adr/0066-three-ios-nine-macos-questions.md)), cold load `< load_warmup_timeout_ms` (`15,000 ms`), declared state-reuse capability (`sequence_copy` / KV prefix reuse / none, accounting for full cost), clean context unload (`<= 20 MB` post-free fragmentation gate **[design choice, ADR-0064 / 29.4]** vs `5.70 MiB` / `5.98 MB` baseline **[verified, M-2026-12-09]**) and full compliance with governor thermal/low-power pause and fail-open rules | Per-item latency budget `<= 5,000 ms` p95 at up to 9 questions, cold load `< 15,000 ms` (accounting for first-run Metal shader compile), clean unload and fail-open governor behavior | [29.9](29-device-performance.md#299-runtime-governor), [budgets](specs/budgets.example.yaml), `PERF-02`, `PERF-10` |
| 7 | **Determinism (R2), integrity, trust and atomic rollback** | Same-device repeatability check aligned with [section 35](35-deterministic-inference.md) (`DEC-03`, or explicit determinism status reported during qualification). SHA-256 manifest verification, bounded archive extraction (anti-traversal, anti-zip-bomb), explicit provenance tier (*Project-signed* vs *User-imported unverified*), iOS `CompleteFileProtection`, atomic `ModelTuple` swap and automatic fallback/rollback on failure (`REQ-MODEL-ATOMIC`) | Same integrity, archive, provenance, atomic activation and per-platform independence (importing a Mac model never alters or breaks iOS, and vice versa) | [32](32-secure-training-model-delivery.md), [35](35-deterministic-inference.md), `MODEL-03`, `MODEL-06`, `SEC-02`, `DEC-03` |

## 36.3 High-level 4-layer verification and import system

**[design choice — draft architecture to be finalized in `BYOM-01`]**

```text
Legend: --> artifact flow; [ ] fail-closed verification stage.

(1) Offline CLI (optional for model authors, macOS/Linux)
    [decisions qualify <bundle>]
      checks format, size, zero-exec, tokenizer, prompt/option contract,
      numerical fixtures, estimated memory ledger (never replaces on-device)
            |
            v  (file picker / AirDrop / iCloud Drive / HTTPS)
(2) Static pre-load admission (in app, zero weight allocation)
    [StaticAdmissionValidator]
      SHA-256 & archive bounds -> file cap (572/858 MiB) -> profile & flags
      (mmap, no mlock/repack) -> declarative decision schema & single-token
      option codes -> PromptFitPort check -> provenance tier classification
            |
            v
(3) Isolated on-device qualification probe (before touching active tuple)
    [OnDeviceQualificationProbe]  (writes probe_in_progress marker first)
      mmap load & context init -> measure kernel ledger_phys_footprint_peak
      (<= 124/730 MiB + governor headroom) -> fixture numerical & NaN check ->
      load time (< 15 s) & 1-post + N-question latency -> repeatability
      check (DTI) -> unload & verify clean memory release (<= 20 MB)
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
   the next launch sees the marker, permanently rejects that candidate for
   exceeding device memory, and leaves the active working model untouched
   **[design choice]**.
3. **Strict separation of provenance tiers.** Project-signed releases retain
   Ed25519 signature verification (`MODEL-06`). User-imported external models
   do not require a project signature, but require explicit user confirmation
   and carry a persistent *User-imported* badge (and *Uncalibrated* when no
   calibration file is supplied).

## 36.4 Open design questions blocking R2 implementation (`BYOM-01`)

The following seven areas are **not yet specified** and constitute the hard
design blocker [BYOM-01](r2-delivery/tasks/BYOM-01-custom-model-verification-architecture.md)
(mirrored in `github.com/bajor/unpolar-inference/docs/r2-model-requirements.md`)
before any R2 implementation starts:

1. **Generalized declarative decision contract (non-basal prompt & readout
   adapter).** How a manifest declares chat template, system framing,
   prompt-injection neutralization, option-code tokens (2 to 5 choices) and
   probability extraction for arbitrary instruction/base GGUF models (e.g.,
   Qwen, Llama, Gemma, Phi) without executable code and without free-text
   generation.
2. **Admitted runtime scope in R2.** Whether R2 ships BYOM strictly on the
   bundled `llama.cpp` GGUF runtime (supporting every architecture compiled
   into the pinned `llama.cpp` build) or also designs a bundled Core ML
   adapter (for encoder/classifier models such as Julia-1).
3. **On-device latency qualification policy.** Exact threshold split between
   hard rejection (e.g., unable to finish within timeout or worst-case cap)
   and user-acknowledged warning (models slower than `pico`/`pico-t` yet
   operable under the 5 s / configurable timeout budget), plus handling models
   that cannot use `llama_memory_seq_cp` (e.g., pure attention vs hybrid SSM).
4. **iOS probe execution context parity.** How layer (3) accounts for the
   measured memory delta between the containing app (UIKit overhead, ~5.5 MiB
   heavier on iPad M-2026-12-09) and `SafariWebExtensionHandler` so valid
   models near the `124 MiB` cap are neither falsely rejected nor allowed to
   crash Safari.
5. **Existing user filters across tokenizer changes.** Exact UX and domain
   behavior when a user activates an imported model whose tokenizer makes an
   already-saved domain filter exceed `n_ctx` (`PromptFitPort` mismatch) or
   changes language support beyond EN/PL.
6. **Archive format, trust enrollment and partial-determinism reporting.**
   Canonical bundle layout (single `.unpolar-model` archive vs directory
   manifest), maximum decompressed/tensor bounds (`SEC-02`), and whether a
   non-deterministic custom model is hard-rejected or explicitly badged under
   [section 35](35-deterministic-inference.md).
7. **Inference engine adaptation & engine-side model capability matrix
   (`unpolar-inference`).** Exact decoupling of `DecisionEngine` /
   `DecisionContract` / `ModelAdmission` from `BasalRuntime` format-2; the
   machine-readable GGUF architecture, GGML operator and quantization allowlist
   maintained by `unpolar-inference` across `llama.cpp` upgrades (determining
   which models the compiled engine can load without `CPU_REPACK`, `mlock` or
   unsupported ops); the `contract/VERSION` MAJOR bump schema; and how
   `PreparationStamp` supports user-imported models without weakening R1's
   5-field invariant (`MODEL-03`).

## 36.5 Blocker exit criteria (`BYOM-01` acceptance)

`BYOM-01` closes — unblocking R2 implementation — only when:

1. Every open question in section 36.4 has a concrete, owner-approved design
   recorded in this document, mirrored in a versioned schema under
   `docs/specs/`, and finalized in `github.com/bajor/unpolar-inference`
   (`docs/r2-model-requirements.md` and the planned `contract/` v2+ layout).
2. The `unpolar-inference` engine adaptation and `contract/` extension
   (`BYOM-02`) and on-device probe protocol (`BYOM-03`) have unambiguous
   failure codes, engine-capability admission rules, seeded negative test cases
   for all seven criterion classes of section 36.2, and explicit enforcement
   gates in [section 20](20-enforcement.md).
3. No requirement in R1 (`ADR-0055`) is weakened, and `verify_architecture.py`
   plus `verify_performance_sync.py` pass with zero errors.
