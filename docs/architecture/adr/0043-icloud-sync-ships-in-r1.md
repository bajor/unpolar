---
type: ADR
status: Superseded
superseded_by: "0063"
amends: "0034 (sync leaves R3), 0040 (release timing only, not its design)"
amended_by: "0055 (deferred until after the mid-2027 milestone), 0056 (sync carries no filter), 0059 (deferred sync scope); 0063 (R1 has no iCloud sync)"
---
# ADR-0043: iCloud sync ships in R1, and export leaves `device-sync`

**Amended on 2026-12-09 by [ADR-0063](0063-icloud-syncs-only-collected-data.md):** R1 has no iCloud sync and its agreement does not mention iCloud; from R2 iCloud carries only Premium collected data, and no setting syncs. The text below is kept as decided then.

**Amended 2026-12-07 by [ADR-0059](0059-r2-capture-sync-and-free-model-import.md).** CloudKit is reserved for Premium collection. Product configuration stays on each device.

**Amended on 2026-12-06 by [ADR-0056](0056-filters-stay-on-their-device.md):** sync carries no filter; each device keeps its own.

## Context

Until 2026-11-29 the [release matrix](../25-roadmap.md#254-releases-after-bootstrap)
scheduled `device-sync` for R3, together with the consented export and the
training framework. Its scope had grown since
[ADR-0034](0034-inference-ships-in-r1.md) kept it there:

1. On 2026-11-28 the owner turned iCloud sync on by default. The mandatory
   first-use agreement discloses it and is the confirmation for it, and
   Settings turns it off ([section 31.1](../31-privacy-consent-and-legal-notices.md#sensitive-by-default)).
   Because R1's agreement did not name iCloud, an R3 upgrade had to show a
   changed agreement before sync first ran.
2. On 2026-11-29 [ADR-0040](0040-configuration-sync-and-history.md) made the
   sites, imported documents and filters one synced configuration with a
   restorable 100-revision history.

`device-sync` owned both the synchronization and the export: the export
snapshot, its preview and the delivery to a file or HTTPS destination. REL-01
proves release scope from the registry and real imports, so R1 could hold
neither half while one module held both.

**[user requirement, 2026-11-29]** The owner asked to move iCloud sync, on by
default and covered by the agreement, from R3 to R1.

## Decision

1. **R1 ships iCloud sync [user requirement, 2026-11-29].** `device-sync`
   ships in R1 with everything it synchronizes: the captures, feedback
   events, removal tombstones and the retention policy, and the
   configuration with its 100-revision history and restore (ADR-0040). Sync
   is on by default after the agreement is accepted, and the user turns it
   off in Settings. Every rule of
   [section 9](../09-data-architecture.md#configuration-sync-and-restorable-history)
   and [section 31.1](../31-privacy-consent-and-legal-notices.md#sensitive-by-default)
   applies unchanged.
2. **R1's agreement names iCloud.** The first agreement version already
   discloses sync, so no upgrade has to accept a changed agreement for it.
   The consent record stays on each device and is never synced.
3. **Export becomes its own module, `training-export`, in R3 [design
   choice].** It owns `DatasetSnapshot`, `ExportPreview`,
   `TrainingExportSink`, the file and HTTPS sinks and the export UI, and
   depends on `device-sync` for the sync boundary its snapshot reads.
   `device-sync` keeps the account partition, the change state, the cloud
   receipts and the configuration history. The two change for different
   reasons: sync with CloudKit and the synced types, export with the
   provider protocol of
   [section 32](../32-secure-training-model-delivery.md#323-version-1-dataset-and-provider-protocol).
4. **Gates move with the capability.** CFG-01, the sync cases of PAIR-01,
   VIEW-01, PRIV-03 and SEC-01, and the sync and configuration models of
   FORM-01 are required from R1. Their export cases stay R3
   ([section 20](../20-enforcement.md#203-gate-catalog)).
5. **REL-01 keeps its strength.** It no longer rejects an R1 sync
   dependency. It rejects an R1 edge to `training-export` and any training
   code or dependency, as before.

Rejected:

- Sync off by default in R1 and on from R3: it contradicts the owner's
  2026-11-28 default, and it would still need a changed agreement in R3.
- Keeping export inside `device-sync` behind a symbol-level release check:
  REL-01 would need a second mechanism below the module, and the two halves
  would keep sharing one owner and one change log.
- A separate sync confirmation in R1: the 2026-11-28 decision made the
  agreement the one confirmation for sync.

## Consequences

1. The first submission now depends on CloudKit evidence: the
   `CKRecord.encryptedValues` assumption of
   [section 31.1](../31-privacy-consent-and-legal-notices.md#sensitive-by-default),
   account change, offline and quota behavior, and the history size and
   two-device journeys of [section 18](../18-risks-and-unknowns.md) become R1
   risks.
2. R1 gains delivery group K
   ([R1 delivery backlog](../r1-delivery/README.md)): the sync port and
   CloudKit adapter, the configuration merge, history and restore, and the
   two-device journeys. They run after the imported-site cards, because the
   configuration includes the imported documents, and before the release
   cards.
3. The App Store privacy declarations and the Privacy Policy of R1 state the
   iCloud storage (LEGAL-01, task 062).
4. R3 keeps the consented export, dataset-tuned models and the training
   framework. An export reads the cloud-confirmed snapshot that R1's sync
   already produces.

## Verification

REL-01's fixtures accept an R1 `device-sync` edge and reject an R1
`training-export` edge; CFG-01, PRIV-03 and SEC-01 run their sync journeys in
R1's release pipeline ([section 20](../20-enforcement.md#203-gate-catalog)).
