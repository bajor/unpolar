---
type: Issue
id: "ENG-04"
trail: ENG
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-02", "FV-02"]
owner_gate: false
status: Deferred
release: R2
---
# ENG-04. GGUF v3 `mmap` loader, `unpolar-ggml-runtime`, Apple backend adapters, threadpool/QoS, and Linux portability check

**[design choice, 2026-12-18 UTC; split & hardened by ADR-0085]** Implements
the GGUF v3 `mmap` weight loader, real Apple backend adapters
(`backend-ggml-cpu` with Accelerate BLAS, `backend-ggml-metal` with embedded
shaders and `@autoreleasepool`) wired into `FV-02`'s `BoundedArenaBackend`,
persistent `ggml_threadpool_t` + Apple Silicon QoS/ISA controls, both
`UnpolarEngine.xcframework` and Metal-free `UnpolarReference.xcframework`, and
the R2 GitHub Actions Apple build + Linux portability check matrix (full
`windows-cuda`/`linux-cuda` builds sit in R6
[ENG-R6-01](ENG-R6-01-windows-and-linux-cuda-full-builds.md); the Qwen3.5
hybrid forward graph and sliced `lm_head` sit in
[ENG-04b](ENG-04b-qwen35-hybrid-graph-and-sliced-lm-head.md);
[ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md),
[ADR-0076](../../adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md),
[ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md),
[ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)).

## Read first

- [ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md),
  [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md), and
  [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
- [Qwen3.5 GGUF contract](../../specs/qwen35-gguf-contract.yaml) and
  [Inference CI example](../../specs/inference-ci.example.yml)
- [ENG-02](ENG-02-rust-core-and-declarative-build-configurator.md),
  [ENG-02a](ENG-02a-rust-type-level-design-and-typestates.md), and
  [FV-02](FV-02-static-arena-verify-plan-zero-alloc-and-ffi-kani.md)
- [ANE-01](ANE-01-coreml-ane-mlstate-backend.md) (R5 whole-model `ModelExecutor` slot)
- [Section 34.6 Gate G1](../../34-inference-optimization.md#346-gate-g1-patch-llamacpp-or-write-an-engine)

## Deliver

1. **Ownership split with `FV-02` & GGUF v3 read-only `mmap` weight loader:**
   `FV-02` owns `verify_arena_layout`, `verify_profile_policy`, and
   `BoundedArenaBackend`; `ENG-04` implements the GGUF v3 `mmap` weight loader
   in `crates/unpolar-ggml-runtime` and wires the real CPU/Metal backend
   adapters into `BoundedArenaBackend`:
   - Strict header/tensor-index validation via `unpolar-admission` before
     mapping weights, validating `FileQuantRecipe` (`Q8_0 | Q5_K_M | Q4_K_M`)
     and per-tensor `QuantFormat` (`F32 | F16 | BF16 | Q8_0 | Q6_K | Q5_K |
     Q4_K`, exact `(block_size, type_size)` per
     [`qwen35-gguf-contract.yaml`](../../specs/qwen35-gguf-contract.yaml)) via
     `QuantFormat::checked_tensor_bytes`.
   - **No whole-file `MADV_WILLNEED` on `ios-decision` & OS-scoped `mmap` seam:**
     isolate `mmap` / `madvise` behind a thin OS-scoped file-mapping module
     (`[design choice]`: `#[cfg(unix)]` in R2, keeping `unpolar-ggml-runtime`
     ready for R4 Windows `CreateFileMappingW`/`MapViewOfFile` and
     `Win32Handle`), forbid whole-file
     `MADV_WILLNEED` during `Warmup` on `ios-decision` (which faults the entire
     weight file into Jetsam-visible memory), and allow only `MADV_SEQUENTIAL`
     or an `O13`-measured bounded prefetch window, with zero `mlock`, zero
     weight copies, and zero `CPU_REPACK`.
   - **Explicit 4-phase `unpolar_engine_create` & pre-allocated graph metadata:**
     implement the 4-phase startup sequence of [`unpolar-ffi-abi.md`](../../specs/unpolar-ffi-abi.md)
     (Phase 1 header admission reading dynamic `block_count` /
     `full_attention_interval` -> Phase 2 dry-run
     `ggml_backend_sched_reserve_size` with `K = graph_context_slots`
     pre-allocated `ggml_context` buffers sized to `64 * block_count` nodes
     (`1536` for 24-layer R2 Qwen3.5) + `mem_buffer != NULL, no_alloc = true`,
     reset via `ggml_reset` -> Phase 3 `verify_plan` with Domain B
     `compute_arena_bytes = sched_reserve_bytes + K * graph_context_meta_bytes`
     -> Phase 4 `BoundArena::try_alloc_once` + `PosixFd`/`MappedSlice`
     validation requiring `offset == 0` or `16 KiB` aligned for Metal no-copy),
     plus `unpolar_engine_diagnostics` and `unpolar_engine_warmup` (atomic
     `CAS(FREE -> LEASED)` / `store(FREE)` leaving arena `Clean`;
     `bit0=metal_shaders` rejected with `INVALID_ARG` on Metal-free profiles,
     `bit1=bounded_prefetch`).
2. Implement `crates/unpolar-ggml-spi` (`GgmlBackendProvider` trait between
   `backend-ggml-*` and `unpolar-ggml-runtime`; neither `backend-ggml-*` nor
   `unpolar-ggml-runtime` may `pub use unpolar_ggml_spi`, and `unpolar-ffi`
   dispatches via a closed enum over concrete `GgmlRuntime<CpuBackend>` /
   `GgmlRuntime<MetalBackend>` types) and mutually independent thin backend
   adapter crates (`MOD-01`, zero cross-backend imports, each verified against
   `unpolar-testkit` with optional feature `ggml-spi` for
   `assert_backend_provider_contract`) selected exclusively via Cargo features
   from `engine-build-config.yaml` (existing kernels only, none of the
   project's own). All `ggml` adapters share **one** `crates/ggml-sys` crate
   pinned **strictly to `b12110`** through `ENG-05`, with `GGML_NATIVE=OFF`,
   `cpu_isa.baseline = armv8.2-a+dotprod`, `runtime_dispatch: []` on Apple
   Silicon R2 (preventing `SIGILL` on M1 while keeping Apple Silicon dotprod
   baseline clean), `POL-01`-tracked `ggml.patches[]` (`<= 5` active patches,
   each carrying a mandatory `verify_test` regression test; `[design choice]`:
   Apple-only patches such as `pthread_set_qos_class_self_np` are guarded with
   `#ifdef __APPLE__` so `crates/ggml-sys` continues to compile on Linux in the
   `ubuntu-latest` `FORM-02` `ASan`/`TSan` CI jobs of
   [`inference-ci.example.yml`](../../specs/inference-ci.example.yml) and stays
   ready for R4 Windows) for Apple Silicon
   QoS (`pthread_set_qos_class_self_np`) and `ggml-alloc.c` capacity retention
   (`n_nodes_cap`/`n_leafs_cap` preventing graph-capacity shrink reallocs),
   plus C++ `try/catch` and ObjC++ `.mm` `@try/@catch (NSException *)` shims
   across `extern "C"`:
   - `crates/backend-ggml-cpu`: thin adapter over `crates/ggml-sys` (`cpu` +
     `accelerate` when `options.blas == apple-accelerate`; plain `cpu` for
     portable fallback — tying `required_links: [Accelerate]` and
     `required_symbols: [ggml_backend_blas_init]` strictly to
     `options.blas == apple-accelerate`), initializing `ggml_backend_blas_init()`
     (when Accelerate is enabled) and `ggml_backend_cpu_init()` wired through
     `ggml_backend_sched` (compute scratch reserved **once** via
     `ggml_backend_sched_reserve` at load and frozen before `eval_item` per
     `FV-02`), owning a persistent `ggml_threadpool_t` per engine configured
     from `contract/profiles.yaml` (`n_threads`, explicit `threadpool_poll`,
     and `threadpool_qos: user_initiated` for `PERF-08` — never leaving `ggml`'s
     battery-draining `poll = 50` default). Verify `ggml_threadpool_params.prio`
     behavior on Apple in `b12110` (adding a `POL-01`-tracked patch to
     `ggml.patches[]` if `b12110` does not set `QOS_CLASS_USER_INITIATED` via
     `pthread_set_qos_class_self_np` on Apple Silicon worker threads), require
     `ggml_threadpool_pause` between Safari `.appex` calls so idle worker
     threads consume zero CPU/battery, and release both BLAS (`~25.6 MiB`
     scratch) and CPU backends cleanly on unload
     (`ios_memory_gate.max_post_free_mib <= 20 MiB`).
   - `crates/backend-ggml-metal`: thin adapter over `crates/ggml-sys` (`metal`
     feature for `macos-decision` XPC service only; `compile_error!` guard if
     targeted at `ios` / `.appex`, plus **`trybuild` compile-fail test #9**
     moved here from `ENG-02a` proving referencing `MetalBackend` fails
     compilation under `--no-default-features --features ios-decision`).
     Mandate `GGML_METAL_EMBED_LIBRARY=ON`, `GGML_METAL_SHADER_DEBUG=OFF`,
     verify `GGML_METAL_EMBED_LIBRARY=ON` shader compilation under the macOS
     App Sandbox / IPC cache directory (falling back to Plan B embedded
     `.metallib` C byte array via `newLibraryWithData:` if sandbox cache writes
     are blocked), verify runtime `has_bfloat` GPU support before dispatching
     BF16 kernels (failing closed or falling back per contract if absent on
     older Apple GPUs), wrap Metal calls in ObjC++ `.mm` `@try/@catch
     (NSException *)` + real `@autoreleasepool` around every Metal `eval_item`,
     enforce `16 KiB` page-rounded slab alignment (and `16 KiB` aligned
     `PosixFd`/`MappedSlice` offsets) for Metal `newBufferWithBytesNoCopy:`
     buffers with non-faulting `BoundArena::drop` teardown (`synchronize ->
     buffer_free -> free slab`), single-shot Metal `ggml_gallocr_reserve` /
     buffer reservation, and carry forward **all 3 possible `069p` verdicts**:
     1. configurable `MTLResidencySet` weight-wiring opt-out (via
        `ggml.patches[]` if `069p` requires it);
     2. optional Plan B precompiled Metal bytecode embedded as a C byte array
        loaded via `newLibraryWithData:` (`0` standalone `.metallib` files);
     3. `MTLCommandBuffer.GPUStartTime` / `GPUEndTime` GPU-time fallback for
        `PERF-08` `MTL0` GPU-execution proof (alongside `cb_eval` placement and
        `wired_memory_delta_mib` reporting).
     Record initial `floor-mac` Metal `native_alloc_stability` bounded-delta
     calibration (iter `10..100..200` on one fixed worst-case prompt, feeding
     `FV-03`/`PERF-R2-02`/`ENG-05` and `formal/hardware-tcb.yaml`).
   - `crates/backend-ggml-cuda`: deferred to **R6** card
     [ENG-R6-01](ENG-R6-01-windows-and-linux-cuda-full-builds.md); the
     `ModelExecutor` trait stays platform-agnostic.
   - Independent non-`ggml` extension slot (zero dependency on `crates/ggml-sys`
     or host `BoundArena`): `crates/backend-coreml-ane` (delivered in R5 by
     `ANE-01`, implementing `unpolar_core::ModelExecutor` directly).
3. Add the R2 GitHub Actions Apple build and Linux portability matrix driven
   by `cargo xtask` (per [`inference-ci.example.yml`](../../specs/inference-ci.example.yml),
   [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md),
   [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)):
   - `macos-26`: builds and verifies `ios-decision` (`ios-arm64`,
     `ios-arm64-simulator`, zero Metal), `macos-decision` (`macos-arm64`, Metal
     embedded), and `macos-cpu-ref` (Metal-free), assembling **both**
     `UnpolarEngine.xcframework` **and** Metal-free
     `UnpolarReference.xcframework` (`macos-cpu-ref`) via
     `cargo xtask assemble-xcframework` (with conditional SwiftPM
     `linkerSettings`).
   - `ubuntu-latest`: runs pure `cargo check --target x86_64-unknown-linux-gnu`
     (and optionally `x86_64-pc-windows-msvc` without CUDA SDK) proving
     `unpolar-core` and `unpolar-admission` stay portable.
   Each built Apple artifact publishes its `build-envelope.json` and passes
   `BUILD-01` (`nm` `required_symbols` + `forbidden_symbols` with Mach-O
   leading-`_` normalization; `otool -L` `required_links` + `forbidden_links`,
   including `Accelerate` + `ggml_backend_blas_init` whenever `options.blas ==
   apple-accelerate`, and `Metal` + `ggml_backend_metal_init` on
   `macos-decision`).

## Verification and acceptance

- Every active R2 Apple profile builds independently from
  `engine-build-config.yaml` (linking `crates/ggml-sys` pinned to `b12110` once
  with zero duplicate `ggml_*` symbols, disjoint from `LlamaRuntime.xcframework`),
  produces both `UnpolarEngine.xcframework` and Metal-free
  `UnpolarReference.xcframework`, passes `BUILD-01` (including `Metal` +
  `ggml_backend_metal_init` on `macos-decision` and zero Metal on
  `ios-decision`/`macos-cpu-ref`), passes `trybuild` test #9 (`MetalBackend`
  compile-fail on `ios-decision`), and passes `cargo check --target
  x86_64-unknown-linux-gnu`.
- `GGML_METAL_EMBED_LIBRARY=ON` (and Plan B `newLibraryWithData:` if selected
  by `069p`) is verified by running `macos-decision` inside a directory
  containing zero standalone `.metallib` / `.metal` files.
- Runtime backend registration and cleanup: `ios-decision` and `macos-cpu-ref`
  register `BLAS` + `CPU` with persistent `ggml_threadpool_t`
  (`threadpool_qos: user_initiated`, tuned `threadpool_poll`,
  `ggml_threadpool_pause` between `.appex` calls), forbid whole-file
  `MADV_WILLNEED` on `ios-decision`, use pre-allocated `ggml_context` +
  dry-run `ggml_backend_sched_reserve_size` before `verify_plan`, and free BLAS
  cleanly on unload (`<= 20 MiB` post-free on iOS); `macos-decision` registers
  `Metal` + `BLAS` + `CPU` with `16 KiB` page-rounded `newBufferWithBytesNoCopy:`
  slab alignment, `synchronize -> buffer_free -> free slab` drop order, `MTL0`
  GPU execution proof (with `GPUStartTime`/`GPUEndTime` fallback), and real
  `@autoreleasepool`.
- `ASan` + `UBSan` + `TSan` pass over `ggml-sys` + C++ shims +
  `unpolar-ggml-runtime` + `unpolar-ffi` synthetic load/eval/cancel/unload tests.
