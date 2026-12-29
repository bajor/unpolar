---
type: ADR
status: Accepted
amends: "0081, 0084, 0087"
amended_by: "0089 (shifts all releases after R2 by +1 to {R1, R2, R3, R4, R5, R6, R7}, moving this sketch release from R6 to R7 with cards R7-01..R7-05 while local opt-in collection/attribution moves to R6 with cards R6-01..R6-07; R1-R6 remain 100% free with zero billing/upload code), 0091 (shifts all releases after R3 by +1 to {R1, R2, R3, R4, R5, R6, R7, R8}, moving this sketch release from R7 to R8 with cards R8-01..R8-05 while local opt-in collection/attribution moves to R7 with cards R7-01..R7-07; R1-R7 remain 100% free with zero billing/upload code)"
---
# ADR-0088: Open Release R6 (sketch) for optional one-time paid automation of personalized model training

## Context

**[user requirement, 2026-12-26 UTC]** The product owner decided to amend the
blanket ban on paid / Premium features from
[ADR-0081](0081-no-premium-no-collection-open-model-tuning-in-r3.md) and open a
sketch sixth release, **R6**, strictly after R5:

- **One-time paid convenience automation, never a subscription:** R6 introduces
  an optional paid ("Premium") feature billed strictly as a **one-time /
  pay-per-run fee** (no recurring subscription or monthly/annual paywall) that
  automates exporting the user's R5 collected data and fine-tuning a
  personalized dense model on that data for the user.
- **Exact parity with the free R5 DIY workflow:** the paid R6 service automates
  the **exact same pipeline** a user can already run themselves for free in R5
  using their local self-export and `github.com/bajor/unpolar-post-training`
  ([ADR-0087](0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)).
  Paying buys automation and managed compute, never proprietary model weights,
  exclusive filters, or paywalled app capabilities.
- **Network-isolated self-hosted teacher models for labeling and verification (zero external LLM APIs):**
  to guarantee sensitive user posts and filter snapshots never leak to any
  third-party LLM API, R6 (the sole optional, explicitly user-consented
  exception to R5's on-machine no-upload boundary under `EPH-01`) executes the
  exact same **offline, zero-external-LLM-API** R5 `unpolar-post-training`
  pipeline (which itself exposes zero cloud attribution backend and zero
  external LLM API calls) using the **exact
  same shared release-manifest pins** of two self-hosted, open-weights
  teacher models (distinct from the *distillation teacher* primary Mac model in
  [section 8.10](../08-ml-architecture.md#810-one-training-derived-ios-model),
  and approved under `LIC-01` including permission to use model outputs for
  training and verifying other models) inside an isolated, default-deny
  egress-restricted ephemeral compute worker: (1) **`labeling_teacher`** for
  **data labeling / pair-to-question attribution (`ATTR-01`)** and
  (2) **`verification_teacher`** (from a distinct model family per `R5-01` to
  avoid self-confirmation bias) for **always-local verification of the
  fine-tuned candidate model** alongside metric-based (seeded) `MEAS-04`
  checks. Zero external third-party AI/LLM API calls are permitted on user data
  in R6.
- **Sketch status:** R6 is intentionally recorded at sketch depth and blocked
  behind a hard pre-implementation owner design gate
  ([R6-01](../r2-delivery/tasks/R8-01-r8-design-gate-payment-rail-privacy-and-ephemeral-service.md))
  that finalizes pricing, payment rail (StoreKit 2 consumable IAP vs
  App-Review-compliant external web checkout), failure/refund policy, hosted
  service topology, and GDPR Art. 9 / Apple App Privacy compliance before any
  R6 implementation begins.

## Decision

1. **Open Release R6 (`{R1, R2, R3, R4, R5, R6}`) and amend ADR-0081's no-paid-feature rule [user requirement].**
   - R1 (inference only), R2 (own Rust engine before DSS June 2027), R3 (BYOM,
     Core ML ANE, imported sites, Sites/Models AI prompts), R4 (full CUDA
     builds and project open model tuning on public datasets), and R5 (opt-in
     local-only user pair collection, user self-export, strictly local off-app
     AI pair-to-question labeling on `labeling_teacher`, and local personal
     fine-tuning guarded by `MEAS-04` + local `verification_teacher` with zero
     external APIs and zero pipeline uploads) keep their exact scope, order, and 100% free &
     open-source guarantees ([ADR-0081](0081-no-premium-no-collection-open-model-tuning-in-r3.md),
     [ADR-0084](0084-r2-engine-first-type-design-and-hardening.md),
     [ADR-0087](0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)).
   - Zero payment, StoreKit, billing, entitlement, or R6 upload code may enter
     any **R1–R5** release closure (`FREE-01`, `REL-01`).
   - **Permanent invariants that stay forbidden in every release (including R6):**
     - **Zero subscriptions:** no recurring billing, no subscription lock-out,
       and no feature degradation if a user never pays or never pays again.
     - **Zero paywalling of core or R1–R5 features:** downloading the app,
       local filtering, user filters, own Rust engine, BYOM dense model import,
       imported site documents, project openly tuned models, and the full R5
       DIY local collection / self-export / strictly local off-app fine-tuning
       / offline import flow stay permanently free and open source (`REQ-FREE`,
       `REQ-OPEN-SOURCE`).
     - **Zero background developer data collection or telemetry**, **zero
       CloudKit/iCloud sync** (`REQ-CONFIG-SYNC`, `CFG-01`), and **zero in-app
       training or attribution runtime** (`REL-01`).
2. **Optional one-time paid automation of personalized training (`REQ-PAID-AUTO-TRAINING`, `PAID-01`) [user requirement, sketch].**
   - Strictly in **R6**, alongside the free local self-export and "Copy AI
     instructions" controls in the R5 Data Collection screen (once the user's
     local pair count reaches readiness `>= M_min`), the app offers an optional
     one-time paid action to automate exporting the local pair bundle and
     running personalized model fine-tuning on the user's behalf.
   - The UI states plainly (in `en` and `pl`) that the user can always export
     and run the exact same pipeline themselves for free using R5 tooling.
   - Exact pricing, payment rail (StoreKit 2 consumable IAP vs Apple-compliant
     external web checkout), optional receipt-bound anonymous job recovery (no
     mandatory persistent account), and transparent failure/withholding/refund
     rules (including when `MEAS-04` blocks a degraded candidate or `ATTR-01`
     quarantines too many pairs) are decided and owner-approved in
     [R6-01](../r2-delivery/tasks/R8-01-r8-design-gate-payment-rail-privacy-and-ephemeral-service.md).
3. **Exact parity with the public Apache-2.0 R5 pipeline (`REQ-PAID-PARITY-OPEN-PIPELINE`, `PAID-01`) [user requirement, design choice].**
   - Every paid R6 run invokes the **exact same published offline,
     zero-external-LLM-API Apache-2.0 `github.com/bajor/unpolar-post-training`
     R5 pipeline** (zero cloud attribution backend or external LLM API code
     anywhere in the pipeline, using the same shared release-manifest teacher
     pins as on-machine R5 DIY and recording both `attribution_model_digest`
     and `verification_teacher_digest` in the run report;
     [R6-02](../r2-delivery/tasks/R8-02-r8-headless-containerized-r7-pipeline-parity.md),
     [R5-07](../r2-delivery/tasks/R7-07-r7-end-to-end-user-finetuning-workflow-and-qualification.md)):
     1. input schema check (`r5-local-export.schema.json`) and **mandatory**
        `local-training scrub` (enforcing GDPR Art. 5(1)(c) data minimization
        on third-party post text before attribution or training, matching
        `REQ-PII-REDACTION`),
     2. **self-hosted `labeling_teacher` data labeling / attribution
        (`ATTR-01`, `R5-05`)**: runs the offline R5 `local-training attribute`
        command on the shared pinned open-weights `labeling_teacher` model
        (`LIC-01`, including output-use approval for training) inside the
        network-isolated ephemeral worker — **zero external third-party LLM API
        calls** are ever permitted on user posts or filter snapshots in R5 or
        R6,
     3. dense-only Mac fine-tuning + calibration + iOS derivation
        ([ADR-0082](0082-dense-models-only-no-moe.md), `REQ-ONE-TRAINING`),
     4. **mandatory multi-domain generalization & always-local
        `verification_teacher` check (`MEAS-04`, `R5-06`)**: runs the exact R5
        `local-training measure-generalization` gate (zero cloud backend
        option) combining metric-based (seeded paired-bootstrap) held-out /
        multi-domain checks (`metric_verdict`: `noWorse` vs `degraded`) **and**
        the distinct-family `verification_teacher` check (`teacher_verdict`:
        `pass` vs `failed`, following the
        post-[ADR-0083](0083-withdraw-deterministic-inference.md) protocol in
        `R5-01`) — refusing to deliver unless **both** pass (emitting
        `meas04_and_teacher_failed`, `meas04_degraded`, or
        `teacher_verification_failed`), and
     5. offline qualification via `decisions qualify` (`TOOL-01`).
   - Delivered personalized models pass the exact same on-device admission,
     **Generalization & Local-Teacher Verification Report** display, atomic
     activation, and rollback path (`ModelArtifactSource`, `MODEL-03`,
     `BYOM-04` / `077`). `R6-01` locks the signing/provenance mechanism
     (keeping offline `MODEL-06` project release keys off any online R6
     server), the complete digest-pinned pre-staged artifact set sealed into
     the runner image or delivered over the internal orchestrator channel
     (starting dense base weights, both local teacher models, `MEAS-04` public
     evaluation suites, `decisions qualify`, and the pinned `scrub` redaction
     config plus pre-installed OS NaturalLanguage assets with zero
     `NLTagger.requestAssets` calls at job time per `PRIV-01`), and the host
     topology reconciling macOS-only `scrub`/`check`/`package` steps ([section 8.11](../08-ml-architecture.md#811-open-source-training-framework)
     rule 4) with per-job ephemeral isolation (`EPH-01`).
   - All first-party repositories — including `github.com/bajor/unpolar`,
     `unpolar-inference`, `unpolar-sites`, `unpolar-post-training`, and the
     external R6 automation service `github.com/bajor/unpolar-premium`
     (authorized in `R6-01`) — remain **public and Apache-2.0** (`OSS-01`,
     [section 14](../14-licensing-strategy.md)) so both `PAID-01` parity and
     `EPH-01` purge code stay publicly auditable; `unpolar-premium` is never a
     compile/build dependency of `unpolar`.
4. **Explicit per-run consent, encrypted transit, bounded ephemeral processing, and GDPR Art. 7(3) cancellation purge (`REQ-EPHEMERAL-TRAINING-TRANSFER`, `EPH-01`) [design choice, sketch].**
   - A user who does not purchase and initiate an R6 run transmits zero bytes
     to the developer (identical to R1–R5, `SEC-01`).
   - Before any upload begins, the app renders an exact preview (pair count,
     domains, active filter snapshots, byte size, SHA-256 digest, destination,
     ephemeral delivery TTL, and refund/withholding terms) and requires an
     explicit **per-run transfer consent** disclosing that the bundle may
     reveal political opinions (GDPR Art. 9) and names every processor involved.
   - Client-side R6 state (`PaidJobSession` receipt-bound job token, per-run
     transfer consent record, and staged downloaded bundle) lives strictly in
     App Group `Sensitive/` under `PRIV-03` (`NSFileProtectionComplete`,
     backup-excluded, non-printable) and is erased by local reset (`041a`,
     [section 9](../09-data-architecture.md#erasure-retention-and-undo)); once
     imported, a personalized model stays in `Sensitive/` under `PRIV-03` and
     is removable via Settings model management.
   - Bundles travel over TLS 1.3 with SHA-256 digest verification, execute in
     an isolated single-user ephemeral compute job enforcing a **default-deny
     outbound network policy** (allowlisting strictly the internal orchestrator
     callback channel for progress/artifact return and, if `R6-01` selects a
     two-stage Linux GPU + macOS topology, the authenticated per-job
     inter-stage channel — zero public internet access and zero external
     third-party LLM API calls) using only **local self-hosted open-weights
     labeling/verification teacher models**, are **never** mixed with
     other users' data or R4 project training corpora, and follow strict
     bounded-ephemeral deletion (`EPH-01`): uploaded pairs, active filter
     snapshots, attributed intermediates, and temporary weights have **zero
     post-run retention** (purged immediately upon run completion, failure, or
     user-initiated mid-run cancellation/withdrawal under GDPR Art. 7(3)), and
     the delivered personalized bundle is held strictly up to a short bounded
     download TTL locked in `R6-01` and purged immediately upon verified client
     download or TTL expiry.
   - **Legal, third-party post-author data, and Apple App Privacy boundary (`LEGAL-01`):**
     R1–R5 remain Apple App Privacy **"Data Not Collected"**. Because R6
     transmits third-party post text (`disliked_post` and
     `random_previous_ok_post`, whose authors cannot be consented for by the
     uploading user per [section 31.9](../31-privacy-consent-and-legal-notices.md#319-processing-authority-and-external-admission))
     alongside the user's filter snapshots and payment receipts to a
     developer-operated service, `R6-01` requires an owner-signed processing
     authority assessment and DPIA under
     [section 31.9](../31-privacy-consent-and-legal-notices.md#319-processing-authority-and-external-admission)
     establishing lawful Art. 6 + Art. 9 authority for **both** the uploading
     user's data and third-party post-author text (with mandatory
     `local-training scrub`, recording whether external legal counsel is
     retained as in ADR-0064's Civil Comments precedent), Article 28 / Chapter
     V processor contracts (compute infrastructure and payment rail only — zero
     external third-party LLM API processors because labeling and model
     verification run strictly on local self-hosted teacher models), Apple App
     Privacy updates, and App Review 3.1.1 / 5.1.1
     clearance recorded at
     `platform/apple/shared/legal/r6-release-assessment.yaml` before any R6
     code ships.

## Consequences

- `ADR-0081` is amended for **R6 only**: the blanket ban on all paid/Premium
  features is narrowed to a permanent ban on **subscriptions**, paywalled core
  or R1–R5 features, background developer data collection/telemetry, CloudKit
  sync, and in-app training runtime. R1–R5 stay 100% free with zero billing or
  upload code.
- `ADR-0084` and `ADR-0087` are amended to extend the release identifiers to
  `{R1, R2, R3, R4, R5, R6}` and attach R6's sketch cards (`R6-01`..`R6-05`)
  strictly after R5 (`R5-04` and `R5-07`).
- New requirements `REQ-PAID-AUTO-TRAINING`, `REQ-PAID-PARITY-OPEN-PIPELINE`,
  and `REQ-EPHEMERAL-TRAINING-TRANSFER` are defined in
  [section 2](../02-product-business-architecture.md#stable-requirement-references),
  enforced by gates `PAID-01` and `EPH-01` in
  [section 20](../20-enforcement.md#203-gate-catalog), and sketched across
  cards `R6-01`..`R6-05` in [docs/r2-delivery/README.md](../r2-delivery/README.md).

Acceptance: R1–R5 scopes, free guarantees, and `"Data Not Collected"` posture
remain intact; R6 is registered across the roadmap, requirements, enforcement
catalog, backlog DAG, Linear mirror plan, and validators with
`verify_architecture.py all` and `next_ticket.py --check` passing with zero
errors.
