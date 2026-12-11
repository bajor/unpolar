---
id: "083-bdd"
trail: K
repository: github.com/bajor/unpolar
depends_on: ["083"]
verifies: "083"
status: Withdrawn
release: R2-or-later
premium_scope: [capture_sync, collection_choice]
---
# 083-bdd. Gherkin scenarios for 083: Sync port, CloudKit adapter and the sync setting

**Withdrawn, 2026-12-09; amended 2026-12-11** ([ADR-0063](../../adr/0063-icloud-syncs-only-collected-data.md), [ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)). R1 has no iCloud sync. Optional private iCloud capture sync of collected records (and no settings) moves to the **Free R2** collection track ([COL-01](../../r2-delivery/tasks/COL-01-reconcile-free-collection-and-export-boundary.md), [COL-02](../../r2-delivery/tasks/COL-02-free-local-collection-opt-in-and-controls.md)): its toggle starts with the user's choice to collect, not with the agreement, and neither the retention policy nor the collection choice syncs. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for the release after the owner's talk in June 2027 and does not run in R1.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [083](083-sync-port-and-cloudkit.md) makes two devices of one
account converge on the same captures, events and removals, never loses an
undo, runs only while the current agreement is recorded and sync is on, and
sends sensitive fields only as encrypted values, under the
[follow-up protocol](../bdd-follow-ups.md). Plain scenarios drive `SyncPort`
with two device stores against the in-memory CloudKit fake, a fake at an
external boundary. Task 083 added integration tests and an SMK-01 journey of
its own; cite each one that already observes an outcome below instead of
writing a second one.

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 083](083-sync-port-and-cloudkit.md) and the sources its Read first
  lists
- [`SyncPort`](../../07-module-catalog-contracts.md#important-boundaries)

## Behavior scenarios

Every scenario carries `@task-083`; B1 and B2 also carry `@REQ-MINUS-UNDO`,
B3 and B6 `@REQ-DATA-VISIBILITY`, B4, B5 and B7
`@REQ-SENSITIVE-BY-DEFAULT`, and B4 and B5 `@REQ-INFORMED-CONSENT`.

- **B1.** Given two device stores of one account with marks and undos
  committed on each, and the device that undoes a mark has a clock behind
  the device that made it, when they sync while the fake delivers duplicate,
  reordered and late batches, then both stores hold the same captures and
  events, and no undone mark is active on either.
- **B2.** Given a capture whose content the fake stored while its event
  failed to store, when sync resumes, then the capture is not acknowledged
  until both are stored, and the other store never holds the content
  without its event.
- **B3.** Given a row removed on one device after it synced, when the other
  device syncs, and a stale copy of the row's record then arrives, then the
  row stays removed on both devices.
- **B4.** Given records waiting in the outbox and an app update that
  changes the agreement's version, when the port gets a lifecycle
  opportunity before the user accepts the new version, then the fake
  receives no record, and after the acceptance it receives them.
- **B5.** Given records waiting in the outbox, when the user withdraws the
  agreement, and in another run turns sync off, and the port then gets a
  lifecycle opportunity, then the fake receives no record, and the records
  stay in the device's store.
- **B6.** Given a retention policy changed on one device, when the other
  device syncs, then it applies the same policy.
- **B7.** Given synced records in one account, when the device signs in to
  another account, then nothing from the old queue is sent to the new
  account's partition, and the old queue is paused rather than deleted.

## Architecture scenarios

- **A1.** Given the commit under test, when REL-01 runs, then it accepts the
  Premium R2 capture sync edge. Fixtures that add the edge to R1 or a free
  closure fail.
- **A2.** Given the commit under test, when the delivered files are listed,
  then none adds an export snapshot, export preview or delivery path to
  `device-sync` (REL-01, the card's stop condition).
- **A3.** Given every record type the port writes, when the fake's stored
  records are read, then each field that section 31.1 lists as sensitive is
  an encrypted value. A field CloudKit refuses blocks the write. No record
  holds consent, Safari access or device-local configuration (CFG-01).
- **A4.** Given the commit under test, when FORM-01 runs, then the capture
  and sync model holds its invariants.

## Seeded deviations

On disposable branches:

- Let the later wall-clock time win a merge of two events: B1 fails.
- Acknowledge a capture when only its content is stored: B2 fails.
- Drop the removal tombstone after the first sync: B3 fails.
- Run the port while the recorded agreement is outdated: B4 fails.
- Upload the outbox after sync is turned off: B5 fails.
- Upload the old queue to the new account: B7 fails.
- Write one sensitive field as a plain value: A3 fails.
- Let the capture and sync model upload after consent is withdrawn: A4
  fails.
- Leave sync off after the agreement is accepted: task 083's SMK-01 journey
  fails.
- Send one record with sync off: task 083's SEC-01 journey fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B7, A1 to A4 and the deviations above. The handoff cites task 083's SMK-01
journey, which shows a fresh install's sync on after acceptance and off after
the user turns it off, its SEC-01 journey, which observes no CloudKit traffic
with sync off, and the experiment 33.20 record.
