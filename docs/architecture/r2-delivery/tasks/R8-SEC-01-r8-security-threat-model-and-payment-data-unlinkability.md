---
type: Issue
id: "R8-SEC-01"
trail: R8-SEC
release: R8
repository: github.com/bajor/unpolar-architecture
depends_on: ["R7-04", "R7-07"]
status: Deferred
---
# R8-SEC-01. R8 security analysis: end-to-end threat model, trust boundaries, payment-to-data unlinkability, and scrub placement (`EPH-01`)

**[user requirement, 2026-12-31 UTC; Sketch / Deferred to R8; [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)]**
Security is the core architectural problem of Release **R8**: across R1–R7,
there is zero developer collection, zero automatic upload, and zero external
developer/cloud pipeline processing of app user data or personal exports
(`REQ-NO-COLLECTION`; R6 trains only on public open datasets, and R7 permits
only user-directed local self-export for strictly local on-machine tooling),
whereas R8 is the sole optional release where GDPR Art. 9 special-category
user data (disliked posts, paired OK posts, active filter snapshots, and
third-party post-author text) is transmitted to developer-operated servers for
one-time paid fine-tuning and returns as a personalized model
(`REQ-EPHEMERAL-TRAINING-TRANSFER`). This analysis builds
the master threat model and asset/adversary baseline for `R8-SEC-02`..`R8-SEC-06`
and **authors draft follow-up R8 implementation tickets (`R8-SEC-IMPL-*`)** to
be consolidated and wired into the R8 backlog in `R8-SEC-06`.

## Read first

- [ADR-0087](../../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)
  and [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)
- [Task R7-04](R7-04-r7-user-self-export-and-data-ui-copy-ai-instructions.md)
  and [Task R7-07](R7-07-r7-end-to-end-user-finetuning-workflow-and-qualification.md)
- [Task R8-01](R8-01-r8-design-gate-payment-rail-privacy-and-ephemeral-service.md)
- [Section 2: Product requirements](../../02-product-business-architecture.md#stable-requirement-references)
  (`REQ-EPHEMERAL-TRAINING-TRANSFER`, `REQ-PAID-AUTO-TRAINING`,
  `REQ-PAID-PARITY-OPEN-PIPELINE`, `REQ-NO-COLLECTION`,
  `REQ-SENSITIVE-BY-DEFAULT`, `REQ-INFORMED-CONSENT`, `REQ-PII-REDACTION`)
- [EPH-01, PAID-01, PRIV-03, SEC-01 and LEGAL-01 in the gate catalog](../../20-enforcement.md#203-gate-catalog)
- [Section 31.9: Processing authority](../../31-privacy-consent-and-legal-notices.md#319-processing-authority-and-external-admission)

## Deliver

1. **Master R8 security analysis (`docs/research/r8-security-01-threat-model-and-unlinkability.md`):**
   - **Sensitive-asset inventory & lifecycle map:** enumerate every byte that
     can reveal user beliefs or third-party identity across the entire R8 run
     (raw `r6-local-export.schema.json`, scrubbed corpus, attributed pairs,
     intermediate vocabulary-selection/frequency tables from
     [section 36.2.2](../../36-custom-model-verification-and-import.md#3622-export-tailored-vocabulary-trimming-in-r7r8-personal-fine-tuning),
     LoRA/fused weights, calibration files, Generalization & Local-Teacher
     Verification Report, payment receipt, job token, IP/network metadata).
   - **Adversary & trust-boundary catalog (STRIDE + LINDDUN):** explicitly
     analyze each adversary class and what it must NEVER learn:
     1. network MITM / compromised CDN, load balancer, or API gateway,
     2. compromised or "honest-but-curious" R8 orchestrator / control plane,
     3. malicious cloud/host infrastructure operator or privileged `unpolar`
        maintainer/admin (insider threat),
     4. co-tenant on shared GPU, CPU, or macOS hardware,
     5. payment processor / Apple / billing ledger correlation,
     6. post-completion legal compulsion / subpoena / server seizure (must
        yield zero user data because nothing survives), and
     7. malicious uploading client targeting the service or other jobs.
   - **Payment-to-data unlinkability analysis:** evaluate mechanisms (e.g.,
     blind-signed single-use redemption tokens / Privacy Pass vs opaque
     receipt-exchange tokens with strict service split) so the payment
     verification boundary sees only payment/receipt validity (never posts,
     filters, or model weights), while the training worker sees only the
     ephemeral training payload (never user identity, Apple/Stripe transaction
     IDs, or billing metadata), including failure/refund reconciliation
     without re-linking plaintext payloads to identities.
   - **Client-side vs worker-side `scrub` boundary analysis (`REQ-PII-REDACTION`):**
     analyze whether running deterministic pre-redaction / `local-training
     scrub` on the user's device *before* upload (reducing third-party PII
     leaving the device under GDPR Art. 5(1)(c)) is feasible while keeping
     exact parity with R7 DIY (`PAID-01`) and zero unreviewed runtime bloat in
     `unpolar` (`REL-01`), vs strictly enclave-side `scrub`, recording concrete
     trade-offs and a recommendation for `R8-SEC-06`.
   - **Security claims vs residual risks:** explicitly separate cryptographically
     enforced guarantees (`[design choice]` verifiable by clients/auditors)
     from operational/legal residual risks (`[assumption]`, e.g., traffic-timing
     correlation or compromised user endpoint) so R8 disclosures (`LEGAL-01`)
     never over-promise.
2. **Spawn follow-up R8 implementation & verification tickets (`R8-SEC-IMPL-*`):**
   - Produce a concrete, open-ended list of draft follow-up R8 ticket specs
     (each naming target repository, threat mitigated, invariants, negative
     fixtures, and `depends_on` placement) for every actionable control
     identified above — at minimum covering unlinkable payment-to-job token
     issuance/redemption, trust-boundary schema fields for
     `r7-training-job.schema.json`, client/worker `scrub` boundary enforcement,
     and billing-vs-compute data-flow separation — ready for synthesis and
     materialization in [R8-SEC-06](R8-SEC-06-r8-security-synthesis-and-implementation-backlog-expansion.md).

## Verification and acceptance

- `docs/research/r8-security-01-threat-model-and-unlinkability.md` exists
  (linked from `docs/research/index.md`), models all seven adversary classes
  and every R8 sensitive asset, explicitly separates cryptographic guarantees
  from residual risks, and includes concrete draft `R8-SEC-IMPL-*` ticket
  specifications for `R8-SEC-06`.
- `verify_architecture.py all` passes with zero errors.

## Stop conditions

Do not start before `R7-04` and `R7-07` finalize the R7 export and local
fine-tuning contracts. Do not weaken `REQ-NO-COLLECTION` for R1–R7, introduce
persistent user accounts or subscriptions, or claim unverified cryptographic
guarantees.
