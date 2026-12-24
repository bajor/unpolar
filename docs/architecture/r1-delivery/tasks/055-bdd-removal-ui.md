---
id: "055-bdd"
trail: G
repository: github.com/bajor/unpolar
depends_on: ["055"]
verifies: "055"
status: Withdrawn
release: R2
---
# 055-bdd. Gherkin scenarios for 055: Removal UI

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [055](055-removal-ui.md) removes rows only through the verified
native removal command, reports only durable outcomes, and keeps retention
off until the user confirms it, under the
[follow-up protocol](../bdd-follow-ups.md). Scenarios drive the containing
app through the accessibility tree and inspect the reopened store.

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 055](055-removal-ui.md) and the sources its Read first lists
- [Erasure rules](../../09-data-architecture.md#erasure-retention-and-undo)

## Behavior scenarios

Every scenario carries `@task-055`; B1 to B5 also carry
`@REQ-DATA-VISIBILITY`, and B6 and B7 `@REQ-INFORMED-CONSENT`.

- **B1.** Given a complete pair, when the user removes the mark's row and the
  app relaunches, then the store no longer holds that row, keeps the pair's
  other row as task 002 specifies, and the list explains the now incomplete
  pair.
- **B2.** Given rows on X and on a fixture catalog site, when the user
  cancels remove-all, then no row is removed; when the user confirms it and
  the app relaunches, then the store holds no row.
- **B3.** Given a removal whose command fails, and one still queued, when the
  screen updates, then it shows failure or pending, never success, and the
  row stays listed until the durable completion.
- **B4.** Given a pending sample fill and a retry racing a removal, when the
  store reopens, then the removed row stays removed.
- **B5.** Given retention off on a new install, when the user enables it with
  a day count, then the screen previews the rows due and nothing changes
  until the user confirms; after the user confirms, it shows the next expiry
  time and the pending removals and explains that execution can be delayed;
  when the user shortens the day count, it asks for the same confirmation;
  when the user disables retention, rows already erased stay erased.
- **B6.** Given the agreement withdrawn and the deletion offer accepted, when
  the deletion completes, then the store holds the same state as after a
  confirmed remove-all.
- **B7.** Given synthetic rows and the agreement withdrawn, and separately an
  outdated document set, when the app opens, then the removal and retention
  controls are reachable without a new acceptance.

## Architecture scenarios

- **A1.** Given one seeded store per path, when a confirmed remove-all, the
  withdrawal's deletion and a retention expiry each run, then each leaves the
  tombstones and counters the store's removal command defines, because all
  three use it.
- **A2.** Given a removal sent with a stale expected generation, when it
  reaches the store, then it is rejected and the screen refreshes, so the UI
  removes no row it has not shown.
- **A3.** Given the removal, retention and withdrawal screens, when the
  accessibility tree is read, then none offers an exclude-but-retain action
  or a second agreement.

## Seeded deviations

On disposable branches:

- Remove both rows of a pair on a single-row removal: B1 fails.
- Hide the row before the durable completion: B3 fails.
- Restore erased rows when retention is disabled: B5 fails.
- Erase without tombstones in the withdrawal path: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B7, A1 to A3 and the deviations above.
