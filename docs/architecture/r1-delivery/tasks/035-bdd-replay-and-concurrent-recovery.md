---
id: "035-bdd"
trail: D
repository: github.com/bajor/unpolar
depends_on: ["035"]
verifies: "035"
status: Withdrawn
release: R2
---
# 035-bdd. Gherkin scenarios for 035: Replay and concurrent recovery

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [035](035-replay-and-concurrent-recovery.md) keeps every
acknowledged operation exactly once across lost replies, killed processes
and concurrent writers, without duplicating or falsely acknowledging data,
under the [follow-up protocol](../bdd-follow-ups.md).

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 035](035-replay-and-concurrent-recovery.md) and the sources its Read
  first lists
- [Commit and retry authority](../../07-module-catalog-contracts.md#state-machines-and-side-effect-authority)

## Behavior scenarios

Every scenario carries `@task-035`; A1 also carries `@REQ-MINUS-UNDO`. Each
runs the real app and extension processes against the real store.

- **B1.** Given a capture whose reply was lost, when the same operation is
  replayed with the same input, then one durable operation exists and the
  replay returns its receipt.
- **B2.** Given an operation identity reused with changed input, when it is
  replayed, then it is rejected with a typed conflict and the stored
  operation is unchanged.
- **B3.** Given a writing process killed around its commit and around its
  acknowledgment, when it restarts and replays, then each acknowledged
  operation exists exactly once.
- **B4.** Given lock contention, a full disk and lost protected data in
  turn, when a write is attempted, then each returns its own typed outcome,
  no partial row remains and the store is not wiped.
- **B5.** Given a retry that keeps failing, when it reaches its bound, then
  it stops with a typed exhausted outcome.

## Architecture scenarios

- **A1.** Given the store after B1, when its files are read, then no digest
  of the captured text is stored, because repeated payloads are compared
  without capture hashing.
- **A2.** Given the two processes with clocks an hour apart, when they write
  conflicting operations, then the outcome equals the one with equal clocks,
  because no wall-clock rule resolves a conflict.
- **A3.** Given the App Group container after recovery, when its files are
  listed, then every capture payload is in the store task 030 qualified and
  no second payload store exists.

## Seeded deviations

On disposable branches:

- Generate a new operation identity on replay: B1 fails.
- Resolve a conflict by the later wall-clock time: A2 fails.
- Reset the store after protected data is lost: B4 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above. Removal arrives with task 036, so
removal authority over old operations has no observation point here;
036-bdd checks that no stale replay restores removed content.
