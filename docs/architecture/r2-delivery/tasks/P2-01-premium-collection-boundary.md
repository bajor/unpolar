---
type: Issue
id: "P2-01"
trail: Premium
repository: github.com/bajor/unpolar-premium
depends_on: ["BYOM-01", "COL-01", "065-bdd"]
status: Withdrawn
release: R3-or-later
---
# P2-01. Enforce the R3 Premium managed-training boundary

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**[user requirement, 2026-12-06 UTC; amended 2026-12-11 UTC by ADR-0071; design choice for implementation]**
Implements the narrowed R3 Premium boundary of
[ADR-0058](../../adr/0058-premium-collection-and-training.md) as amended by
[ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)
and REQ-PREMIUM-DATA-TRAINING. Per ADR-0071, **R2 is 100% free and open source**
(including opt-in local data collection, private iCloud capture sync, local
self-export and BYOM model import), and **all Premium features move to R3 or
later**: managed cloud personal training, consented provider upload, training
orchestration, delivered-model history and billing. This card starts only in R3
(after the June 2027 talk, [BYOM-01](BYOM-01-custom-model-verification-architecture.md)
and [COL-01](COL-01-reconcile-free-collection-and-export-boundary.md)); R2 ships
before the talk **[user requirement, 2026-12-17]**
([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and R3
is unchanged. Publishing
this plan creates no repository and authorizes no account or spending changes.

## Read first

- [ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)
- [Product boundary](../../02-product-business-architecture.md#stable-requirement-references)
- [Release and tier allocation](../../25-roadmap.md#254-releases-after-bootstrap)
- FREE-01, OSS-01, PAIR-01 and REL-01 in the
  [gate catalog](../../20-enforcement.md#203-gate-catalog)
- [COL-01](COL-01-reconcile-free-collection-and-export-boundary.md)

## Deliver

1. The Premium owner composes `github.com/bajor/unpolar-premium` on top of
   the public R2 host's free collection/export contracts (`COL-01`..`COL-03`):
   keep opt-in collection UI, PII redaction, local storage, private iCloud
   capture sync and local self-export public in `github.com/bajor/unpolar`
   (Apache-2.0), and place only StoreKit 2 entitlement checks, consented HTTPS
   upload to the Premium training service, managed fine-tuning/derivation
   orchestration (reusing Apache-2.0 `unpolar-training`), delivered-model
   history (`REQ-PREMIUM-MODEL-HISTORY`) and provider erasure controls in
   closed `github.com/bajor/unpolar-premium`.
2. The release tooling owner keeps the protected tier field beside release
   scope (`R1`, `R2`, `R3`). REL-01 rejects any R1/R2 free closure containing
   closed Premium billing/provider-upload/orchestration code or training
   dependencies, while allowing free opt-in collection, capture sync and local
   self-export in R2 Free (and rejecting all of them in R1).
3. The Premium owner checks active Premium access and explicit transfer consent
   independently before every HTTPS upload to the Premium provider and every
   managed training job. Missing, expired or revoked access denies only new
   Premium uploads and managed training jobs; local filtering, custom model
   import, opt-in collection, capture sync and local self-export keep working.
4. The data owner keeps provider-delivered model history activation/removal
   and provider erasure requests available after Premium expires, without
   requiring payment or new upload consent.

## Verification

The product and Premium builds run the FREE-01 and boundary journeys:

- Given no Premium access in R2 Free, local filtering, custom model import,
  opt-in collection, private capture sync and local self-export all work;
  managed Premium upload and cloud training are unavailable/denied.
- Given active Premium access without explicit per-transfer upload consent,
  no data is sent to the Premium provider.
- Given a queued Premium upload or managed training job, when access expires
  before execution, it performs no new upload or job.
- Given previously uploaded data and expired Premium access, the user can
  still view/erase local rows and submit a provider erasure request.
- Given a free build at R2, when its closure includes closed Premium provider
  upload/billing or training dependencies, REL-01 fails.

Acceptance: these cases pass on the real host/package composition, free R2
collection and self-export remain fully functional without Premium, and both
free and Premium builds pass their applicable gates. A UI-only entitlement
check fails acceptance.
