---
id: "016-bdd"
trail: B
repository: github.com/bajor/unpolar
depends_on: []
verifies: "016"
status: Merged
merged_into: "016"
---
# 016-bdd. Behavioral spec for 016: Requirement traceability and test inventory

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `016` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `016`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that
[016](016-traceability-and-test-inventory.md) lets no current
coverage disappear unnoticed and no future work count as delivered, under
the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 016](016-traceability-and-test-inventory.md) and the sources its
  Read first lists

## Behavior checks

Every behavioral check carries `@task-016` and runs the repository's traceability
check on fixture tests and registries.

- **B1.** Given a test tagged with a REQ ID that the docs/02 table does not
  define, when the check runs, then TRACE-01 fails naming the tag and the
  file.
- **B2.** Given an implemented portion that no tagged test covers, when the
  check runs, then TRACE-01 fails naming the portion.
- **B3.** Given an R2 portion and a group I portion that are not yet
  delivered, when the check runs, then neither needs a test, and declaring
  either one delivered fails naming the portion.
- **B4.** Given a change that removes a test, when the check runs against the
  merge base, then TINV-01 reports the removed test, and the policy check
  holds the build for a maintainer (POL-01).
- **B5.** Given a native behavioral test (`@Test`, Vitest, `pytest`, or XCUITest)
  tagged `@task-<ID>` and with a `REQ-*` tag, when the inventory is collected,
  then the test is in it, its `REQ-*` tag counts as coverage, and removing it
  is reported like any removed test (`BDD-01`, `TINV-01`).
- **B6.** Given a malformed REQ table, and separately an unreadable test
  file, when the check runs, then it fails naming the input.

## Architecture checks

- **A1.** Given the same fixture, when the check runs through `make check`
  and in the unconditional CI traceability step, then both report the same
  result.
- **A2.** Given a REQ ID defined in a table outside the docs/02 table, when
  the check runs, then that ID counts as undefined.

## Seeded deviations

On disposable branches:

- Accept a REQ tag the table does not define: B1 fails.
- Leave native `@Test` / Vitest behavioral tests out of the inventory: B5 fails.
- Read requirement definitions from a second table: A2 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1, A2 and the deviations above.
