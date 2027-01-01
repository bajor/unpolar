---
name: device-perf
description: Use to run local on-device performance qualification for unpolar under tools/device-lock on the required physical floor devices (floor-mobile single device: iPhone Air first, iPad Air M3 fallback mandatory in R1, plus optional R1 / mandatory R2 floor-mac MacBook Air M4; ADR-0065, ADR-0073, ADR-0092, ADR-0099) — covering delivered launch_idle, inert_extension_bridge, and repeated lifecycle transition exploration now, and extending to PERF-01 engine benchmark, PERF-02 Safari scroll session, MODEL-05 on device, and battery sustained runs in task 079.
---

# device-perf

Product-local physical device performance qualification skill for
`github.com/bajor/unpolar` (tasks `026a` and `079`, gate `PERF-09`,
[section 29.8](../../../docs/architecture/29-device-performance.md#298-validation-protocol-and-pass-or-fail),
[ADR-0065](../../../docs/architecture/adr/0065-single-mobile-floor-device.md),
[ADR-0073](../../../docs/architecture/adr/0073-r1-informational-perf-regressions-and-ipad-only-perf-check.md),
and `ADR-0092` local-only device execution with zero self-hosted GitHub Actions runners).

## When to Run (Relevance Gate)

Run `device-perf` physical device workloads **only** on tickets that touch
`perf/**`, `performance/**`, `device_perf: true` hot paths, inference/model
runtime, Safari extension lifecycle/footprint, or explicit performance /
release-qualification gates (`026a`, `079`, `perf/*`, `bump/*`, release tags).
**Skip physical device runs completely** on docs-only, tooling/hooks, CI,
skills, non-hot-path UI, or pure unit/E2E harness tickets where on-device
performance cannot change.

## Prerequisites

1. Run strictly locally on the owner's Mac behind `tools/device-lock`
   (`ADR-0092`: zero self-hosted GitHub Actions runners). Connect physical
   floor devices over USB cable or local network via `devicectl` (wireless
   required for battery/Power Profiler runs), unlocked with Auto-Lock off,
   Developer Mode enabled, UI Automation ON, and the Unpolar Safari extension
   enabled (one-time manual step per device).
2. Confirm physical readiness before running benchmarks:
   ```sh
   .venv/bin/python tools/repo perf-run --device floor-mobile --doctor
   .venv/bin/python tools/repo perf-run --device floor-mac --doctor
   ```
   Never substitute an iOS Simulator (`026a-bdd` A2) for physical `floor-mobile`
   (`iPhone18,4` first, `iPad15,3` fallback per `ADR-0099`). If neither physical
   mobile device is available, record an explicit `outcome: "blocked"` record
   (`--write-blocked-record`), never a zero-cost result (`026a-bdd` B5).
3. Record OS build and Xcode/Swift versions with every measurement. On OS or
   tool version upgrades, record an explicit new baseline (`baseline_record: null`)
   rather than comparing across mismatched environments.
4. For kernel termination records when needed, only
   `sudo log collect --device-udid <udid>` is permitted as root. Because
   `devicectl device copy from --domain-type appGroupDataContainer` fails with
   CoreDevice error `7000/11007` on iPadOS (`M-2026-12-09`), export `.appex`
   telemetry via `XCUITest` attachments (`.xcresult`) or `appDataContainer`.
5. Energy runs (task `079`): devices on battery, connected over wireless
   debugging; Power Profiler reads `0` while charging.

## Delivered R1 Qualification Workloads (`026a`)

All delivered workloads are listed in `perf/workloads.yaml` (zero unscheduled
collection or training dependencies, `REL-01`, `026a-bdd` A3) and execute
exclusively behind `tools/device-lock`:

```sh
tools/device-lock acquire --device floor-mobile -- \
  .venv/bin/python tools/repo perf-run --device floor-mobile --workload launch_idle
tools/device-lock acquire --device floor-mobile -- \
  .venv/bin/python tools/repo perf-run --device floor-mobile --workload inert_extension_bridge

# Optional in R1 (ADR-0073); mandatory from R2 PERF-R2-01:
tools/device-lock acquire --device floor-mac -- \
  .venv/bin/python tools/repo perf-run --device floor-mac --workload launch_idle
tools/device-lock acquire --device floor-mac -- \
  .venv/bin/python tools/repo perf-run --device floor-mac --workload inert_extension_bridge
```

1. **`launch_idle` (`LaunchIdleSmokeBenchmarks`):** measures
   `app_launch_cold_ms`, `app_launch_warm_ms`, and `app_idle_memory_mib` with
   median, p95, stddev, and `cv_pct` noise/repeatability statistics against the
   pinned `origin/main` baseline for the same `(device, OS, tools, workload)`.
2. **`inert_extension_bridge` (`InertExtensionBridgeBenchmarks`):** measures
   `inert_extension_load_ms` and `synthetic_bridge_roundtrip_ms` (with the
   containing app closed) over the isolated `127.0.0.1:41973` loopback fixture,
   plus the indirect-risk repeated lifecycle transitions exploration
   (`testRepeatedInertExtensionLifecycleTransitionsExploration`) recording
   `lifecycle_retained_memory_mib`, `lifecycle_message_count`, and a structured
   `exploratory_check` tied to candidate `measured_commit`, `code_tree_hash`,
   and `build_digest` (`026a-bdd` B4).
3. **Verify locally and in portable CI:**
   ```sh
   make check-r1-performance CHECK_COMMITTED_HISTORY=1 BASE_SHA=origin/main
   make check-pre-push-perf
   ```
   `.githooks/pre-push` enforces `make check-pre-push-perf` on `perf/*`,
   `bump/*`, release tags, and perf-closure pushes while skipping docs-only
   commits via `tools/repo affected`. GitHub-hosted CI (`ubuntu-latest`)
   verifies committed schemas, freshness, exploratory records, and verdicts
   with zero self-hosted runners (`ADR-0092`).

## Engine Benchmark, Scroll Session & Sustained Runs (Extended in Task `079`)

Group I (`079`) extends `perf/workloads.yaml` and this skill with:

1. **Engine benchmark (`PERF-01`, `MODEL-05` on device):** 3 consecutive
   fresh-process completions per case over `perf/fixtures/engine-corpus-v1.jsonl`
   checking `PERF-08` envelope compliance, all-finite outputs within `0.01` of
   CPU reference, and kernel `ledger_phys_footprint_peak <= cap_mib`
   (`124 MiB` iOS `.appex`, `730 MiB` macOS XPC).
2. **Scroll session (`PERF-02`):** XCUITest over isolated synthetic
   `x-feed-v1.html` and `instagram-feed-v1.html` (`ADR-0062`), A/B against the
   extension pause setting, recording frame gaps, handler relaunches/min, and
   peak footprint.
3. **Sustained battery/thermal runs (release tier):** unplugged wireless
   saturated-duty + Power Profiler capture on `floor-mobile` (`iPhone Air` first,
   `iPad Air M3` fallback) and `2,100 s` `IOPSCopyPowerSourcesInfo` +
   `caffeinate -dimsu` + Power Profiler capture on `floor-mac` (`Mac16,12`).

## Outputs

- Append-only JSON records under `performance/measurements/` with explicit
  source (`measured_commit`, `code_tree_hash`), `build_digest`,
  `fixture_identity`, OS/tool versions, power/transport environment, sample
  statistics (`cv_pct`), baseline deltas, and `exploratory_check`.
- Sanitized call-path profiles under `performance/profiles/` (via
  `tools/repo perf-sanitize-profile`) when investigating past-threshold deltas.
- Zero device UDIDs, serial numbers, CoreDevice hostnames, Team IDs, emails,
  UUIDs, or local filesystem paths in any committed file.

## Never

- Substitute a simulator for a physical device row (`026a-bdd` A2).
- Record a blocked or unavailable measurement as a zero-cost `0` pass
  (`026a-bdd` B5).
- Widen tolerances, replace a failing baseline with the candidate, delete or
  rewrite committed records under `performance/measurements/`, or compare runs
  across mismatched OS/tool/workload identities.
- Use a sampled maximum as the kernel peak, or measure energy while charging.

## Acceptance

Every required floor device (`floor-mobile` in R1; `floor-mobile` + `floor-mac`
in R2 `PERF-R2-01`) has fresh physical measurements for every delivered
workload in `perf/workloads.yaml` plus `exploratory_check` evidence, or an
explicit `outcome: "blocked"` record; `make check-r1-performance
CHECK_COMMITTED_HISTORY=1 BASE_SHA=origin/main` passes with zero identifier
leaks and zero self-hosted runners.
