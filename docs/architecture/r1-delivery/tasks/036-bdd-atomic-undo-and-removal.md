---
id: "036-bdd"
trail: D
repository: github.com/bajor/unpolar
depends_on: ["036"]
verifies: "036"
status: Withdrawn
release: R2
---
# 036-bdd. Gherkin scenarios for 036: Atomic undo and removal

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [036](036-atomic-undo-and-removal.md) makes undo, removal and
retention expiry durable, and that no stale replay, fill or retry brings
removed content back, under the [follow-up protocol](../bdd-follow-ups.md).

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 036](036-atomic-undo-and-removal.md) and the sources its Read first
  lists
- [Retention policy](../../09-data-architecture.md#retention-policy)

## Behavior scenarios

Every scenario carries `@task-036`; B1 and B3 also carry `@REQ-MINUS-UNDO`,
and B2 and B5 to B8 carry `@REQ-DATA-VISIBILITY`. Commands go through the
feature's public API against the real store, with injected time.

- **B1.** Given a complete pair, when the user's undo commits, then after
  the store is reopened both payloads are gone and only non-content
  tombstones remain.
- **B2.** Given a complete pair, when one row is removed, then the other row
  remains and the pair reads as incomplete.
- **B3.** Given a pending mark, when it is removed and its late fill
  arrives, then nothing attaches and nothing is restored.
- **B4.** Given a confirmed remove-all racing a replay and a capture from the
  other process, when the store is reopened, then no removed payload is
  reachable from the store or its side files.
- **B5.** Given the default policy, when injected time passes, then nothing
  expires; given a confirmed policy of a positive number of days, when the
  injected time is one second before the cutoff, then the pair is still
  stored, and when it reaches the cutoff exactly, then the whole pair expires
  through the erasure path and is recorded as expired, apart from manual
  removals.
- **B6.** Given an expired pair, when a stale replay with its original
  timestamp arrives, then the pair stays erased and its age is not reset.
- **B7.** Given a due pair under a confirmed `DeleteAfter` policy, when the
  policy is changed to `KeepForever`, or to a `DeleteAfter` longer than the
  pair's age, before expiry runs, then expiry leaves the pair stored.
- **B8.** Given a day count of 0, -1, 1.5 or one that overflows, when it is
  submitted as a `DeleteAfter` policy, then it is rejected and the stored
  policy is unchanged.

## Architecture scenarios

- **A1.** Given the generated `steps.yml`, when its steps are listed, then a
  FORM-01 step names the local-capture model and MUT-01 steps name the
  erasure targets (GEN-01).
- **A2.** Given the commit under test, when PERF-05 runs, then the extension
  uses no `Timer`, so expiry needs no extension timer or daemon.
- **A3.** Given one pair erased by undo, by removing both rows, by
  remove-all and by expiry, when the store is reopened, then each leaves only
  non-content tombstones and no payload, because one erasure path serves all
  four.

## Seeded deviations

On disposable branches:

- Remove the deletion-generation guard: B3 fails.
- Expire a pair one day before its cutoff: B5 fails.
- Reset a pair's age on replay: B6 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B8, A1 to A3 and the deviations above. The scenarios observe reachability
through the store and its files, not physical erasure from flash or backups.
Only the GitHub Actions run shows the FORM-01 and MUT-01 runs on the merge
commit, so the handoff records that run once.
