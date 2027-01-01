---
name: perf-check
description: Use on main, nightly, release, perf/*, and bump/* runs (or before finishing any change touching platform/apple, perf/, or device_perf modules) to run physical benchmarks on floor-mobile (single device: iPhone Air first, iPad Air M3 fallback per ADR-0099; floor-mac optional in R1 per ADR-0073), record append-only history under performance/measurements/, compare against matching baselines, report R1 slowdown deltas informationally (without blocking merges until R2 PERF-R2-01), investigate past-threshold deltas with cause and sanitized performance/profiles/ call paths, and run bounded indirect-risk exploration. Never reports pass for a missing floor-mobile measurement and never defers floor-mobile to CI.
---

# perf-check

Product-local R1 verification skill for `github.com/bajor/unpolar` (gate `PERF-09`, [section 29.8.1](../../../docs/architecture/29-device-performance.md#2981-r1-pre-publication-regression-check), [ADR-0064](../../../docs/architecture/adr/0064-architecture-review-hardening.md), [ADR-0065](../../../docs/architecture/adr/0065-single-mobile-floor-device.md), [ADR-0073](../../../docs/architecture/adr/0073-r1-informational-perf-regressions-and-ipad-only-perf-check.md), and binary MiB caps in `perf/budgets.yaml`).

## R1 Hardware Constraints & Scope

| Profile | Physical device (R1 `PERF-09` status) | Peak footprint cap (MiB) | Delivered R1 workload |
|---|---|---:|---|
| `ios-decision` | `floor-mobile` (single device: `iPhone Air` `iPhone18,4` first, `iPad Air M3` `iPad15,3` fallback per ADR-0099, **required**, USB or local network) | `124 MiB` (`180 MiB` Jetsam limit) | `launch_idle` (`app_launch_cold_ms`, `app_launch_warm_ms`, `app_idle_memory_mib`) |
| `macos-decision` | `floor-mac` (`Mac16,12`, **optional in R1** per ADR-0073; macOS unit+UI tests stay in GitHub Actions `macos-26` CI) | `730 MiB` (persistent XPC service) | `launch_idle` (`app_launch_cold_ms`, `app_launch_warm_ms`, `app_idle_memory_mib`) |

- **Gated branches/runs:** `main`, `nightly`, `release`, `perf/*`, and `bump/*`.
- **R1 informational slowdown policy (ADR-0073):** In R1, slowdown deltas past `max_regression_pct` are recorded and reported informationally (requiring `cause` attribution) and **never block merging**. Merge-blocking enforcement on larger regressions past `max_regression_pct` (while still allowing small deviations within tolerance) moves to R2 card `PERF-R2-01`.
- **When to run (relevance gate):** Run physical `floor-mobile` benchmarks **only** on `main`, `nightly`, `release`, `perf/*`, and `bump/*` runs or tickets that actually touch `perf/`, `device_perf: true` modules, model/inference hot paths, or Apple runtime lifecycle. Skip physical device execution completely on unrelated feature, tooling, E2E harness, CI, skills, or docs-only tickets.
- **Exclusions:** `docs-only` changes (every changed path owned exclusively by module `docs`) report `PERF-09: not-applicable` and require zero device runs. Never blocks local `pre-push` on ordinary feature PRs.
- **No simulator substitution, no CI deferral:** If neither physical `iPhone Air` (`iPhone18,4`) nor physical `iPad Air M3` (`iPad15,3`) is available, unlocked, and signed on a perf-gated run, report **blocked** and fail the run. Never report pass for a missing `floor-mobile` measurement.

## Launch

Benchmarks build and launch the real `Unpolar.app` bundle via `xcodebuild test` (`LaunchIdleSmokeBenchmarks` in `UnpolarIOSUITests`, plus optional `UnpolarMacOSUITests`) using external `apple-dev` storage (`DerivedData` outside the repository) and per-device OS locks (`/tmp/unpolar-device-locks/<device>.lock`):

```sh
.venv/bin/python tools/repo perf-run --device floor-mobile --workload launch_idle
# Optional in R1 (ADR-0073):
# .venv/bin/python tools/repo perf-run --device floor-mac --workload launch_idle
```

- Preconditions: active `floor-mobile` (`iPhone Air` first, `iPad Air M3` fallback) unlocked with Auto-Lock off and **Settings -> Developer -> Enable UI Automation** ON; Apple Development signing available (never store Team IDs, signing identities, or device UDIDs in tracked files). Optional `floor-mac` runs require an unlocked macOS GUI session and `automationmodetool enable-automationmode-without-authentication`.
- Each invocation acquires `/tmp/unpolar-device-locks/<device>.lock` exclusively, preventing concurrent runs against the same physical device.

## Doctor

Run these read-only checks before driving physical devices or whenever a run looks off:

```sh
.venv/bin/python tools/repo perf-run --device floor-mobile --doctor
make check-r1-performance
```

- Exit `0` (`PERF-09 doctor OK`): active `floor-mobile` (`iPhone Air` first, `iPad Air M3` fallback) is reachable, unlocked, and matched with Xcode/Swift versions.
- Exit `2` (`PERF-09: BLOCKED`): neither `iPhone Air` nor `iPad Air M3` is available/unlocked, or automation/signing prerequisites are missing. Stop immediately and report **blocked**; never substitute an iOS Simulator, and never claim a pass.

## Drive

Follow these steps in exact order on every perf-gated run:

1. **Scope check (docs-only exclusion):**
   ```sh
   make check-r1-performance CHECK_COMMITTED_HISTORY=1 BASE_SHA=origin/main
   ```
   If the diff contains only `docs` module files, `PERF-09: not-applicable (docs-only change; no device runs required, ADR-0064)` prints and exits `0`. Stop and report `not-applicable`.
2. **Host static/budget checks:**
   ```sh
   make check-fast
   ```
   Confirms `PERF-03` ledger, `PERF-09` budgets/distribution, `OWN-01`, `SKL-01`, and `HYG-01` pass before spending device cycles.
3. **Doctor on required `floor-mobile` (`iPhone Air` first, `iPad Air M3` fallback):**
   Run `--device floor-mobile --doctor`. If it exits `2`, stop and report **blocked** (fail the gated run; do not skip `floor-mobile` or defer to CI). `floor-mac` is optional in R1 per ADR-0073.
4. **Capture physical measurements on `floor-mobile` (`iPhone Air` first, `iPad Air M3` fallback):**
   Run `tools/repo perf-run --device floor-mobile --workload launch_idle` (and optionally `--device floor-mac` when desired).
   - Each command writes one append-only JSON record to `performance/measurements/` tied to `measured_commit`, `code_tree_hash` (excluding `performance/measurements/` and `performance/profiles/`), and `build_digest`, with all P01a record fields (`metric`, `statistic`, `unit`, `value`, `command`, `threshold_pct`, `baseline_record`, `baseline_value`).
   - Baseline selection picks the newest accepted `main` record with identical `device_class`, `os_version`, `tool_versions`, and `workload`. If OS or tool versions changed, the run explicitly records a new baseline (`baseline_record: null`) with no comparison.
   - A slowdown record stays on record in `performance/measurements/` (with `verdict: "regression"` so it never replaces the accepted baseline) and does **not** block merging in R1 (ADR-0073); never delete or rewrite an existing record.
5. **Investigate any value past `threshold_pct` (slower OR faster):**
   Whenever any value's `abs(delta_pct) > threshold_pct` (regression or improvement):
   - Re-run the parent commit or inspect the diff/profile (`sample <pid>` / `xctrace`) to attribute the exact commit or pin move.
   - If you read a profile, export only the sanitized heaviest call paths into `performance/profiles/<record-stem>.txt`:
     ```sh
     .venv/bin/python tools/repo perf-sanitize-profile \
       --input /tmp/raw-profile.txt \
       --output performance/profiles/<record-stem>.txt
     ```
     Output contains one line per call path (`weight=<n> | <symbols> | <binary>`) with zero addresses, file paths, UUIDs, emails, or device/run metadata.
   - Record `cause` in the measurement JSON (`attributed_commit` + `evidence` + `summary` + optional `profile_file`, or `attributed_commit: "unknown"` with `evidence` detailing what was tried).
6. **Bounded indirect-risk exploration (section 29.8.1 step 4):**
   Inspect `git diff origin/main...HEAD` for one indirect risk outside the named benchmark (e.g., repeated launches leaving files in the App Group container, observer retention, excess background wakeups). State the hypothesis and expected result before running one bounded check, and record the observation in the report. Promote any confirmed defect to a maintained regression test.
7. **Validate committed history (or live CI outputs):**
   - On `perf/*` / `perf-check` branches:
     ```sh
     make check-r1-performance CHECK_COMMITTED_HISTORY=1 BASE_SHA=origin/main
     ```
   - On `device-lab` live CI (`main`, `bump/*`, nightly, release):
     ```sh
     make check-r1-performance LIVE_CI=1 RECORDS=build/perf
     ```

## Evidence

- **Append-only measurement records:** `performance/measurements/<YYYY-MM-DD>-<HHMMSS>Z-<device>-<workload>-<sha7>.json` (registered under `docs` evidence module `id: performance`, `path: performance`).
- **Sanitized call-path profiles:** `performance/profiles/<record-stem>.txt` (when a profile is inspected for a past-threshold delta; profile files are not measurement records).
- **Proof standards:**
  - Every measurement runs the real signed `Unpolar.app` on physical `floor-mobile` (`iPhone18,4` first, `iPad15,3` fallback, required; optional `floor-mac`, `Mac16,12`) via `LaunchIdleSmokeBenchmarks`.
  - Records and profiles must pass `A1` identifier/path hygiene: zero device UDIDs, CoreDevice hostnames, Team IDs, signing identities, `/Users/...` or `/home/...` paths, emails, UUIDs, or hex memory addresses.
  - Evidence-only commits touching only `performance/measurements/` and `performance/profiles/` preserve `code_tree_hash` and keep the committed record valid.

## Cleanup

Remove only temporary raw profile exports or scratch build bundles (e.g., `/tmp/raw-profile.txt`); never delete committed files under `performance/measurements/` or `performance/profiles/`. After cleanup, re-run `make check-r1-performance CHECK_COMMITTED_HISTORY=1 BASE_SHA=origin/main` to confirm all proof artifacts survive and pass.

## Helpers

| Helper command | Purpose |
|---|---|
| `.venv/bin/python tools/repo perf-run --device <floor-mobile\|floor-mac> --doctor` | Read-only physical device, lock, automation, and Xcode/Swift readiness check |
| `.venv/bin/python tools/repo perf-run --device <floor-mobile\|floor-mac> --workload launch_idle` | Locked physical benchmark execution and append-only P09/P01a record writer |
| `.venv/bin/python tools/repo perf-sanitize-profile --input <raw> --output performance/profiles/<name>.txt` | Extracts heaviest call paths stripped of addresses, file paths, UUIDs, and device info |
| `make check-r1-performance CHECK_COMMITTED_HISTORY=1 BASE_SHA=origin/main` | Enforces append-only history, P01a fields, `cause`, profile hygiene, exact `code_tree_hash`, and budgets |
| `make check-r1-performance LIVE_CI=1 RECORDS=build/perf` | Live CI evaluation of fresh `build/perf/` outputs against newest accepted `main` baseline |

## Report

Include this table in the final response or trail description:

| Check | Result |
|---|---|
| Scope decision | `applicable` (`<branch/event>`) or `not-applicable` (`docs-only`) |
| `floor-mobile` (`iPhone18,4` / `iPad15,3`, required) | `pass` / `informational-regression` / `new baseline` / `blocked` (`<record path>`, deltas) |
| `floor-mac` (`Mac16,12`, optional in R1) | `skipped (optional in R1, ADR-0073)` or `<record path>`, deltas |
| Past-threshold `cause` & profiles | `<attributed commit + profile path>` or `none` |
| Indirect-risk exploration (29.8.1 §4) | `<hypothesis, command/observation, outcome>` |
| Gate `make check-r1-performance` | `PASS` / `FAIL` / `BLOCKED` / `not-applicable` |

## Never / Stop Conditions

- Never widen tolerances, edit `perf/budgets.yaml` to pass, replace a failing baseline with the candidate, delete or rewrite a record under `performance/measurements/`, or reuse a baseline across OS or tool version changes.
- Never substitute an iOS Simulator for `floor-mobile`, and never report pass when a required physical device or measurement is missing.
- Never store device UDIDs, hostnames, Team IDs, signing identities, emails, UUIDs, or file paths inside `performance/`.
