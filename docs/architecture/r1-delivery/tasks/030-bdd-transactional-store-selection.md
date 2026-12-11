---
id: "030-bdd"
trail: D
repository: github.com/bajor/unpolar
depends_on: []
verifies: "030"
status: Merged
merged_into: "030"
---
# 030-bdd. Behavioral spec for 030: Transactional store selection

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `030` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `030`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
merged task [030](030-transactional-store-selection.md) qualified one store
mechanism that keeps commits atomic and recoverable across the real app and
extension processes, without speculative infrastructure, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 030](030-transactional-store-selection.md) and the sources its Read
  first lists
- [Persistence choice](../../12-technology-decisions.md)

## Behavior checks

Every behavioral check carries `@task-030`. Each writes synthetic records through the
store adapter from the real app process and the real extension process,
which share one App Group container.

- **B1.** Given both processes writing records at the same time, when a
  reader in either process reads, then it sees only whole committed records,
  never part of one.
- **B2.** Given a commit interrupted by killing the writing process, when the
  store is reopened, then the interrupted record is absent or whole, and
  every record acknowledged before the kill is present.
- **B3.** Given an acknowledged record, when both processes restart, then
  each reads it unchanged.
- **B4.** Given the protected storage unavailable, when a write is
  attempted, then it returns a typed failure and nothing is written in any
  other location.
- **B5.** Given more records than a read's bound, when a bounded read runs,
  then it returns at most the bound.

## Architecture checks

- **A1.** Given the commit under test, when OWN-01 and DEP-01 run, then the
  store adapter belongs to its feature, and no generic repository or event
  framework module exists.
- **A2.** Given the store mechanism's dependencies, when they are listed,
  then each is a system framework or a lock entry that the protected-path
  policy check reports as protected (PKG-01).
- **A3.** Given section 12, when it is read, then it names the selected
  mechanism, its serialization authority and its rationale, once.

## Seeded deviations

On disposable branches:

- Serialize writers with an in-process lock only: B1 fails.
- Acknowledge a record before its commit is durable: B2 fails.
- Write the record outside the protected store when protected storage is
  unavailable: B4 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above. A same-process fixture is not
evidence for B1 to B3.
