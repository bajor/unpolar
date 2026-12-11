---
id: "084"
trail: K
repository: github.com/bajor/unpolar
depends_on: ["083-bdd"]
status: Withdrawn
release: R2-or-later
premium_scope: [capture_sync, collection_choice]
---
# 084. Configuration merge, history and restore

**Withdrawn, 2026-12-07** ([ADR-0059](../../adr/0059-r2-capture-sync-and-free-model-import.md)). The following material records the earlier design.

**Withdrawn from every release, 2026-12-09** ([ADR-0063](../../adr/0063-icloud-syncs-only-collected-data.md)): R1 has no iCloud sync, and no setting syncs in any release, so this card has no later home.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for the release after the owner's talk in June 2027 and does not run in R1.

**Amended, 2026-12-06** ([ADR-0056](../../adr/0056-filters-stay-on-their-device.md)): filters no longer sync, so the steps and scenarios below that merge, restore or show filters drop when this card is scheduled.

**[design choice]** The sites, imported documents and filters converge as one configuration, and the user's iCloud keeps the 100 most recent revisions ([ADR-0040](../../adr/0040-configuration-sync-and-history.md), [ADR-0042](../../adr/0042-site-filters-with-answer-choices.md), [ADR-0045](../../adr/0045-one-filter-per-domain.md)).

## Read first

- [Agent protocol](../agent-protocol.md)
- [Configuration sync and restorable history](../../09-data-architecture.md#configuration-sync-and-restorable-history) and [erasure](../../09-data-architecture.md#erasure-retention-and-undo)
- [`ConfigurationMerge` and `ConfigurationRestore`](../../07-module-catalog-contracts.md#important-boundaries)
- [CFG-01 and FORM-01](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Add `ConfigurationRevision`, `ConfigurationConflict`, `ConfigurationMerge`
   and `ConfigurationRestore` to `filter-settings` as pure transitions over
   the existing preference, filter and imported-site revisions. The
   collection choice merges as a switch, and a restore keeps the current
   choice ([section 9](../../09-data-architecture.md#configuration-sync-and-restorable-history)
   items 4 and 7, [ADR-0051](../../adr/0051-collection-is-the-users-choice.md)).
2. Store the revisions through `SyncPort`, acknowledging a revision only with
   every definition and document it adds, and prune to the 100 most recent.
3. Implement the configuration erasure epoch: the Settings erasure removes
   the configuration and its history, and a device that was offline discards
   its revisions from before the epoch.
4. Add the configuration model of
   [FORM-01](../../23-feature-maps-and-formal-verification.md#233-formal-checks-form-01).

## Verification and evidence

CFG-01's property tests over generated histories, its type tests that a
`ConfigurationRevision` holds no capture, OK sample, event, consent record,
Safari access or model weights, and the two-store integration tests against
the CloudKit fake. FORM-01 checks the configuration model.

## Stop conditions

If experiment 33.20 shows the history does not fit at the limits, stop: the
100 revisions are a REQ-CONFIG-SYNC number the owner decides. Do not resolve a
conflict by wall-clock time or leave a configuration inactive until the user
answers.

## Acceptance

Any arrival order of the same edits gives one head with the same ID on every
store, never two filters for one registrable domain, never a Mac's local question
(ADR-0045 decision 8) and never a filter
dropped because no site covers its domain, every addition is in the revision or in a shown conflict, and a restore adds a
revision without removing one and without changing the collection choice.
