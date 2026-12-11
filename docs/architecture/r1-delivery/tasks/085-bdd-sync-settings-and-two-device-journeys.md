---
id: "085-bdd"
trail: K
repository: github.com/bajor/unpolar
depends_on: ["085"]
verifies: "085"
status: Withdrawn
release: R2-or-later
premium_scope: [capture_sync, collection_choice]
---
# 085-bdd. Gherkin scenarios for 085: Sync settings, configuration history UI and the two-device journeys

**Withdrawn, 2026-12-07** ([ADR-0059](../../adr/0059-r2-capture-sync-and-free-model-import.md)). The following material records the earlier design.

**Withdrawn from every release, 2026-12-09** ([ADR-0063](../../adr/0063-icloud-syncs-only-collected-data.md)): R1 has no iCloud sync, and no setting syncs in any release, so this card has no later home.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for the release after the owner's talk in June 2027 and does not run in R1.

**Amended, 2026-12-06** ([ADR-0056](../../adr/0056-filters-stay-on-their-device.md)): filters no longer sync, so the steps and scenarios below that merge, restore or show filters drop when this card is scheduled.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that,
after the merged task [085](085-sync-settings-and-two-device-journeys.md),
the user can reach sync, the configuration history, its restore, the
resolved conflicts and the deletion of the configuration in Settings on
every device, and that nothing they do there changes a collected row, under
the [follow-up protocol](../bdd-follow-ups.md). Scenarios drive both apps
through the accessibility tree. Task 085's SMK-01 journeys run section 10's
two acceptance scenarios on two devices; cite them instead of writing them
again.

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 085](085-sync-settings-and-two-device-journeys.md) and the sources
  its Read first lists
- [Restorable history](../../09-data-architecture.md#configuration-sync-and-restorable-history),
  items 6 to 8

## Behavior scenarios

Every scenario carries `@task-085`; B1 to B5 also carry `@REQ-CONFIG-SYNC`,
B5 `@REQ-DATA-VISIBILITY` and B4 `@REQ-SENSITIVE-BY-DEFAULT`.

- **B1.** Given the iOS app and the Mac app with the current agreement, when
  Settings opens in each, then the iCloud sync setting, the configuration
  history with restore and the deletion of the configuration with its
  history are reachable there.
- **B2.** Given a seeded history whose chosen revision turns a site on,
  changes a filter's hiding answers and removes a filter, when the user opens
  it and chooses restore, then the preview lists each of those differences,
  including the site it turns on, and nothing changes until the user
  confirms.
- **B3.** Given a seeded merge that resolved a conflict for one domain, when
  the filter editor and Settings open, then both show the conflict until the
  user dismisses it, and its one action applies the other filter as a new
  revision.
- **B4.** Given sync turned off in Settings, when the user edits a filter and
  opens the history, then the edit applies on the device, the CloudKit fake
  receives no record and no restore is offered; when the user turns sync on
  again, the fake receives the edit.
- **B5.** Given the configuration deleted with its history from Settings,
  when the deletion completes, then the history lists no revision, the fake
  holds no revision, definition, document or conflict, only the erasure
  tombstone, and the Collected data screen shows the same rows and counts
  as before.
- **B6.** Given the history measurement record, when it is read, then it
  covers 1,024 filters and 32 documents on the floor devices, names the
  devices and the commit, and the section 18 row cites it.

## Architecture scenarios

- **A1.** Given the commit under test, when the delivered files are listed,
  then the screens belong to the module the registry names for them
  (OWN-01), and they reach the configuration only through the public
  transitions of `filter-settings` (DEP-01).
- **A2.** Given B2 to B5 with the app's logs captured, when the logs are
  searched, then they hold no question text, answer text or document bytes.
- **A3.** Given the history screen, when the accessibility tree is read, then
  it offers no export, upload or sharing of a revision (REL-01).

## Seeded deviations

On disposable branches:

- Hide the history from the Mac app's Settings: B1 fails.
- Leave the site a restore turns on out of the preview: B2 fails.
- Dismiss a conflict when the editor closes: B3 fails.
- Offer restore while sync is off: B4 fails.
- Stay off after the user turns sync on: B4 fails.
- Leave the kept revisions in iCloud after the deletion: B5 fails.
- Remove the collected rows with the configuration: B5 fails.
- Log the restored filter's question: A2 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1 to A3 and the deviations above. The handoff cites task 085's SMK-01
journeys for section 10's two acceptance scenarios, the second of which
shows that a restore changes no collected row, and its SEC-01 check, which
finds no fixture capture text in any configuration record.
