---
type: Issue
id: "PERF-R2-01"
trail: R2
release: R2
repository: github.com/bajor/unpolar
depends_on: ["065a"]
owner_gate: true
status: Deferred
---
# PERF-R2-01. Enforce merge-blocking performance regressions in `PERF-09` and `perf-check` (R2)

**[user requirement, 2026-12-17 UTC; Deferred to start of R2 per ADR-0073]**
During R1, `PERF-09` (`make check-r1-performance`) and `.agents/skills/perf-check/`
recorded physical `floor-mobile` (`iPad Air M3`) performance history and
reported slowdown deltas past `max_regression_pct` informationally without
blocking merges ([ADR-0073](../../adr/0073-r1-informational-perf-regressions-and-ipad-only-perf-check.md)).
At the beginning of R2 — immediately after R1 releases (`065`) and freezes
its full Mac + iPad + iPhone baseline (`065a`), before R2 engine
implementation tracks land ([ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)) — promote
`PERF-09` and `perf-check` regression deltas back to a hard merge-blocking gate,
harden `perf/budgets.yaml` with the thermal/statistical benchmark protocol, and
define the owner-gated `engine-cutover` protocol for `ENG-05b`.

## Read first

- [R2 delivery README](../README.md) and [R2 handoff](../HANDOFF.md)
- [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md) (R2 unblocked from R5 `BYOM-01`) and
  [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
- [ADR-0073](../../adr/0073-r1-informational-perf-regressions-and-ipad-only-perf-check.md)
- [ADR-0064](../../adr/0064-architecture-review-hardening.md) and [ADR-0065](../../adr/0065-single-mobile-floor-device.md)
- [`engine-perf-matrix.example.yaml`](../../specs/engine-perf-matrix.example.yaml) (`benchmark_protocol` source)
- [Section 29.8 & 29.8.1](../../29-device-performance.md#298-validation-protocol-and-pass-or-fail)
- [Task P09](../../r1-delivery/tasks/P09-device-performance-history.md) and [ENG-05b](ENG-05b-unpolar-rust-engine-cutover-and-uvocab.md)

## Deliver (start of R2, after R1 `065a`)

1. **Adopt hardened `benchmark_protocol` in `perf/budgets.yaml` (`PO-05`):**
   before `PERF-09` begins blocking merges, mirror
   [`engine-perf-matrix.example.yaml`](../../specs/engine-perf-matrix.example.yaml)'s
   statistical and thermal protocol into `perf/budgets.yaml` and
   `tools/repo/perf_runner.py` (`POL-01` owner-approved):
   - `warmup_iterations >= 3`, `measured_iterations >= 20`, 3 fresh processes
     aggregated by `median` for latency and `max` for memory / `ru_majflt`;
   - inter-row cooldown plus 1-item thermal canary within `±5%` of cold-nominal
     reference before each measured case;
   - calibrate `max_regression_pct` using
     `noise_band_formula: max(3.0, ceil(300.0 * IQR / median))` in percentage
     points over `>= 5` unchanged runs across reboots.
2. Update `tools/repo/r1_performance.py`, `tools/repo/perf_runner.py`, and
   `make check-r1-performance` (both `--live-ci` and `--check-committed-history`
   modes) so **small deviations within the tolerance/noise band
   (`<= max_regression_pct`) pass without blocking**, while **larger slowdowns
   exceeding `max_regression_pct`** against their matching baseline (or
   breaking an absolute `max` budget) return a non-zero exit code and prevent
   merging on perf-gated runs (`main`, `nightly`, `release`, `perf/*`,
   `bump/*`).
3. **Define the explicit latency-only `engine-cutover` protocol for [ENG-05b](ENG-05b-unpolar-rust-engine-cutover-and-uvocab.md) (`PO-01`, `POL-01` owner-gated):**
   - **Hard limits and memory ceilings block unconditionally (ZERO RAM loosening)**
     during cutover: `<= 124 MiB` iOS `.appex` cap, `< 115 MiB` `078p` real-load
     Safari gate with `0` Jetsam kills, `<= 730 MiB` macOS IPC service cap,
     `item_latency_p95_ms <= 5,000 ms`, AND `engine_peak_mib` delta vs `065a`
     stays strictly subject to normal blocking `max_regression_pct` (never
     loosened by `engine-cutover`);
   - **Latency-only delta vs R1 `065a` `llama.cpp` baseline** during the
     `ENG-05b` cutover (before `O12` / `O14` land) uses an explicit `POL-01`
     owner-approved `engine-cutover` mode: a temporary cutover envelope
     (`<= +15%` latency only vs `065a` prior to `O12`/`O14`) that preserves the
     frozen `065a` `llama.cpp` reference comparison column in every PR report
     and in `unpolar-performance`;
   - **Mandatory sunset before [REL-R2-01](REL-R2-01-r2-release-signoff-and-cutover-closure.md):**
     `engine-cutover` mode MUST be disabled (removing the `+15%` latency
     allowance and restoring strict normal blocking tolerances against the
     R2 baseline) before `REL-R2-01` can close.
4. Update `.agents/skills/perf-check/SKILL.md` and its `features/` maps so
   past-threshold slowdowns are blocking failures (requiring either a fix and
   recovery measurement, or explicit owner-approved budget / `engine-cutover`
   update per `POL-01`) while keeping the failing record preserved in
   append-only history.
5. Restore `floor-mac` (`Mac16,12`) alongside `floor-mobile` (`iPad Air M3`) as
   a mandatory physical `PERF-09` device for R2 engine work (aligning `PERF-09`
   with `PERF-R2-02` / `PERF-13` which already requires `floor-mac`), explicitly
   decoupling non-GUI `floor-mac` engine benchmarking in `tools/repo/perf_runner.py`
   and `perf/budgets.yaml` from GUI `UnpolarMacOSUITests` so headless/Aqua
   engine latency and memory checks run reliably without UI-test flakiness.
6. Add native behavioral tests (`@task-PERF-R2-01`) verifying that:
   - a seeded slowdown past `max_regression_pct` fails `make check-r1-performance`
     even when `cause` is populated, and passes only after the slowdown is
     removed and re-measured while the failing record stays in
     `performance/measurements/`;
   - `engine-cutover` mode still fails unconditionally when any hard limit
     (`124 MiB`, `115 MiB`, `730 MiB`, `5,000 ms`) OR any `engine_peak_mib`
     memory regression past normal `max_regression_pct` is breached, while
     accepting an owner-approved latency-only cutover delta within `<= +15%`
     and preserving the `065a` reference delta.
7. **Modular R2 configuration regression tracking:** moved to
   [PERF-R2-02](PERF-R2-02-engine-configuration-performance-matrix.md)
   (gate PERF-13,
   [ADR-0076](../../adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md)),
   which measures each engine configuration of the device pool against its
   own baseline in `github.com/bajor/unpolar-inference`. This card keeps
   the product's PERF-09 and `perf-check`.

## Verification and acceptance

- `perf/budgets.yaml` carries the hardened `benchmark_protocol` (`warmup >= 3`,
  `measured >= 20`, 3-process median/max aggregation, inter-row cooldown +
  `±5%` thermal canary, and `noise_band_formula`) and calibrated
  `max_regression_pct`, approved by the owner under `POL-01`.
- `make check-r1-performance` passes on clean `floor-mobile` + `floor-mac` runs
  and blocks merges on a seeded regression past `max_regression_pct` even when
  `cause` is populated (with the failing entry retained in append-only
  `performance/measurements/`).
- Native `@task-PERF-R2-01` tests verify both standard blocking mode and the
  `ENG-05b` `engine-cutover` protocol (unconditional hard-limit blocking +
  `065a` reference delta preservation).
- Activation evidence, calibrated noise bands, and `floor-mobile`/`floor-mac`
  verification commands are recorded in [../HANDOFF.md](../HANDOFF.md).

## Stop conditions

Do not start before R1 completes (`065`) and `065a` publishes the frozen
Mac + iPad + iPhone baseline on `unpolar-performance`; R2 ships
before the June 2027 DSS talk
([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md),
[ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)). Never delete or rewrite historical R1 records in
`performance/measurements/` when activating R2 blocking enforcement.
