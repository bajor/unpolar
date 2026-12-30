---
type: Specification
status: Proposed
---
# 38. R3 Apple-First Engine Optimization Program (and R4 Vulkan/Android Pass — Open-Source Inference Engines Catalog)

**[user requirement, 2026-12-27 UTC; swapped to R3 Apple-first by [ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md); [ADR-0091](adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md)]**
*(Filename `docs/38-r4-engine-optimization.md` is kept unchanged for link stability per [ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md).)*

This chapter is the single home for **Release R3** — an entire Apple-first
release dedicated exclusively to **systematic, measurement-driven optimization
of the project's modular Rust inference engine (`github.com/bajor/unpolar-inference`)**
grounded in the techniques cataloged in
[`github.com/bajor/open-source-inference-engines`](https://github.com/bajor/open-source-inference-engines)
(published catalog view for unpolar:
<https://bajor.github.io/open-source-inference-engines/unpolar/>) — plus the
downstream **R4 Vulkan & Android `arm64` CPU optimization pass**
([`R4-05`](r2-delivery/tasks/R4-05-r4-windows-linux-vulkan-and-android-arm64-optimizations.md)).

R3 runs **immediately after `REL-R2-01`** (producing strong measured Apple
optimization evidence for the mid-2027 milestone) and **before R4** (multi-platform
Chrome & Firefox desktop + Android builds, which inherit R3's already-fast
engine on day one). It is **100% Free & Open Source (Apache-2.0)** and adds
zero multi-platform Chrome/Firefox/Android packaging, zero BYOM, zero Core ML
ANE, zero training, zero data collection, zero
iCloud sync, and zero paid features (`REL-01`; R1 imported site documents
remain preserved untouched). Every R3 implementation card
(`R3-02`..`R3-08`) is blocked behind the Linux supervisor/OSIE prep
(`R3-00a` -> `R3-00b`) and the hard owner catalog & profiling gate
[`R3-01`](r2-delivery/tasks/R3-01-r3-engine-optimization-catalog-and-profiling-gate.md)
([ADR-0094](adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md),
[ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)).

## 38.1 Authoritative source catalog (`open-source-inference-engines`)

**[verified, 2026-12-27 UTC]** At `origin/main` commit `8f4d729` of
`github.com/bajor/open-source-inference-engines`, the machine-validated index
`analyses/unpolar.toml` lists **179 rated techniques** (**26 `high` fit** and
**153 `partial` fit**), each pinned to a specific report heading and full
40-character upstream commit SHAs across **19 analyzed open-source engines**:

- **Reference & mobile/edge engines:** `ggml-org/llama.cpp` (46),
  `pytorch/executorch` (19), `trymirai/uzu` (18), `alibaba/MNN` (17),
  `mlc-ai/mlc-llm` (14), `ikawrakow/ik_llama.cpp` (10),
  `google-ai-edge/LiteRT-LM` (8), `cactus-compute/cactus` (6),
  `UbiquitousLearning/mllm` (5).
- **Local CPU/GPU engines:** `turboderp-org/exllamav3` (8),
  `EricLBuehler/candle-vllm` (5), `OpenNMT/CTranslate2` (4),
  `lucienhuangfu/eLLM` (4), `turboderp-org/exllamav2` (4),
  `foldl/chatllm.cpp` (3), `crabml/crabml` (3), `lucasjinreal/Crane` (2),
  `kkokosa/dotLLM` (2), `Betelgeuse-AI/Betelgeuse` (1).
- **Open queue completed in `R3-00b` before `R3-01` freezes:** at `8f4d729`,
  `analyses/README.md` still has `88` unchecked entries (`[ ]`). Card
  [`R3-00b`](r2-delivery/tasks/R3-00b-r3-osie-pre-triage-and-parallel-analysis-completion.md)
  first pre-triages all `88` entries (skipping excluded JS/WASM browser-only
  targets and thin API/UI wrappers with zero custom runtime) and then runs
  `N = 4` parallel analysis tracks on `linux-opt-host` via `next-ticket-r3` to
  finish every remaining relevant engine (`PowerServe`, `InferLLM`,
  `quant.cpp`, `TinyChatEngine`, `MLX Swift LM`, `ANEMLL`, `SIE`, `mistral.rs`,
  `FastLLM`, `torchchat`, `PMetal`, `Z-Ant`, etc.) and update
  `analyses/unpolar.toml` before `R3-01` filters strictly for `unpolar`.

**R3 vs R4 platform filtering rule [user requirement, 2026-12-28 UTC, ADR-0095]:**
- **R3 authoritative verification targets (Apple Mac + iPad ONLY):**
  - **`iOS / iPadOS` (`ios-decision`, ARM64 CPU on `floor-mobile` `iPad Air M3`)** —
    tightest memory (`124 MiB` cap / `< 115 MiB` real-load gate `078p`) and
    prefill latency envelope;
  - **`macOS Apple Silicon` (`macos-decision` Metal + `macos-cpu-ref` on `floor-mac` `Mac16,12`)** —
    serving Safari XPC in R3 and inherited by R4 macOS Chrome & Firefox `unpolar-host`.
  - **Development & screening host:** `linux-opt-host` (`x86_64-unknown-linux-gnu`)
    screens portable CPU/GDN/memory/threadpool candidates in parallel and proves
    clean Linux compilation, tests, `MODEL-05` parity, and `MOD-01` crate
    isolation (zero Apple-only leakage into shared crates, parameterized
    `Alignment::Page16K` / `Page4K`). **Zero Windows or Android variants are
    built or tested in R3.**
- **Deferred to R4 (`R4-05`) after R4 adds desktop & Android builds:**
  - **`Windows 11 x64` & `Linux x86_64` Vulkan (`coopmat`, pipeline cache)** —
    screened on `linux-opt-host` RTX 2060 and verified on no-dGPU iGPU
    `floor-windows` / `floor-linux`;
  - **`Android arm64` CPU (`16 KiB` pages, when admitted by `R4-01`)** —
    optimized and verified on owned `floor-android`.
- **Excluded backends & later releases:**
  - **Excluded ([ADR-0089](adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md), [ADR-0093](adr/0093-r3-add-firefox-desktop-and-android-companion.md)):**
    `Hexagon` NPU, Adreno `OpenCL`, Android host-pointer OpenCL, and
    in-browser `WebGPU`/`WASM` paths (`llama.cpp T62/T63/T65`, `MNN T20`,
    `crabml T14`, `MLC LLM T54`, `LiteRT-LM T17`).
  - **Deferred releases:** Core ML / ANE (`ANE-01`, R5) and dedicated NVIDIA
    CUDA / HIP / ROCm / SYCL (`ENG-R6-01`, R6).

## 38.1.1 R3 North Star, ranked 4-pillar priority order, and `open-source-inference-engines` filter playbook

**[design choice, 2026-12-29 UTC]** R3 does **not** chase generic LLM
decode benchmarks. Every R3 investment serves one exact workload profile:
**batch-1 short prefill (`150–600` tokens, EN and PL) + `0` generated tokens
(1 readout step on `2..5` option rows) through `qwen35`'s 24 layers (`18`
Gated DeltaNet + `6` GQA Attention) with read-only `mmap` `Q8_0` weights**,
bounded by **`< 115 MiB` `078p` CPU-only on `floor-mobile` (`iPad Air M3`)**
and **`<= 730 MiB` Metal on `floor-mac` (`Mac16,12`)**, driven strictly by
dev-only `--features dev-telemetry` `PhaseTimingsUs` profiles (zero user
telemetry in shipped builds per `BUILD-01`).

### Ranked 4-pillar R3 focus order (Amdahl priority above R2 `O12a`–`O12d`)

R3 builds directly on top of what R2 already landed (`ENG-03` `.uvocab` `mmap`,
`ENG-04b` `PrefillGraph` without `lm_head` + 2–5 row sliced `lm_head`,
persistent `ggml_threadpool_t`, and `O12a`–`O12d`) in strict bottleneck order:

```text
Priority  Pillar & Card   Primary Target & Expected Bottleneck Wall
--------  --------------  ------------------------------------------------------
#1 (MAX)  Pillar 1: R3-02 CPU Q8_0 GEMM without 25.6 MiB F32 BLAS scratch:
                          panel/slice dequant, on-the-fly tile repack (iqk),
                          direct int8 SDOT/i8mm/SME + runtime ISA (M1+),
                          reinvesting freed RAM into n_ubatch=128 under 078p.
#2        Pillar 2: R3-03 18-layer Gated DeltaNet CPU prefill (75% of layers!):
                          (a) zero-drift 2-pass / register-resident F32 state
                          (cuts 4 -> 2 passes over 64 KiB/head), (b) chunked
                          WY/UT crossover on 64..600 tok EN+PL, (c) NEON conv1d
                          + gate/up/norm fusions, (d) tiled CPU FlashAttention.
#3        Pillar 3: R3-06 macOS Metal (3 & 9 questions + cold shader load):
                          Metal GDN + SSM_CONV+SiLU fusions, async command
                          buffers / commitAndContinue, binary shader archive,
                          simdgroup Q8_0 GEMM + FP32 accumulation parity guard.
#4        Pillar 4: R3-04 Zero-drift RAM first (memset #32043, view-parent
                  + R3-05 #34030, 1-question n_seq_max=1) BEFORE risky KV/FP16
                          GDN compression; P-core-only threadpool + isb pause
                          against M5 300s iPad / 2,100s Mac sustained thermal.
```

### What to hunt for vs. immediately reject in `open-source-inference-engines` (`R3-00b` & `R3-01` filter)

When triaging the `88` unchecked repositories in `analyses/README.md`
(`R3-00b`) and freezing `analyses/unpolar.toml` (`R3-01`), apply this exact
decision filter so analysis and trial capacity stays concentrated on
techniques that can actually move `unpolar`:

| Disposition | Concrete technical patterns | Concrete targets in the `88`-item OSIE queue (`8f4d729`) |
|---|---|---|
| **HUNT (Tier A — highest signal for R3 Apple CPU/Metal)** | (1) ARM64 CPU `Q8_0`/`int8` GEMM without copying weights to heap (`SDOT`, `i8mm`, `SME`/`SME2`, KleidiAI, *on-the-fly tile repacking*, *panel/slice dequant*); (2) Gated DeltaNet / linear-attention / SSM / Mamba CPU & Metal prefill (2-pass state, register-resident state, chunked WY/UT, streaming `conv1d`); (3) Apple Metal short-prefill kernels (*simdgroup* `Q8_0`, async command buffers, shader precompilation/archives, FP32 accum); (4) Apple P-core threadpool (`QoS`, `isb` spin/pause), zero-init arena reuse (`< 115 MiB`), selective `mmap` prefetch | **CPU GEMM / low-RAM edge:** `PowerServe`, `InferLLM`, `quant.cpp`, `TinyChatEngine`, `MACE`, `Tengine`, `Paddle-Lite`, `FastLLM`, `OnnxStream`, `PicoLM`, `Z-Ant`, `dabnn`, `CosmoEdge`, `TinyEngine`; **GDN / Metal / Rust:** `mistral.rs`, `MLX LM`, `MLX Swift LM`, `PMetal`, `lithos-metal`, `vllm-metal`, `torchchat`, `SIE`, `xInfer` |
| **TAG FOR LATER RELEASE (do not spend R3 trials)** | Vulkan `coopmat`/pipeline cache & Android `arm64` CPU -> tag **`R4-05`**; Core ML / ANE (`MLState`) -> tag **`R5 ANE-01`**; CUDA / TensorRT -> tag **`R6 ENG-R6-01`** | `ANEMLL` (tag R5 `ANE-01`), `NVIDIA/TensorRT-Edge-LLM` (tag R6), Vulkan/Android-only commits in `MACE`/`Tengine`/`Paddle-Lite` (tag R4 `R4-05`) |
| **REJECT IMMEDIATELY (noise for `unpolar`'s workload)** | (1) **Autoregressive decode-only** techniques (speculative decoding, Medusa/Eagle, continuous batching, multi-tenant PagedAttention, 32k+ KV eviction H2O/SnapKV — `unpolar` generates `0` tokens!); (2) **MoE** (`ADR-0082`, dense-only); (3) **1–3 bit / BitNet / double-quant** that slow down CPU or breach `MODEL-05 <= 0.01`; (4) **Full heap weight repacking** (`CPU_REPACK` breaching `124 MiB`); (5) **Pure JS/WASM/WebGPU** browser engines and **thin HTTP/UI/FFI wrappers** around `llama.cpp`/`MLX`/`ExecuTorch` with zero original engine optimization commits (verified by repo inspection per `R3-00b`) | Browser-only (`BrowserAI`, `Paddle.js`, `TensorFlow.js`, `Transformers.js`, `Web-RWKV`, `WebDNN`, `WebLLM`, `wllama`), 1-bit MCU (`BitNetMCU`), thin API/UI/RN/Swift wrappers once repo inspection confirms zero custom runtime commits (`mlx-openai-server`, `mlx-omni-server`, `mlx-engine`, `MLX-Serve`, `oMLX`, `vllm-mlx`, `vMLX`, `Swama`, `SwiftLM`, `LLM.swift`, `llama.rn`, `react-native-executorch`, `react-native-fast-tflite`, `TabbyAPI`, `Shimmy`, `NobodyWho`, `AFM`, `Ollaya`, `Laya-*`) |

## 38.2 R3 workstream taxonomy, Linux-vs-Mac host split, and mapping to backlog cards

Every R3 optimization card explicitly declares its **`execution_host`**
(`linux-opt-host` vs `floor-mac`) and **`required_devices`**, verified by
blocking gate **`DEV-REACH-01`** ([`device-reachability.example.yaml`](specs/device-reachability.example.yaml))
before dispatching any ticket or running any trial:

| Card | Trail | Host (`DEV-REACH-01`) | Workstream & scope | Representative catalog techniques (`open-source-inference-engines` `8f4d729`+) | Primary metrics targeted |
|---|---|---|---|---|---|
| [`R3-00a`](r2-delivery/tasks/R3-00a-r3-linux-multitrack-supervisor-and-host-provisioning.md) | `R3-CORE` | `linux-opt-host` | **Linux multi-track supervisor (`next-ticket-r3`) & host provisioning** | Local Linux equivalent of `next-ticket-r1`, `sccache`, `DEV-REACH-01`, `tools/check_rulesets.py`, `bench-lock` (with sibling compile pause), `formal-lock = 2` (`MemoryMax=10G`), `vulkan-lock = 1`, `frontier-merge-lock = 1`, Linear sync + commit/push/merge onto `opt/linux-frontier` | Parallel throughput, zero bench contention |
| [`R3-00b`](r2-delivery/tasks/R3-00b-r3-osie-pre-triage-and-parallel-analysis-completion.md) | `R3-CORE` | `linux-opt-host` | **OSIE pre-triage & `N = 4` parallel analysis completion** (`open-source-inference-engines`) | Pre-triage `88` unchecked entries (skip thin wrappers & JS/WASM browser-only), analyze all remaining relevant engines in `4` parallel worktrees, update `analyses/unpolar.toml` with 40-char SHAs | Complete verified candidate pool |
| [`R3-01`](r2-delivery/tasks/R3-01-r3-engine-optimization-catalog-and-profiling-gate.md) | `R3-CORE` | `floor-mac` (+ `floor-mobile`, `linux-opt-host`) | **Catalog freeze, `unpolar` filtering, post-R2 Apple profiling & `OPT-01` gate** (owner gate) | Full `analyses/unpolar.toml` audit (`R3-00b` SHA), strict `unpolar`-chance filter (R3 Apple/portable CPU vs R4 Vulkan/Android queue), atomic `OPT-R3-<nnn>` trial queue with disjoint crate tags (`N = 3`), post-R2 Apple `PhaseTimingsUs` + `linux-opt-host` screening baseline, `ggml.patches[]` policy | Baseline M1–M6, predicted gain ranking |
| [`R3-02`](r2-delivery/tasks/R3-02-r3-cpu-quantized-gemm-panel-dequant-and-isa-dispatch.md) | `R3-CORE` | `linux-opt-host` (screen) -> `R3-07b` | **CPU Quantized GEMM, panel dequantization & runtime ISA dispatch** | Panel/sliced dequantization (`ExLlamaV2 T5`, `ExLlamaV3 T6`); direct int8 Q8_0×Q8_0 / dynamic activation quantization (`llama.cpp T1/T13/T14/T16`, `MNN T1`, `ExecuTorch T2`, `LiteRT-LM T21`); on-the-fly tile repacking & `iqk_mul_mat` (`ik_llama.cpp T1/T3/T36`); runtime ISA dispatch (`Cactus T17`, `MNN T7`); read-only `MAP_SHARED` packed weight cache (`MNN T16`, `ExecuTorch T14`, `LiteRT-LM T7`) | M1 (prefill ms), M2 (removing `25.6 MiB` F32 scratch), M3 (`<= 0.01`) |
| [`R3-03`](r2-delivery/tasks/R3-03-r3-gated-deltanet-prefill-and-cpu-operator-fusions.md) | `R3-CORE` | `linux-opt-host` (screen) -> `R3-07b` | **18-layer Gated DeltaNet CPU prefill & operator fusions** | Two-pass & register-resident fused GDN recurrence (`ik_llama.cpp T11`, `MNN T10`, `mllm T7`, `uzu T20`, `CTranslate2 T29`); chunked WY/UT & FLA GDN prefill (`ChatLLM.cpp T2`, `Crane T2`, `ExecuTorch T9`, `uzu T5`, `ExLlamaV3 T15`, `llama.cpp T43`); streaming `conv1d` & GDN/norm/residual/FFN fusions (`ExLlamaV3 T17/T18`, `uzu T21/T47`, `candle-vllm T16/T29`, `MLC LLM T16/T17`, `ik_llama.cpp T8`, `llama.cpp T21/T45/T47/T48`); tiled CPU FlashAttention (`llama.cpp T33`, `ik_llama.cpp T6`, `MNN T8`) | M1 (prefill + per-question ms across 18 GDN + 6 attn layers), M6 op share |
| [`R3-04`](r2-delivery/tasks/R3-04-r3-memory-footprint-zero-init-kv-and-state-compression.md) | `R3-CORE` | `linux-opt-host` (screen) -> `R3-07b` | **Memory footprint, zero-init elimination, compressed KV/GDN state & Static Arena** | Zero-init (`memset`) elimination on graph metadata, KV & scratch + in-place view reuse (`llama.cpp T6` #34030, `T11` #32043, `crabml T5`, `LiteRT-LM T19`, `uzu T42/T17`, `ExecuTorch T17/T29`); `n_outputs_max = 1` & tight logit reservation (`llama.cpp T8`, `ExecuTorch T8`, `Cactus T10`, `MLC LLM T6/T8`, `uzu T18`, `LiteRT-LM T31`); drift-bounded KV quantization & FP16 GDN/conv state (`MNN T9/T11`, `ChatLLM.cpp T5/T7`, `ExLlamaV3 T10/T16`, `ExLlamaV2 T11`, `Betelgeuse T13`, `ik_llama.cpp T13`, `dotLLM T14`, `ExecuTorch T23`, `uzu T13`, `MLC LLM T19`); 1-question `n_seq_max = 1` / partial snapshot trade-off (`llama.cpp T44`, `MLC LLM T30`, `LiteRT-LM T11`) | M2 (`phys_footprint`, `cap_headroom_mib`, `TCB-01`), M3 (`<= 0.01`), M1 (`n_ubatch` headroom) |
| [`R3-05`](r2-delivery/tasks/R3-05-r3-threadpool-pcore-prefix-reuse-and-cold-start-prefetch.md) | `R3-CORE` | `linux-opt-host` (screen) -> `R3-07b` | **Threadpool P-core scheduling, 37-token prefix reuse & cold-start prefetch/warmup** | Persistent P-core-only threadpool, spin/pause power saving, grain threshold & `userInteractive` QoS (`CTranslate2 T8`, `llama.cpp T17` #32378, `ExecuTorch T10/T11`, `MLC LLM T27`); 37-token system prefix reuse (`SystemPrefix3Slot` on desktop & headroom-gated mobile study: `llama.cpp T34`, `CTranslate2 T17`, `ExLlamaV2 T9`, `ExLlamaV3 T19`, `candle-vllm T18`, `Cactus T15/T16`, `uzu T24`, `MLC LLM T60`); selective `madvise(MADV_WILLNEED)` / `F_RDADVISE`, startup warmup & artifact cache (`llama.cpp T5/T12`, `ExecuTorch T13/T31`, `LiteRT-LM T5`) | M1 (cold + warm item ms), M5 (battery/thermal), `cold_to_warm_ratio`, `ru_majflt` |
| [`R3-06`](r2-delivery/tasks/R3-06-r3-macos-metal-gdn-fusions-and-command-pipelining.md) | `R3-BACKENDS` | `floor-mac` (Mac-only) | **macOS Apple Metal backend optimizations** (`macos-decision`) | Fused/chunked GDN & `SSM_CONV+SiLU` on Metal (`llama.cpp T46/T53/T58`, `MNN T19`, `uzu T5/T22`, `Crane T2`); async command buffers / `commitAndContinue`, concurrent dispatches & shader pipeline precompilation at load (`llama.cpp T50/T51/T52/T56`, `ExecuTorch T41`); Metal Q8_0 GEMM, Split-K & causal-triangle FlashAttention skipping (`MNN T17/T18`, `uzu T6/T33`); FP32 accumulation guarding `0.01` parity vs `macos-cpu-ref` (`MLC LLM T52`) | M1 (3- and 9-question Mac ms), `model_load_cold_ms`, `wired_memory_delta_mib`, M3 |
| [`R3-07b`](r2-delivery/tasks/R3-07b-r3-apple-perf13-frontier-promotion-and-three-repo-docs.md) | `R3-CORE` | `floor-mac` (+ `floor-mobile` iPad) | **Authoritative Apple (`Mac` + `iPad`) physical `PERF-13` promotion, bisect & 3-repo docs** (owner gate) | Local physical qualification of `opt/linux-frontier` + `R3-06` Metal on `floor-mobile` (`iPad Air M3` + `078p` `< 115 MiB`) and `floor-mac` (`Mac16,12`), automated `git bisect` for Apple regressions, `promote/r3-<YYYY-MM-DD> -> main` merge, 3-repo doc parity (zero Windows/Android variants in R3) | Full M1–M6 on Apple Mac + iPad, `TCB-01`, `078p` `< 115 MiB` |
| [`R3-08`](r2-delivery/tasks/R3-08-r3-engine-optimization-release-signoff-and-r4-unlock.md) | `R3-CORE` | `floor-mac` (+ `floor-mobile` iPad) | **R3 Apple release sign-off (performance report) & R4 unlock** (owner gate) | Integrated Apple engine cutover in `unpolar`, full Mac + iPad `PERF-13` + `OPT-01` + `DEV-REACH-01` audit, adopted/rejected ledger + `R1->R2->R3` trajectory on `unpolar-performance`, owner release sign-off, R4 unlock | Full M1–M6 across Apple floor devices |
| *(R4)* [`R4-05`](r2-delivery/tasks/R4-05-r4-windows-linux-vulkan-and-android-arm64-optimizations.md) | `R4-PLAT` | `linux-opt-host` + R4 floor devices | **Windows 11 & Linux Vulkan (`coopmat`, pipeline cache) + Android `arm64` CPU optimization pass** | Persistent Vulkan pipeline cache, push constants, timeline semaphores, `coopmat1`/`coopmat2` (`llama.cpp T59/T60`, `ExecuTorch T47`, `uzu T59`, `crabml T15`, `MNN T21`) + Android `arm64` CPU pass (`16 KiB` pages), promoted via `promote/r4-<YYYY-MM-DD> -> main` | M1 (Windows/Linux iGPU & Android ms), cold first-item ms, M2 RSS, M3 (`<= 0.01`) |

```text
Legend: --> must finish before; [L] linux-opt-host; [M] floor-mac.

[REL-R2-01] + [RULESET-R2-01] + [DEV-REACH-R2-01] (R2 closed)
   |
   v
[L R3-00a] (Linux supervisor next-ticket-r3 & Ryzen 2600X / RTX 2060 locks)
   |
   v
[L R3-00b] (OSIE pre-triage & N=4 parallel completion of relevant engines)
   |
   v
[M R3-01] (HARD R3 CATALOG & PROFILING GATE, owner_gate: true)
   |
   +--> [L R3-02] CPU GEMM, panel dequant & ISA dispatch  \
   +--> [L R3-03] 18-layer Gated DeltaNet CPU prefill     | N=3 Linux tracks
   +--> [L R3-04] Memory footprint, zero-init, KV/GDN    | -> opt/linux-frontier
   +--> [L R3-05] P-core threadpool, prefix & prefetch   / (bench-lock = 1)
   +--> [M R3-06] macOS Metal GDN & command pipelining (local floor-mac only)
   |
   +------------------------------------------------------+
                                                          v
                                            [M R3-07b] (Apple Mac + iPad ONLY
                                                        PERF-13 + TCB-01 + 078p
                                                        promote/r3-* -> main,
                                                        bisect & 3-repo docs)
                                                          |
                                                          v
                                            [M R3-08] (Apple sign-off,
                                                      report and owner gate)
                                                          |
                                                          v
                                           [R4: Chrome/Firefox + Android +
                                                R4-05 Vulkan/Android opt]
```

## 38.3 Discipline, invariants, and blocking gate `OPT-01`

R3 (and R4 `R4-05`) inherits every experiment rule of
[section 34.4](34-inference-optimization.md#344-rules-for-every-experiment) and
adds release-level enforcement via blocking gate **`OPT-01`**
([section 20.3](20-enforcement.md#203-gate-catalog)), paired with
**`OPT-GUARD-01`** and **`DEV-REACH-01`**:

1. **Host & device preflight before every trial (`DEV-REACH-01`):** every
   ticket verifies `execution_host` match (`linux-opt-host` vs `floor-mac`) and
   physical device availability (`floor-mobile` `iPad Air M3` reachable from
   `floor-mac` for Apple promotion) BEFORE starting work.
2. **Traceability to catalog evidence (`REQ-ENGINE-OPT-CATALOG`):** every
   candidate experiment in `R3-02`..`R3-06` (and R4 `R4-05`) cites its exact
   entry in `github.com/bajor/open-source-inference-engines`
   (`analyses/unpolar.toml` engine, technique heading `T<n>`, and upstream
   commit SHAs) or a dated analysis record committed there before measurement.
3. **One change and pre-run prediction:** each optimization PR isolates one
   technique (or one tightly coupled kernel pair), commits and pushes its
   predicted M1, M2, and M3 delta (plus M5 where energy/thermal is targeted,
   and the refutation criterion) in `perf/trials/<trial-id>.yaml` before
   measuring, demonstrates a qualifying improvement in M1, M2, or M5 beyond
   noise threshold, and compares against the frozen post-R2 baseline and the
   last adopted R3 state.
4. **Zero regressions on any active platform or language (`PERF-13`):** an
   optimization that accelerates one platform or language (`en`) while
   regressing another (`pl`, `ios-decision`, `macos-decision`, `macos-cpu-ref`
   in R3; plus `windows-decision`, `linux-decision`, `android-decision` in R4)
   is rejected or scoped cleanly via declarative profile flags in
   `engine-build-config.yaml` (`BUILD-01` + `POL-01`).
5. **Hard correctness, memory, and modularity boundaries:**
   - **Numerical drift & same-model classification parity (`MODEL-05`, `CLASS-01`):**
     `<= 0.01` max probability delta and `<= 1e-2` centered option-logit delta
     against the immutable frozen `llama.cpp b12110` reference (never chaining
     drift across steps), plus blocking `CLASS-01` (`cargo xtask
     verify-classification` / `verify-engine-classification`,
     [ADR-0096](adr/0096-r2-r3-formal-engine-classification-parity-verification.md))
     proving exact post-NFC `.uvocab` v1 tokenization, non-degenerate finite
     sanity + `100%` accuracy on reference-admitted EN+PL probes
     (`bench/fixtures/class-probes-pl-en.jsonl`), per-model (`basal-omni-pico`,
     `pico-t`) and per-language (`overall`, `en`, `pl`) `0` `FilterGate.covers`
     flips outside the `0.01` threshold band (`<= 0.5%` raw same-device) and
     ground-truth non-inferiority (`0` additional outside-band errors,
     `Delta Accuracy >= -0.01`, `Delta F1 >= -0.01`, `Delta Brier <= +0.005`,
     `Delta ECE <= 0.005`), 1/3/9-question `seq_copy` parity, and sequential
     order invariance (with Tier 2 running `--mode fast-canary` and Tier 4
     running full `--mode linux-screening` / `--mode full-models`).
   - **Static Arena & TCB (`TCB-01`, `FORM-02`):** `0 B` Rust heap allocation
     and bounded native `libmalloc` delta during `eval_item`, verified under
     `Kani`, `Miri`, `cargo-fuzz`, and split `ASan`/`UBSan`/`TSan`; read-only
     `mmap` weights remain intact (any offline-packed weight cache must stay
     read-only `MAP_SHARED` outside `phys_footprint` and fail-safe to stock
     GGUF).
   - **Crate isolation & architectural portability (`MOD-01`):** `cargo xtask
     check-modularity` and `x86_64-unknown-linux-gnu` compile/test parity must
     remain green; optimizations may never leak Apple/Metal symbols into
     `unpolar-core`, `unpolar-arena`, `unpolar-tokenizer`,
     `unpolar-ggml-runtime`, or `unpolar-ffi`, and `Alignment::Page16K` /
     `Page4K` stay parameterized (zero Windows/Android target testing in R3).
   - **Licensing & patch governance (`LIC-01`, `POL-01`, `BUILD-01`):** any
     ported code must be MIT/Apache-2.0/BSD-compatible (`LIC-01`); `ggml`
     patches stay in `POL-01`-protected `ggml.patches[]` with mandatory
     `verify_test`. Raising `max_active_patches` or admitting scoped kernel
     implementations requires an explicit owner ADR in `R3-01`.
6. **Rejected techniques keep their records:** every tested technique from the
   catalog that produces no qualifying gain (within noise threshold) or breaks
   a limit keeps its dated measurement record under
   `docs/measurements/rejected/` and appears in the R3 summary on
   `github.com/bajor/unpolar-performance` so the same dead ends are never
   re-attempted.

## 38.4 Linux multi-track optimization server & track sizing (`linux-opt-host`)

**[user requirement, 2026-12-27 UTC; [ADR-0094](adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md), [ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)]**
R3 parallel OSIE analysis (`R3-00b`) and CPU/GDN/memory/threadpool screening
runs (`R3-02`..`R3-05`, plus R4 `R4-05` Vulkan screening) execute locally on
the owner's dedicated Linux screening server (`linux-opt-host`,
`role: screening_host_never_deciding` — distinct from R4's no-dGPU
`floor-linux` laptop in section 37, with zero self-hosted GitHub Actions
runners per [ADR-0092](adr/0092-local-only-device-testing-and-withdraw-self-hosted-runners.md)),
controlled by the local Linux supervisor `next-ticket-r3` (`R3-00a`, Linux
counterpart of macOS `next-ticket-r1`) under
[`opt-trial-guard.example.yaml`](specs/opt-trial-guard.example.yaml) and
[`device-reachability.example.yaml`](specs/device-reachability.example.yaml):

| Hardware component | Specification | Engineering constraint for parallelism |
|---|---|---|
| CPU | AMD Ryzen 5 2600X (`6C / 12T`, Zen+, `2 × 3`-core CCX, AVX2/FMA, `16 MiB` L3) | Cap `CARGO_BUILD_JOBS=3` (`2` while formal active); pin CPU benchmarks dynamically via sysfs `thread_siblings_list` (with single-CCX option) under exclusive `bench-lock` |
| Motherboard | MSI B450 Tomahawk (`MS-7C02`) | PCIe 3.0 x4 NVMe + AM4 single-socket |
| RAM | `32 GiB` DDR4-2666 (`4 × 8 GiB`, `~30.5 GiB` usable) | Reserve `~4 GiB` OS/supervisor; `formal-lock = 2` with `MemoryMax=10G` cgroup (verified via `RULESET-R2-01` / `R3-00a --doctor`) + `>= 10 GiB` free-RAM admission check; DDR4-2666 bandwidth is the CPU GEMM/GDN bottleneck -> cooperatively pause sibling compile jobs during benchmarks (never `SIGSTOP`ing active `Kani`/`TSan`) |
| GPU | NVIDIA RTX 2060 (`6 GiB` VRAM, Turing TU106, Vulkan 1.3 `coopmat1`) | Exclusive `vulkan-lock = 1`, `< 4.5 GiB` VRAM cap (`basal-omni-pico Q8_0 < 1 GiB`) for R4 `R4-05` Vulkan screening; CUDA stays in R6 `ENG-R6-01` |
| Storage | Crucial P3 Plus `4 TB` NVMe | Ample room for `4`+ isolated `git worktree`s + cloned OSIE repos; share `sccache` + `CARGO_HOME` to minimize QLC writes |

Workload-aware track concurrency (strict lock order `frontier-merge-lock ->
formal-lock -> bench-lock -> vulkan-lock`):
- **`R3-00b` (OSIE analysis, `execution_host: linux-opt-host`):** **`N = 4`**
  concurrent agent tracks (`~1–1.5 GiB` RAM/track, LLM I/O bound) in `4`
  isolated worktrees of `open-source-inference-engines`, serialized by
  `git-merge-lock = 1`.
- **`R3-02`..`R3-05` (R3 optimization trials, `execution_host: linux-opt-host`):**
  **`N = 3`** steady-state concurrent tracks (disjoint crate ownership),
  automatically stepping down to **`N = 2`** if available RAM `< 8 GiB` or swap
  `> 1 GiB`; heavy `Kani`/`TSan`/`ASan` bounded by `formal-lock = 2`
  (`MemoryMax=10G` per slot + `>= 10 GiB` free-RAM admission); all benchmarks
  strictly serialized behind exclusive `bench-lock = 1` (cooperatively pausing
  sibling compile jobs + `±5%` thermal canary). Rejected trial records are
  archived append-only under `docs/measurements/rejected/` on
  `opt/linux-frontier` (or `opt/rejected-trials`) before worktree cleanup.
- **`R3-06` (Metal) & `R3-07b` (Apple Mac + iPad promotion, `execution_host: floor-mac`):**
  `R3-06` Metal branches (`opt/metal-*`) run locally on `floor-mac` (`DEV-REACH-01`
  verifying `floor-mac == reachable_local`) and join promotion directly in
  `R3-07b`; `R3-07b` qualifies strictly on local physical `floor-mac` +
  `floor-mobile` (`iPad Air M3`) under `DEV-REACH-01` + `tools/device-lock`
  (`N = 1` per device; zero Windows/Android testing in R3).

## 38.5 Two-stage frontier promotion (`opt/linux-frontier -> main`) and 3-repo documentation

1. **Stage 1 (`opt/linux-frontier`, `execution_host: linux-opt-host`):**
   passing Linux-screened trials (`OPT-GUARD-01` Tiers 1–4 green, Pareto
   improvement beyond noise band on Linux CPU, zero Linux EN/PL regressions,
   `MODEL-05` + `CLASS-01` (`--mode fast-canary` in Tier 2, `--mode linux-screening` in Tier 4 against frozen `perf/parity-ref-b12110-linux-x86_64.jsonl`) + `MOD-01` + `FORM-01` + `FORM-02` green) are auto-merged by
   `next-ticket-r3` onto `opt/linux-frontier` under `frontier-merge-lock = 1`
   (rebasing and re-verifying if another track moved `opt/linux-frontier`
   first) with Linear sync + git push (triggering CI on `opt/**`).
2. **Stage 2 — R3 Apple promotion (`R3-07b` on `promote/r3-<YYYY-MM-DD>` -> `main`, `execution_host: floor-mac`):**
   `opt/linux-frontier` (together with `R3-06` Metal branches) is promoted on a
   dedicated owner promotion branch `promote/r3-<YYYY-MM-DD>` (outside `opt/*`
   so any owner-approved `POL-01` profile-scoping flag in
   `engine-build-config.yaml` is permitted) to `unpolar-inference` `main`
   strictly after `DEV-REACH-01` confirms `floor-mac` + `floor-mobile` (`iPad
   Air M3`) are reachable and authoritative local physical `PERF-13` + `TCB-01`
   + `078p` (`< 115 MiB` real-load) + `MODEL-05` + `CLASS-01` (`--mode full-models` on `floor-mac` and `floor-mobile`) + `FORM-01` + `FORM-02` pass
   on **Mac + iPad only**. Any win from the Ryzen 2600X Linux screening server
   that regresses `ios-decision`, `macos-decision`, `macos-cpu-ref`, `078p`, or
   either language (`pl` vs `en`) is isolated by automated `git bisect` into an
   owner-approved `engine-build-config.yaml` profile flag or dropped with a
   dated rejection record. (In **R4**, `R4-05` uses the identical mechanism on
   `promote/r4-<YYYY-MM-DD>` across `floor-windows`, `floor-linux`,
   `floor-android`, and Apple.)
3. **Mandatory 3-repo documentation for every merged optimization:**
   - `github.com/bajor/unpolar-inference`: dated record in `docs/measurements/`,
     `HIST-01` entry, regenerated `HIST-02` SVG charts, and `ARCH-SYNC-01` when
     topology/kernels change;
   - `github.com/bajor/unpolar-architecture`: updated adopted/rejected catalog
     status in this chapter and any changed limits/ADRs;
   - `github.com/bajor/unpolar-performance`: refreshed limits, `raporty.html`,
     `postep.html`, and `silnik-r2.html` via `refresh-limits` +
     `bro-visual-review` (`make build && make check`, pushed to `main`).
