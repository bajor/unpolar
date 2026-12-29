---
type: Issue
id: "ENG-02"
trail: ENG
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-01", "FV-01", "DEAD-R2-01"]
owner_gate: false
status: Deferred
release: R2
---
# ENG-02. Shared Rust core workspace, declarative build configurator and `BUILD-01` checks

**[design choice]** Develop and test the portable Rust workspace on
`linux-opt-host` during R2. Keep Apple packaging and ABI checks on the Mac.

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
- [Unpolar FFI ABI contract](../../specs/unpolar-ffi-abi.md)
- `BUILD-01` and `PERF-08` in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Create the Cargo workspace in `github.com/bajor/unpolar-inference` honoring
   the `toolchain` block of
   [`engine-build-config.example.yaml`](../../specs/engine-build-config.example.yaml)
   (pinned MSRV, Rust edition, resolver, Apple deployment targets, `panic =
   "abort"` strictly in `[profile.release]` so `cargo test` harnesses retain
   unwinding, and the single `global-tracking-alloc` binary rule) with
   workspace-wide strict lints (`[workspace.lints]`: `#![forbid(unsafe_code)]`
   on `unpolar-core` and `unpolar-admission`; `#![deny(unsafe_op_in_unsafe_fn,
   clippy::undocumented_unsafe_blocks)]` on FFI/backend crates; non-test
   `#![deny(clippy::unwrap_used, clippy::expect_used, clippy::panic,
   clippy::indexing_slicing, clippy::arithmetic_side_effects,
   clippy::cast_possible_truncation, clippy::cast_sign_loss,
   clippy::cast_possible_wrap)]`; `#[must_use]` on proof tokens and FFI
   status returns; [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)).
   **Single-ownership boundary:** `ENG-02` delivers the workspace scaffold,
   crate boundaries, `ggml-sys`, `unpolar-ffi` ABI stub (`unpolar_ffi.h`),
   `xtask` CLI + `BUILD-01` smoke, `PURE-01`/`DEAD-01` checks, and the Swift 6
   adapter shell; domain types/typestates belong to
   [ENG-02a](ENG-02a-rust-type-level-design-and-typestates.md), full
   `verify_arena_layout`/`verify_profile_policy`/`BoundedArenaBackend` belong
   to [FV-02](FV-02-static-arena-verify-plan-zero-alloc-and-ffi-kani.md),
   and real GGUF/backend/Qwen3.5 execution belongs to
   [ENG-04](ENG-04-pluggable-backend-adapters-apple-and-cuda.md) and
   [ENG-04b](ENG-04b-qwen35-hybrid-graph-and-sliced-lm-head.md):
   - `crates/unpolar-core` (`#![no_std]` + `extern crate alloc` +
     `#![forbid(unsafe_code)]` under `PURE-01`: crate scaffold and trait seams
     for `ModelExecutor`, `ModelFamily`, `DecisionContract`, `TokenizerEngine`,
     and zero-cost `TelemetrySink`; zero `ggml` types and zero `std::`
     IO/clocks/randomness; full newtypes/typestates implemented in `ENG-02a`
     and `plan_validator::verify_arena_layout` implemented in `FV-02`)
   - `crates/unpolar-admission` (`#![no_std]` + `extern crate alloc` +
     `#![forbid(unsafe_code)]` under `PURE-01`: crate scaffold for static
     GGUF/manifest/archive admission; zero IO/clocks/randomness; full
     `AdmittedModel` and `verify_profile_policy` implemented in `ENG-02a`/`FV-02`)
   - `crates/unpolar-arena` (`#![no_std]` + `extern crate alloc`, zero
     `ggml-sys` or OS/Metal dependency, hosting pure `ArenaSlicer` and
     alignment math in `FV-02` so `Kani` and `Miri` prove non-overlapping
     arena slicing directly without C/C++ FFI; enforced by `MOD-01`)
   - `crates/unpolar-ggml-spi` (thin contract crate depending solely on
     `[unpolar-core, ggml-sys]`, defining the `GgmlBackendProvider` trait so
     `backend-ggml-cpu`/`backend-ggml-metal` and `unpolar-ggml-runtime` plug
     together cleanly under `MOD-01` without raw pointers or cross-backend
     coupling; **[user requirement, 2026-12-26 UTC]** in R2 we add only
     `unpolar-ggml-spi`, deferring any further split of `unpolar-ggml-runtime`
     into `unpolar-gguf` and `unpolar-graph-qwen35` to **R5** for BYOM)
   - `crates/unpolar-ggml-runtime` (crate scaffold isolating `ggml-sys` from
     `unpolar-core`, `unpolar-arena`, `unpolar-tokenizer`, and `unpolar-ffi`;
     houses `BoundedArenaBackend` in `FV-02`, GGUF v3 `mmap` loader in `ENG-04`,
     and Qwen3.5 hybrid forward graphs, `GraphProvider`, and feature-gated
     `#[cfg(feature = "debug-tap")]` `DebugTap` in `ENG-04b`;
     [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md))
   - `crates/unpolar-testkit` (dev-only `[dev-dependencies]` crate forbidden in
     all production dependency graphs and forbidden as a dev-dep of
     `unpolar-core` by `MOD-01` to avoid Cargo duplicate-crate cycles; default
     deps are `[unpolar-core]` only — zero `ggml-sys`/CMake so pure crates run
     Miri and `dev-check` in `< 30 s` — hosting `assert_tokenizer_contract<T:
     TokenizerEngine>()` and `assert_executor_contract<E: ModelExecutor>()`
     [state isolation `A->B->A`, cancel, `Dirty`, EN↔PL switch on `MockExecutor`
     and real backends], with `assert_backend_provider_contract<B:
     GgmlBackendProvider>()` gated behind optional feature `ggml-spi` enabled
     only by `backend-ggml-*` and `unpolar-ggml-runtime`, plus per-module
     micro-benchmarks)
   - `crates/ggml-sys` (**single shared** CMake/FFI build crate pinned
     **exactly** to the `ggml/` subtree of `ggml-org/llama.cpp` tag `b12110`
     through `ENG-05`, parameterized by Cargo features `cpu`, `accelerate`,
     `metal`, `cuda` so co-enabled backends like Metal+CPU or CUDA+CPU compile
     ggml once with zero duplicate `ggml_*` linker symbols; `accelerate`
     enables `GGML_BLAS=ON` + `GGML_BLAS_VENDOR=Apple`; `metal` mandates
     `GGML_METAL_EMBED_LIBRARY=ON` and `GGML_METAL_SHADER_DEBUG=OFF`;
     `GGML_NATIVE=OFF` with baseline `armv8.2-a+dotprod` and
     `runtime_dispatch: []` on Apple Silicon R2; links native `ggml` archives
     with `cargo:rustc-link-lib=static:-bundle=...` or a single Cargo-bundled
     `libunpolar_ffi.a` so `libggml*.a` is never double-bundled)
   - `crates/unpolar-ffi` (thin, backend-agnostic `staticlib`/`cdylib`
     versioned `extern "C"` C ABI stub conforming to
     [`unpolar-ffi-abi.md`](../../specs/unpolar-ffi-abi.md) + `cbindgen`
     `unpolar_ffi.h` checked by `cargo xtask check-ffi-header`,
     `unpolar_abi_version() -> u32`, `struct_size` including in
     `UnpolarByteSource`, `unpolar_capabilities()` with caller `err_buf`,
     `unpolar_engine_diagnostics()` (`UnpolarEngineDiagnostics` reading
     process-wide `HOT_PATH_VIOLATIONS`, thread TLS, `vbuffer_realloc_count`,
     and `warmup_runs_completed`), `unpolar_engine_warmup()` (atomic
     `CAS(FREE -> LEASED)` / `store(FREE)` Metal shader warm-up and `O13`
     bounded prefetch leaving arena `Clean`, rejecting invalid `flags` or
     `bit0=metal_shaders` on Metal-free profiles with `INVALID_ARG`),
     `UnpolarByteSource` [`PathUtf8` | `PosixFd` | `Win32Handle` |
     `MappedSlice`], separate opaque structs `UnpolarTokenizer*` /
     `UnpolarTokenizerScratch*` / `UnpolarEngine*` / `UnpolarSession*`, raw
     `u32` input wrappers validated via `TryFrom`, closed 13-code
     `UnpolarStatus` enum including `UNPOLAR_STATUS_BUFFER_TOO_SMALL = 11` +
     `out_ids == NULL` size query, 3-state `AtomicU8` session lease
     (`FREE=0, LEASED=1, DESTROYING=2`) returning `UNPOLAR_STATUS_BUSY`,
     caller-provided `(char* err_buf, size_t err_buf_len)` with zero shared
     static error buffers, optional `const uint8_t* cancel_flag` read via
     `AtomicU8::load(Acquire)` -> `UNPOLAR_STATUS_CANCELLED`, Rust
     `const { assert!(size_of/align_of/offset_of) }` + C `_Static_assert`,
     `[profile.release]` `panic = "abort"`, feature-gated
     `global-tracking-alloc` `TrackingSystemAlloc` scoped per-thread via
     `.try_with()` + per-thread `HOT_PATH_VIOLATIONS_TLS` [hard-fail in
     tests/`bench/`/`TCB-01`; true fail-open + diagnostic counter in production
     release builds], fallible `Vec::try_reserve_exact(1)` ->
     `UNPOLAR_STATUS_OOM`, mandatory C++ `try/catch` + ObjC++ `.mm`
     `@try/@catch (NSException *)` shims, and documented `GGML_ABORT` TCB
     boundary; zero Apple/Safari/XPC/App-Group concepts and zero direct
     `ggml-sys` or `unpolar-ggml-spi` dependency under `MOD-01`)
   - `xtask/` (declarative build configurator CLI: `cargo xtask check-config`,
     `cargo xtask check-modularity` (**blocking gate `MOD-01`**),
     `cargo xtask dev-check --module <crate>` (fast `< 30 s` local loop running
     unit tests, `unpolar-testkit` contract suites, `Miri` on pure crates,
     module micro-benchmark, and `MOD-01` for a single changed module),
     `cargo xtask check-ffi-header`, `cargo xtask check-formal` [CLI
     scaffolding + subcommand dispatch wired here so `FV-02` and `FV-03` plug
     in `Kani`/`Miri`/`TLA+`/`cargo-fuzz`/sanitizer runners without recreating
     `xtask`], `cargo xtask build --config <profile>`, `cargo xtask
     assemble-xcframework`, `cargo xtask verify-artifact`).
2. Implement **`MOD-01` (`cargo xtask check-modularity`)**, **`BUILD-01`**, and
   **Rust `LIC-01`** (`cargo-deny` + `THIRD_PARTY_NOTICES.txt`) in `xtask`:
   - **Blocking `MOD-01` crate DAG & independent compilability gate:**
     `cargo xtask check-modularity` reads `modularity_policy` from
     `engine-build-config.yaml`, parses `cargo metadata --format-version 1` and
     `cargo tree` per crate, verifies every allowed/forbidden edge (`unpolar-core`
     & `unpolar-admission` pure `#![no_std]`; `unpolar-arena` zero
     `ggml-sys`/`unpolar-ggml-spi`; `unpolar-tokenizer`
     zero `ggml-sys`/`unpolar-ggml-spi`/`unpolar-ggml-runtime`/backends;
     `unpolar-ggml-spi` only `[unpolar-core, ggml-sys]`; `unpolar-ggml-runtime`
     zero `unpolar-tokenizer`/`unpolar-ffi`/`backend-ggml-*` and zero
     `pub use unpolar_ggml_spi` re-exports; backends mutually independent,
     depending on `unpolar-ggml-spi` without re-exporting it; `unpolar-ffi`
     zero direct `ggml-sys` or `unpolar-ggml-spi` (using closed enum dispatch
     over concrete `GgmlRuntime<CpuBackend>` / `GgmlRuntime<MetalBackend>`
     types, never `Box<dyn GgmlBackendProvider>`); `unpolar-testkit` strictly
     `[dev-dependencies]` only, forbidden in `unpolar-core` dev-deps, and
     keeping `ggml-spi` behind an optional feature), runs independent
     `cargo check -p <crate> --no-default-features` for every pure/independent
     crate, and audits `Package.swift` targets for disjoint `LlamaRuntime` vs
     `UnpolarEngine` linkage.
   - **Pre-compile fail-fast checks (`BUILD-01` + `LIC-01`):** reject illegal
     platform/backend combos (e.g., `ios-decision` + `backend-ggml-metal` or
     `backend-ggml-cuda`), forbid `debug-tap` and `dev-telemetry` in release
     profiles (`forbidden_release_features: [debug-tap, dev-telemetry]` —
     ensuring zero per-post timing instrumentation or user tracking ever ships
     in release binaries), enforce `ggml.patches[]` cap
     (`max_active_patches: 5`, requiring an owner ADR to exceed 5) and
     mandatory `verify_test` per patch entry, enforce `runtime_dispatch: []` on
     Apple Silicon R2, enforce single `crates/ggml-sys` compilation per profile,
     enforce `#![no_std]` + `alloc` (`PURE-01`) on `crates/unpolar-core` and
     `crates/unpolar-admission`, enforce `embedded_profile` forbidden-crate
     checks scoped strictly to `cargo tree -p unpolar-ffi --no-default-features
     --features <profile>`, enforce `single_vocab_ownership: true`, run
     `cargo deny check licenses advisories bans` + verify
     `THIRD_PARTY_NOTICES.txt` (`LIC-01`), and validate schema fields including
     the `toolchain` block.
   - **Compile-time isolation:** invoke `cargo build -p <pkg> --release
     --no-default-features` (single-package isolation preventing Cargo
     workspace feature unification across profiles) with only the configured
     backend and tokenizer features for the profile's target triples.
   - **Post-build linkage audit, packaging & coexistence isolation (`ADR-0085`):**
     on Apple targets, avoid double-bundling `libggml*.a` by using
     `static:-bundle` in `ggml-sys` with one `libtool -static` merge (or one
     Cargo-bundled `libunpolar_ffi.a` without re-merging `libggml*.a`), and
     assemble `ios-decision` (`ios-arm64`, `ios-arm64-simulator`, zero Metal)
     + `macos-decision` (`macos-arm64`) slices via `cargo xtask
     assemble-xcframework` into checksum-pinned `UnpolarEngine.xcframework`
     plus Metal-free `UnpolarReference.xcframework` (`macos-cpu-ref` for
     `decisions-reference`), copying `PrivacyInfo.xcprivacy` into **every
     slice** of the XCFramework (in addition to `DecisionKit` resources) and
     exposing the canonical Swift wrapper module `UnpolarEngine`, publishing
     release artifacts under the tag scheme
     `unpolar-engine-<sha>-<flags-hash>[-rN]` (`REL-02`,
     `.binaryTarget(url:, checksum:)` per
     [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md),
     [ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md),
     [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)).
     Because static `.a` archives carry no `LC_LOAD_DYLIB` commands, declare
     explicit SwiftPM wrapper `linkerSettings`: `[.linkedLibrary("c++"),
     .linkedFramework("Accelerate"), .linkedFramework("Foundation"),
     .linkedFramework("Metal", .when(platforms: [.macOS])),
     .linkedFramework("MetalKit", .when(platforms: [.macOS]))]` and forbid
     `link framework "Metal"` in shared modulemaps. During `ENG-02..ENG-05`
     coexistence with `LlamaRuntime.xcframework`, do **not** attempt
     `ld -r -exported_symbol` coexistence in the same process (Objective-C
     classes inside `ggml-metal` still collide in the ObjC runtime); instead,
     mandate disjoint SwiftPM targets and separate processes
     (`UnpolarRustRuntime` / `UnpolarEngine.xcframework` and Metal-free
     `UnpolarReference.xcframework` never link `LlamaRuntime` in the same
     Mach-O image). Distinguish `forbidden_links` (Mach-O `LC_LOAD_*`
     framework/dylib names such as `Metal`, `LlamaRuntime`, `libllama`) from
     `forbidden_symbols` (exact unprefixed C-API names/prefixes such as
     `llama_model_`, `llama_init_`, `llama_decode`, `llama_vocab_`,
     `ggml_backend_metal_` — never bare `llama`, avoiding false positives on
     Rust `LlamaBpe`). `cargo xtask verify-artifact` normalizes a leading `_`
     on Mach-O symbol tables so all `required_symbols` and `forbidden_symbols`
     in `engine-build-config.example.yaml` use canonical unprefixed C names.
     Apply `strip: true` only to final linked Mach-O binaries (never pre-`nm`
     static `.a` slices). Run `nm` on static `.a` slices and unstripped
     test-linked images against `forbidden_symbols` and `required_symbols`,
     and run `otool -L` on linked Mach-O images against `forbidden_links` and
     `required_links`, verify zero duplicate `ggml_*` symbols, and write a
     digest-bound `build-envelope.json` recording profile, features, target
     triple, compiler version, artifact SHA-256, the ggml upstream tag
     (`b12110`) and source-tree SHA-256, and any `POL-01`-protected
     `ggml.patches[]` entries (`path`, `sha256`, `upstream_pr`, `verify_test`,
     enforcing `len <= max_active_patches (5)` per
     [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md) and
     [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md));
     `verify-artifact` runs each patch's `verify_test` regression check and
     fails any unlisted ggml diff, missing `verify_test`, `> 5` active patches,
     or patch SHA-256 mismatch (still forbidding hand-written kernels from
     scratch per
     [ADR-0075](../../adr/0075-r2-rust-engine.md)).
     In `ENG-02`, scope XCFramework assembly and `BUILD-01` checks to the
     `unpolar-ffi` ABI stub + `BUILD-01` smoke harness (full `ggml_backend_blas_init`
     / `ggml_backend_metal_init` backend XCFramework builds belong to `ENG-04`,
     and `DEC-01` / `MODEL-05` execution belongs to `ENG-04b`/`ENG-05`).
   - **Follow-on Rust type-level design (`ENG-02a`, [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md), [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)):**
     `ENG-02a` populates `unpolar-core` and `unpolar-admission` with the
     validated domain newtypes, integer witness chain (`AdmittedModel ->
     verify_plan -> PlanAdmission -> BoundArena`), `SessionInner`-guarded
     `EngineSession<'a, E: ModelExecutor, Idle | Prefilled | Dirty>` typestate,
     and ADTs immediately after `ENG-02` (followed in parallel by `ENG-03` and
     `FV-02`).
3. Update `verify_inference_contract.py`, `tools/lib/source_checks.py`,
   `tools/lib/contract_checks.py`, `tools/lib/policy_and_release.py`,
   `tools/protected-paths.yaml`, and
   `Tests/DecisionKitTests/InferenceRepositoryArchitectureTests.swift` in
   `unpolar-inference`, and wrap `UnpolarEngine.xcframework` inside `DecisionKit`
   via the canonical Swift module `UnpolarEngine` (in an isolated SwiftPM target
   separate from `LlamaRuntime`) as a thin Swift 6 adapter shell using
   non-copyable RAII handles (`UnpolarEngineHandle: ~Copyable`) inside
   `actor RustDecisionExecutor`, a non-actor `Sendable` `CancelFlag` backed by
   an atomic `uint8_t` byte per
   [`unpolar-ffi-abi.md`](../../specs/unpolar-ffi-abi.md) (so cancellation is
   never blocked behind the actor mailbox), immutable `Sendable`
   `UnpolarTokenizerHandle` + per-worker `UnpolarTokenizerScratch` for
   `PromptFitPort`, and exhaustive `switch` over the 13 `UnpolarStatus` codes
   with `throws(DecisionEngineError)`
   ([ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)):
   - Extend `tools/lib/source_checks.py` and `verify_inference_contract.py`
     (`PURE-01`, `LINT-01`, `SIZE-01`) to scan Rust/C++ sources under `crates/`
     (enforcing `#![no_std]`, `#![forbid(unsafe_code)]`, zero forbidden `std::`
     modules, zero unjustified `#[allow(...)]`, and `<= 1,000` lines).
   - Extend `tools/lib/contract_checks.py` (`MODEL-08`) to watch
     `crates/unpolar-core/**` alongside `contract/**` (explicitly keeping
     `formal/hardware-tcb.yaml`, `perf/perf-matrix-baselines/**`,
     `perf/parity-ref-b12110-*.jsonl`, and `perf/debug-tap-ref-b12110-*.jsonl`
     outside `contract/` under `POL-01` only so recalibrations never force
     breaking `contract/VERSION` MAJOR bumps).
   - Update `tools/lib/policy_and_release.py`, `tools/protected-paths.yaml`,
     and `Tests/DecisionKitTests/InferenceRepositoryArchitectureTests.swift`
     to recognize the R2 Cargo workspace, `MOD-01` modularity gate, and
     `UnpolarEngine` target without relaxing any R1 invariant.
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

- On `linux-opt-host`, run `cargo xtask check-modularity`, then
  `cargo check -p unpolar-core --no-default-features --target x86_64-unknown-linux-gnu`
  and `cargo test -p unpolar-core --target x86_64-unknown-linux-gnu`.
  Record the commit and results alongside the Apple build evidence.
- Compare a clean build with a repeat build in a second isolated worktree
  at the same commit using shared `CARGO_HOME` and `sccache`, separate
  `CARGO_TARGET_DIR` values and `CARGO_INCREMENTAL=0` for this comparison.
  Record elapsed time, cache hits and available RAM including editor load.
  Keep the interactive development profile independent of this experiment.
- Seeded modularity breaches (`unpolar-tokenizer -> ggml-sys`,
  `unpolar-arena -> ggml-sys`, `backend-ggml-cpu -> backend-ggml-metal`,
  `unpolar-ffi -> ggml-sys`, `unpolar-ffi -> unpolar-ggml-spi`, or a production
  crate depending on `unpolar-testkit`) fail `cargo xtask check-modularity`
  (`MOD-01`), every pure/independent crate passes independent `cargo check -p
  <crate> --no-default-features`, and `cargo xtask dev-check --module
  unpolar-core` completes in `< 30 s` running unit tests, `unpolar-testkit`
  contract suites, `Miri`, micro-benchmark, and `MOD-01`.
- `cargo deny check licenses advisories bans` and `THIRD_PARTY_NOTICES.txt`
  pass (`LIC-01`).
- A seeded unused function in a crate and a seeded unused Cargo dependency
  fail `verify-dead-code` (`DEAD-01`) and pass after removal; the
  `unpolar-ffi` `extern "C"` exports are allowlisted with reasons.
- Seeded illegal configs (`ios-decision` with Metal, `ios-decision` with CUDA,
  iOS `unpolar-ffi` dependency tree pulling `rayon` or `jemallocator`,
  `single_vocab_ownership: false` on iOS) fail `cargo xtask check-config`
  before compilation starts; workspace dev-deps inside `xtask` do **not**
  falsely trip the scoped `cargo tree -p unpolar-ffi --no-default-features
  --features <profile>` check.
- `cargo xtask check-formal --help` and dry-run CLI dispatch work cleanly and
  are ready for `FV-02`/`FV-03` harnesses.
- Seeded impure Rust code in `crates/unpolar-core` or `crates/unpolar-admission`
  (removing `#![no_std]` or importing `std::fs`/`std::time`) fails
  `verify_inference_contract.py` (`PURE-01`).
- Seeded C++ exception (`std::bad_alloc`, `std::runtime_error`) thrown inside a
  test C++ FFI shim returns `UNPOLAR_STATUS_OOM` / `UNPOLAR_STATUS_BACKEND`
  across `extern "C"` with zero `SIGABRT` / UB; concurrent session acquisition
  on one `UnpolarEngine*` returns `UNPOLAR_STATUS_BUSY`.
- Seeded forbidden linkage or forbidden symbol in an ABI-stub test slice fails
  `cargo xtask verify-artifact` (`BUILD-01`, `PERF-08`), confirming Mach-O
  leading-`_` normalization (canonical unprefixed C names in config).
- Seeded C-ABI header drift (modifying a field in `unpolar-ffi` without
  regenerating `unpolar_ffi.h`) fails `cargo xtask check-ffi-header`, and a
  Rust helper named `LlamaBpe` (`llama_bpe`) does **not** falsely trip
  `forbidden_symbols` while a seeded `llama_decode` C symbol fails `BUILD-01`.
- A seeded unlisted ggml diff, `ggml.patches[]` SHA-256 mismatch, patch entry
  missing `verify_test`, 6th active patch exceeding `max_active_patches: 5`, or
  release profile enabling `debug-tap` or `dev-telemetry` fails `cargo xtask
  check-config` / `verify-artifact` (`BUILD-01`), while a listed `POL-01`-approved
  patch entry with matching SHA-256, `upstream_pr`, and passing `verify_test`
  passes (`ADR-0084`, `ADR-0085`).
- The `unpolar-ffi` ABI stub builds cleanly for `ios-decision`,
  `macos-decision`, and `macos-cpu-ref` from declarative configs (linking
  `crates/ggml-sys` pinned to `b12110` once with zero duplicate `ggml_*`
  symbols and no double-bundled `libggml*.a`), assembles smoke
  `UnpolarEngine.xcframework` + `UnpolarReference.xcframework` preserving
  `PrivacyInfo.xcprivacy` in a SwiftPM target disjoint from `LlamaRuntime`,
  and emits matching `build-envelope.json` digests (`unpolar-engine-<sha>-<flags-hash>[-rN]`
  naming verified).
