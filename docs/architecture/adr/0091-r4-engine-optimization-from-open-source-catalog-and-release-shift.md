---
type: ADR
status: Accepted
amends: "0076 (extends cross-platform PERF-13 qualification across dedicated R4 engine optimization release; CUDA stays in R6 ENG-R6-01), 0081, 0084, 0085 (shifts post-R3 BYOM / ANE / imported-site references to R5 and open model tuning / CUDA to R6 while keeping R1, R2, and R3 unchanged), 0086, 0087, 0088, 0089 (shifts every release after R3 by +1: former R4->R5 BYOM/ANE/imported sites, former R5->R6 open model tuning & CUDA, former R6->R7 opt-in local pair collection/attribution/generalization guard, former R7->R8 sketch optional one-time paid automation; opens new Release R4 dedicated exclusively to systematic optimization of the project's Rust inference engine based on findings curated in github.com/bajor/open-source-inference-engines so release identifiers become {R1, R2, R3, R4, R5, R6, R7, R8}), 0090 (updates basal bundled-default sunset from R4/R5 to R5/R6)"
amended_by: "0093 (adds Android arm64 CPU to the R4 optimization target platforms when Android is admitted by R3-05, while keeping Hexagon, OpenCL, WebGPU, and WASM excluded), 0094 (expands R4 with Linux multi-track supervisor R4-00a, pre-triaged parallel OSIE analysis completion R4-00b, N=3 worktree optimization execution onto opt/linux-frontier, authoritative Apple PERF-13 promotion + bisect R4-07b, and mandatory 3-repo documentation), 0095 (swaps R3 and R4 so Apple-first OSIE engine optimization runs in R3 R3-00a..R3-08 with future cross-platform compatibility checks, while Windows/Linux Vulkan and Android arm64 CPU optimizations execute in R4 R4-05)"
---
# ADR-0091: Open Release R4 for systematic engine optimization from `open-source-inference-engines` and shift all post-R3 releases by +1 (`R4..R7 -> R5..R8`)

## Context

**[user requirement, 2026-12-27 UTC]** After R1 (inference-only Apple + Safari),
R2 (the project's own modular Rust inference engine replacing `llama.cpp`
before the June 2027 Data Science Summit AI Edition talk), and R3 (desktop
Google Chrome limits research and native builds on `Windows 11 x64`, `macOS
Apple Silicon`, and `Linux x86_64`), the product owner decided to dedicate an
entire release — **Release R4** — exclusively to **optimizing the project's
Rust inference engine (`github.com/bajor/unpolar-inference`)** using the
techniques cataloged in the owner's public research repository
[`github.com/bajor/open-source-inference-engines`](https://github.com/bajor/open-source-inference-engines),
and to shift every release after R3 forward by `+1`:

1. **Shift every release after R3 to `R(n+1)`:**
   - Former **R4** (BYOM custom dense model import, Core ML ANE, imported site
     documents, `BYOM-01`..`BYOM-07`, `077`, `FV-04`, `ANE-01`, `080`..`082a`,
     `SITE-R5-01`, `BMB-R5-01`) moves to **R5**.
   - Former **R5** (full `windows-cuda` / `linux-cuda` engine builds
     `ENG-R6-01`, open model tuning on public datasets in
     `unpolar-post-training` `066b`..`078d`, `L0`/`L1`/`L2`/`L5`, and public
     Hugging Face publication `D-01`..`D-03`) moves to **R6**.
   - Former **R6** (opt-in local-only pair collection, user self-export,
     strictly local off-app AI pair-to-question labeling `ATTR-01`, and
     strictly local off-app personal fine-tuning with generalization & local
     teacher verification guard `MEAS-04`) moves to **R7** (`R7-01`..`R7-07`).
   - Former **R7 (sketch)** (optional one-time paid automation of the exact
     same public R7 local personalized fine-tuning pipeline using self-hosted
     local teacher models, `PAID-01`, `EPH-01`) moves to **R8 (sketch)**
     (`R8-01`..`R8-05`).
2. **Dedicate Release R4 strictly to catalog-driven engine optimization across
   all shipped R1–R3 platforms (`iOS/iPadOS` ARM64 CPU, `macOS` Apple Silicon
   Metal/CPU, `Windows 11 x64` CPU/Vulkan, `Linux x86_64` CPU/Vulkan):**
   - **[verified, 2026-12-27 UTC]** At commit `8f4d729` of
     `github.com/bajor/open-source-inference-engines`, `analyses/unpolar.toml`
     contains **179 rated optimization techniques** (`26` rated `high` fit and
     `153` rated `partial` fit) extracted with full commit SHAs from **19
     analyzed open-source inference engines** (`llama.cpp`, `ik_llama.cpp`,
     `MNN`, `mllm`, `ExecuTorch`, `Cactus`, `LiteRT-LM`, `uzu`, `MLC LLM`,
     `Betelgeuse`, `candle-vllm`, `ChatLLM.cpp`, `crabml`, `Crane`,
     `CTranslate2`, `dotLLM`, `eLLM`, `ExLlamaV2`, `ExLlamaV3`), with
     additional queued engines (`PowerServe`, `InferLLM`, `quant.cpp`,
     `TinyChatEngine`, `MLX Swift LM`, `ANEMLL`, `SIE`, `mistral.rs`, and
     others in `analyses/README.md`) still being analyzed.
   - R1's pre-talk optimization cards (`O01`–`O11`, `O13`) and R2's initial
     Rust-engine cutover optimization pass (`O12`, `O14`, `O15`) are
     time-boxed to land R2 before the June 2027 talk, and R3 focuses strictly
     on desktop Chrome limits and native builds (`R3-01`..`R3-05`). Consolidating
     deep cross-platform engine optimization into its own dedicated R4 release
     ensures every adopted optimization is measured across all four shipped
     operating systems (`iOS/iPadOS`, `macOS`, `Windows 11 x64`, `Linux x86_64`)
     under `PERF-13`, `MODEL-05`, `TCB-01`, `MOD-01`, and `FORM-02` before
     BYOM (`R5`) widens the supported model surface.

## Decision

1. **Extend release identifiers to `{R1, R2, R3, R4, R5, R6, R7, R8}` (`REL-01`)
   and shift all post-R3 releases by +1 [user requirement].**
   - **R1** (before DSS June 2027): inference only on Apple + Safari
     (unchanged).
   - **R2** (before DSS June 2027, unblocked from `BYOM-01`, `R3-01`, and
     `R4-01`): own modular Rust engine on Apple + Safari (unchanged;
     `REL-R2-01` unlocks R3).
   - **R3** (after `REL-R2-01`, gated by `R3-01`): desktop Google Chrome
     (`Windows 11 x64`, `macOS Apple Silicon`, `Linux x86_64`) limits research
     and native builds (`R3-01`..`R3-05`, `PLAT-01`; unchanged scope; `R3-05`
     now unlocks **R4**).
   - **R4 (NEW — after `R3-05`, gated by `R4-01`):** **100% Free & Open Source
     (Apache-2.0)** — systematic, measurement-driven optimization of the
     project's Rust inference engine (`github.com/bajor/unpolar-inference`)
     across all shipped R1–R3 platforms based on techniques curated in
     `github.com/bajor/open-source-inference-engines`
     (`R4-01`..`R4-08`, [section 38](../38-r4-engine-optimization.md),
     `REQ-ENGINE-OPT-CATALOG`, gate `OPT-01`). Zero BYOM, zero Core ML ANE,
     zero imported site documents, zero training, zero collection, zero paid
     features, zero iCloud sync, and zero excluded-platform backends
     (Android/Hexagon/OpenCL-Adreno/WebGPU remain excluded; `REL-01`).
   - **R5 (former R4, gated by `BYOM-01` + `R4-08`):** BYOM custom dense model
     import (`BYOM-01`..`BYOM-07`, `077`, `FV-04`), Core ML ANE (`ANE-01`),
     imported site documents (`080`–`082a`, `SITE-R5-01`), and Bombadil Safari
     recheck (`BMB-R5-01`).
   - **R6 (former R5, after R5 ships):** full dedicated `windows-cuda` /
     `linux-cuda` engine builds and RunPod CUDA matrix runs (`ENG-R6-01`),
     plus the project's open model tuning on public datasets in
     `github.com/bajor/unpolar-post-training`
     (`066b`..`078d`, `L0`/`L1`/`L2`/`L5`) and public Hugging Face publication
     (`D-01`..`D-03`).
   - **R7 (former R6, after R6 ships, gated by `R7-01`):** opt-in (`OFF` by
     default) local-only user pair collection, user self-export, strictly local
     off-app AI pair-to-question labeling on pinned local `labeling_teacher`
     (`ATTR-01`), and strictly local off-app personal fine-tuning with
     generalization & local `verification_teacher` guard (`MEAS-04`, zero
     external LLM APIs and zero pipeline uploads; `R7-01`..`R7-07`).
   - **R8 (former R7, sketch, after R7 ships, gated by `R8-01`):** optional
     one-time paid (never subscription) automation of the exact same public R7
     export + personalized fine-tuning pipeline using self-hosted local teacher
     models inside a default-deny egress-restricted ephemeral worker (`PAID-01`,
     `EPH-01`, `R8-01`..`R8-05`).
   - **Permanent invariants unchanged:** all core and **R1–R7** capabilities
     stay permanently 100% free and open source (Apache-2.0) with zero
     billing/upload code and Apple App Privacy `Data Not Collected`; zero
     subscriptions, zero background developer telemetry/collection, zero
     CloudKit/iCloud sync, and zero in-app training in any release (`R1–R8`).
2. **Define requirement `REQ-ENGINE-OPT-CATALOG`, blocking gate `OPT-01`,
   specification chapter [section 38](../38-r4-engine-optimization.md), and
   eight Deferred R4 cards (`R4-01`..`R4-08`).**
   - Define `REQ-ENGINE-OPT-CATALOG` in
     [section 2](../02-product-business-architecture.md#stable-requirement-references).
   - Define blocking gate **`OPT-01`** in
     [section 20](../20-enforcement.md#203-gate-catalog): every optimization
     adopted in R4 must cite its verified `open-source-inference-engines`
     technique entry (and upstream commit SHAs or dated analysis record),
     record a pre-run M1/M2/M3 prediction before measurement, pass `PERF-13`
     (all active `(configuration × language)` rows on owned floor devices with
     zero regressions), `MODEL-05` (`<= 0.01` probability drift against the
     frozen reference), `TCB-01`, `MOD-01`, `BUILD-01`, and `FORM-02` (zero
     loss of crate isolation or Static Arena safety), and archive rejected
     techniques with their measured records.
   - Preserve the `BUILD-01` / `ADR-0075` discipline during R4: prefer clean
     Rust orchestration/graph/allocator/scheduling improvements in
     `unpolar-inference` and upstreamable `POL-01`-protected `ggml.patches[]`
     entries (with mandatory `verify_test`); if `R4-01` determines that
     adopting high-value `open-source-inference-engines` kernel improvements
     (for example two-pass or chunked Gated DeltaNet CPU kernels, panel
     dequantization, or Vulkan pipeline caching) requires raising the
     `max_active_patches: 5` cap or admitting scoped kernel code under
     MIT/Apache-2.0 (`LIC-01`), that decision is recorded explicitly in `R4-01`
     via an owner-approved ADR before any implementation card (`R4-02`..`R4-07`)
     merges such code.
   - Schedule eight Deferred R4 cards in
     [docs/r2-delivery/README.md](../r2-delivery/README.md) across two trails
     (`R4-CORE` and `R4-BACKENDS`):
     - **`R4-01` (HARD R4 DESIGN & CATALOG GATE, `owner_gate: true`, `R4-CORE`):**
       freeze `open-source-inference-engines` candidate catalog, run post-R3
       baseline profiling (`PhaseTimingsUs`, M1–M6) on all owned floor devices,
       deduplicate against R1–R3, lock prioritized R4 experiment matrix,
       patch/kernel policy, and `OPT-01` acceptance rules.
     - **`R4-02` (`unpolar-inference`, `R4-CORE`):** CPU quantized GEMM,
       panel/sliced weight dequantization, runtime ISA dispatch (`dotprod` /
       `i8mm` / AVX2 / AVX-512), and read-only `mmap` packed-weight cache
       studies.
     - **`R4-03` (`unpolar-inference`, `R4-CORE`):** 18-layer Gated DeltaNet
       CPU prefill acceleration (two-pass/register-resident recurrence vs
       WY/UT chunked prefill), streaming `conv1d`, operator fusions
       (`RMSNorm+SiLU+residual`, `gate+up`, attention gate), and tiled CPU
       FlashAttention.
     - **`R4-04` (`unpolar-inference`, `R4-CORE`):** memory footprint and Static
       Arena optimization — zero-init (`memset`) elimination on metadata/KV/
       scratch, `n_outputs_max = 1` / tight logit bounds, in-place view reuse,
       and drift-bounded KV cache / GDN state precision compression.
     - **`R4-05` (`unpolar-inference`, `R4-CORE`):** P-core-only persistent
       threadpool with pause/grain tuning and `userInteractive` QoS,
       37-token system prefix reuse (`SystemPrefix3Slot` / partial snapshots),
       and cold-start `madvise`/`F_RDADVISE` prefetch and warmup.
     - **`R4-06` (`unpolar-inference`, `R4-BACKENDS`):** macOS Apple Metal
       backend optimizations — fused/chunked GDN and `SSM_CONV+SiLU` on Metal,
       `simdgroup` norm-gate, async command buffers / `commitAndContinue`,
       startup shader pipeline precompilation, causal-triangle FlashAttention
       skipping, and FP32 accumulation parity.
     - **`R4-07` (`unpolar-inference`, `R4-BACKENDS`):** Windows 11 x64 and
       Linux x86_64 Vulkan backend optimizations — persistent on-disk pipeline
       cache, push constants, timeline semaphores, host overhead reduction,
       and `coopmat1`/`coopmat2` + W8A8/int8 FlashAttention/GEMM evaluation.
     - **`R4-08` (`unpolar`, `owner_gate: true`, `R4-CORE`):** R4 release
       sign-off, full cross-platform `PERF-13` / `OPT-01` qualification across
       all floor devices, `unpolar-performance` adopted/rejected catalog
       publication, and R5 unlock.

## Consequences

- `R1`, `R2`, and `R3` scopes, tasks, gates, and the June 2027 DSS talk
  milestone remain unchanged (`REL-R2-01` unlocks R3; `R3-05` now unlocks R4).
- Every former R4–R7 release shifts cleanly by +1 (`R5`, `R6`, `R7`, `R8`),
  with release-suffixed card IDs renamed consistently (`BMB-R4-01 -> BMB-R5-01`,
  `SITE-R4-01 -> SITE-R5-01`, `ENG-R5-01 -> ENG-R6-01`,
  `D-03-models-ui-r5-... -> D-03-models-ui-r6-...`,
  `R6-01..R6-07 -> R7-01..R7-07`, `R7-01..R7-05 -> R8-01..R8-05`) and
  `RELEASE_ORDER`, `linear_plan.py`, `verify_architecture.py`,
  `r2-delivery-contract.yaml`, `unpolar-performance`, and Linear updated to
  `{R1, R2, R3, R4, R5, R6, R7, R8}`.
- Historical ADRs (`0001`–`0090`) keep their original historical text and
  filenames; `0076`, `0081`, `0084`, `0085`, `0086`, `0087`, `0088`, `0089`,
  and `0090` receive `amended_by: "0091 ..."` annotations, and
  [section 25.4](../25-roadmap.md#254-releases-after-bootstrap) records how to
  read historical release numbers.
- No R4 implementation card (`R4-02`..`R4-08`) may start before `R3-05` closes
  and `R4-01` is owner-approved; design-only `BYOM-01` (`unpolar-architecture`,
  `depends_on: ["065a"]`) may be drafted/approved early, while **no R5
  implementation card** (`BYOM-02`..`BYOM-07`, `077`, `ANE-01`, `FV-04`,
  `080`..`082a`, `SITE-R5-01`, `BMB-R5-01`) starts before both `R4-08` and
  `BYOM-01` close.

Acceptance: R1, R2, and R3 scopes remain untouched; `{R1, R2, R3, R4, R5, R6,
R7, R8}` is consistent across all living docs, specs, cards, validators,
`unpolar-performance`, and Linear; `verify_architecture.py all`,
`next_ticket.py --check`, unit tests, and `verify_performance_sync.py all` pass
with zero errors.
