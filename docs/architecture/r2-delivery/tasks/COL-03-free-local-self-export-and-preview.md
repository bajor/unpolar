---
type: Issue
id: "COL-03"
trail: Collection
repository: github.com/bajor/unpolar
depends_on: ["COL-02"]
status: Withdrawn
release: R2
---
# COL-03. Free R2 local self-export with preview and explicit user confirmation

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**[user requirement, 2026-12-11 UTC]** Allows any R2 user who opted into
collection to preview, confirm and export their own collected dataset locally
for themselves — free, offline-capable and without sending anything to the
developer ([ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).

## Read first

- [Task COL-02](COL-02-free-local-collection-opt-in-and-controls.md)
- [Section 10: Critical data flows](../../10-critical-data-flows.md)
- [Section 32.3: Version 1 dataset and provider protocol](../../32-secure-training-model-delivery.md#323-version-1-dataset-and-provider-protocol)
- [`secure-delivery.schema.json`](../../specs/secure-delivery.schema.json)

## Deliver

1. Implement the local `TrainingExportSink` implementation in the free R2 app
   (`github.com/bajor/unpolar`, Apache-2.0):
   - Projects only effective complete pairs (marked row + its redacted OK
     sample), excluding undone, conflicting, pending or erased rows, and
     removes any OK sample whose export-time text hash matches a marked row
     (`REQ-MINUS-UNDO`; hashes are computed during export only and never
     persisted).
   - Shows an exact preview of every row, filter and count before export
     (`REQ-DATA-VISIBILITY`), warns when capture sync is off (export covers
     this device only) or when synced marks from other devices are paired with
     only this device's filters, and requires explicit user confirmation for
     the chosen destination (`REQ-TRANSFER-CONSENT`).
   - Writes the indexed batch snapshot conforming to
     `secure-delivery.schema.json` (no whole-snapshot cap) exclusively via
     user-controlled local handoff (system file picker, AirDrop or iCloud
     Drive), disclosing clearly that copies saved outside the app leave app
     protection (`REQ-ENCRYPTED-TRANSIT`).
2. Document clearly in the in-app export screen and user guide how the user
   can use their self-exported snapshot with the Apache-2.0 `unpolar-training`
   framework or any external training/analysis tool, and then import a
   compliant resulting model back into `unpolar` via `BYOM-04`.

## Verification and acceptance

- `DATA-01`, `CON-02`, `VIEW-01`, `SEC-01` and `FREE-01` pass on the free R2
  build: exported bytes match the preview digest exactly, no network request
  is sent to any developer endpoint, no StoreKit/Premium gate blocks local
  self-export, and `REL-01` confirms zero training dependencies enter the app.
