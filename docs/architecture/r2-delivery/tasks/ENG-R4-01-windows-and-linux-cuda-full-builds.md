---
type: Issue
id: "ENG-R4-01"
trail: ENG
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-04", "ENG-05", "BYOM-05"]
owner_gate: false
status: Deferred
release: R4
---
# ENG-R4-01. Full `windows-cuda` and `linux-cuda` engine builds and CI CUDA runners (R4)

**[user requirement, 2026-12-24 UTC; Deferred to R4 per ADR-0084]**
Moves full `windows-cuda` and `linux-cuda` builds (CUDA Toolkit installation,
`crates/backend-ggml-cuda`, `windows-latest` and `ubuntu-latest` CI build
runners, `dumpbin`/`ldd` `BUILD-01` audits, and optional RunPod CUDA
`perf-matrix` runs) out of R2 into **R4**, because R2 ships Apple platforms
only and the device pool holds no Windows machine or owned NVIDIA GPU
([ADR-0076](../../adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md),
[ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)).

During R2 (`ENG-04`), Rust core portability is guarded cheaply via
`cargo check --target x86_64-unknown-linux-gnu` (and optionally
`x86_64-pc-windows-msvc` without CUDA SDK) without maintaining CUDA runner
toolchains before the June 2027 talk.

## Read first

- [ADR-0076](../../adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md)
- [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)
- [ENG-04](ENG-04-pluggable-backend-adapters-apple-and-cuda.md)
- [engine-build-config.example.yaml](../../specs/engine-build-config.example.yaml)
- [engine-perf-matrix.example.yaml](../../specs/engine-perf-matrix.example.yaml)

## Deliver

1. Implement `crates/backend-ggml-cuda` over shared `crates/ggml-sys` (`cuda`
   feature, configurable `cuda_archs` `80`/`86`/`89`/`90`) behind the existing
   `unpolar-core` backend trait with zero changes to `unpolar-core`.
2. Enable the `windows-latest` (`windows-cuda`: `.dll`, `.lib`, `.h`, CLI,
   `dumpbin /dependents`) and `ubuntu-latest` (`linux-cuda`: `.so`, `.a`, `.h`,
   CLI, `ldd`) jobs in the `unpolar-inference` GitHub Actions build matrix
   driven by `cargo xtask build` and `cargo xtask verify-artifact` (`BUILD-01`).
3. Wire the optional RunPod CUDA `cargo xtask perf-matrix` runner in
   `unpolar-inference` under [ADR-0050](../../adr/0050-runpod-training-and-device-tests.md)
   as amended by [ADR-0076](../../adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md)
   (digest-pinned image, no user data or write credential, owner-approved
   GPU-hour budget in run manifest; `linux-cuda` rows stay `optional` and
   `windows-cuda` stays `build-only` until owned hardware joins the pool).
4. Verify `MODEL-05` (`<= 0.01` vs `macos-cpu-ref`) and `TOK-02` on CUDA builds.

## Verification and acceptance

- `windows-cuda` and `linux-cuda` build cleanly with a single `crates/ggml-sys`
  compilation (zero duplicate `ggml_*` symbols) and pass `BUILD-01`
  (`dumpbin`/`ldd`, zero `llama`/`Metal` linkage, valid `build-envelope.json`).
- `linux-cuda` RunPod runs report `optional` rows keyed by GPU type without
  blocking merges; `windows-cuda` is reported as `not measured` (`build-only`)
  until an owned Windows NVIDIA machine joins the pool.

## Stop conditions

Do not start before R2 completes (`ENG-04`, `ENG-05`) and R4 begins. Never
start a RunPod pod without an owner-approved GPU-hour budget.
