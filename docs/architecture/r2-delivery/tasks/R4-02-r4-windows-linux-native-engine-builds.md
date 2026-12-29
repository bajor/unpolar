---
type: Issue
id: "R4-02"
trail: R4-PLAT
release: R4
repository: github.com/bajor/unpolar-inference
depends_on: ["R4-01"]
owner_gate: false
execution_host: "any_with_bridge"
required_devices: ["floor-windows", "floor-linux"]
status: Deferred
---
# R4-02. Native Rust engine builds, backend adapters, and `PERF-13` baselines for Windows 11 and Linux (inheriting R3 optimized engine)

**[user requirement, 2026-12-26 UTC; swapped to R4 by [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md); Deferred to R4; [ADR-0089](../../adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md), [ADR-0093](../../adr/0093-r3-add-firefox-desktop-and-android-companion.md)]**
Builds, qualifies, and locks per-configuration `PERF-13` baselines in
`github.com/bajor/unpolar-inference` for the desktop R4 profiles approved in
[`R4-01`](R4-01-r4-cross-platform-browser-limits-and-hardware-floor-study.md):
Windows 11 x64 and Linux x86_64 — directly inheriting R3's optimized Rust
engine (macOS Chrome/Firefox reuse R2/R3's `macos-decision` Metal/CPU engine,
and the Android `arm64` CPU engine profile lives in separate card
[`R4-06`](R4-06-r4-android-arm64-engine-profile.md)) — without modifying the
`#![no_std]` `unpolar-core` or regressing any Apple profile.

## Read first

- [Task R4-01](R4-01-r4-cross-platform-browser-limits-and-hardware-floor-study.md)
  (approved R4 profiles, backend choices, and owned floor devices)
- [ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md),
  [ADR-0076](../../adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md),
  [ADR-0089](../../adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md),
  [ADR-0093](../../adr/0093-r3-add-firefox-desktop-and-android-companion.md), and
  [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)
- [Section 37](../../37-cross-platform-and-browser-limits.md)
- [`device-reachability.example.yaml`](../../specs/device-reachability.example.yaml),
  [`engine-build-config.example.yaml`](../../specs/engine-build-config.example.yaml), and
  [`engine-perf-matrix.example.yaml`](../../specs/engine-perf-matrix.example.yaml)

## Deliver

1. **Pluggable backend adapters over shared `crates/ggml-sys` (`MOD-01`, `BUILD-01`):**
   - Add the `R4-01`-approved desktop backend adapter crate(s)
     (`backend-ggml-cpu` and/or `backend-ggml-vulkan` for Windows 11 and Linux
     — dedicated CUDA stays in R6 `ENG-R6-01`) over the single shared
     `crates/ggml-sys` without violating `MOD-01` crate DAG isolation.
   - Add declarative profiles in `engine-build-config.yaml` for:
     - `windows-decision` (`x86_64-pc-windows-msvc`: `.dll`/`.lib`/CLI,
       `dumpbin /dependents` `BUILD-01` audit), and
     - `linux-decision` (`x86_64-unknown-linux-gnu`: `.so`/`.a`/CLI, `ldd`
       `BUILD-01` audit).
2. **CI cross-platform build matrix (`BUILD-01`, `MOD-01`, `TOK-02`):**
   - Enable `windows-latest` and `ubuntu-latest` build jobs in
     `unpolar-inference` CI driven by `cargo xtask build` and
     `cargo xtask verify-artifact`, checking `forbidden_links`/`forbidden_symbols`
     and `MODEL-05` parity (`<= 0.01` vs `macos-cpu-ref`) on every target.
3. **Owned floor-laptop `PERF-13` baselines (`DEV-REACH-01`, `REQ-CROSS-PLATFORM-LIMITS`, `REQ-PLATFORM-FLOOR`):**
   - Verify `DEV-REACH-01` reachability for owned `floor-windows` and
     `floor-linux` no-dGPU laptops (as admitted by `R4-01`, plus optional GPU
     comparison rows), register them in `engine-perf-matrix.yaml` for both `en`
     and `pl` (`storage_char_limit: 1200`, `item_latency_p95_max_ms: 5000`),
     record owner-approved initial baselines, and verify zero regression on all
     existing Apple rows.
   - Feed baseline `PhaseTimingsUs` directly into [`R4-05`](R4-05-r4-windows-linux-vulkan-and-android-arm64-optimizations.md)
     for Vulkan / iGPU optimization.

## Verification and acceptance

- All `R4-01`-admitted desktop engine profiles build cleanly from one
  `crates/ggml-sys`, pass `MOD-01`, `BUILD-01`, `TOK-02`, `DEV-REACH-01`, and
  `MODEL-05` parity checks, and record `PERF-13` EN+PL baselines on owned
  `floor-windows` and `floor-linux` hardware.
- Inline behavioral tests (`@task-R4-02`, `@REQ-CROSS-PLATFORM-LIMITS`,
  `@REQ-PLATFORM-FLOOR`) verify ISA/memory admission and artifact contracts.

## Stop conditions

Do not start before `R4-01` is owner-approved. Keep Android `arm64` engine work
isolated in `R4-06` and Vulkan/Android optimizations in `R4-05`; do not add
BYOM, MoE, or training features. Any unowned target must stay `build-only`
("not measured").
