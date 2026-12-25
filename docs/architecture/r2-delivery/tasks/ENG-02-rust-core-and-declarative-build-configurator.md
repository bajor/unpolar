---
type: Issue
id: "ENG-02"
trail: ENG
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-01", "FV-01"]
status: Deferred
release: R2
---
# ENG-02. Shared Rust core workspace, declarative build configurator and `BUILD-01` checks

**[design choice, 2026-12-18 UTC]** Establishes the shared Rust core workspace
and declarative `cargo xtask` build configurator in
`github.com/bajor/unpolar-inference`, producing target-specific libraries with
compile-time backend isolation and automated pre- and post-build verification
([ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md),
`BUILD-01`).

## Read first

- [ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md) and [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
- [ENG-01 spike measurement record](ENG-01-ios-rust-staticlib-and-tokenizer-memory-spike.md)
- [Declarative build config example](../../specs/engine-build-config.example.yaml)
- `BUILD-01` and `PERF-08` in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Create the Cargo workspace in `github.com/bajor/unpolar-inference` with
   workspace-wide strict lints (`[workspace.lints]`: `#![forbid(unsafe_code)]`
   on `unpolar-core` and `unpolar-admission`; `#![deny(unsafe_op_in_unsafe_fn,
   clippy::undocumented_unsafe_blocks)]` on FFI/backend crates; non-test
   `#![deny(clippy::unwrap_used, clippy::expect_used, clippy::panic,
   clippy::indexing_slicing, clippy::arithmetic_side_effects,
   clippy::cast_possible_truncation, clippy::cast_sign_loss,
   clippy::cast_possible_wrap)]`; `#[must_use]` on proof tokens and FFI
   status returns; [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)):
   - `crates/unpolar-core` (`#![no_std]` + `extern crate alloc` +
     `#![forbid(unsafe_code)]` under `PURE-01`: backend-agnostic
     `ModelExecutor` trait, `EngineSession<'a, E: ModelExecutor, S>`,
     `ModelFamily` / `DecisionContract` / `TokenizerEngine` internal seams
     [R2 implements `Qwen35Hybrid`, `BasalFormat2`, `tok-bpe-bytelevel` only],
     pure `plan_validator::verify_arena_layout` mechanism with
     profile-parameterized `min_align_bytes`, zero-cost `TelemetrySink` trait,
     prompt rendering, and option-logit readout; zero `ggml` types and zero
     `std::` IO/clocks/randomness)
   - `crates/unpolar-admission` (`#![no_std]` + `extern crate alloc` +
     `#![forbid(unsafe_code)]` under `PURE-01`: pure static GGUF/manifest/
     archive validator producing `AdmittedModel` and `verify_profile_policy`
     owning `124/115 MiB` tiering, `artifact_cap_bytes`, `PromptFit`, and
     backend flags; zero IO/clocks/randomness)
   - `crates/unpolar-ggml-runtime` (owns GGUF v3 `mmap` weight loader,
     `BoundedArenaBackend` two-domain Static Arena [Steady State Arena +
     once-reserved frozen `ggml_backend_sched_reserve` Compute Scratch], and
     Qwen3.5 hybrid forward graph implementing `ModelExecutor` over `backend-ggml-*`,
     keeping `ggml-sys` out of `unpolar-core` and `unpolar-ffi`; [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md))
   - `crates/ggml-sys` (**single shared** CMake/FFI build crate pinned to the
     `ggml/` subtree of pinned `ggml-org/llama.cpp`, parameterized by Cargo
     features `cpu`, `accelerate`, `metal`, `cuda` so co-enabled backends like
     Metal+CPU or CUDA+CPU compile ggml once with zero duplicate `ggml_*`
     linker symbols; `accelerate` enables `GGML_BLAS=ON` +
     `GGML_BLAS_VENDOR=Apple`; `metal` mandates `GGML_METAL_EMBED_LIBRARY=ON`
     and `GGML_METAL_SHADER_DEBUG=OFF`; `GGML_NATIVE=OFF` with baseline
     `armv8.2-a+dotprod` and runtime `i8mm`/`sme` dispatch)
   - `crates/unpolar-ffi` (thin, backend-agnostic `staticlib`/`cdylib`
     versioned `extern "C"` C ABI + `cbindgen` header checked by `cargo xtask
     check-ffi-header`, `unpolar_abi_version() -> u32`, `struct_size`,
     `unpolar_capabilities()`, `UnpolarByteSource` [`PathUtf8` | `PosixFd` |
     `Win32Handle` | `MappedSlice`], separate opaque structs
     `UnpolarTokenizer*` / `UnpolarEngine*` / `UnpolarSession*`, raw `u32`
     input wrappers validated via `TryFrom`, closed `UnpolarStatus` enum,
     caller-provided `(char* err_buf, size_t err_buf_len)` with zero shared
     static error buffers, optional `const uint8_t* cancel_flag` (read via
     `AtomicU8::load(Acquire)` -> `UNPOLAR_STATUS_CANCELLED`), Rust
     `const { assert!(size_of/align_of/offset_of) }` + C `_Static_assert`,
     `panic = "abort"`, feature-gated `global-tracking-alloc`
     `TrackingSystemAlloc` scoped per-thread [hard-fail in tests/`bench/`/
     `TCB-01`; true fail-open + diagnostic counter in production release builds],
     fallible `try_reserve` -> `UNPOLAR_ERR_OOM`, and mandatory C++ `try/catch`
     shims; zero Apple/Safari/XPC/App-Group concepts)
   - `xtask/` (declarative build configurator CLI: `cargo xtask check-config`,
     `cargo xtask check-ffi-header`, `cargo xtask build --config <profile>`,
     `cargo xtask assemble-xcframework`, `cargo xtask verify-artifact`).
2. Implement `BUILD-01` configuration and linkage verification in `xtask`:
   - **Pre-compile fail-fast checks:** reject illegal platform/backend combos
     (e.g., `ios-decision` + `backend-ggml-metal` or `backend-ggml-cuda`),
     enforce single `crates/ggml-sys` compilation per profile (no duplicate ggml
     build crates), enforce `#![no_std]` + `alloc` (`PURE-01`) on
     `crates/unpolar-core` and `crates/unpolar-admission`, enforce
     `rust_ios_embedded_profile` forbidden-crate checks (`cargo tree` must
     contain zero `tokio`, `rayon`, `jemallocator`, `mimalloc` on iOS), enforce
     `single_vocab_ownership: true`, and validate schema fields.
   - **Compile-time isolation:** invoke `cargo build -p <pkg> --release
     --no-default-features` (single-package isolation preventing Cargo
     workspace feature unification across profiles) with only the configured
     backend and tokenizer features for the profile's target triples.
   - **Post-build linkage audit & coexistence isolation (`ADR-0085`):** on
     Apple targets, merge `libunpolar_ffi.a` + `libggml*.a` via `libtool -static`
     and assemble `ios-decision` (`ios-arm64`, `ios-arm64-simulator`, zero
     Metal) + `macos-decision` (`macos-arm64`, Metal embedded via
     `GGML_METAL_EMBED_LIBRARY=ON`) slices via `cargo xtask assemble-xcframework`
     into one checksum-pinned `UnpolarEngine.xcframework`
     (`.binaryTarget(url:, checksum:)` per [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md),
     [ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md),
     [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)).
     Because static `.a` archives carry no `LC_LOAD_DYLIB` commands, declare
     explicit SwiftPM wrapper `linkerSettings`: `[.linkedLibrary("c++"),
     .linkedFramework("Accelerate"), .linkedFramework("Foundation"),
     .linkedFramework("Metal", .when(platforms: [.macOS])),
     .linkedFramework("MetalKit", .when(platforms: [.macOS]))]` and forbid
     `link framework "Metal"` in shared modulemaps. During `ENG-02..ENG-05`
     coexistence with `LlamaRuntime.xcframework`, prevent `ggml_*` `ld64`
     symbol collisions by hiding internal symbols via
     `ld -r -exported_symbol _unpolar_*` (running `nm required_symbols` on
     pre-hidden `libggml*.a` slices) or keeping `UnpolarRustRuntime` in an
     isolated SwiftPM target whose test/bench executables never link
     `LlamaRuntime` in the same Mach-O process. Distinguish `forbidden_links`
     (Mach-O `LC_LOAD_*` framework/dylib names such as `Metal`, `LlamaRuntime`,
     `libllama`) from `forbidden_symbols` (exact C-API prefixes such as
     `_llama_model_`, `_llama_decode`, `_ggml_backend_metal_` — never bare
     `llama`, avoiding false positives on Rust `LlamaBpe`); apply `strip: true`
     only to final linked Mach-O binaries (never pre-`nm` static `.a` slices).
     Run `nm` on static `.a` slices and unstripped test-linked images against
     `forbidden_symbols` and `required_symbols` (`ggml_backend_blas_init` on
     Apple Accelerate profiles, plus `ggml_backend_metal_init` on
     `macos-decision`), and run `otool -L` on linked Mach-O images against
     `forbidden_links` and `required_links` (`Accelerate` on Apple Accelerate
     profiles, plus `Metal` on `macos-decision`), verify zero duplicate `ggml_*`
     symbols, and write a digest-bound `build-envelope.json` recording profile,
     features, target triple, compiler version, artifact SHA-256, the ggml
     upstream tag and source-tree SHA-256, and any `POL-01`-protected
     `ggml.patches[]` entries (`path`, `sha256`, `upstream_pr` per
     [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md));
     `verify-artifact` fails any unlisted ggml diff or patch SHA-256 mismatch
     (still forbidding hand-written kernels from scratch per
     [ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)).
   - **Pragmatic Rust type-level design (`ENG-02a`, [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md), [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)):**
     `unpolar-core` and `unpolar-admission` expose validated domain newtypes
     (`Bytes(u64)`, `Alignment`, `AlignedOffset`, `TokenId`, `SeqId`, `Logit`,
     `TempScale`, `FiniteProb`, `VerifiedSha256`, `BoundedTokens`,
     `VerifiedQuestion`), the integer-only `AdmittedModel -> verify_plan ->
     PlanAdmission { plan: VerifiedPlan, warnings } -> BoundArena` (owning, no
     `'a`) witness chain, `EngineSession<'a, E: ModelExecutor, Idle | Prefilled
     | Dirty>` with `active_lang`, `Option<SessionInner>`-guarded `Drop`
     cleanup, and `EngineSession::with_session(&mut E, &dyn HotPathHook, ...)`,
     and ADTs (`Provenance`, `Calibration`), implemented and verified by
     [ENG-02a](ENG-02a-rust-type-level-design-and-typestates.md) right after
     `ENG-02` (followed in parallel by `ENG-03` and `FV-02`).
3. Update `verify_inference_contract.py` and `tools/lib/source_checks.py` in
   `unpolar-inference` and wrap `UnpolarEngine.xcframework` inside `DecisionKit`
   as a thin Swift 6 adapter using non-copyable RAII handles
   (`UnpolarEngineHandle: ~Copyable`) inside `actor RustDecisionExecutor`
   (guaranteeing exclusive `&mut` access and zero UAF/double-free at compile
   time), immutable `Sendable` `UnpolarTokenizerHandle` for `PromptFitPort`,
   and exhaustive `switch` over `UnpolarStatus` with `throws(DecisionEngineError)`
   ([ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)):
   - Extend `check_purity` (`PURE-01`) to scan Rust sources under
     `crates/unpolar-core` and `crates/unpolar-admission` for `#![no_std]`,
     `#![forbid(unsafe_code)]`, zero forbidden `std::` modules (`fs`, `net`,
     `time`, `env`, `process`, `thread`), and zero impure crates in `Cargo.toml`.
   - Keep `DecisionContract` at `dependencies: []` and allow `ModelAdmission` to
     depend only on `DecisionContract` (plus pure `#![no_std]` Rust admission
     bindings when wired), keeping product `InferencePort` and `DecisionEngine`
     contracts unchanged (`DEP-01`, `PURE-01`).
4. Extend `verify-dead-code` of
   [DEAD-R2-01](DEAD-R2-01-dead-code-verification-skill.md) to the new crates
   (gate `DEAD-01`): `rustc -D dead_code -D unused`, `cargo-machete` (fast,
   no nightly required) for unused Cargo dependencies, and allowlist entries
   for the `extern "C"` exports of `unpolar-ffi`.

## Verification and acceptance

- A seeded unused function in a crate and a seeded unused Cargo dependency
  fail `verify-dead-code` (`DEAD-01`) and pass after removal; the
  `unpolar-ffi` `extern "C"` exports are allowlisted with reasons.
- Seeded illegal configs (`ios-decision` with Metal, `ios-decision` with CUDA,
  iOS profile pulling `rayon` or `jemalloc`, `single_vocab_ownership: false` on
  iOS) fail `cargo xtask check-config` before compilation starts.
- Seeded impure Rust code in `crates/unpolar-core` or `crates/unpolar-admission`
  (removing `#![no_std]` or importing `std::fs`/`std::time`) fails
  `verify_inference_contract.py` (`PURE-01`).
- Seeded C++ exception (`std::bad_alloc`, `std::runtime_error`) thrown inside a
  test C++ FFI shim returns `UNPOLAR_ERR_OOM` / `UNPOLAR_ERR_BACKEND` across
  `extern "C"` with zero `SIGABRT` / UB.
- Seeded forbidden linkage in a test slice fails `cargo xtask verify-artifact`
  (`BUILD-01`, `PERF-08`); a seeded `ios-decision`, `macos-decision`, or
  `macos-cpu-ref` static `.a` archive missing defined `ggml_backend_blas_init`
  fails `nm` `required_symbols`, and a seeded linked Mach-O image missing
  `Accelerate` fails `otool -L` `required_links` in `cargo xtask verify-artifact`
  (`BUILD-01`).
- Seeded C-ABI header drift (modifying a field in `unpolar-ffi` without
  regenerating `unpolar_ffi.h`) fails `cargo xtask check-ffi-header`, and a
  Rust helper named `LlamaBpe` (`llama_bpe`) does **not** falsely trip
  `forbidden_symbols` while a seeded `_llama_decode` C symbol fails `BUILD-01`.
- A seeded unlisted ggml diff or `ggml.patches[]` SHA-256 mismatch fails
  `cargo xtask verify-artifact` (BUILD-01), while a listed `POL-01`-approved
  patch entry with matching SHA-256 and `upstream_pr` passes (`ADR-0084`).
- `ios-decision`, `macos-decision`, and `macos-cpu-ref` build cleanly from
  declarative configs (linking `crates/ggml-sys` once with zero duplicate
  `ggml_*` symbols, merged via `libtool -static` into `UnpolarEngine.xcframework`)
  with matching `build-envelope.json` digests and zero regression on R1
  `DEC-01` / `MODEL-05` fixtures.
