---
id: "047-bdd"
trail: F
repository: github.com/bajor/unpolar
depends_on: ["047"]
verifies: "047"
status: Withdrawn
release: R2
---
# 047-bdd. Gherkin scenarios for 047: OK-sample candidate pool

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [047](047-ok-sample-candidate-pool.md) selects one permitted OK
sample for each mark from a bounded pool with the injected draw, and keeps
every other candidate transient, under the
[follow-up protocol](../bdd-follow-ups.md). Viewport traces and random draws
are inputs, so every outcome is exact; no scenario claims uniformity from
repeated random runs.

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 047](047-ok-sample-candidate-pool.md) and the sources its Read first
  lists

## Behavior scenarios

Every scenario carries `@task-047`; B1, B2, B5 and B6 also carry
`@REQ-MINUS-UNDO`.

- **B1.** Given a viewport trace in which several items enter and leave
  unmarked and an injected draw, when the user marks an item, then the
  candidate the draw selects from the eligible pool is stored as that mark's
  OK sample, and no other candidate is stored.
- **B2.** Given a pool that would contain the marked item and an item marked
  earlier, when each possible draw is tried, then neither is ever selected.
- **B3.** Given a trace longer than the pool's bound, when each possible draw
  is tried, then every selection is one of the items that the approved pool
  policy of task 004 keeps.
- **B4.** Given an empty eligible pool, when the user marks an item, then the
  mark is stored as a pending pair with no sample.
- **B5.** Given an item stored earlier as an OK sample, when the user marks
  it, then the store holds a new marked row for it, the earlier OK-sample row
  is unchanged, and no file holds a hash of either text, because only an
  export removes the matching OK sample
  ([section 10](../../10-critical-data-flows.md#capture-synchronize-and-export),
  PAIR-01).
- **B6.** Given unselected candidates of a session, when the mark commits and
  the page is torn down, then no store file, log or error description holds
  an unselected candidate's text.

## Architecture scenarios

- **A1.** Given one viewport trace and one injected draw, when the scenario
  runs twice, then the same sample is selected both times, because the draw
  comes only from the approved randomness owner.
- **A2.** Given the synthetic feed and the fake bridge, when the user scrolls
  past many items, then the bridge counts no per-item native status query
  (PERF-06).
- **A3.** Given the commit under test, when PURE-01 and DEP-01 run, then the
  selection takes the draw as an input and reads no clock or random source
  itself, and the candidate pool imports no storage API.

## Seeded deviations

On disposable branches:

- Let the marked item enter the pool: B2 fails.
- Remove the earlier OK-sample row when its item is marked: B5 fails.
- Write the pool to the store: B6 fails.
- Let the selection read a random source, not the injected draw: A3 fails.
- Send a native status query per candidate: A2 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1 to A3 and the deviations above.
