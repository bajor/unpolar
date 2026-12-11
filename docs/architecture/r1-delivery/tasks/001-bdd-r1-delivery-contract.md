---
id: "001-bdd"
trail: A
repository: github.com/bajor/unpolar-architecture
depends_on: []
verifies: "001"
status: Merged
merged_into: "001"
---
# 001-bdd. Behavioral spec for 001: R1 delivery contract

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `001` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `001`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
merged task [001](001-r1-delivery-contract.md) left one R1 contract in which
every obligation has an owner, an acceptance case, a gate and a task, and
which lets no partial build count as R1, under the [inline test protocol](../bdd-follow-ups.md). The task changed documents only,
so every check reads `docs/` at the commit under test.

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 001](001-r1-delivery-contract.md) and the sources its Read first lists

## Behavior checks

Every behavioral check carries `@task-001`.

- **B1.** Given the R1 portions of the release matrix in section 25.4, when
  each is looked up in the contract, then it names an owning module, an
  observable acceptance case, a catalog gate and a task card that exists.
- **B2.** Given the contract, when its REQ IDs are compared with the docs/02
  table, then each is defined there and none is defined again in the
  contract.
- **B3.** Given the contract's list of bootstrap checks, when each is looked
  up, then it states whether it needs a real target or a physical canary, and
  the card that introduces it precedes, through `depends_on`, every card that
  consumes it.
- **B4.** Given an export or training portion, when it is looked up in the
  contract, then it maps to no R1 task and no R1 gate case.
- **B5.** Given the obligations of group I, when they are looked up, then
  they are listed apart from R2 collection obligations and name only the
  scheduled prebuilt defaults (`pico-t`, `basal-omni-pico-Q8_0`) as shipped R1
  model assets.
- **B6.** Given a sync portion, when it is looked up in the contract, then
  it maps to Free R2 opt-in collection (`COL-02`) and its CFG-01 gate cases
  ([ADR-0063](../../adr/0063-icloud-syncs-only-collected-data.md),
  amended by [ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).

## Architecture checks

- **A1.** Given the commit under test, when `verify-unpolar-architecture` (`verify_architecture.py all`) runs its
  documentation checks, then no link, anchor or REQ reference is broken.
- **A2.** Given each gate the contract names, when it is looked up in the
  catalog of section 20.3, then it exists there with a command and a stage.

## Seeded deviations

On disposable branches:

- Remove the gate from one R1 portion: B1 fails.
- Map an export portion to an R1 task: B4 fails.
- Map a sync portion to R1: B6 fails.
- Name a gate the catalog lacks: A2 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1, A2 and the deviations above. Parts of the contract no step can read
mechanically, such as the reasoning behind a decision, are listed in the
handoff as having no observation point.
