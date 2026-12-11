---
id: "084-bdd"
trail: K
repository: github.com/bajor/unpolar
depends_on: ["084"]
verifies: "084"
status: Withdrawn
release: R2-or-later
premium_scope: [capture_sync, collection_choice]
---
# 084-bdd. Gherkin scenarios for 084: Configuration merge, history and restore

**Withdrawn, 2026-12-07** ([ADR-0059](../../adr/0059-r2-capture-sync-and-free-model-import.md)). The following material records the earlier design.

**Withdrawn from every release, 2026-12-09** ([ADR-0063](../../adr/0063-icloud-syncs-only-collected-data.md)): R1 has no iCloud sync, and no setting syncs in any release, so this card has no later home.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for the release after the owner's talk in June 2027 and does not run in R1.

**Amended, 2026-12-06** ([ADR-0056](../../adr/0056-filters-stay-on-their-device.md)): filters no longer sync, so the steps and scenarios below that merge, restore or show filters drop when this card is scheduled.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [084](084-configuration-merge-and-history.md) gives every device
the same configuration for any arrival order, never holds two filters for
one domain, loses no addition silently, restores without removing history
and keeps captured content out of the configuration, under the
[follow-up protocol](../bdd-follow-ups.md). Scenarios drive the public
transitions of `filter-settings` and two device stores that sync through
`SyncPort` against the in-memory CloudKit fake. The settings screens arrive
with task 085, so no scenario here drives them.

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 084](084-configuration-merge-and-history.md) and the sources its Read
  first lists
- [Configuration sync and restore](../../10-critical-data-flows.md#configuration-sync-and-restore),
  its acceptance edges

## Behavior scenarios

Every scenario carries `@task-084` and `@REQ-CONFIG-SYNC`; B3 also carries
`@REQ-IMPORTED-SITES`, B2, B3, B5 and B10 `@REQ-USER-FILTERS`, B8 and B11
`@REQ-COLLECTION-CHOICE`, and A1 and A2 `@REQ-SENSITIVE-BY-DEFAULT`.

- **B1.** Given three heads with edits on each, when the same edits arrive
  at two stores in every order, then both stores hold one head with the same
  content and the same revision ID.
- **B2.** Given two offline stores that each add a filter for x.com, when
  they reconnect in either order, then the merged revision holds the filter
  of the head with the lower revision ID, and a conflict that names the rule
  holds the other with its full definition.
- **B3.** Given one head that removed an imported site and another that
  edited a filter for one of its domains, when they merge, then the merged
  revision keeps that filter inactive under "No site covers this domain",
  the removed document stays removed, and the removal is recorded as a
  conflict.
- **B4.** Given a site switched off on one head and on on the other, and in
  another run a site with no stored choice on one head and switched on on
  the other, when they merge, then the first ends off and the second ends
  on.
- **B5.** Given two heads whose additions together pass 1,024 filters, and
  in another run 32 imported documents, when they merge, then the merged
  revision is within the limit, and every addition it does not hold is in a
  conflict with its full definition or document.
- **B6.** Given a history of revisions A, B and a current head B, when A is
  restored, then a new revision C equals A's content with parent B, A and B
  stay in the history, a restored filter whose domain no restored site covers
  is restored inactive, and content the current limits reject is listed and not
  restored; a restore against a stale head is a conflict.
- **B7.** Given 150 committed revisions spread over two stores, where one
  of the 100 most recent in causal order has a display time earlier than
  that of a revision outside them, when both have synced, then each keeps
  the same 100 most recent revisions in causal order and no definition or
  document that no kept revision refers to.
- **B8.** Given a configuration erasure on one store while the other is
  offline with unsynced revisions, when the offline store reconnects, then
  every revision, definition, document and conflict from before the erasure
  epoch is gone on both, including the offline store's unsynced ones, and
  both hold the collection choice `unanswered`.
- **B9.** Given a revision whose new filter definition fails to store in the
  fake, when sync resumes, then the revision is not acknowledged, and the
  other store does not apply it until the definition is stored.
- **B10.** Given a filter whose definition two heads edit differently, the
  head with the higher revision ID having the later display time, when they
  merge, then the merged revision keeps the whole definition of the head
  with the lower revision ID, and a conflict holds the other whole.
- **B11.** Given two offline stores that answer the collection choice `on`
  and `off`, and separately one that answers `on` while the other is still
  `unanswered`, when they sync, then the first pair ends `off` and the
  second `on` on both stores; and given a kept revision with collection
  `on` and a head with `off`, when the user restores the kept revision,
  then the new head has collection `off`.

## Architecture scenarios

- **A1.** Given a two-store sync with captures, marks, undos and
  configuration edits, when the fake's configuration records are read, then
  none holds capture text, an OK sample, an event, a statistic, a consent
  record, Safari's website access or model weights.
- **A2.** Given the same records, when they are read, then each question and
  answer text, document's bytes and site identity is an encrypted value,
  except a field the experiment 33.20 record names as refused, which the
  agreement's sync disclosure then names.
- **A3.** Given the commit under test, when PURE-01 runs, then the domain
  target of `filter-settings` imports no time API and no CloudKit API.
- **A4.** Given the commit under test, when the repository is searched for
  the 1,024-filter, 32-document and 100-revision limits, then each is
  defined once, and the merge and the pruning read that definition.
- **A5.** Given the commit under test, when FORM-01 runs, then the
  configuration model holds its invariants.

## Seeded deviations

On disposable branches:

- Merge three heads in arrival order: B1 fails.
- Choose the winning definition by the later display time: B10 fails.
- Merge two definitions field by field: B10 fails.
- Keep the filter of the head with the higher revision ID: B2 fails.
- Drop a filter whose domain no site covers: B3 fails.
- End a switch changed both ways on: B4 fails.
- Drop an addition past the filter limit without a conflict: B5 fails.
- Restore by moving the head back to A: B6 fails.
- Prune by display time: B7 fails.
- Apply a revision from before the erasure epoch: B8 fails.
- Acknowledge a revision before its definitions: B9 fails.
- Store question text as a plain value: A2 fails.
- Restore the collection choice with the kept revision: B11 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B11, A1 to A5 and the deviations above.
