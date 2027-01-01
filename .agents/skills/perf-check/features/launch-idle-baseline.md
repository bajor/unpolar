# Physical Launch & Idle Baseline Capture

## Sub-features

- Read-only device & toolchain preflight (`--doctor`) on required `floor-mobile` (single device: `iPhone Air` `iPhone18,4` first, `iPad Air M3` `iPad15,3` fallback per ADR-0099) and optional `floor-mac` (`Mac16,12`, optional in R1 per ADR-0073).
- Physical `LaunchIdleSmokeBenchmarks` execution (`app_launch_cold_ms`, `app_launch_warm_ms`, `app_idle_memory_mib`) behind shared `/tmp/unpolar-device-locks/<device>.lock`.
- Automatic matching against the newest accepted `main` baseline with identical `(device_class, os_version, tool_versions, workload)`, or explicit `new baseline` when none matches (including OS/tool upgrades).

## How to get to it (user POV)

An engineer or agent preparing a `main`, `nightly`, `release`, `perf/*`, or `bump/*` verification run checks that `floor-mobile` (`iPhone Air` first, `iPad Air M3` fallback) is ready, captures fresh launch and idle memory measurements for the exact code commit, and records deltas against `perf/budgets.yaml` `bootstrap_tolerances.launch_idle` (informational in R1 per ADR-0073).

## Driving it with tools/repo

```sh
.venv/bin/python tools/repo perf-run --device floor-mobile --doctor
.venv/bin/python tools/repo perf-run --device floor-mobile --workload launch_idle
make check-r1-performance CHECK_COMMITTED_HISTORY=1 BASE_SHA=origin/main
```

Observable end state: a new JSON file under `performance/measurements/` for `floor-mobile` carrying `measured_commit`, `code_tree_hash`, `build_digest`, raw samples, statistics, P01a value fields, and baseline comparison (or `baseline_record: null` for a new baseline), passing `check-r1-performance` with exit `0`.

## Gotchas

- If neither physical `iPhone Air` (`iPhone18,4`) nor physical `iPad Air M3` (`iPad15,3`) is connected, unlocked, and has UI Automation enabled, `--doctor` and `perf-run` exit `2` (`PERF-09: BLOCKED`). Never substitute a simulator.
- `floor-mac` is optional for R1 `PERF-09` / `perf-check` (ADR-0073); if run opportunistically, it requires an unlocked macOS GUI session and `automationmodetool enable-automationmode-without-authentication`.
- An OS or Xcode/Swift version change must record `baseline_record: null` (`os_or_tool_version_changed`), never a comparison against an older OS/tool baseline.
