---
id: "078a-bdd"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: []
verifies: "078a"
status: Merged
merged_into: "078a"
---
# 078a-bdd. Behavioral spec for 078a: Measure every push and chart each metric

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `078a` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `078a`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-12-04 UTC]** Verify with behavioral tests that the
merged task [078a](078a-measure-every-push.md) measures every `main`, `perf/*`,
nightly, and release run (and explicit `device-lab` runs) of the inference
repository on the required floor devices (`floor-mobile` — iPad or iPhone,
[ADR-0065](../../adr/0065-single-mobile-floor-device.md) — plus `floor-mac`),
keeps local `make check` host-safe while running `HIST-01`/`PERF-11` via
`make check-device-perf`, fails a measured run that breaks a limit the contract
declares, and draws one chart per performance metric with the commits on the
horizontal axis, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 078a](078a-measure-every-push.md) and the sources its Read first
  lists

## Behavior checks

Every behavioral check carries `@task-078a`.

- **B1.** Given a run whose code has entries from `floor-mac` but **neither**
  `floor-ipad` nor `floor-iphone` (`floor-mobile`), when PERF-11 runs, then it
  fails naming `floor-mobile` and the commit; given entries from `floor-mac`
  plus either `floor-ipad` or `floor-iphone` (`one_of_ios_devices`, ADR-0065),
  PERF-11 passes (`@device`).
- **B2.** Given a measured iOS engine peak above the bound
  `contract/profiles.yaml` declares, when PERF-11 runs, then it fails naming
  the value, the bound and the device (`@device`).
- **B3.** Given a decode time past its noise threshold with no `cause`, when
  PERF-11 runs, then it fails; given the same value with a `cause`, then it
  passes and the entry stays in the history.
- **B4.** Given a history, when `make perf-charts` runs twice, then both
  renders are byte-identical, and each performance metric of each profile
  has one chart whose horizontal axis lists the measured commits in history
  order and whose vertical axis carries the metric's unit.
- **B5.** Given a chart that differs from a fresh render, when HIST-02 runs,
  then it fails naming the chart.
- **B6.** Given an unavailable device, when a fresh session runs
  `metrics-history` during a perf-gated `device-lab` run (`main`, `perf/*`,
  `bump/*`, nightly, or release), then the entry records that device as blocked
  with no number and the session stops before completing the gated run (`@agent`).

## Architecture checks

- **A1.** Given a chart of the engine peak, when its lines are read, then the
  declared bound is drawn from `contract/profiles.yaml` at the measured
  commit and no product budget appears
  ([ADR-0037](../../adr/0037-inference-repository.md) decision 6).
- **A2.** Given a rebased merge whose tree equals a measured commit's tree
  without the evidence directories, when HIST-01 runs on `main`, then the
  entry stays valid.
- **A3.** Given an entry, when its fields are read, then it holds no device
  identifier, no quality score and no comparison between models (HIST-01).
- **A4.** Given a `device-lab` run of `unpolar-inference` and a product
  device step targeting the same floor device simultaneously, when both start,
  then the second waits on task `017a`'s shared per-device OS lockfile until
  the first releases it (`@device`, moved from `078-bdd` after `017b`).

## Seeded deviations

On disposable branches:

- Skip `floor-mobile` when it is busy instead of stopping: B1 and B6 fail.
- Read the engine peak bound from a copy in the skill instead of
  `contract/profiles.yaml`: A1 fails.
- Add a render timestamp to the charts: B4 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1 to A4 and the deviations above.
