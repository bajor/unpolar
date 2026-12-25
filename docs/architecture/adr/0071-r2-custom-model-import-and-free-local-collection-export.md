---
type: ADR
status: Accepted
amends: "ADR-0027 (closed Premium scope narrowed to R3 managed cloud training), ADR-0032 (R2 user-imported model scope beyond basal), ADR-0036 (reusable training framework paired with free R2 self-export), ADR-0047 (Premium model history moves to R3), ADR-0049 (restores R3 as the Premium release identifier), ADR-0051 (collection choice is free in R2), ADR-0058 (moves opt-in collection, capture sync and self-export to R2 Free and defers all Premium features to R3), ADR-0059 (opens R2 import to any compliant model and frees capture sync), ADR-0063 (free R2 opt-in capture sync scope), ADR-0064 (two-language boundary moves collection to public host in R2)"
amended_by: "0075 (R2 ships after R1 and before the June 2027 talk), 0081 (no collection, capture sync, self-export or Premium; BYOM stays), 0082 (dense models only; MoE refused at import), 0084 (splits R2 into R2 engine-first unblocked from BYOM-01 and R3 BYOM/ANE/sites gated by BYOM-01)"
---
# ADR-0071: R2 custom non-basal model import (BYOM) and free opt-in data collection, sync and self-export

**Amended on 2026-12-18 UTC by
[ADR-0075](0075-r2-before-the-talk-and-one-rust-engine.md):** R2 ships
after R1 and before the June 2027 talk, not after it. Its scope below is
unchanged.

## Context

**[user requirement, 2026-12-11 UTC]** Two strategic shifts govern R2 (the
release after the June 2027 Data Science Summit AI Edition talk):

1. **Any compliant model in R2, not only basal.** Until this decision,
   [ADR-0032](0032-basal-runtime-prompts.md) and
   [ADR-0059](0059-r2-capture-sync-and-free-model-import.md) admitted only
   basal models and models derived from a registered basal base, even for
   user-imported R2 models. The owner wants R2 to turn `unpolar` into a tool
   where any user can plug in **any custom model** (not only `basal`) on iOS,
   iPadOS and macOS, **strictly provided the model satisfies the constraints
   jointly determined by `unpolar-performance` (hardware/OS budgets),
   `unpolar-inference` (inference engine capabilities, supported GGUF
   architectures/quantizations and generalized decision contract — requiring
   engine adaptation in R2) and `unpolar` (app/Safari extension, privacy and
   App Review 2.5.2 boundaries)**
   ([section 29](../29-device-performance.md),
   [section 30](../30-inference-placement.md),
   [section 36](../36-custom-model-verification-and-import.md), mirrored in
   `github.com/bajor/unpolar-inference/docs/r2-model-requirements.md`).
   Because the generalized engine adaptation, verification and import
   architecture for arbitrary non-basal models is not yet designed in detail,
   **completing and approving that architecture (`BYOM-01`) across both
   `unpolar-architecture` and `unpolar-inference` is a hard pre-implementation
   blocker for R2**.
2. **Free opt-in data collection, capture sync and self-export in R2.**
   Until this decision, [ADR-0058](0058-premium-collection-and-training.md)
   restricted all data collection, capture sync and export to paid Premium.
   The owner decided that in R2 **every user** (free tier, open source, no
   payment or account) who explicitly opts in must be able to collect their
   own examples on device, optionally sync collected records across their own
   devices via their private iCloud (CloudKit) database, and export their own
   data locally for themselves (for standalone training or any user-chosen
   workflow).

**R1 is unchanged.** Per [ADR-0055](0055-inference-only-until-dss-2027.md),
until the June 2027 talk R1 remains inference-only with bundled stock `basal`
defaults (`basal-omni-pico` on macOS and `pico-t` on iOS/iPadOS), zero data
collection, zero iCloud sync, zero export and zero model import.

## Decision

1. **R2 Bring Your Own Model (BYOM) beyond basal [user requirement,
   2026-12-11 UTC].**
   - R1 and project-shipped/project-trained defaults keep `REQ-BASAL-MODELS`
     (`basal-omni-pico` and `pico-t`, and basal-derived models from the
     project's training framework).
   - From R2, `REQ-USER-MODELS` admits **any user-supplied or externally
     obtained model** on iOS/iPadOS and independently on macOS — without
     requiring a `basal` lineage, payment, project account or developer
     approval — **if and only if** it passes the full multi-layer verification
     and admission contract defined in
     [section 36](../36-custom-model-verification-and-import.md) (hard memory
     caps `<= 130 MB` iOS / `<= 730 MB` macOS, file caps `<= 600 MB` /
     `<= 900 MB`, read-only `mmap` with no `mlock` and no weight repacking,
     App Review 2.5.2 zero-executable-code payload rule, context/prompt-fit
     guarantees, generalized declarative decision contract without baked-in
     questions, numerical validity, latency and governor compatibility,
     provenance disclosure, and atomic rollback).
   - **Hard R2 pre-implementation blocker (`BYOM-01`) [user requirement,
     2026-12-11 UTC].** [Section 36](../36-custom-model-verification-and-import.md)
     records the high-level verification and import plan and its open design
     questions. Completing that architecture and receiving explicit owner
     approval in [BYOM-01](../r2-delivery/tasks/BYOM-01-custom-model-verification-architecture.md)
     is a mandatory gate before any R2 implementation card starts.
2. **Free opt-in collection, private iCloud capture sync and self-export in R2
   [user requirement, 2026-12-11 UTC].**
   - In R2, the free, open-source product (`github.com/bajor/unpolar`,
     Apache-2.0) provides optional, explicitly opted-in data collection
     (`REQ-COLLECTION-CHOICE`, unanswered/off by default, per device, never
     synced), minus/undo controls and OK-sample pairing (`REQ-MINUS-UNDO`),
     on-device PII redaction before storage (`REQ-PII-REDACTION`), durable
     local storage, row viewing, deletion, local statistics and retention
     (`REQ-DATA-VISIBILITY`), optional private-iCloud CloudKit capture sync
     carrying **collected records only** (captures, OK samples, feedback
     events and removal tombstones; no filters, site switches, retention or
     collection choice ever sync per
     [ADR-0063](0063-icloud-syncs-only-collected-data.md)), and previewed,
     explicitly confirmed **local self-export** (file, AirDrop or iCloud Drive
     via the system picker — never sent to the developer).
   - Users may feed their self-exported snapshot into the Apache-2.0
     `unpolar-training` framework or any external tool of their choice and
     import the resulting model through R2 free model import. The app itself
     still bundles no training runtime or training dependencies (`REL-01`).
3. **All Premium features move to R3 (or later) [user requirement,
   2026-12-11 UTC].**
   - R2 is **100% free and open source** (Apache-2.0): BYOM custom model import,
     explicit opt-in collection, optional private-iCloud capture sync, local
     self-export, deterministic inference, imported site documents and bundled
     model publication.
   - All paid, closed-source Premium features (`github.com/bajor/unpolar-premium`)
     move to **R3 or later** (amending [ADR-0049](0049-training-ships-in-r2.md)
     and restoring `R3` as a valid release identifier in `REL-01`): StoreKit 2
     entitlement checks and billing, consented HTTPS upload of a confirmed
     export snapshot to the Premium service, managed cloud fine-tuning and
     derivation orchestration (reusing Apache-2.0 `unpolar-training`),
     delivered-model history (`REQ-PREMIUM-MODEL-HISTORY`), and in-app provider
     erasure requests.
   - Missing, expired or revoked Premium access in R3+ blocks only new managed
     uploads and cloud training jobs; all R1 and R2 capabilities (local
     filtering, custom model import, opt-in collection, capture sync, local
     self-export, viewing/erasing local rows and requesting provider erasure)
     remain available without payment.

## Consequences and verification

- [Section 2](../02-product-business-architecture.md#stable-requirement-references)
  updates `REQ-USER-MODELS`, `REQ-BASAL-MODELS`, `REQ-PREMIUM-DATA-TRAINING`,
  `REQ-COLLECTION-CHOICE`, `REQ-DATA-VISIBILITY`, `REQ-CONFIG-SYNC`,
  `REQ-FREE` and `REQ-OPEN-SOURCE`.
- [Section 25.4](../25-roadmap.md#254-releases-after-bootstrap) and
  [section 20](../20-enforcement.md#203-gate-catalog) make R2 100% free (BYOM,
  opt-in collection, capture sync, local self-export, deterministic inference,
  imported sites) and allocate all Premium features to **R3 or later**
  (`REL-01` recognizes `R1`, `R2` and `R3`), while keeping R1 strictly
  inference-only (`ADR-0055`) so no R1 gate or card changes.
- [Section 36](../36-custom-model-verification-and-import.md) owns the
  high-level custom-model verification and import architecture and open design
  questions; [section 18](../18-risks-and-unknowns.md) registers `BYOM-01` as
  a hard R2 pre-implementation blocker.
- [R2 delivery backlog](../r2-delivery/README.md) adds track `BYOM`
  (`BYOM-01`..`BYOM-05`) and track `COL` (`COL-01`..`COL-03`) in R2 Free and
  moves [P2-01](../r2-delivery/tasks/P2-01-premium-collection-boundary.md) to
  `release: R3-or-later`.

Acceptance: R1 remains strictly inference-only with bundled `basal` defaults;
R2 planning blocks implementation on owner approval of `BYOM-01` and is 100%
free and open source (BYOM + opt-in collection/capture sync/self-export); all
Premium features live in R3 or later.
