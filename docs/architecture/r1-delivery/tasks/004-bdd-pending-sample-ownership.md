---
id: "004-bdd"
trail: A
repository: github.com/bajor/unpolar
depends_on: ["004"]
verifies: "004"
status: Withdrawn
release: R2
---
# 004-bdd. Gherkin scenarios for 004: Pending OK-sample ownership

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [004](004-pending-sample-ownership.md) gave each pending pair one
durable owner, one completion policy and bounded transient memory, under the
[follow-up protocol](../bdd-follow-ups.md). The task changed documents only,
so every scenario reads `docs/architecture/` at the commit under test.

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 004](004-pending-sample-ownership.md) and the sources its Read first
  lists

## Behavior scenarios

Every scenario carries `@task-004`.

- **B1.** Given the traces of task 004 (an empty pool, several pending marks,
  a duplicate completion and an undo before the fill), when each is read,
  then it yields at most one sample per mark, and no payload returns after
  its removal.
- **B2.** Given pending pairs, candidate eligibility and the random draw,
  when each is looked up, then it names exactly one owner, and the draw is an
  explicit input of the pure policy.
- **B3.** Given the completion policy, when it is read, then it states
  whether completion is session-scoped; a session-scoped policy cites the
  owner's acceptance, and any other policy names a bounded recovery with no
  background orchestrator.
- **B4.** Given multiple pending marks, reload or navigation, undo,
  disablement, a lost reply and competing fills, when each case is looked up,
  then it states the candidate reuse rule and how an incomplete row is shown.
- **B5.** Given the candidate pool, when its lifetime is read, then it is
  transient and bounded, it is never persisted, and R1 has no cross-device
  completion.

## Architecture scenarios

- **A1.** Given the Capture contract of section 7, the PAIR-01 row and the
  data-screen states of section 31.7, when their pending-pair cases are
  compared, then all three cover the same cases with the same outcomes.
- **A2.** Given the selection rule, when it is read, then selection is
  uniform over the bounded eligible pool, the pure Swift policy makes it, and
  the browser adapter only holds the transient pool
  ([section 27.1](../../27-functional-core-verification.md#271-pure-transitions-and-explicit-effects)).
- **A3.** Given the commit under test, when `make check-fast` runs its
  documentation checks, then no link, anchor or REQ reference is broken.

## Seeded deviations

On disposable branches:

- Let a duplicate completion attach a second sample: B1 fails.
- Persist the candidate pool: B5 fails.
- Drop the competing-fill case from PAIR-01 only: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above. Whether the lifecycle is documented
clearly enough to implement is judgment, listed in the handoff as having no
observation point.
