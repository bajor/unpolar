---
id: "066f-bdd"
trail: I
repository: github.com/bajor/unpolar-post-training
depends_on: ["066f"]
verifies: "066f"
status: Deferred
release: R6
---
# 066f-bdd. Gherkin scenarios for 066f: Training metrics history

**Moved to R6 (formerly R3 in ADR-0081; renumbered by ADR-0084 and ADR-0089)** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), superseding the 2026-12-06 R2 deferral of [ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): the project's open model tuning and the publication of its models ship in R6; this card does not run in R1, R2, R3, R4 or R5.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [066f](066f-training-metrics-history.md) records the training
repository's metrics with the UTC time and the measured commit before every
push, that HIST-01 fails a stale or unsourced entry, and that no entry judges
model quality, under the [follow-up protocol](../bdd-follow-ups.md).

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 066f](066f-training-metrics-history.md) and the sources its Read
  first lists

## Behavior scenarios

Every scenario carries `@task-066f`.

- **B1.** Given a commit with no history entry naming it, when `make check`
  runs, then HIST-01 fails naming the missing entry.
- **B2.** Given a newest entry that names another commit, and separately one
  with a value that lacks its source or its threshold, when HIST-01 runs,
  then each fails naming the entry and the field.
- **B3.** Given a change to a measured path after the newest entry, when
  HIST-01 runs, then it fails; given only an evidence-only commit after the
  entry, then it passes.
- **B4.** Given two runs on one commit, when their entries are compared,
  then both name the same commit, inference tag and sources, each with its
  own UTC time and timings.
- **B5.** Given a metric that cannot be measured, when a fresh session
  follows `metrics-history` before a push, then the entry records that
  metric as blocked with no number, and the entry is committed with the push
  (`@agent`).

## Architecture scenarios

- **A1.** Given an entry, when its fields are read, then it holds wall time,
  peak memory, package sizes and either the divergence numbers the pinned
  `decisions check` reports or, while the pinned tag reports none, the
  divergence recorded as blocked, and no quality score, model comparison or
  annotation-derived number
  (HIST-01, [section 20](../../20-enforcement.md#203-gate-catalog)).
- **A2.** Given an entry that holds divergence values, when their source is
  read, then it is the `decisions check` of the tag in
  `model-import.lock.json`, not a computation of this repository.
- **A3.** Given a fresh session in this repository, when it lists its
  skills, then it discovers `metrics-history`, which names the entry path
  and the command that produces each metric (`@agent`).

## Seeded deviations

On disposable branches:

- Accept an entry that names the parent commit: B2 fails.
- Treat a measured-path change as an evidence-only commit: B3 fails.
- Record a model-quality score in an entry: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above.
