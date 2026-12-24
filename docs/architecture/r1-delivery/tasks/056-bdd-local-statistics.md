---
id: "056-bdd"
trail: G
repository: github.com/bajor/unpolar
depends_on: ["056"]
verifies: "056"
status: Withdrawn
release: R2
---
# 056-bdd. Gherkin scenarios for 056: Local statistics

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [056](056-local-statistics.md) shows counts that agree with the
durable local history under the approved semantics, stays usable as history
grows, and never sends anything off the device, under the
[follow-up protocol](../bdd-follow-ups.md). Time and calendar are injected,
so every bucket boundary is exact.

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 056](056-local-statistics.md) and the sources its Read first lists

## Behavior scenarios

Every scenario carries `@task-056`; B1 to B4 also carry
`@REQ-DATA-VISIBILITY`, and B5 `@REQ-NO-COLLECTION`.

- **B1.** Given task 002's approved example history, with a duplicate
  capture, a pending completion, an undo, a single removal and a remove-all,
  when the statistics screen opens, then each count by status equals the
  example's expected count, with marked and sample totals apart.
- **B2.** Given captures on both sides of a week boundary of the injected
  calendar, when the weekly history is shown, then each capture counts in its
  own week.
- **B3.** Given rows removed by retention expiry and rows removed by the
  user, when the statistics open, then the two counts appear apart, and no
  store file holds the removed text.
- **B4.** Given the chart, when it is read through the accessibility tree,
  then its text alternative states the same counts as the chart.
- **B5.** Given the statistics opening and updating, when the device's
  network traffic is observed, then the app sends no request other than
  sync's requests to the user's private CloudKit database.

## Architecture scenarios

- **A1.** Given the statistics open, when a row is removed through the
  store's removal command, then the refreshed counts change by that row,
  because they are computed from the authoritative history and kept in no
  second store.
- **A2.** Given a large seeded history, when the statistics open, then they
  complete and every row is still stored afterwards, because statistics
  expire nothing.
- **A3.** Given the statistics screen, when its statuses are read, then none
  is an exported or training status (REL-01).

## Seeded deviations

On disposable branches:

- Count an undone pair as collected: B1 fails.
- Read the system clock instead of the injected calendar: B2 fails.
- Merge expired and removed counts: B3 fails.
- Keep counts in a second store that removal does not update: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above.
