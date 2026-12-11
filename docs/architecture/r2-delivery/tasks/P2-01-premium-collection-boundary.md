---
type: Issue
id: "P2-01"
trail: Premium
repository: github.com/bajor/unpolar-premium
depends_on: ["065-bdd"]
status: Deferred
tier: Premium
release: R2-or-later
---
# P2-01. Enforce the Premium collection and training boundary

**[user requirement, 2026-12-06 UTC; design choice for implementation]**
Implements [ADR-0058](../../adr/0058-premium-collection-and-training.md) and
REQ-PREMIUM-DATA-TRAINING. This card starts only after the June 2027 talk,
when an R2+ Premium release is scheduled. Publishing this plan creates no
repository and authorizes no account or spending changes.

## Read first

- [Product boundary](../../02-product-business-architecture.md#stable-requirement-references)
- [Release and tier allocation](../../25-roadmap.md#254-releases-after-bootstrap)
- FREE-01, OSS-01, PAIR-01 and REL-01 in the
  [gate catalog](../../20-enforcement.md#203-gate-catalog)
- [Deferred R1 cards](../../r1-delivery/README.md#deferred-until-after-the-talk)

## Deliver

1. The Premium owner reconciles every deferred collection/training card and
   its follow-up with the new tier before implementation. Move product
   collection UI, storage, capture sync, export and orchestration to the
   closed package; leave reusable mechanisms and inert ports public. Keep CloudKit in the Premium capture path and retire the public
   configuration sync and restore cards under
   [ADR-0059](../../adr/0059-r2-capture-sync-and-free-model-import.md).
   Plan the capture-sync work of the withdrawn R1 card
   [083](../../r1-delivery/tasks/083-sync-port-and-cloudkit.md) here, as
   new Premium cards: CloudKit carries only captures, OK samples, feedback
   events and their removal tombstones; the collection choice and the
   retention policy stay per device; capture sync's default and disclosure
   come with the collection question
   ([ADR-0063](../../adr/0063-icloud-syncs-only-collected-data.md),
   [section 31.5](../../31-privacy-consent-and-legal-notices.md#315-notices-and-consent-before-first-use)
   item 6).
   Update repository metadata and prerequisites to their real owners; do not
   execute the old public collector instructions unchanged.
2. The release tooling owner adds a protected tier field beside release scope.
   REL-01 rejects every free closure containing collection or a training
   workflow. The public app builds and filters without the private package.
3. The Premium owner checks access and consent independently at activation,
   native commits, capture sync, export and training job boundaries. Missing,
   expired or revoked access denies new work even from stale page state.
   Expiry removes controls, clears pending samples and sets collection off;
   renewal alone never starts it again.
4. The data owner keeps read/remove controls and provider erasure requests
   available after access expires, without a new collection agreement. No
   erased row can return through pending sync. An expired user gets no new
   collection, capture sync, export or training action through those controls.

## Verification

The product and Premium builds run the same FREE-01/PAIR-01 journeys:

- Given no access, when onboarding or a site opens, then no collection prompt
  or controls appear; filtering works and capture/export/training are denied.
- Given active Premium but no collection choice, when posts pass, then no
  capture occurs. Given choice on too, an authorized mark saves its pair.
- Given a queued mark, sync, export or job, when access expires before its
  effect, then it performs no new write/transfer/job and clears pending work.
- Given renewed access, when the user has not chosen collection again, then
  no collection resumes.
- Given retained data and no access, when the user views or erases it, then
  the operation succeeds, including a provider erasure request.
- Given a free build at R2, when its closure includes a collector or training
  workflow, then REL-01 fails even though the release is eligible for Premium.

Acceptance: these cases pass on the real host/package composition, deferred
cards have correct owners and dependencies, and both free and Premium builds
pass their applicable gates. A UI-only entitlement check fails acceptance.
