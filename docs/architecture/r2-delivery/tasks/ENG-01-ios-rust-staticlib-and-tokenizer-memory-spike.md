---
type: Issue
id: "ENG-01"
trail: ENG
repository: github.com/bajor/unpolar-inference
depends_on: ["PERF-R2-01", "POL-R2-01", "CI-R2-01"]
owner_gate: true
status: Deferred
release: R2
---
# ENG-01. Physical iOS Safari Extension memory spike for Rust `staticlib` and Single Vocab Ownership

**[design choice, 2026-12-18 UTC; owner gate before full iOS Rust migration]**
Measures the real dirty-memory (`phys_footprint`) and stability overhead of
linking a minimal Rust `staticlib` and an independent `mmap`-backed Rust
tokenizer into the real `SafariWebExtensionHandler` on `floor-ipad`
(`iPad Air M3`) before migrating `DecisionKit` internals to the shared Rust
core ([ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md),
[research 2026-12-18](../../research/2026-12-18-r2-modular-rust-engine-and-configurator.md)).

## Read first

- [ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md) and [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
- [Research 2026-12-18: Rust overhead on iOS Safari Extension](../../research/2026-12-18-r2-modular-rust-engine-and-configurator.md#3-rust-memory-overhead-in-ios-safari-web-extension-180-mib-jetsam--124-mib-cap)
- [Section 29.4 Memory ledger](../../29-device-performance.md#294-memory-ledger-and-weight-mapping) and [Section 29.8 Validation protocol](../../29-device-performance.md#298-validation-protocol-and-pass-or-fail)
- [Unpolar FFI ABI contract](../../specs/unpolar-ffi-abi.md) and [`.uvocab` v1 binary format](../../specs/uvocab-v1-format.md)
- [M-2026-12-09 Safari handler baseline](../../measurements/2026-12-09-review-measurements/index.md)

## Deliver

1. Build a minimal Rust `staticlib` (`aarch64-apple-ios`) under the embedded
   profile of
   [`engine-build-config.example.yaml`](../../specs/engine-build-config.example.yaml):
   - feature-gated `TrackingSystemAlloc` wrapping `std::alloc::System` (per-thread
     tracking; hard-fail in `strict-alloc-audit`, true fail-open + diagnostic
     counter in prod per [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md))
   - `opt-level = "s"`, `lto = true`, `codegen-units = 1`, `strip` on final linked binary
   - workspace strict lints (`clippy::unwrap_used`, `expect_used`, `panic`,
     `indexing_slicing`, `arithmetic_side_effects`), fallible `try_reserve`
     allocations, zero `tokio`/`rayon`/`jemalloc`/`mimalloc`/JSON-DOM vocab crates.
2. Link the Rust `staticlib` + prototype `mmap`-backed `.uvocab` v1 reader
   conforming to [`uvocab-v1-format.md`](../../specs/uvocab-v1-format.md) into
   the `bench/` `SafariWebExtensionHandler` harness and run two measurements on
   physical `floor-ipad` (`iPad Air M3`, three fresh processes each, section 29.8):
   - **Case A (baseline delta):** Rust `staticlib` linked alongside existing
     `llama.cpp` `pico-t` decode without removing `llama_vocab`.
   - **Case B (Single Vocab Ownership):** `unpolar-tokenizer` owns the read-only
     `mmap` `.uvocab` v1 vocabulary
     ([`uvocab-v1-format.md`](../../specs/uvocab-v1-format.md)) and `llama.cpp`
     skips allocating `llama_vocab` (`14.02 MiB` baseline) to prove dirty-page
     headroom on physical hardware (full `TOK-01` Hugging Face parity belongs
     to `ENG-03`, though `ENG-01`'s `.uvocab` reader should be structured as
     `ENG-03`'s seed to avoid throwaway work). **Note on `skip_vocab`:**
     upstream `llama.cpp b12110` does not expose a `skip_vocab` flag in
     `llama_model_params`; Case B uses a one-off, isolated spike-branch patch
     solely to measure physical headroom in `ENG-01` (never merged into R1
     `main`; in R2 `ENG-05` removes `llama.cpp` and `llama_vocab` completely per
     [ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)).
3. Verify fail-open flat C-ABI (`extern "C"`) FFI resilience per
   [`unpolar-ffi-abi.md`](../../specs/unpolar-ffi-abi.md): C++ shim wrappers
   catch all exceptions (`try/catch` -> `UNPOLAR_STATUS_OOM` /
   `UNPOLAR_STATUS_BACKEND` / `UNPOLAR_STATUS_UNKNOWN`, zero unwinding across
   FFI), Rust compiles with `panic = "abort"` (in `[profile.release]`) and
   fallible `try_reserve`, and seeded null pointers, malformed UTF-8, oversized
   inputs (`> 2,400 B`), simulated C++ `std::bad_alloc`, and Rust allocation
   errors return typed `UnpolarStatus` codes to Swift with zero `SIGABRT`.
4. Record a dated measurement record in `unpolar-inference/docs/measurements/`
   with `ledger_phys_footprint_peak` (MiB), `cap_headroom_mib`, `jetsam_headroom_mib`,
   binary size delta, post-free footprint, **physical C/C++
   `malloc_statistics_t.size_in_use` (all zones via `malloc_get_all_zones` +
   `vm_deallocate`) and `ledger_phys_footprint` bounded-delta stability across
   `eval_item` iterations `10..100..200` on one fixed worst-case prompt**
   (`delta(10->200) <= max_jitter_kib && delta(100->200) <= max_jitter_kib`,
   accounting for `ggml-blas` `std::async` jitter, e.g. `16..64 KiB`, to
   calibrate `ios-decision` CPU `native_alloc_stability.max_jitter_kib` in
   `formal/hardware-tcb.yaml`; `macos-decision` Metal jitter is calibrated
   separately in `ENG-04`/`PERF-R2-02` per
   [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)),
   `calibrated_on` (`device_model`, `os_version`, `os_build`, `ggml_tag`), and
   the initial calibrated iOS TCB residuals (`os_baseline_mib`,
   `mapped_overhead_mib`, and clean pre-hot-path `allocator_slack_mib` without
   the legacy `~2.77 MiB` `os_baseline_mib` double-count, **tightening
   `allocator_slack_mib` from the legacy `13.00 MiB` down to the measured value
   + at most `2.00 MiB` margin** per
   [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md))
   to seed `POL-01`-protected `formal/hardware-tcb.yaml` (kept outside
   `contract/` so recalibrations never force a `MODEL-08` MAJOR bump) in
   [FV-01](FV-01-formal-verification-adr-tcb-schema-and-skills.md)
   ([ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md)),
   and obtain explicit owner approval before `ENG-02` begins. (Note: `ENG-01`
   is decoupled from `DEAD-R2-01` and `ARCH-SYNC-R2-01` so iPad Rust headroom
   can be validated early once R1 `065a` closes and start gates (`PERF-R2-01`,
   `POL-R2-01`, `CI-R2-01`) permit.)

## Verification and acceptance

- **Case A** `delta_peak_mib <= +2.0 MiB` vs the R1 `floor-ipad` handler baseline.
- **Case B (Single Vocab Ownership)** achieves `delta_peak_mib <= 0.0 MiB`
  (net reduction or neutral footprint vs `llama_vocab`) and stays strictly
  `<= 124 MiB` (`< 115 MiB` real-load gate), with post-free footprint `<= 20 MiB`.
- Zero `Metal` symbols (`nm` / `otool -L`) and zero `SIGABRT` across negative FFI cases.
- If the spike exceeds budget on physical hardware, stop and present evidence to
  the owner rather than proceeding to `ENG-02`.
