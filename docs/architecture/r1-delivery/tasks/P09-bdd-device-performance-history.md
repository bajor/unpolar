---
id: "P09-bdd"
trail: P
repository: github.com/bajor/unpolar
depends_on: []
verifies: "P09"
status: Merged
merged_into: "P09"
---
# P09-bdd. Behavioral spec for P09: Device performance history

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `P09` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `P09`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC; amended 2026-12-17 by [ADR-0073](../../adr/0073-r1-informational-perf-regressions-and-ipad-only-perf-check.md)]** Verify with behavioral tests that the
merged task [P09](P09-device-performance-history.md) enforces fresh records for
the exact code on the required physical mobile floor device (`floor-mobile`,
`iPad Air M3` / `iPad15,3`; `floor-mac` optional in R1 per ADR-0073) for
perf-gated runs (`main`, `nightly`, `release`, `perf/*`, `bump/*`), compares
each record with a matching baseline, reports slowdown deltas informationally
without blocking merges in R1 (blocking deferred to R2 `PERF-R2-01`), and that
its `perf-check` skill never reports a missing measurement as passed, under the
[inline test protocol](../bdd-follow-ups.md). This card also covers redirect
card 026b, the `perf-check` skill that P09 absorbed.

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task P09](P09-device-performance-history.md) and the sources its Read
  first lists

## Behavior checks

Every behavioral check carries `@task-P09`; B1 and B3 also carry `@REQ-EFFICIENCY`.

- **B1.** Given a record for the required physical mobile floor device
  (`floor-mobile`, `iPad Air M3`, [ADR-0073](../../adr/0073-r1-informational-perf-regressions-and-ipad-only-perf-check.md)) for the exact commit (with `floor-mac` optional in R1),
  when `make check-r1-performance` runs, then it passes, and each record
  names the full commit, the tree hash, the build digest and its delta
  against the device's baseline.
- **B2.** Given the `floor-mobile` record deleted, and separately a record for
  other code and a missing baseline, when the check runs, then each fails,
  and the deleted-record failure names the device.
- **B3.** Given a seeded launch slowdown measured on `floor-mobile`
  (`iPad Air M3`), when the check compares it with the baseline, then it
  records the regression past `max_regression_pct` and reports an informational
  warning without blocking merge once `cause` is recorded (ADR-0073; blocking
  deferred to R2 `PERF-R2-01`); after the slowdown is removed and measured
  again, the new record returns within tolerance and the earlier regression
  record stays in `performance/measurements/`; and a change that deletes that
  earlier record fails the append-only check (`@device`).
- **B4.** Given an evidence-only commit after the tested commit, when the
  check runs, then it passes; given a docs-only change, then `PERF-09` records
  `not-applicable` and requires no device runs (ADR-0064 decision 16).
- **B5.** Given a candidate whose OS or tool version differs from the
  baseline's, when the check runs, then it records a new baseline
  explicitly and reports no comparison.
- **B6.** Given a fresh session running `perf-check` on a perf-gated run
  (`main`, `perf/*`, `bump/*`, nightly, or release) with `floor-mobile`
  (`iPad Air M3`) unavailable, when it follows `perf-check`, then it reports
  blocked and fails the gated run (`@agent`).
- **B7.** Given added fixture records with a value past its
  `max_regression_pct` and no `cause`, one slower and one faster, one whose
  value has no `command`, and a profile file holding a `/Users/<name>/`
  path, when the check runs, then each fails naming the file and, for a
  record, the field; with `cause` set to `unknown` and what was tried, and
  the path removed, it passes.
- **B8.** Given B3's seeded slowdown, when a fresh session follows
  `perf-check`, then the regression record names the seeding commit in
  `cause` with how the skill showed it (and does not block merge on the
  slowdown itself in R1 per ADR-0073), and any profile it read is a text
  file in `performance/profiles/` (`@device`, `@agent`).

## Architecture checks

- **A1.** Given the records under `performance/measurements/` and the
  profile files under `performance/profiles/`, when they are searched, then
  none holds a device identifier, file path or UUID.
- **A2.** Given `performance/`, when OWN-01 and `check-changelog` classify it,
  then `id: performance` (`path: performance`) is a single `docs` evidence
  module covering both `performance/measurements/` and `performance/profiles/`
  whose files need no changelog entry.
- **A3.** Given section 29.8.1, the PERF-09 row of the catalog and the root
  `AGENTS.md`, when they are read, then each preserves the `docs-only`
  not-applicable exclusion and scopes physical runs to `main`, nightly,
  release, `perf/*`, and `bump/*` branches (ADR-0064 decision 16).

## Seeded deviations

On disposable branches:

- Compare a candidate with a baseline from another OS version: B5 fails.
- Fail/block merge on an R1 informational slowdown that has valid `cause`: B3 fails.
- Accept a change that deletes a record: B3 fails.
- Accept an added record with a past-threshold value and no `cause`: B7
  fails.
- Accept a record whose tree hash names other code: B2 fails.
- Require device runs on a docs-only change: B4 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B8, A1 to A3 and the deviations above.
