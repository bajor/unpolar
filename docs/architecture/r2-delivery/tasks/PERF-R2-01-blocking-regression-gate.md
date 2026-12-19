---
id: "PERF-R2-01"
trail: R2
release: R2
repository: github.com/bajor/unpolar
depends_on: ["BYOM-01"]
owner_gate: false
status: Deferred
---
# PERF-R2-01. Enforce merge-blocking performance regressions in `PERF-09` and `perf-check` (R2)

**[user requirement, 2026-12-17 UTC; Deferred to start of R2 per ADR-0073]**
During R1, `PERF-09` (`make check-r1-performance`) and `.agents/skills/perf-check/`
recorded physical `floor-mobile` (`iPad Air M3`) performance history and
reported slowdown deltas past `max_regression_pct` informationally without
blocking merges ([ADR-0073](../../adr/0073-r1-informational-perf-regressions-and-ipad-only-perf-check.md)).
At the beginning of R2 — immediately after `BYOM-01` closes and before R2
engine, BYOM, collection, and determinism implementation tracks land — promote
`PERF-09` and `perf-check` regression deltas back to a hard merge-blocking gate.

## Read first

- [R2 delivery README](../README.md)
- [BYOM-01](BYOM-01-custom-model-verification-architecture.md) (hard R2 pre-implementation blocker)
- [ADR-0073](../../adr/0073-r1-informational-perf-regressions-and-ipad-only-perf-check.md)
- [ADR-0064](../../adr/0064-architecture-review-hardening.md) and [ADR-0065](../../adr/0065-single-mobile-floor-device.md)
- [Section 29.8 & 29.8.1](../../29-device-performance.md#298-validation-protocol-and-pass-or-fail)
- [Task P09](../../r1-delivery/tasks/P09-device-performance-history.md)

## Deliver (start of R2, after `BYOM-01`)

1. Update `tools/repo/r1_performance.py`, `tools/repo/perf_runner.py`, and
   `make check-r1-performance` (both `--live-ci` and `--check-committed-history`
   modes) so **small deviations within the tolerance/noise band
   (`<= max_regression_pct`) pass without blocking**, while **larger slowdowns
   exceeding `max_regression_pct`** against their matching baseline (or
   breaking an absolute `max` budget) return a non-zero exit code and prevent
   merging on perf-gated runs (`main`, `nightly`, `release`, `perf/*`,
   `bump/*`).
2. Update `.agents/skills/perf-check/SKILL.md` and its `features/` maps so
   past-threshold slowdowns are blocking failures (requiring either a fix and
   recovery measurement or explicit owner-approved budget update per `POL-01`)
   while keeping the failing record preserved in append-only history.
3. Re-evaluate whether `floor-mac` (`Mac16,12`) should be restored alongside
   `floor-mobile` (`iPad Air M3`) as a mandatory physical `PERF-09` device for
   R2 BYOM/engine work, and record the owner's decision in an ADR if changed.
4. Add native behavioral tests (`@task-PERF-R2-01`) verifying that a seeded
   slowdown past `max_regression_pct` fails `make check-r1-performance` even
   when `cause` is populated, and passes only after the slowdown is removed and
   re-measured while the failing record stays in `performance/measurements/`.
5. **Modular R2 configuration regression tracking:** moved to
   [PERF-R2-02](PERF-R2-02-engine-configuration-performance-matrix.md)
   (gate PERF-13,
   [ADR-0076](../../adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md)),
   which measures each engine configuration of the device pool against its
   own baseline in `github.com/bajor/unpolar-inference`. This card keeps
   the product's PERF-09 and `perf-check`.

## Stop conditions

Do not start before R1 completes and owner approval closes `BYOM-01`; R2 ships
before the June 2027 DSS talk
([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)). Never delete or rewrite historical R1 records in
`performance/measurements/` when activating R2 blocking enforcement.
