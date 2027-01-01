---
type: Issue
id: "R8-03"
trail: R8-SVC
release: R8
repository: github.com/bajor/unpolar-premium
depends_on: ["R8-01", "R8-02"]
status: Deferred
---
# R8-03. R8 ephemeral managed training automation service, one-time payment verification, and zero-retention purge (`PAID-01`, `EPH-01`)

**[user requirement, 2026-12-26 UTC; Sketch / Deferred to R8; [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)]**
Implements the hosted R8 automation backend (authorized in `R8-01`) that
verifies a one-time payment, accepts an encrypted user-consented
`r6-local-export.schema.json` upload, runs the pinned public Apache-2.0
`unpolar-post-training` R7 runner (`R8-02`) in an isolated ephemeral worker,
delivers the qualified personalized model bundle + Generalization &
Local-Teacher Verification Report, and enforces verified zero-retention purge
(`REQ-PAID-AUTO-TRAINING`, `REQ-PAID-PARITY-OPEN-PIPELINE`,
`REQ-EPHEMERAL-TRAINING-TRANSFER`).

## Read first

- [Task R8-01](R8-01-r8-design-gate-payment-rail-privacy-and-ephemeral-service.md),
  [Task R8-02](R8-02-r8-headless-containerized-r7-pipeline-parity.md),
  and [Task R8-SEC-06](R8-SEC-06-r8-security-synthesis-and-implementation-backlog-expansion.md)
  (R8 security invariants and all `R8-SEC-IMPL-*` cards targeting
  `unpolar-premium`)
- [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)
- [PAID-01, EPH-01 and OSS-01 in the gate catalog](../../20-enforcement.md#203-gate-catalog)
- [Section 31.9: Processing authority](../../31-privacy-consent-and-legal-notices.md#319-processing-authority-and-external-admission)

## Deliver

1. **One-time payment verification & anonymous job session (zero subscriptions):**
   - Implement receipt/token verification for the `R8-01`-approved one-time
     payment rail (strictly single-run purchase, zero recurring subscriptions,
     zero mandatory persistent user accounts).
   - Enforce idempotent job creation per verified payment receipt and execute
     the `R8-01` refund/credit state machine whenever `ATTR-01` or `MEAS-04`
     withholds a model.
2. **Encrypted upload, isolated ephemeral execution & pinned public runner:**
   - Accept TLS 1.3 encrypted `r6-local-export.schema.json` uploads with exact
     SHA-256 digest verification and strict payload bounds matching
     `r7-training-job.schema.json`.
   - Dispatch an isolated single-user ephemeral worker enforcing **verified
     operator exclusion during execution on every plaintext-processing host or
     stage** (`R8-SEC-03`/`R8-SEC-06`) and a **default-deny outbound network
     firewall/policy** following `R8-01` (allowlisting strictly the internal
     orchestrator callback channel for progress/artifact return and, if
     two-stage Linux GPU + operator-excluded macOS topology is used, the
     authenticated per-job inter-stage channel — zero public internet access
     and zero connections outside that allowlist, plus verified VM/snapshot
     wipe/reset between jobs on any macOS stage admitted by `R8-SEC-06`/`R8-01`)
     executing **only** the pinned public `R8-02` offline,
     zero-external-LLM-API runner from `github.com/bajor/unpolar-post-training`
     with mandatory `local-training scrub` and the complete `R8-01`
     digest-verified pre-staged artifact set (starting dense primary weights
     plus every pre-shipped starting profile tuple required as a `MEAS-04`
     baseline such as `pico-t`, shared-pin `LIC-01` `labeling_teacher` and
     `verification_teacher` weights per `R7-01`, `MEAS-04` evaluation suites,
     `decisions qualify` binary, and topology-specific pinned `scrub` redaction
     assets — portable Linux redaction assets for all-Linux, or pre-installed
     OS NaturalLanguage assets with zero `NLTagger.requestAssets` calls at job
     time strictly if a macOS stage is selected — sealed in the worker image or
     staged via the internal orchestrator channel so the worker fetches zero
     bytes from the public internet) — **zero external third-party LLM API
     calls**, zero shared volumes across jobs, zero access to R6 project
     corpora, and zero reuse of customer pairs.
3. **Verified delivery, GDPR Art. 7(3) mid-run cancellation & bounded-ephemeral purge (`EPH-01`):**
   - Expose status polling, mid-run cancellation/withdrawal (GDPR Art. 7(3),
     aborting the worker immediately and triggering immediate input/intermediate
     purge), and authenticated, digest-verified download of the qualified dense
     model bundle + **Generalization & Local-Teacher Verification Report**
     (compatible with `ModelArtifactSource` / `BYOM-04`).
   - Automatically purge uploaded pairs, active filter snapshots, attributed
     intermediates, intermediate vocabulary-selection/frequency tables, and
     temporary weights immediately upon job completion, failure, or mid-run
     cancellation (zero post-run retention), and purge the delivered artifact
     immediately after verified download or expiry of the short bounded TTL
     locked in `R8-01`, writing a content-free purge audit record, and enforce
     every ingress-encryption, unlinkability, compute-isolation, operator-lockout,
     dead-man's-switch, and zero-retention control materialized by `R8-SEC-06`
     (verified adversarially in
     [R8-SEC-07](R8-SEC-07-r8-security-implementation-verification-red-team-and-purge-audit.md)).

## Verification and acceptance

- Automated service tests (`PAID-01`, `EPH-01`, `OSS-01`):
  - **B1.** Valid one-time receipt + synthetic export runs the exact pinned
    `R8-02` offline, zero-external-LLM-API runner inside the default-deny
    egress-restricted
    worker with mandatory `local-training scrub` and `LIC-01`-approved local
    self-hosted teacher models (labeling + fine-tuned model verification) and
    delivers a digest-verified dense bundle + Generalization & Local-Teacher
    Verification Report.
  - **B2.** Seeded `meas04_degraded`, `teacher_verification_failed`,
    `meas04_and_teacher_failed`, or `fixture: true` report/bundle is refused
    for delivery, triggers the `R8-01` refund/credit path, and purges all
    uploaded/intermediate data; mid-run GDPR Art. 7(3) cancellation aborts
    execution and triggers the same purge.
  - **B3.** Cross-job isolation and egress-allowlist tests prove job B cannot
    observe any byte from job A (including across macOS host reset if used),
    prove the compute worker's default-deny firewall blocks every outbound
    connection outside the internal orchestrator/inter-stage allowlist (zero
    public internet or third-party LLM API egress during labeling, training,
    and model verification), and confirm post-completion, post-cancel, and
    post-TTL storage scans find zero surviving export pairs, filter snapshots,
    intermediate vocabulary-selection/frequency tables, or intermediate weights
    (`EPH-01`).
  - **B4.** Zero subscription APIs or persistent account requirements exist,
    this repository is Apache-2.0, `github.com/bajor/unpolar` has zero
    compile/build dependency on it (`OSS-01`), and `LIC-01` verifies the pinned
    runner image's teacher digests against `unpolar-post-training`'s single
    `licenses.yaml` register and release-manifest pins (rejecting any
    mismatched or unapproved teacher digest).

## Stop conditions

Do not retain user export data or intermediate training artifacts past the
`R8-01` ephemeral bounds, do not allow outbound third-party LLM API calls from
the compute worker, do not bypass `MEAS-04`, local teacher verification, or
`decisions qualify`, and do not add recurring subscription billing.
