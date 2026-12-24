---
type: ADR
status: Superseded
supersedes: "0040, 0043"
amends: "0034, 0040, 0043, 0051, 0055, 0056 and 0059 (what iCloud carries, and when)"
amended_by: "0064 (collection=off also disables CloudKit pull on that device, reconciling CFG-01 and PRIV-03; retention UI discloses cross-device tombstones) and 0071 (R2 opt-in private iCloud capture sync is available to free users alongside opt-in collection and self-export)"
superseded_by: "0081 (no iCloud sync in any release)"
---
# ADR-0063: No iCloud sync in R1; from R2, iCloud carries only collected data

## Context

**[user requirement, 2026-12-09 UTC]** The owner decided: "nie robimy icloud
sync w ogóle R1, natomiast w R2 będziemy jedynie do synchronizowania
zebranych danych używać" (no iCloud sync at all in R1; from R2, iCloud is
used only to synchronize collected data).

[ADR-0055](0055-inference-only-until-dss-2027.md) had already deferred sync
out of R1, and [ADR-0059](0059-r2-capture-sync-and-free-model-import.md)
had limited CloudKit to Premium collection in R2. Two things were still
open. The collection choice kept its own sync rule
([ADR-0051](0051-collection-is-the-users-choice.md) decision 4, as kept by
ADR-0059), so a setting crossed devices. And several documents still
described R1 iCloud sync, on by default and named in the first agreement
([ADR-0043](0043-icloud-sync-ships-in-r1.md)).

## Decision

1. **R1 has no iCloud sync [user requirement].** R1 ships no CloudKit
   container, entitlement, subscription or record type, and no sync
   setting. Nothing of R1 leaves the device through iCloud: not filters,
   site switches, decision settings, model choices, statistics or the
   consent record. R1's agreement does not mention iCloud, because there is
   nothing to disclose.
2. **From R2, iCloud carries only collected data [user requirement].** When
   Premium collection ships (R2 at the earliest,
   [ADR-0058](0058-premium-collection-and-training.md)), CloudKit carries
   only the collection records of
   [section 9](../09-data-architecture.md#capture-and-synchronization): the
   captures, the feedback events and their removal tombstones. It carries
   no setting. The collection choice, the retention policy, site switches,
   imported site documents, filters, decision settings and model choices
   stay on the device where they were set.
3. **The collection choice is per device [design choice, refined by
   ADR-0064].** Each device asks for it and keeps its own answer. A device
   that collects writes and pulls its records through the user's private
   iCloud database while capture sync is on; a device whose choice is `off`
   neither writes nor pulls collection records through CloudKit (satisfying
   `PRIV-03`, `31.1 item 3` and `CFG-01` without contradiction), while rows
   previously stored locally on that device stay visible and removable
   (REQ-DATA-VISIBILITY). This replaces ADR-0051 decision 4.
4. **Capture sync stays the user's to switch off.** Its default and the
   agreement that discloses it are set where Premium collection is
   consented to ([section 31](../31-privacy-consent-and-legal-notices.md)),
   not in R1.
5. **Opening a file is not sync.** Choosing a model file from iCloud Drive
   in the system file picker (R2 import, ADR-0059) creates no unpolar
   CloudKit path and is unaffected.

Rejected:

- Syncing the collection choice with the records: the owner limited iCloud
  to collected data, and a per-device choice needs no merge rule for two
  devices that answered differently.
- Syncing the retention policy with the records: it is a setting, so each
  device keeps its own. **[design choice]** A row that retention removes on
  one device is removed like any other removal, by a synced tombstone, so
  the shortest retention set on any device applies to the synced rows.

## Consequences and verification

- R1 cards 083, 084 and 085 (sync port and CloudKit, configuration merge
  and history, two-device journeys) and their follow-ups are withdrawn from
  R1. The Premium capture-sync work moves to the R2 Premium track.
- REL-01 and SEC-01 check that the R1 closure holds no CloudKit dependency
  or entitlement. CFG-01 applies only to the Premium record allowlist, from
  the release that ships Premium collection.
- REQ-CONFIG-SYNC, REQ-COLLECTION-CHOICE and REQ-SENSITIVE-BY-DEFAULT in the
  [requirements table](../02-product-business-architecture.md#stable-requirement-references)
  state the boundary; section 9 owns the record scope and section 31 the
  disclosure.
