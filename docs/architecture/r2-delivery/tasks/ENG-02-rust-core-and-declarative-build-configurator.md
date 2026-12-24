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

- [ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md)
- [ENG-01 spike measurement record](ENG-01-ios-rust-staticlib-and-tokenizer-memory-spike.md)
- [Declarative build config example](../../specs/engine-build-config.example.yaml)
- `BUILD-01` and `PERF-08` in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Create the Cargo workspace in `github.com/bajor/unpolar-inference`:
   - `crates/unpolar-core` (`#![no_std]` + `extern crate alloc` under `PURE-01`:
     pure declarative decision contract, prompt rendering, option-logit readout,
     deterministic execution policy, backend & tokenizer traits; zero `std::` IO/clocks/randomness)
   - `crates/unpolar-admission` (`#![no_std]` + `extern crate alloc` under
     `PURE-01`: pure static GGUF/manifest/archive validator, zero IO/clocks/randomness)
   - `crates/ggml-sys` (**single shared** CMake/FFI build crate for all ggml
     backends, parameterized by Cargo features `cpu`, `accelerate`, `metal`,
     `cuda` so co-enabled backends like Metal+CPU or CUDA+CPU compile ggml once
     with zero duplicate `ggml_*` linker symbols)
   - `crates/unpolar-ffi` (`staticlib`/`cdylib` flat `extern "C"` C ABI +
     `cbindgen` header, `panic = "abort"`, `TrackingSystemAlloc` over
     `std::alloc::System` on iOS enforcing `0 B` Rust heap alloc during
     `eval_item` per [ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md),
     zero-panic lints, fallible `try_reserve` -> `UNPOLAR_ERR_OOM`, no heap
     allocation on error formatting, and mandatory C++ `try/catch` shims so zero
     C++ exceptions unwind across FFI)
   - `xtask/` (declarative build configurator CLI: `cargo xtask check-config`
     also validating `static_arena_and_formal_policy` and
     `contract/hardware-tcb.yaml` schema, `cargo xtask build --config <profile>`,
     `cargo xtask verify-artifact`).
2. Implement `BUILD-01` configuration and linkage verification in `xtask`:
   - **Pre-compile fail-fast checks:** reject illegal platform/backend combos
     (e.g., `ios-decision` + `backend-ggml-metal` or `backend-ggml-cuda`),
     enforce single `crates/ggml-sys` compilation per profile (no duplicate ggml
     build crates), enforce `#![no_std]` + `alloc` (`PURE-01`) on
     `crates/unpolar-core` and `crates/unpolar-admission`, enforce
     `rust_ios_embedded_profile` forbidden-crate checks (`cargo tree` must
     contain zero `tokio`, `rayon`, `jemallocator`, `mimalloc` on iOS), enforce
     `single_vocab_ownership: true`, and validate schema fields.
   - **Compile-time isolation:** invoke `cargo build --release --no-default-features`
     with only the configured backend and tokenizer features for the profile's
     target triples.
   - **Post-build linkage audit:** on Apple targets, merge `libunpolar_ffi.a` +
     `libggml*.a` via `libtool -static` with explicit `libc++` linkage into a
     checksum-pinned `UnpolarEngine.xcframework` (`.binaryTarget(url:, checksum:)`
     per [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)
     and [ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md));
     run `nm` + `otool -L` (Apple), `dumpbin /dependents` (Windows), or `ldd` +
     `nm` (Linux) against `forbidden_links`, verify zero duplicate `ggml_*`
     symbols, and write a digest-bound `build-envelope.json` recording profile,
     features, target triple, compiler version, artifact SHA-256, and the ggml
     upstream tag and source-tree SHA-256; `verify-artifact` fails a ggml tree
     that differs from the pinned one (seeded patched tree), until the owner
     decides whether a patch inside an existing kernel is allowed
     ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)).
3. Update `verify_inference_contract.py` and `tools/lib/source_checks.py` in
   `unpolar-inference` and wrap `UnpolarEngine.xcframework` inside `DecisionKit`
   as a thin Swift 6 adapter:
   - Extend `check_purity` (`PURE-01`) to scan Rust sources under
     `crates/unpolar-core` and `crates/unpolar-admission` for `#![no_std]`, zero
     forbidden `std::` modules (`fs`, `net`, `time`, `env`, `process`, `thread`),
     and zero impure crates in `Cargo.toml`.
   - Keep `DecisionContract` at `dependencies: []` and allow `ModelAdmission` to
     depend only on `DecisionContract` (plus pure `#![no_std]` Rust admission
     bindings when wired), keeping product `InferencePort` and `DecisionEngine`
     contracts unchanged (`DEP-01`, `PURE-01`).

## Verification and acceptance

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
  (`BUILD-01`, `PERF-08`).
- A seeded ggml tree that differs from `ggml.source_sha256` fails
  `cargo xtask verify-artifact` (BUILD-01).
- `ios-decision`, `macos-decision`, and `macos-cpu-ref` build cleanly from
  declarative configs (linking `crates/ggml-sys` once with zero duplicate
  `ggml_*` symbols, merged via `libtool -static` into `UnpolarEngine.xcframework`)
  with matching `build-envelope.json` digests and zero regression on R1
  `DEC-01` / `MODEL-05` fixtures.
