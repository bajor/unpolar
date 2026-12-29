---
type: Issue
id: "ENG-R6-01"
trail: ENG
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-04b", "ENG-05b", "BYOM-05", "ANE-01", "082a", "FV-04"]
owner_gate: false
status: Deferred
release: R6
---
# ENG-R6-01. Full `windows-cuda` and `linux-cuda` engine builds and CI CUDA runners (R6)

**[user requirement, 2026-12-24 UTC; Deferred to R6 per ADR-0084 and ADR-0089]**
Holds dedicated `windows-cuda` and `linux-cuda` builds (CUDA Toolkit installation,
`crates/backend-ggml-cuda`, `windows-latest` and `ubuntu-latest` CI CUDA
runners, `dumpbin`/`ldd` `BUILD-01` audits, and optional RunPod CUDA
`perf-matrix` runs) in **R6** alongside open model tuning. If `R4-01` elects to
ship CUDA on R4 desktop, that CUDA backend scope is added directly to `R4-02`
while this card retains RunPod CUDA benchmarking or is explicitly withdrawn by
ADR (never shifting `ENG-R6-01` across release order; R4 desktop builds
otherwise use `ggml-cpu` and cross-vendor `ggml-vulkan` per
[ADR-0089](../../adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md),
[ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md),
and [section 37](../../37-cross-platform-and-browser-limits.md)).
([ADR-0076](../../adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md),
[ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)).

During R2 (`ENG-04`), Rust core portability is guarded cheaply via
`cargo check --target x86_64-unknown-linux-gnu` (and optionally
`x86_64-pc-windows-msvc` without CUDA SDK) without maintaining CUDA runner
toolchains before the mid-2027 milestone.

## Read first

- [ADR-0076](../../adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md)
- [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)
- [ENG-04](ENG-04-pluggable-backend-adapters-apple-and-cuda.md),
  [ENG-04b](ENG-04b-qwen35-hybrid-graph-and-sliced-lm-head.md), and
  [ENG-05b](ENG-05b-unpolar-rust-engine-cutover-and-uvocab.md)
- [engine-build-config.example.yaml](../../specs/engine-build-config.example.yaml)
- [engine-perf-matrix.example.yaml](../../specs/engine-perf-matrix.example.yaml)

## Deliver

1. Implement `crates/backend-ggml-cuda` over shared `crates/ggml-sys` (`cuda`
   feature, configurable `cuda_archs` `80`/`86`/`89`/`90`) behind the existing
   `unpolar-core` backend trait with zero changes to `unpolar-core`.
2. Enable the `windows-latest` (`windows-cuda`: `.dll`, `.lib`, `.h`, CLI,
   `dumpbin /dependents`) and `ubuntu-latest` (`linux-cuda`: `.so`, `.a`, `.h`,
   `decisions` CLI used by R6 `unpolar-post-training` RunPod calibration and
   study evaluation per
   [ADR-0090](../../adr/0090-decouple-from-basal-from-r2-onward.md), `ldd`) jobs
   in the `unpolar-inference` GitHub Actions build matrix driven by
   `cargo xtask build` and `cargo xtask verify-artifact` (`BUILD-01`). Expose an
   explicit raw/uncalibrated option-logit readout mode (`decisions eval
   --raw-logits`, requiring no calibration file) and a deterministic prompt-
   rendering dump subcommand (`decisions render-prompt`, emitting exact
   `unpolar-core` prompt string, post-NFC `token_ids`, `state_end`, and option
   `code_ids`) across the macOS and Linux `decisions` CLIs so `L0-05` fits
   temperature calibration and verifies synthetic tiny-fixture train/serve
   prompt parity directly against the single pinned `unpolar-inference` engine
   with zero second inference implementation (`TOOL-01`).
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
- `decisions eval --raw-logits` emits pre-temperature option logits without
  requiring a calibration file on both macOS and Linux CLIs, a fixture parity
  test confirms applying a fitted temperature to `--raw-logits` matches
  calibrated `decisions` readout within `1e-5`, and `decisions render-prompt`
  reproduces frozen `contract/basal-format2/` and `contract/declarative-v2/`
  golden fixtures (keyed by `(decision_contract, canonical_vocab_sha256,
  render_config_sha256)` per
  [`uvocab-v1-format.md` §3.1](../../specs/uvocab-v1-format.md#31-render_config_sha256-framing-dec-01--tool-01-golden-fixture-key))
  byte- and token-exactly.
- `linux-cuda` RunPod runs report `optional` rows keyed by GPU type without
  blocking merges; `windows-cuda` is reported as `not measured` (`build-only`)
  until an owned Windows NVIDIA machine joins the pool.

## Stop conditions

Do not start before R2 (`ENG-04b`, `ENG-05b`) and R5 (`BYOM-05`, `ANE-01`,
`082a`, `FV-04`) complete and R6 begins. Never start a RunPod pod without an
owner-approved GPU-hour budget.
