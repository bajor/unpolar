---
id: "078p"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["078"]
owner_gate: true
status: Done
completed_at: 2026-12-30
completed_commit: "3c6fe28bee81e6827ad79dcd2cb023d654b0dbf1"
completed_ref: "https://entire.com/gh/bajor/-/trails/330/changes/unpolar-inference/44"
---
# 078p. Qualify iOS real-load Jetsam & `mmap` thrashing protocol (admitted `>= 8 GB` mobile floor)

**[design choice, amended 2026-12-24 by [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)]**
Extend the iOS qualification harness to measure `mmap` page faults and enforce
the mandatory R1 real-load Safari pressure gate before shipping iOS in R1
([ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)).
Because `UIRequiredDeviceCapabilities: iphone-performance-gaming-tier` admits
only iPhone 15 Pro and later (`>= 8 GB` RAM) **[assumption until 33.12 / P17
confirms gaming-tier on TestFlight]** and the lab owns an `8 GB` `iPad Air M3`
(`floor-mobile`) and `12 GB` `iPhone Air`, this gate targets the tightest
owned/admitted mobile floor (`8 GB` `floor-ipad` or an admitted `8 GB` iPhone
under 12–15 active Safari tabs; a 6 GB device is no longer a blocker).

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)
- [Validation protocol](../../29-device-performance.md#298-validation-protocol-and-pass-or-fail)
- [Experiment 33.4](../../33-r1-experiments.md#334-the-engine-in-a-safari-extension-handler)
- [Task 078](078-decision-runtime-qualification.md)

## Deliver

1. Extend the `bench/` iOS qualification harness (`github.com/bajor/unpolar-inference`)
   to capture and export per-item and per-session structured JSON + Markdown
   telemetry:
   - `phys_footprint` current and peak (`ledger_phys_footprint_peak`) strictly
     in **binary MiB**, with `cap_headroom_mib = 124.0 - peak_mib` and
     `jetsam_headroom_mib = 180.0 - peak_mib`.
   - **Major page faults:** `ru_majflt` (from `getrusage(RUSAGE_SELF, ...)`)
     and `task_events_info.pageins` delta per item and across the session to
     detect `mmap` weight thrashing under OS page-cache eviction.
   - **Prefill latency (`p50` / `p95` ms)** for state prefill (`seq 0`).
   - **Per-question latency (`p50` / `p95` ms)** after `llama_memory_seq_cp`.
2. Add a reproducible qualification script and runbook under `bench/scripts/`
   (and `bench/README.md`) encoding the **mandatory R1 iOS device gate**:
   - **Device & background pressure:** tightest owned/admitted mobile floor
     (`8 GB` `floor-ipad` `iPad Air M3` or admitted `8 GB` iPhone) with
     **12–15 active Safari tabs** open under realistic browsing memory pressure.
   - **Workload:** **20 sequential posts x 3–5 filters** (`3` = `ADR-0066`
     production cap; `4–5` = stress margin) executed inside the real
     `SafariWebExtensionHandler` using `BasalRuntime` + `pico-t`.
   - **Hard pass criteria:**
     - **0 Jetsam kills** (`per-process-limit` or `vnode`/`system` kill checked
       via `devicectl --domain-type systemCrashLogs` and in-flight marker).
     - **Peak `phys_footprint < 115 MiB`** (`cap_headroom_mib > 9.00 MiB`,
       `jetsam_headroom_mib > 65.00 MiB`).
     - Complete `ru_majflt` / `pageins`, prefill `p50`/`p95`, and
       post-`llama_memory_seq_cp` per-question `p50`/`p95` logged to a dated
       measurement record under `docs/measurements/`.
3. Preserve automated CI `floor-mobile` routing on `iPad Air M3` (`ADR-0065`)
   while making this real-load Safari tab-pressure qualification record an
   explicit R1 iOS release gate (`078b` / `079` / `064`). (R2 re-qualification
   on the Rust engine is owned by
   [ENG-05](../../r2-delivery/tasks/ENG-05-replace-llama-cpp-with-the-rust-engine.md)
   and [ENG-05b](../../r2-delivery/tasks/ENG-05b-unpolar-rust-engine-cutover-and-uvocab.md).)

## Verification and evidence

- Host unit/behavioral tests (`make check`): inline spec
  [078p-bdd](078p-bdd-ios-real-load-jetsam-mmap-qualification.md) verifies
  telemetry fields (`phys_footprint_peak_mib`, `ru_majflt`, `pageins`,
  `prefill_p50_ms`, `prefill_p95_ms`, `per_question_p50_ms`,
  `per_question_p95_ms`) and gate enforcement (`< 115 MiB`, `0` Jetsam kills).
- Physical device run on the tightest owned/admitted mobile floor (`@device`):
  `bench/scripts/run-ios-real-load-qualification.sh --tabs 12-15 --posts 20 --filters 3-5`
  producing a dated record under `docs/measurements/` with matched crash-log
  audit.

## Stop conditions

Any Jetsam kill, peak `phys_footprint >= 115 MiB`, missing `ru_majflt`/latency
telemetry, or unavailable mobile floor device blocks R1 iOS release (R1
TestFlight beta ships **macOS-only** per `ADR-0064` / `ADR-0069` rather than
waiving the gate or raising the cap).

## Acceptance

`bench/` logs peak MiB, `ru_majflt`/`pageins`, prefill `p50`/`p95`, and
post-`llama_memory_seq_cp` per-question latency, and the scripted real-load
Safari tab-pressure qualification passes on the tightest admitted mobile floor
(`>= 8 GB`) with `0` Jetsam kills and peak `phys_footprint < 115 MiB` (or
blocks iOS R1 truthfully).
