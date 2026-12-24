---
id: "054-bdd"
trail: G
repository: github.com/bajor/unpolar
depends_on: ["054"]
verifies: "054"
status: Withdrawn
release: R2
---
# 054-bdd. Gherkin scenarios for 054: Collected-row list

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [054](054-collected-row-list.md) lets the user reach every
retained row exactly as stored, through paged reads of the one store, and
explains a failure instead of showing an empty list, under the
[follow-up protocol](../bdd-follow-ups.md). Scenarios seed the real store
and drive the containing app through the accessibility tree.

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 054](054-collected-row-list.md) and the sources its Read first lists

## Behavior scenarios

Every scenario carries `@task-054`; B1 to B5 also carry
`@REQ-DATA-VISIBILITY`.

- **B1.** Given a store seeded with complete pairs, incomplete rows and
  metadata-only rows, when the user goes through the list, then every row
  appears once in the approved order with its exact stored text, its pair
  relationship, site, date and status.
- **B2.** Given a history that crosses page boundaries, when the user goes to
  its end, then no row is skipped or repeated at a boundary.
- **B3.** Given a stored row whose text holds HTML markup, when it is shown,
  then the markup appears as literal text, and nothing in it renders or
  runs.
- **B4.** Given protected data that is unavailable, and in another run a
  failing query, when the list opens, then it explains the failure and shows
  no empty list as a success, and the store still holds every row
  afterwards.
- **B5.** Given the list open, when a new capture commits from Safari, and
  then the app relaunches, then the list shows the new row and every earlier
  one.

## Architecture scenarios

- **A1.** Given two seeded histories, one many times longer than the other,
  when each list opens on its first page, then the app's memory footprint
  does not grow with the history's length, because reads are paged.
- **A2.** Given the list open, when a row is removed through the feature's
  removal command, then the refreshed list no longer shows it, because the
  list keeps no copy of the store.
- **A3.** Given the list, when the accessibility tree is read, then no row
  offers a model category or an export control, and no row limit is stated
  or applied (REL-01).
- **A4.** Given B4's failures with the app's logs captured, when the logs are
  searched, then they hold no stored row text.

## Seeded deviations

On disposable branches:

- Hide incomplete rows: B1 fails.
- Render stored text as HTML: B3 fails.
- Show an empty list when the query fails: B4 fails.
- Load the whole history before showing the first page: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A4 and the deviations above.
