---
type: Issue
id: "COL-02"
trail: Collection
repository: github.com/bajor/unpolar
depends_on: ["COL-01"]
status: Withdrawn
release: R2
---
# COL-02. Free R2 opt-in collection, PII redaction, retention and private iCloud capture sync

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**[user requirement, 2026-12-11 UTC]** Delivers explicit opt-in data
collection on device and optional private iCloud capture sync for every R2
user, free and without any account or Premium subscription
([ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).

## Read first

- [Task COL-01](COL-01-reconcile-free-collection-and-export-boundary.md)
- [Section 9: Data, privacy and explicit state ownership](../../09-data-architecture.md)
- [Section 31: Privacy, consent and legal notices](../../31-privacy-consent-and-legal-notices.md)
- [ADR-0046](../../adr/0046-redact-handles-and-names.md),
  [ADR-0051](../../adr/0051-collection-is-the-users-choice.md),
  [ADR-0063](../../adr/0063-icloud-syncs-only-collected-data.md)

## Deliver

1. Implement explicit per-device `CollectionChoice` (`REQ-COLLECTION-CHOICE`)
   in the free R2 app: starts unanswered (neither option preselected), asked
   only after the mandatory agreement is accepted, changeable anytime in
   Settings, never synced across devices. While off or unanswered, Safari shows
   no minus control, keeps no OK-sample pool, sends no capture, and native
   storage refuses capture writes.
2. When the user explicitly opts in, enable minus/undo controls and OK-sample
   pairing (`REQ-MINUS-UNDO`), on-device PII redaction before storage
   (`REQ-PII-REDACTION`, `PRIV-01`), durable local storage using the
   model-independent `1,200`-char / `2,400`-B window (`ADR-0064`, `ADR-0067`),
   the Collected Data screen (view every row, remove one row or all rows,
   local statistics) and per-device retention policy disabled by default
   (`REQ-DATA-VISIBILITY`, `VIEW-01`, `PAIR-01`).
3. Implement optional private-iCloud CloudKit capture sync (`REQ-CONFIG-SYNC`,
   `CFG-01`) carrying **only** redacted captures, OK samples, feedback events
   and removal tombstones encrypted via `CKRecord.encryptedValues` (or refusing
   writes if encryption is unsupported, per section 31.1). A device with
   `CollectionChoice == off` neither writes nor pulls collection records;
   turning collection off keeps existing local rows (offering to erase them)
   and stops new captures immediately.

## Verification and acceptance

- `PAIR-01`, `VIEW-01`, `PRIV-01`, `CFG-01` and `PERF-07` (with re-measured
  R2 redaction budget) pass on the free R2 build with zero Premium code or
  StoreKit entitlement checks.
- Given collection off, filtering works identically with zero minus controls,
  zero storage writes and zero CloudKit activity.
