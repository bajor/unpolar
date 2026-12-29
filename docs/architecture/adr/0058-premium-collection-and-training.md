---
type: ADR
status: Superseded
amends: "ADR-0027 (paid scope and timing), ADR-0036 (framework is not a free product workflow), ADR-0049 (R2 scope), ADR-0051 (Premium eligibility), ADR-0055 (deferred scope allocation)"
amended_by: "0059 (deferred sync scope), 0064 (two-language Premium seam, offline StoreKit 2 JWS), and 0071 (opt-in collection, private iCloud capture sync and local self-export move to R2 Free; all Premium features move to R3), 0075 (R2 ships before the mid-2027 milestone; R3 unchanged)"
superseded_by: "0081 (no Premium and no collection in any release)"
---
# ADR-0058: Collection and training belong to Premium, in R2 or later

## Context

**[user requirement, 2026-12-06 UTC]** The owner moved every data-collection
and fine-tuning feature to Premium and to R2 or later, including the minus
controls on posts. Until this decision the free product promised collection,
export and self-hosted training in R2, with Premium managed training only
after R2. [ADR-0055](0055-inference-only.md) already keeps all
of them out of R1 until the mid-2027 milestone.

## Decision

1. **Premium only, R2 or later [user requirement].** The product's entire
   collection and training path is Premium: collection choice, minus/undo,
   OK samples, redaction for capture, durable rows and events, retention,
   statistics, collected-data screens, capture sync, preview/export/upload,
   clustering, personal and dataset fine-tuning, trained-model derivation,
   measurement, suggestions, retraining and delivered-model history.
   R2 is the earliest eligible release, after the mid-2027 milestone; it is not a promise
   that all these features ship in R2. Premium no longer waits for all of R2.
2. **Free filtering remains complete [user requirement; design choice for
   the boundary].** The free app keeps local inference, the user's filters,
   dim/reveal and compatible model import at its scheduled release. It has
   no collection prompt, minus control, OK-sample pool, capture store, export
   or training workflow. Importing an externally obtained model is not a
   route to collect or train in the free app. R1's vocabulary trim remains
   an inference conversion, not training.
3. **Two independent permissions [design choice].** Before new collection,
   capture sync, export or a training job, require both active Premium access
   and the operation's consent. The collection choice alone grants no access.
   Check at page activation and again at the native write or external-effect
   boundary. Missing, expired or revoked access denies new work, removes
   collection controls and clears pending OK samples. It sets collection off;
   renewal requires an explicit choice to resume. Filtering keeps working.
   Viewing and erasing previously collected data, including provider erasure
   requests, remain available without payment or renewed collection consent.
4. **Ownership [design choice].** The closed package and service in
   `et/unpolar/unpolar-premium` own collection UI, storage, capture sync,
   export and training orchestration. The free host exposes inert contracts,
   not a working collector. CloudKit is limited to Premium collection, as amended by
   [ADR-0059](0059-r2-capture-sync-and-free-model-import.md). The open-source training framework stays a reusable
   implementation dependency; its license is unchanged. Running it outside
   unpolar is not an entitlement-controlled product feature, and the free app
   offers no self-hosted training guide, export or job launcher. There is one
   pipeline and one set of measurement and device checks, reused by Premium.

## Consequences and verification

- The requirement table in [section 2](../02-product-business-architecture.md#stable-requirement-references)
  owns the product boundary, and [section 25.4](../25-roadmap.md#254-releases-after-bootstrap)
  separates release from tier. Existing deferred cards keep their IDs and
  gain Premium scope; mixed cards keep only their free portions in the host.
- FREE-01, OSS-01, PAIR-01 and REL-01 in the
  [gate catalog](../20-enforcement.md#203-gate-catalog) enforce the boundary.
  [P2-01](../r2-delivery/tasks/P2-01-premium-collection-boundary.md) establishes
  the access checks and reconciles deferred cards before implementation.
- The earlier free collection/self-hosted product workflow is replaced at the
  owner's request. Existing contracts and privacy protections remain useful
  specifications for Premium; no product capability or check is claimed here.

Acceptance: R1 and every free build filter without Premium; neither can collect
or start training. Eligible R2+ Premium builds require access and consent for
new work, deny stale queued writes, and allow existing-data erasure after expiry.
