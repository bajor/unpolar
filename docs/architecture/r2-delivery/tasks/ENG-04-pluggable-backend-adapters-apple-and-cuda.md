---
type: Issue
id: "ENG-04"
trail: ENG
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-03", "FV-02"]
status: Deferred
release: R2
---
# ENG-04. Pluggable backend adapter crates (Apple CPU/Metal, Windows/Linux CUDA, ANE slot) and multi-OS build matrix

**[design choice, 2026-12-18 UTC]** Implements the independent,
compile-time-selectable compute backend adapter crates behind `unpolar-core`'s
backend trait and wires the declarative GitHub Actions build matrix producing
target-specific libraries for Apple and CUDA platforms
([ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md),
[engine-build-config.example.yaml](../../specs/engine-build-config.example.yaml)).
**[user requirement, 2026-12-18 UTC]** The adapters are modular so the
engine can later be built natively for other platforms (Windows, Android,
Linux) and device classes without changing the core; a new platform adds
a profile and, at most, an adapter over an existing kernel library
([ADR-0076](../../adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md)).

## Read first

- [ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md)
- [ENG-02](ENG-02-rust-core-and-declarative-build-configurator.md) and [ENG-03](ENG-03-independent-tokenizer-and-deterministic-checks.md)
- [ANE-01](ANE-01-coreml-ane-mlstate-backend.md) and [DTI-02](DTI-02-deterministic-engine.md)
- [Section 34.6 Gate G1](../../34-inference-optimization.md#346-gate-g1-patch-llamacpp-or-write-an-engine)

## Deliver

1. Implement thin backend adapter crates selected exclusively via Cargo
   features from `engine-build-config.yaml` (existing kernels only, none of the
   project's own). All ggml adapters share **one** `crates/ggml-sys` build crate
   (parameterized by Cargo features `cpu`, `accelerate`, `metal`, `cuda`) so
   profiles enabling two ggml backends (`macos-decision`, `windows-cuda`,
   `linux-cuda`) compile CMake `ggml` exactly once with zero duplicate `ggml_*`
   linker symbols, while every C++ shim crossing `extern "C"` catches all
   exceptions (`try/catch` -> typed error codes):
   - `crates/backend-ggml-cpu`: thin adapter over `crates/ggml-sys` (`cpu` +
     optional `accelerate` feature for `ios-decision`, `macos-cpu-ref`,
     Linux/Windows CPU fallback), read-only `mmap`, no ggml `CPU_REPACK` buffer
     type, zero `mlock`, single-sequence decode, Single Vocab Ownership.
   - `crates/backend-ggml-metal`: thin adapter over `crates/ggml-sys` (`metal`
     feature for `macos-decision` XPC service only; `compile_error!` guard if
     targeted at `ios` / `.appex`).
   - `crates/backend-ggml-cuda`: thin adapter over `crates/ggml-sys` (`cuda`
     feature for `windows-cuda` and `linux-cuda` targets, configurable `cuda_archs`).
   - Independent non-ggml extension slot (documented trait contract, zero
     dependency on `crates/ggml-sys`): `crates/backend-coreml-ane` (delivered by
     `ANE-01`). The optional `backend-custom-pico` is withdrawn: the project
     writes no kernel
     ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)).
   - Every adapter links ggml's backend, not llama.cpp's model layer
     (`llama_model`, `llama_context`, `llama_vocab`), so the Rust core
     builds each model's graph itself (ADR-0075).
   - The forward graphs of both bundled defaults (`pico-t` on iOS/iPadOS,
     `basal-omni-pico` on macOS) in the Rust core, built from ggml
     operations through these adapters on pre-allocated Static Arenas validated
     by `verify_plan` (`BoundedArenaBackend`, `0 B` Rust heap alloc during
     `eval_item` via `TrackingSystemAlloc`, [FV-02](FV-02-static-arena-verify-plan-zero-alloc-and-ffi-kani.md),
     [ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md)),
     with the tokenizer of ENG-03 and the
     core's option-code readout. An operation ggml's graph API does not
     expose is recorded as a refusal, never written as a kernel.
2. Add the multi-OS GitHub Actions build matrix driven by `cargo xtask`:
   - `macos-26`: builds and verifies `ios-decision` (`XCFramework`, zero Metal),
     `macos-decision` (`XCFramework`, Metal), and `macos-cpu-ref` (CLI/ref).
   - `windows-latest`: builds and verifies `windows-cuda` (`.dll`, `.lib`, `.h`, CLI).
   - `ubuntu-latest`: builds and verifies `linux-cuda` (`.so`, `.a`, `.h`, CLI).
   Each artifact publishes its `build-envelope.json` and passes `BUILD-01`
   linkage checks (`nm`/`otool -L`/`dumpbin`/`ldd`).
   Each built profile has its configurations in
   [`engine-perf-matrix.example.yaml`](../../specs/engine-perf-matrix.example.yaml)
   (`required`, `optional` or `build-only`), which
   [PERF-R2-02](PERF-R2-02-engine-configuration-performance-matrix.md)
   turns into gate PERF-13.
3. Verify numerical parity (`MODEL-05 <= 0.01` vs `macos-cpu-ref`) across
   each built profile, record same-device repeatability as input to DTI-01,
   plus physical `floor-ipad` (`<= 124 MiB`, `< 115 MiB` real-load gate) and
   `floor-mac` (`<= 730 MiB` XPC service) runs (`PERF-01`, `PERF-11`).
   `DEC-03` (built by DTI-02) and the Rust core's `PERF-08` settings check
   are first required in ENG-05 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)).

## Verification and acceptance

- Every configured profile builds independently from one declarative config
  (including multi-backend `macos-decision`, `windows-cuda`, and `linux-cuda`
  linking `crates/ggml-sys` once with zero duplicate `ggml_*` symbols) and
  passes `BUILD-01` (`forbidden_links` empty) and `TOK-02` (Single Vocab
  Ownership + 3-tier checks).
- Attempting to compile `backend-ggml-metal` for `ios-decision` or
  `backend-ggml-cuda` for Apple fails deterministically at config check and
  compile time.
- The Rust core builds the forward graphs of both bundled defaults
  (`pico-t`, `basal-omni-pico`) from ggml operations; an operation ggml's
  graph API does not expose is recorded as a refusal with the operation's
  name, and ENG-05 does not start until both graphs build.
- Physical `floor-ipad` and `floor-mac` runs meet `PERF-01`, `PERF-11` and
  `MODEL-05` parity against `macos-cpu-ref`, with repeatability recorded for
  DTI-01; CUDA profiles pass host/GPU `MODEL-05` and `TOK-02` verification.
