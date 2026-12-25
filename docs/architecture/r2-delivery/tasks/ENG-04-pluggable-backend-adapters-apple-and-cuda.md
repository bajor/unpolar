---
type: Issue
id: "ENG-04"
trail: ENG
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-02", "FV-02"]
status: Deferred
release: R2
---
# ENG-04. GGUF v3 `mmap` loader, `unpolar-ggml-runtime`, Apple backend adapters, threadpool/QoS, and Linux portability check

**[design choice, 2026-12-18 UTC; split & hardened by ADR-0085]** Implements
the GGUF v3 `mmap` weight loader, `crates/unpolar-ggml-runtime` (housing
`BoundedArenaBackend` and `ggml_backend_sched`), the compile-time-selectable
Apple backend adapters (`backend-ggml-cpu` with Accelerate BLAS,
`backend-ggml-metal` with embedded shaders and `@autoreleasepool`), persistent
`ggml_threadpool_t` + Apple Silicon QoS/ISA controls, and the R2 GitHub Actions
Apple build + Linux portability check matrix (full `windows-cuda`/`linux-cuda`
builds sit in R4 [ENG-R4-01](ENG-R4-01-windows-and-linux-cuda-full-builds.md);
the Qwen3.5 hybrid forward graph and sliced `lm_head` sit in
[ENG-04b](ENG-04b-qwen35-hybrid-graph-and-sliced-lm-head.md);
[ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md),
[ADR-0076](../../adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md),
[ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md),
[ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)).

## Read first

- [ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md),
  [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md), and
  [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
- [ENG-02](ENG-02-rust-core-and-declarative-build-configurator.md),
  [ENG-02a](ENG-02a-rust-type-level-design-and-typestates.md), and
  [FV-02](FV-02-static-arena-verify-plan-zero-alloc-and-ffi-kani.md)
- [ANE-01](ANE-01-coreml-ane-mlstate-backend.md) (R3 whole-model `ModelExecutor` slot)
- [Section 34.6 Gate G1](../../34-inference-optimization.md#346-gate-g1-patch-llamacpp-or-write-an-engine)

## Deliver

1. Implement the **GGUF v3 read-only `mmap` weight loader** in
   `crates/unpolar-ggml-runtime` (strict header/tensor-index validation via
   `unpolar-admission` before mapping weights, tensor alignment checks via
   `QuantFormat::checked_tensor_bytes`, `MADV_SEQUENTIAL` / optional
   `MADV_WILLNEED` during `Warmup` [default heuristic in `ENG-04`, tunable if
   `O13` runs before the `2027-03-01` cutoff], zero `mlock`, zero weight copies,
   zero `CPU_REPACK`).
2. Implement thin backend adapter crates selected exclusively via Cargo
   features from `engine-build-config.yaml` (existing kernels only, none of the
   project's own). All `ggml` adapters share **one** `crates/ggml-sys` crate
   pinned explicitly to the `ggml/` subtree of pinned `ggml-org/llama.cpp`
   (e.g. `b12110+`, guaranteeing every Qwen3.5 Gated DeltaNet op), with
   `GGML_NATIVE=OFF`, `cpu_isa.baseline = armv8.2-a+dotprod`, and runtime
   `i8mm`/`sme` dispatch (preventing `SIGILL` on M1 while keeping `O06`/`O07`
   speedups), plus `try/catch` C++ shims across `extern "C"`:
   - `crates/backend-ggml-cpu`: thin adapter over `crates/ggml-sys` (`cpu` +
     `accelerate` for Apple profiles; plain `cpu` for portable fallback),
     initializing both `ggml_backend_blas_init()` and `ggml_backend_cpu_init()`
     wired through `ggml_backend_sched` (compute scratch reserved **once** via
     `ggml_backend_sched_reserve` at load and frozen before `eval_item` per
     `FV-02`), owning a persistent `ggml_threadpool_t` per engine (envelope
     `n_threads`, explicit `poll` tuning — never leaving `ggml`'s battery-draining
     `poll = 50` default — and `QOS_CLASS_USER_INITIATED` /
     `pthread_set_qos_class_self_np` on Apple Silicon worker threads so XNU
     does not pin Safari `.appex` inference onto E-cores), and releasing both
     BLAS (`~25.6 MiB` scratch) and CPU backends cleanly on unload
     (`ios_memory_gate.max_post_free_mib <= 20 MiB`).
   - `crates/backend-ggml-metal`: thin adapter over `crates/ggml-sys` (`metal`
     feature for `macos-decision` XPC service only; `compile_error!` guard if
     targeted at `ios` / `.appex`), mandating `GGML_METAL_EMBED_LIBRARY=ON`
     and `GGML_METAL_SHADER_DEBUG=OFF`, mandatory `@autoreleasepool` around
     every Metal `eval_item`, single-shot Metal `ggml_gallocr_reserve` /
     buffer reservation, configurable residency-set weight-wiring opt-out (via
     `ggml.patches[]` if `069p` requires it), `wired_memory_delta_mib`
     reporting, `PERF-08` `MTL0` GPU-execution proof (`cb_eval` placement + GPU
     time `> 0`), and initial `floor-mac` Metal `native_alloc_stability`
     jitter/slope calibration (iter `10..100..200`, feeding `FV-03`/`ENG-05`
     and `contract/hardware-tcb.yaml`).
   - `crates/backend-ggml-cuda`: deferred to **R4** card
     [ENG-R4-01](ENG-R4-01-windows-and-linux-cuda-full-builds.md); the
     `ModelExecutor` trait stays platform-agnostic.
   - Independent non-`ggml` extension slot (zero dependency on `crates/ggml-sys`
     or host `BoundArena`): `crates/backend-coreml-ane` (delivered in R3 by
     `ANE-01`, implementing `unpolar_core::ModelExecutor` directly).
3. Add the R2 GitHub Actions Apple build and Linux portability matrix driven
   by `cargo xtask` ([ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md),
   [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)):
   - `macos-26`: builds and verifies `ios-decision` (`ios-arm64`,
     `ios-arm64-simulator`, zero Metal), `macos-decision` (`macos-arm64`, Metal
     embedded), assembles `UnpolarEngine.xcframework` via
     `cargo xtask assemble-xcframework` (with conditional SwiftPM
     `linkerSettings`), and builds `macos-cpu-ref`.
   - `ubuntu-latest`: runs pure `cargo check --target x86_64-unknown-linux-gnu`
     (and optionally `x86_64-pc-windows-msvc` without CUDA SDK) proving
     `unpolar-core` and `unpolar-admission` stay portable.
   Each built Apple artifact publishes its `build-envelope.json` and passes
   `BUILD-01` (`nm` `required_symbols` + `forbidden_symbols`; `otool -L`
   `required_links` + `forbidden_links`, including `Metal` and
   `ggml_backend_metal_init` on `macos-decision`).

## Verification and acceptance

- Every active R2 Apple profile builds independently from
  `engine-build-config.yaml` (linking `crates/ggml-sys` once with zero
  duplicate `ggml_*` symbols, isolated from `LlamaRuntime.xcframework`), passes
  `BUILD-01` (including `Metal` + `ggml_backend_metal_init` on `macos-decision`
  and zero Metal on `ios-decision`), and passes `cargo check --target
  x86_64-unknown-linux-gnu`.
- `GGML_METAL_EMBED_LIBRARY=ON` is verified by running `macos-decision` inside
  a directory containing zero standalone `.metallib` / `.metal` files.
- Runtime backend registration and cleanup: `ios-decision` and `macos-cpu-ref`
  register `BLAS` + `CPU` with persistent `ggml_threadpool_t`
  (`QOS_CLASS_USER_INITIATED`, tuned `poll`) and free BLAS cleanly on unload
  (`<= 20 MiB` post-free on iOS); `macos-decision` registers `Metal` + `BLAS` +
  `CPU` with `MTL0` GPU execution proof and `@autoreleasepool`.
- `ASan` + `UBSan` + `TSan` pass over `ggml-sys` + C++ shims +
  `unpolar-ggml-runtime` + `unpolar-ffi` synthetic load/eval/cancel/unload tests.
