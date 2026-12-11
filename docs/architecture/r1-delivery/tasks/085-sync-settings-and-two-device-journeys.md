---
id: "085"
trail: K
repository: github.com/bajor/unpolar
depends_on: ["084-bdd"]
status: Withdrawn
release: R2-or-later
premium_scope: [capture_sync, collection_choice]
---
# 085. Sync settings, configuration history UI and the two-device journeys

**Withdrawn, 2026-12-07** ([ADR-0059](../../adr/0059-r2-capture-sync-and-free-model-import.md)). The following material records the earlier design.

**Withdrawn from every release, 2026-12-09** ([ADR-0063](../../adr/0063-icloud-syncs-only-collected-data.md)): R1 has no iCloud sync, and no setting syncs in any release, so this card has no later home.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for the release after the owner's talk in June 2027 and does not run in R1.

**Amended, 2026-12-06** ([ADR-0056](../../adr/0056-filters-stay-on-their-device.md)): filters no longer sync, so the steps and scenarios below that merge, restore or show filters drop when this card is scheduled.

**[user requirement, 2026-11-29]** The user sees the same sites, imported documents and filters on every device, the conflicts a merge resolved, and the earlier configurations to restore (REQ-CONFIG-SYNC).

## Read first

- [Agent protocol](../agent-protocol.md)
- [Configuration sync and restore](../../10-critical-data-flows.md#configuration-sync-and-restore), with its two acceptance scenarios
- [Always reachable in Settings](../../31-privacy-consent-and-legal-notices.md#315-notices-and-consent-before-first-use), item 7
- [CFG-01 and SMK-01](../../20-enforcement.md#203-gate-catalog)
- [Per-app UX verification](P10-per-app-ux-verification.md)

## Deliver

1. Add to Settings in both apps: the iCloud sync setting, the configuration
   history with a preview of the differences and restore, the conflicts a
   merge resolved, and the deletion of the filters and sites with their
   history.
2. Add SMK-01 journeys for both acceptance scenarios of section 10 on two
   devices signed in to one test iCloud account.
3. Measure the history at the 1,024-filter and 32-document limits on the
   floor devices and record it against the
   [section 18](../../18-risks-and-unknowns.md) row.

## Verification and evidence

Both section 10 scenarios pass on two devices: a Mac edit appears on the
iPhone, and an overwrite synced to both devices is restored on both. A SEC-01
check finds no fixture capture text in any configuration record. Record the
history measurement with its devices and commit.

## Stop conditions

If two simulators cannot share one test account, run the journeys on
physical devices in the release pipeline; never skip them.

## Acceptance

A user can turn sync off and on, see and restore an earlier configuration on
either device, and see every conflict a merge resolved, and both CFG-01
scenarios pass on two devices.
