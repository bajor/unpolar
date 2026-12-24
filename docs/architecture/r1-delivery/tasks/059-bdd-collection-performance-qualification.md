---
id: "059-bdd"
trail: H
repository: github.com/bajor/unpolar
depends_on: ["059"]
verifies: "059"
status: Withdrawn
release: R2
---
# 059-bdd. Gherkin scenarios for 059: Collection performance qualification

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
complete shipped collection path the merged task
[059](059-collection-performance-qualification.md) qualified has repeatable
physical evidence and measured limits on every floor device, and that a
regression or a missing row cannot pass, under the
[follow-up protocol](../bdd-follow-ups.md).

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 059](059-collection-performance-qualification.md) and the sources
  its Read first lists
- [R1 pre-publication check](../../29-device-performance.md#2981-r1-pre-publication-regression-check)

## Behavior scenarios

Every scenario carries `@task-059` and `@REQ-EFFICIENCY`.

- **B1.** Given the synthetic X scroll and capture workloads,
  with cold handler starts, repeated transitions and a long retained
  history, when they run on the floor iPhone, iPad and Mac, then each run
  records collection latency, allocations, kernel peak, page work, Safari
  responsiveness and thermal state, with matched workload and source
  identities (`@device`).
- **B2.** Given a seeded collection slowdown, and separately a page-work
  count over its PERF-06 bound, when `make check-r1-performance` runs, then
  each fails naming the device and the metric (`@device`).
- **B3.** Given the extension paused and then active on the same scroll
  workload, when the two runs are compared, then the comparison is recorded
  per device, apart from the host regression measurements (`@device`).
- **B4.** Given each `capture_profile` entry in `perf/budgets.yaml`, when
  BUDGET-03 runs, then each non-null value cites an existing measurement
  record, and an applicable per-device collection budget still null blocks
  `make check-r1-performance` in release mode.
- **B5.** Given a missing device row, or no conclusive energy figure from
  the human Power Profiler review, when PERF-09's release case runs, then it
  reports blocked, never pass, and the retained history holds the same rows
  before and after the run.

## Architecture scenarios

- **A1.** Given this task's collection results and task 079's inference
  results, when the release evidence is assembled, then the two sets stay
  apart and neither is counted for the other.
- **A2.** Given task 020a's release-compatible fixture workloads, when the
  release configuration they ran against is inspected, then it holds no
  fixture host, test routing or test resource (SITE-01, REL-01).
- **A3.** Given the complete shipped workload inventory, when PERF-09's
  records for the candidate are compared with it, then every workload,
  including the retained-history and lifecycle cases, has a baseline and
  candidate comparison on each floor device.

## Seeded deviations

On disposable branches:

- Make `make check-r1-performance` ignore the page-work count: B2 fails.
- Give a `capture_profile` value no measurement record: B4 fails.
- Let PERF-09 pass with the floor iPad row missing: B5 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above. The energy figure comes from the
human Power Profiler review that
[section 29.7](../../29-device-performance.md#297-metrics-and-benchmarks)
makes the release method, and the handoff records it once.
