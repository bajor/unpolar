---
type: Issue
id: "R8-01"
trail: R8-SVC
release: R8
repository: github.com/bajor/unpolar-architecture
depends_on: ["R7-04", "R7-07", "R8-SEC-06"]
owner_gate: true
status: Deferred
---
# R8-01. R8 design gate: one-time pricing, payment rail, ephemeral service architecture, and legal/privacy clearance

**[user requirement, 2026-12-26 UTC; Sketch / Deferred to R8; [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)]**
Hard pre-implementation owner design gate for Release **R8**, building on the
owner-approved R8 Security Architecture and materialized `R8-SEC-IMPL-*`
backlog from
[R8-SEC-06](R8-SEC-06-r8-security-synthesis-and-implementation-backlog-expansion.md).
Finalizes and obtains owner approval for one-time pricing, payment rail,
failure/refund policy, hosted ephemeral training service topology, wire
schemas, and GDPR Art. 9 / Apple App Privacy clearance before any R8
implementation card (`R8-02`..`R8-05` and materialized `R8-SEC-IMPL-*` cards)
begins.

## Read first

- [ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
  [ADR-0087](../../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md),
  and [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)
- [Task R8-SEC-01](R8-SEC-01-r8-security-threat-model-and-payment-data-unlinkability.md)
  through [Task R8-SEC-06](R8-SEC-06-r8-security-synthesis-and-implementation-backlog-expansion.md)
  (R8 security analyses, invariants, and materialized `R8-SEC-IMPL-*` backlog)
- [Task R7-04](R7-04-r7-user-self-export-and-data-ui-copy-ai-instructions.md)
  and [Task R7-07](R7-07-r7-end-to-end-user-finetuning-workflow-and-qualification.md)
- [Section 2: Product requirements](../../02-product-business-architecture.md#stable-requirement-references)
  (`REQ-PAID-AUTO-TRAINING`, `REQ-PAID-PARITY-OPEN-PIPELINE`,
  `REQ-EPHEMERAL-TRAINING-TRANSFER`, `REQ-FREE`, `REQ-OPEN-SOURCE`)
- [PAID-01, EPH-01, FREE-01, LEGAL-01, SEC-01 and REL-01 in the gate catalog](../../20-enforcement.md#203-gate-catalog)
- [Section 31.9: Processing authority](../../31-privacy-consent-and-legal-notices.md#319-processing-authority-and-external-admission)

## Deliver

1. **One-time pricing, payment rail, and refund/withholding policy:**
   - Choose and record with owner sign-off the one-time pay-per-run payment
     rail (e.g., StoreKit 2 consumable IAP vs Apple-Review-compliant external
     web checkout, strictly zero subscriptions and zero paywalling of R1–R7),
     enforcing the payment-to-data unlinkability boundary locked in
     `R8-SEC-01` / `R8-SEC-06`.
   - Define the per-run unit economics (covering ephemeral GPU compute for
     fine-tuning **and** local self-hosted teacher-model inference for data
     labeling and candidate verification, plus payment fees) and exact
     user-visible policy when a run cannot package a model (e.g., `MEAS-04` or
     local teacher verification blocks a degraded candidate, or `ATTR-01`
     quarantines pairs below `M_min`: automatic refund / credit vs free retry
     rules).
2. **Hosted ephemeral automation service topology, macOS/Linux split & open repository authorization:**
   - Authorize creating `github.com/bajor/unpolar-premium` as a **public
     Apache-2.0 repository** (`REQ-OPEN-SOURCE`, `OSS-01`,
     [section 14](../../14-licensing-strategy.md)) so `PAID-01` parity and
     `EPH-01` purge code stay publicly auditable while guaranteeing `unpolar`
     has zero compile/build dependency on it.
   - Reconcile the macOS host requirement of `scrub`, `check`/`decisions
     qualify`, and `package` ([section 8.11](../../08-ml-architecture.md#811-open-source-training-framework)
     rule 4) with per-job isolation and **operator exclusion** (`EPH-01`)
     following the compute-isolation decision locked in `R8-SEC-03` /
     `R8-SEC-06`: **every host or stage that processes plaintext user data or
     unencrypted personalized weights MUST satisfy the same operator-exclusion
     invariant during execution** (post-run wipe alone is insufficient). Adopt
     either (a) a single-enclave portable Linux `scrub` (with `PRIV-01` parity
     fixtures) + Rust `decisions qualify` + client-key-encrypted `package`
     worker path, or (b) a two-stage Linux GPU + macOS topology **only** if
     the macOS stage satisfies the same attested operator-exclusion invariant
     locked in `R8-SEC-06` plus verified per-job ephemeral wipe/reset under
     `EPH-01`; block R8 if no supported topology meets operator exclusion.
   - **Shared local self-hosted open-weights teacher pins (mandatory, zero data
     leakage):** adopt the **exact same single shared release-manifest pins**
     defined in `R7-01` for `labeling_teacher` (data labeling / `ATTR-01`) and
     `verification_teacher` (distinct-family per `R7-01`, always-local
     candidate verification alongside metric-based seeded `MEAS-04` checks —
     both distinct from the *distillation teacher* primary Mac model in
     [section 8.10](../../08-ml-architecture.md#810-one-training-derived-ios-model)):
     any teacher upgrade approved in `R8-01` updates that single shared
     `unpolar-post-training` release-manifest pin so on-machine DIY R7 and
     network-isolated ephemeral R8 always run identical self-hosted teacher
     models (within `R7-01`'s empirically verified local DIY hardware floor).
     Verify `LIC-01` approval for both teacher models (including explicit
     license permission to use outputs for training and verifying other
     models), benchmark EN + PL quality and GPU VRAM/latency, and lock the hard
     rule that neither R7 nor R8 permits **any external third-party LLM API
     calls** on user data (with R8 explicitly documented as the sole optional,
     per-run GDPR Art. 9 consented upload exception to R7's on-machine
     no-upload boundary).
   - **Pre-staged artifact set & default-deny egress allowlist (`EPH-01`):**
     lock the complete, digest-pinned inventory of artifacts either sealed into
     the runner image or delivered strictly over the internal orchestrator
     channel so the worker never fetches anything from the public internet
     during a user job: (1) starting dense primary model weights plus every
     pre-shipped starting profile tuple required as a `MEAS-04` baseline
     (e.g., `pico-t` for `ios-decision` per `R7-01`), (2) pinned
     `labeling_teacher` and `verification_teacher` weights (`LIC-01`), (3)
     `R7-01` `LIC-01`-approved multi-domain unseen-question EN+PL and HateCheck
     EN+PL evaluation suites, (4) pinned `decisions qualify` binary
     (`unpolar-inference`, `TOOL-01`), and (5) topology-specific
     `local-training scrub` redaction assets: pinned portable Linux redaction
     assets + `PRIV-01` parity fixtures when the all-Linux single-enclave path
     is chosen, or pinned redaction configuration + pre-installed OS
     NaturalLanguage assets (zero `NLTagger.requestAssets` calls at job time,
     matching `PRIV-01`) strictly if an operator-excluded macOS stage is
     selected.
     Lock the worker's **default-deny outbound network policy** under `EPH-01`, allowlisting strictly the
     internal orchestrator callback channel (progress events + encrypted
     artifact return) and, if two-stage Linux GPU + macOS topology is chosen,
     the authenticated per-job inter-stage channel (zero public internet access
     and zero outbound connections outside that allowlist).
   - Specify anonymous receipt-bound job tokens (no mandatory persistent user
     account), target-platform profile selection in
     `r7-training-job.schema.json` (allowing the user to request
     export-tailored vocabulary-trimmed artifacts for `ios-decision` and
     optionally other R4/R5-admitted trimmed profiles per
     [section 36.2.2](../../36-custom-model-verification-and-import.md#3622-export-tailored-vocabulary-trimming-in-r7r8-personal-fine-tuning),
     computed strictly after mandatory `local-training scrub` from the
     training split only), immediate post-job/post-cancellation deletion (GDPR
     Art. 7(3)) of uploaded pairs, filter snapshots, attributed intermediates,
     intermediate vocabulary-selection/frequency tables, and temporary weights,
     and the short bounded delivery TTL for the finished model bundle
     (`EPH-01`).
3. **Versioned R8 wire, signing/provenance, and `PRIV-03` schemas (`docs/specs/`):**
   - Publish `docs/specs/r7-training-job.schema.json` covering the
     application-layer encrypted upload envelope and attestation/key-exchange
     fields locked in `R8-SEC-02` / `R8-SEC-06` (wrapping
     `r6-local-export.schema.json` + SHA-256 digest plus requested target
     platform profiles for optional/required export-tailored vocabulary
     trimming per
     [section 36.2.2](../../36-custom-model-verification-and-import.md#3622-export-tailored-vocabulary-trimming-in-r7r8-personal-fine-tuning)),
     job status transitions (including GDPR Art. 7(3) mid-run cancellation),
     quarantine and **Generalization & Local-Teacher Verification Report**
     payload (per-profile `metric_verdict` and `teacher_verdict` plus
     fail-closed all-profile aggregate `metric_verdict`, `teacher_verdict`,
     `attribution_model_digest`, `verification_teacher_digest`,
     `withholding_reasons[]`, and per-check reason codes), structured
     `withholding_code` following `R7-01` precedence (`insufficient_pairs` > `meas04_and_teacher_failed` > `meas04_degraded` >
     `teacher_verification_failed`), and model download manifest compatible
     with `ModelArtifactSource` (`BYOM-04` / `077`).
   - Require the attested worker-and-job cryptographic return authentication
     binding locked in `R8-SEC-02` / `R8-SEC-06` in `r7-training-job.schema.json`
     (keeping offline `MODEL-06` project release keys off any online R8 server;
     treat the UI user-personalized provenance badge strictly as separate
     provenance metadata, never as a substitute for attested worker/job
     authentication), and confirm `PRIV-03` App Group `Sensitive/` storage +
     `041a` local reset for `PaidJobSession`, `PerRunTransferConsent`, and
     staged downloads.
4. **R8 legal, third-party post-author GDPR Art. 6/9, processor, and Apple App Privacy clearance (`LEGAL-01`):**
   - Draft and approve R8 Terms of Use, Privacy Policy, per-run transfer
     consent wording (explicitly disclosing political-opinion GDPR Art. 9
     sensitivity, GDPR Art. 7(3) mid-run cancellation/purge right, named
     compute/payment processors, local-only self-hosted teacher models with
     zero external LLM API calls, and bounded ephemeral delivery TTL), and
     updated R8 Apple App Privacy declarations (keeping R1–R7 strictly
     `"Data Not Collected"`).
   - Define `platform/apple/shared/legal/r7-release-assessment.yaml` signed
     by the privacy/product owner under
     [section 31.9](../../31-privacy-consent-and-legal-notices.md#319-processing-authority-and-external-admission)
     documenting a completed DPIA and lawful Art. 6 + Art. 9 basis for
     **both** the uploading user's data and **third-party post-author text**
     inside `disliked_post`/`random_previous_ok_post` (requiring mandatory
     `local-training scrub` for Art. 5(1)(c) data minimization and recording
     whether external GDPR legal counsel is retained as in ADR-0064's Civil
     Comments precedent), Art. 28 processor contracts (compute infrastructure
     and payment rail only — certifying zero external AI/LLM API processors),
     Chapter V transfer safeguards, and App Review 3.1.1 / 5.1.1 checklists.

## Verification and acceptance

- Schemas (including `metric_verdict`, `teacher_verdict`,
  `attribution_model_digest`, `verification_teacher_digest`,
  `withholding_reasons[]`, and `withholding_code` precedence in
  `r7-training-job.schema.json`) validate under `verify_architecture.py all`,
  both teacher models share the single `R7-01` release-manifest pin with
  `LIC-01` commercial + output-use approval, the complete pre-staged artifact
  inventory (starting weights, both teachers, `MEAS-04` suites, `decisions
  qualify`, and topology-specific pinned `scrub` assets — portable Linux
  redaction assets + `PRIV-01` parity evidence for all-Linux, or pre-installed
  NaturalLanguage assets strictly if an operator-excluded macOS stage is
  selected) and default-deny egress allowlist are locked, every `R8-SEC-06`
  security decision and residual-risk disclosure is incorporated into the
  schemas, unit economics, and DPIA, every open decision above has an explicit
  owner sign-off, and `R8-02`..`R8-05` plus materialized `R8-SEC-IMPL-*` cards
  stay `Deferred` until `R8-SEC-06` and `R8-01` close.

## Stop conditions

Do not introduce subscriptions, paywall any R1–R7 feature, bundle training
dependencies into `github.com/bajor/unpolar` (`REL-01`), send user data to any
external third-party LLM API, or retain user export data after run completion
(`EPH-01`).
