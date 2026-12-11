---
id: "083"
trail: K
repository: github.com/bajor/unpolar
depends_on: ["082a-bdd"]
status: Withdrawn
release: R2-or-later
premium_scope: [capture_sync, collection_choice]
---
# 083. Sync port, CloudKit adapter and the sync setting

**Withdrawn, 2026-12-09; amended 2026-12-11** ([ADR-0063](../../adr/0063-icloud-syncs-only-collected-data.md), [ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)). R1 has no iCloud sync. Optional private iCloud capture sync of collected records (and no settings) moves to the **Free R2** collection track ([COL-01](../../r2-delivery/tasks/COL-01-reconcile-free-collection-and-export-boundary.md), [COL-02](../../r2-delivery/tasks/COL-02-free-local-collection-opt-in-and-controls.md)): its toggle starts with the user's choice to collect, not with the agreement, and neither the retention policy nor the collection choice syncs. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for the release after the owner's talk in June 2027 and does not run in R1.

**[user requirement, 2026-11-29; amended 2026-12-11 by ADR-0071]** Optional private iCloud collection sync is on by default once a user opts in to R2 Free collection and can be turned off in Settings ([ADR-0063](../../adr/0063-icloud-syncs-only-collected-data.md), [ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).

## Read first

- [Agent protocol](../agent-protocol.md)
- [Capture and synchronization](../../09-data-architecture.md#capture-and-synchronization) and the [capture flow](../../10-critical-data-flows.md#capture-synchronize-and-export), steps 1 to 4
- [Sensitive by default](../../31-privacy-consent-and-legal-notices.md#sensitive-by-default)
- [Experiment 33.20](../../33-r1-experiments.md#3320-cloudkit-for-the-synced-types)
- [PRIV-03, SEC-01, FORM-01 and REL-01](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Put `device-sync` and the CloudKit adapter in the closed Premium package.
   REL-01 rejects the dependency in R1 or a free build.
2. Implement `SyncPort` over the private CloudKit database: the account
   partition, the persisted change state, idempotent IDs, receipts that
   acknowledge content and its event together, and a paused old queue after
   an account switch. Sensitive fields are written only as encrypted values.
   Removal tombstones and the retention policy travel the same way.
3. Compose the sync setting: on once the current agreement is recorded, off
   from Settings. The port requires active Premium, current consent and sync on (CFG-01). The
   consent record and Safari's website access are never synced.
4. Add the capture and sync model of
   [FORM-01](../../23-feature-maps-and-formal-verification.md#233-formal-checks-form-01).

## Verification and evidence

Integration tests run two device stores against an in-memory CloudKit fake
through `SyncPort`: replay, duplicates and reordering converge, and undo is
never lost. An SMK-01 journey shows a fresh install's sync on after
acceptance and off after the user turns it off; a SEC-01 journey with sync
off observes no CloudKit traffic. Attach the experiment 33.20 record.

## Stop conditions

If experiment 33.20 finds a sensitive field CloudKit will not encrypt, apply
that experiment's branch before this card is accepted. Add no export
snapshot, preview or delivery code; that is `training-export` in R2.

## Acceptance

Two fake-backed device stores converge on the same captures, events and
removals, sync never runs before the agreement or after the user turns it
off, and REL-01 passes with the R1 `device-sync` edge.
