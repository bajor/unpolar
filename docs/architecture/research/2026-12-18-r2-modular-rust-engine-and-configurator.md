---
type: Research Note
status: Verified
date: 2026-12-18 UTC
---
# R2 modular Rust inference core, pluggable backend adapters, independent tokenizer, and iOS memory overhead

**[design choice, 2026-12-18 UTC; measured/verified where tagged]**
Technical evaluation of an R2 modular architecture for `github.com/bajor/unpolar-inference`
where a single shared Rust core orchestrates compile-time-selectable compute
backend adapters (`CPU/Accelerate`, `Metal`, `CUDA`, `Core ML/ANE`) and
independent tokenizer engines with deterministic model-tokenizer verification
and a declarative build configurator producing per-target libraries/binaries.

R1 is unaffected ([ADR-0055](../adr/0055-inference-only-until-dss-2027.md)):
until the June 2027 talk, R1 ships Swift 6 `DecisionKit` over `llama.cpp b12110`
XCFrameworks with bundled `basal` defaults only.

## 1. Decision summary

1. **Adopt in R2 ([ADR-0074](../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md)):**
   shared Rust core + **pluggable backend adapter crates** (wrapping battle-tested
   backends such as `ggml-cpu`, `ggml-metal`, `ggml-cuda`, `coreml-ane`, plus an
   optional `custom-pico` crate only if Gate G1 `O09` adopts Branch B) +
   **independent, compile-time-selectable tokenizer engines** with **Single Vocab
   Ownership** + **3-tier deterministic model-tokenizer compatibility checks** +
   **declarative build configurator (`cargo xtask`)** with post-build linkage checks.
2. **Reject for R2:** writing custom GPU/CPU kernels from scratch for arbitrary
   R2 BYOM models. That conflicts directly with
   [ADR-0071](../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)
   (arbitrary non-basal models across architectures and quantizations) and bypasses
   Gate G1 ([section 34.6](../34-inference-optimization.md#346-gate-g1-patch-llamacpp-or-write-an-engine)).
3. **Hard hardware constraint restated:** on iOS/iPadOS `SafariWebExtensionHandler`,
   linking `Metal.framework` adds `70.6–72.5 MiB` even at `n_gpu_layers = 0`
   **[measured, [M-2026-11-24](../measurements/2026-11-24-decision-runtime-spike/index.md)]**
   against the enforced `180.00 MiB` Jetsam limit and `124 MiB` project cap
   ([ADR-0072](../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)).
   Therefore `ios-decision` remains strictly Metal-free (`ggml-cpu-accelerate`,
   and optionally `coreml-ane` in R2 `ANE-01`), `macos-decision` uses `Metal` in
   the persistent XPC service, and non-Apple targets (`windows-cuda`, `linux-cuda`)
   use `CUDA` or `CPU`.

## 2. Evaluation of Rust inference approaches against unpolar constraints

| Approach | Kernel strategy | Fits iOS `.appex` (`124 MiB` / App Review 2.5.2)? | Fits R2 BYOM (`ADR-0071`)? | Verdict |
|---|---|---|---|---|
| **Burn + CubeCL** | `#[cube]` JIT-compiled to MSL/PTX/SPIR-V at runtime | **No** — runtime JIT, compilation cache RAM, and cold-start overhead conflict with `124 MiB` cap and App Review 2.5.2 **[verified]** | Partial | Rejected |
| **Custom Rust engine + custom kernels from scratch** | Hand-written NEON/MSL/PTX kernels per architecture & quant | Potentially lean for 1 fixed model **[assumption]** | **No** — re-implementing Qwen3.5 Gated DeltaNet, Llama, Gemma, Phi across Q8_0/Q5_K_M/Q4_K_M on CPU+Metal+CUDA blocks R2 BYOM/COL/DTI | Rejected for R2 (single-model custom backend remains gated by `O09`) |
| **Candle / Crane / crabml** | Rust tensor core + native CUDA/Metal kernel crates | **Unqualified** — prior engine analysis found `candle-vllm` lacks CPU Gated DeltaNet kernels and `Crane`'s CPU path is unmeasured on iOS `.appex` **[verified, `open-source-inference-engines`]** | Partial | Inspiration for workspace layout, not drop-in replacement |
| **Shared Rust core + pluggable backend adapters** | Rust workspace (`unpolar-core`, `unpolar-tokenizer`, `unpolar-admission`, `unpolar-ffi`) calling isolated backend crates (`backend-ggml-cpu`, `backend-ggml-metal`, `backend-ggml-cuda`, `backend-coreml-ane`, optional `backend-custom-pico`) | **Yes** — compile-time Cargo features exclude Metal/CUDA from iOS `.appex`, verified post-build (`BUILD-01`, `PERF-08`), gated by `ENG-01` physical spike **[design choice]** | **Yes** — inherits full `ggml` GGUF architecture/quant coverage while enabling Core ML/ANE and CUDA targets | **Selected (`ADR-0074`)** |

## 3. Rust memory overhead in iOS Safari Web Extension (`180 MiB` Jetsam / `124 MiB` cap)

Active mobile floor headroom is narrow **[measured, [M-2026-12-09](../measurements/2026-12-09-review-measurements/index.md), [section 29.4](../29-device-performance.md#294-memory-ledger-and-weight-mapping)]**:
- Real `SafariWebExtensionHandler` peak on `floor-ipad` (`iPad Air M3`, `pico-t`,
  `u64`, `GGML_BLAS=ON`): `107.89 MiB` (`+ 2.0 MiB` result-cache estimate =
  `109.89 MiB`; `cap_headroom_mib = 14.11 MiB` vs `124 MiB` cap;
  `jetsam_headroom_mib = 72.11 MiB` vs `180.00 MiB` Jetsam limit).
- Steady engine ledger anchored to optional `floor-iphone`: `113.66 MiB`
  (`+ 2.0 MiB` = `115.66 MiB`; `cap_headroom_mib = 8.34 MiB`), of which
  `llama.cpp`'s in-RAM vocabulary is `14.02 MiB` (`pico-t` 40k tokens).

### 3.1 Why Rust itself is NOT excessive overhead

1. **Zero GC / VM / ARC runtime:** Rust compiles to native ARM64 machine code
   with compile-time ownership and no background runtime thread or ARC metadata
   tables **[verified]**.
2. **Clean `__TEXT` does not count toward `phys_footprint`:** XNU excludes clean
   file-backed pages from `phys_footprint`
   **[verified, [xnu `task.c`](https://github.com/apple-oss-distributions/xnu/blob/main/osfmk/kern/task.c), [M-2026-11-11](../measurements/2026-11-11-extension-model-load/index.md)]**.
   A size-optimized Rust `staticlib` (`opt-level = "s"`, `lto = true`,
   `codegen-units = 1`, `strip = true`) adds `~0.5–3 MiB` of clean binary code
   (negligible vs `548.95 MiB` `pico-t` weights) and `< 0.5–1.5 MiB` baseline
   dirty `__DATA`/heap **[assumption — qualified in `ENG-01`]**.
3. **Shared system allocator:** On iOS, `std::alloc::System` delegates directly
   to Apple's `libmalloc`, sharing zones with Swift and C++ without a second heap
   manager **[verified]**.
4. **Small FFI payloads:** Per-post inputs are capped at `2,400 B` UTF-8 plus
   `<= 300`-char question and 2–5 float outputs (`< 16 KiB`), while model weights
   and vocabulary remain read-only `mmap` with zero copying across FFI.

### 3.2 Real traps that WOULD break iOS `124 MiB` if left unguarded

| Trap | Mechanism | Estimated dirty RAM impact | Mandatory mitigation (`ADR-0074`, `TOK-02`, `ENG-01`) |
|---|---|---|---|
| **Double vocabulary in RAM** | Loading an external Rust tokenizer (`5–15 MiB`) while `llama.cpp` also allocates `llama_vocab` (`14.02 MiB` for `pico-t`) | `+5 to +15 MiB` steady (exhausts `8.34–14.11 MiB` headroom) | **Single Vocab Ownership (`TOK-02`):** when Rust tokenizer is active, backend MUST NOT allocate a second vocabulary (`skip_vocab` / shared `mmap` binary index). Target: net RAM savings vs `llama_vocab`'s duplicated `token_to_id`/`id_to_token` tables |
| **Transient load peaks & server crates** | Default `hf-tokenizers` (`rayon` thread pool + `onig`/`fancy-regex`) or `serde_json::Value` DOM parsing (`3x–5x` JSON file size in peak RAM) | `+10 to +40 MiB` transient peak (breaks `ledger_phys_footprint_peak` / Jetsam) | **iOS embedded Rust profile (`ENG-01`):** forbid `tokio`, `rayon`, and full JSON DOM for vocabularies on `ios-decision`; use pre-validated flat binary `mmap` index or streaming parse inside a dropped arena |
| **Second global allocator** | Linking `jemalloc` or `mimalloc` beside Apple `libmalloc` + `ggml` | Retained dirty pages + post-free fragmentation risking `<= 20 MiB` unload gate | Enforce `#[global_allocator] static GLOBAL: std::alloc::System = std::alloc::System;` |
| **Unwinding / OOM `SIGABRT`** | Rust OOM or uncaught panic across `extern "C"` aborts the `.appex`, violating fail-open | Stability failure | `#![deny(clippy::unwrap_used, clippy::expect_used, clippy::panic)]`, `try_reserve` on user-bounded allocations, typed error codes across FFI |

### 3.3 Mandatory physical spike gate (`ENG-01`)

Before full Rust core migration on iOS, `ENG-01` links the minimal Rust
`staticlib` + `unpolar-tokenizer` into the real `SafariWebExtensionHandler` on
`floor-ipad` (`iPad Air M3`) under the section 29.8 protocol. Acceptance requires:
- `delta_peak_mib <= +2.0 MiB` before `llama_vocab` deduplication (and net
  `<= 0 MiB` delta once Single Vocab Ownership skips `llama_vocab`),
- total peak strictly `<= 124 MiB` (`< 115 MiB` real-load gate),
- clean unload `<= 20 MiB` post-free (`5.70 MiB` baseline),
- zero `SIGABRT` on seeded invalid/oversized FFI inputs.

## 4. Independent tokenizer and 3-tier deterministic compatibility verification (`TOK-02`)

```text
Legend: --> validation/data flow; [ ] fail-closed deterministic check.

Build configurator (engine-build-config.yaml)
  compile-time tokenizer engines: [bpe-bytelevel | unigram-spm | wordpiece]
         |
         v
Model bundle (GGUF / Safetensors / Core ML + tokenizer data + manifest)
         |
         +--> [Tier 1: Structural & tensor check] (build + static load, 0 RAM)
         |      algorithm & pre-tokenizer match (e.g. gpt2/qwen2)
         |      vocab_size <= embed_tokens.shape[0] & max_id < embed_rows
         |      special/chat tokens + 2..5 option codes map to single IDs
         |
         +--> [Tier 2: Canonical crypto binding] (build + static load)
         |      SHA-256(algo, pre, tokens, merges/scores, specials)
         |      matches GGUF embedded vocab (bit-exact) or pinned manifest
         |
         +--> [Tier 3: Golden vector + semantic probe] (qualify + on-device)
                TOK-01 EN/PL/NFD/diacritics exact token IDs
                + 1..3 fixture forward passes (catches wrong same-size vocab)
```

Separating **compile-time tokenizer engines** (selected in the configurator so
minimal builds omit unused algorithms) from **runtime vocabulary data** (carried
by each R2 BYOM bundle and verified across all three tiers) lets the exact same
Rust tokenizer serve `PromptFitPort` (UI), `decisions qualify` (CLI), `ggml`
backends, and `ANE-01` (`Core ML`), while deterministically rejecting mismatched
tokenizers — including the subtle case where two different tokenizers share the
same `vocab_size` on raw `safetensors` weights (caught by Tier 2 manifest binding
and Tier 3 semantic probe).

## 5. Declarative build configurator and post-build linkage checks (`BUILD-01`)

Each target artifact is defined declaratively in `engine-build-config.yaml`
([example](../specs/engine-build-config.example.yaml)) and built by
`cargo xtask build --config <profile>`:

1. **Pre-compile config validation (fail-fast):** rejects illegal target/backend
   combinations (`ios-decision` + `Metal` or `CUDA`), validates Rust embedded
   profile rules (`System` allocator, forbidden crates on iOS), checks Single
   Vocab Ownership flags, and runs Tier 1–2 tokenizer compatibility checks when
   a profile pins a default model.
2. **Isolated compilation:** invokes `cargo build --release --no-default-features`
   with only the enabled backend adapter and tokenizer engine features for the
   target triple.
3. **Target packaging:** emits `XCFramework` + thin Swift `DecisionKit` wrapper
   on Apple (`macos-26` CI runner), `.dll`/`.lib`/`.h` + CLI on Windows CUDA
   (`windows-latest` CI runner), and `.so`/`.a`/`.h` + CLI on Linux CUDA
   (`ubuntu-latest` CI runner). Because `nvcc` cannot run on macOS and
   `xcodebuild` cannot run on Windows/Linux, one configurator drives a
   multi-OS GitHub Actions matrix.
4. **Post-build linkage audit (`BUILD-01` + `PERF-08`):** inspects every output
   slice with `nm`/`otool -L` (Apple), `dumpbin /dependents` (Windows), or `ldd`/`nm`
   (Linux) against `forbidden_links`, then emits a digest-bound `build-envelope.json`.
