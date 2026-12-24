---
type: Issue
id: "COL-01"
trail: Collection
repository: github.com/bajor/unpolar
depends_on: ["BYOM-01", "PERF-R2-01", "POL-R2-01", "CI-R2-01", "065-bdd"]
status: Withdrawn
release: R2
---
# COL-01. Reconcile R2 free opt-in collection, capture sync and self-export boundary

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**[user requirement, 2026-12-11 UTC]** Implements the tier split of
[ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md):
in R2, optional user-authorized data collection, private iCloud capture sync
and local self-export belong to the **free, open-source product**
(`github.com/bajor/unpolar`, Apache-2.0), while R1 remains strictly
inference-only ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)).

## Read first

- [ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)
- [ADR-0063](../../adr/0063-icloud-syncs-only-collected-data.md)
- [Deferred R1 cards](../../r1-delivery/README.md#deferred-to-r2-or-r3)
- [Release and tier allocation](../../25-roadmap.md#254-releases-after-bootstrap)
- `REL-01`, `FREE-01`, `OSS-01`, `PAIR-01`, `CFG-01` and `PRIV-01` in the
  [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Reconcile the deferred collection cards (`002`, `004`, `026`, `027`, `029`,
   `033`–`036`, `043`, `046`–`049`, `054`–`056`, `059` — noting `028` was
   superseded by ADR-0064's model-independent capture window) under `tier: Free`,
   `release: R2` in `github.com/bajor/unpolar` (Apache-2.0), rather than
   moving them into closed `github.com/bajor/unpolar-premium`.
2. Plan the free R2 opt-in CloudKit capture-sync work (replacing withdrawn R1
   card `083`): private iCloud database carries **only** redacted captures, OK
   samples, feedback events and removal tombstones; `CollectionChoice`,
   `RetentionPolicy`, site switches, imported site documents, filters,
   `DecisionSettings` and model choices stay strictly per device and never sync
   ([ADR-0063](../../adr/0063-icloud-syncs-only-collected-data.md)).
3. Update `modules.yaml` and `REL-01` so that:
   - `target_release: R1` continues to forbid all collection, CloudKit and
     export code or entitlements.
   - `target_release: R2`, `target_tier: Free` admits opt-in collection,
     private CloudKit capture sync and local self-export, while continuing to
     reject any training runtime, training dependencies or closed Premium
     billing/upload/orchestration code.

## Verification and acceptance

- `REL-01`, `FREE-01` and `OSS-01` fixture checks pass for both R1 (zero
  collection/sync/export) and R2 Free (opt-in collection/sync/self-export
  enabled, zero Premium/training dependencies).
- Every reconciled collection card has accurate repository, tier, release and
  dependency metadata before implementation begins.
