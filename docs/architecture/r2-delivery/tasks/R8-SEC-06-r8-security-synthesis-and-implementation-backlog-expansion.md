---
type: Issue
id: "R8-SEC-06"
trail: R8-SEC
release: R8
repository: github.com/bajor/unpolar-architecture
depends_on: ["R8-SEC-01", "R8-SEC-02", "R8-SEC-03", "R8-SEC-04", "R8-SEC-05"]
owner_gate: true
status: Deferred
---
# R8-SEC-06. R8 security synthesis, owner architecture lock, and follow-up implementation backlog expansion (`EPH-01`)

**[user requirement, 2026-12-31 UTC; Sketch / Deferred to R8; HARD R8 SECURITY GATE; [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)]**
Consolidates all five R8 security analyses (`R8-SEC-01`..`R8-SEC-05`), resolves
every cross-cutting security vs cost/UX/parity trade-off with explicit owner
sign-off, and **materializes the concrete follow-up R8 security implementation
and verification tickets (`R8-SEC-IMPL-*`) into `docs/r2-delivery/tasks/` and
the R8 DAG** before [R8-01](R8-01-r8-design-gate-payment-rail-privacy-and-ephemeral-service.md)
locks R8 pricing, wire schemas, and GDPR Art. 9 DPIA clearance or any R8
implementation card (`R8-02`..`R8-05`) begins.

## Read first

- [Task R8-SEC-01](R8-SEC-01-r8-security-threat-model-and-payment-data-unlinkability.md),
  [Task R8-SEC-02](R8-SEC-02-r8-security-e2e-cryptographic-ingress-and-model-delivery.md),
  [Task R8-SEC-03](R8-SEC-03-r8-security-confidential-compute-isolation-and-operator-exclusion.md),
  [Task R8-SEC-04](R8-SEC-04-r8-security-zero-retention-cryptographic-erasure-and-forensics.md),
  and [Task R8-SEC-05](R8-SEC-05-r8-security-adversarial-ml-input-hardening-and-abuse-defense.md)
- [Task R8-01](R8-01-r8-design-gate-payment-rail-privacy-and-ephemeral-service.md)
  and [Task R8-SEC-07](R8-SEC-07-r8-security-implementation-verification-red-team-and-purge-audit.md)
- [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)
- [EPH-01, PAID-01, PRIV-03, SEC-01, OSS-01 and LEGAL-01 in the gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Unified R8 Security Architecture & Invariants specification:**
   - Reconcile and freeze all cross-analysis decisions with explicit owner
     sign-off (recording an ADR if any R8 architectural boundary changes beyond
     `ADR-0088`):
     - payment-to-data unlinkability design and client-vs-worker `scrub`
       placement (`R8-SEC-01`),
     - HPKE / attestation-bound upload encryption and client-ephemeral-key
       encrypted personalized-model return protocol (`R8-SEC-02`),
     - compute isolation tier (Confidential GPU TEE vs hardened ephemeral
       microVM), single-enclave Linux vs macOS split resolution, reproducible
       worker-image build attestation, and operator lockout (`R8-SEC-03`),
     - RAM-only / crypto-shred storage, GPU VRAM scrub/reset, crash/log/core-dump
       suppression, dead-man's-switch watchdog, GDPR Art. 7(3) cancellation SLA,
       and bounded delivery TTL (`R8-SEC-04`),
     - parser/deserialization hardening, teacher prompt-injection defenses,
       supply-chain integrity, and anti-abuse quotas (`R8-SEC-05`).
   - Update `EPH-01` (and define any new dedicated R8 security gate in
     [section 20](../../20-enforcement.md#203-gate-catalog) if warranted) plus
     [section 32](../../32-secure-training-model-delivery.md#322-consent-transport-and-storage)
     with exact, machine-checkable security invariants and failure modes.
2. **Materialize & wire the dynamic R8 security implementation backlog (`R8-SEC-IMPL-*`):**
   - Convert the draft ticket proposals authored by `R8-SEC-01`..`R8-SEC-05`
     into concrete, deduplicated, properly scoped issue cards
     `docs/r2-delivery/tasks/R8-SEC-IMPL-<nn>-*.md` (trail `R8-SEC`,
     `release: R8`, targeting `unpolar-post-training`, `unpolar-premium`,
     `unpolar`, or `unpolar-architecture` as appropriate), each with explicit
     `depends_on`, executable verification criteria, and negative security
     fixtures.
   - Wire every materialized `R8-SEC-IMPL-*` card into:
     - `docs/r2-delivery/README.md` (Ordered tasks DAG and R8 card list),
     - `R8-01` as a prerequisite (directly or transitively via `R8-02`..`R8-04`
       so no `R8-SEC-IMPL-*` card can start before `R8-01`'s design and legal
       gate closes),
     - `R8-02`, `R8-03`, and `R8-04` prerequisites/cross-references where
       needed so security controls are built *into* the runner, service, and
       app rather than bolted on afterward, and
     - [R8-SEC-07](R8-SEC-07-r8-security-implementation-verification-red-team-and-purge-audit.md)'s
       `depends_on` list so **no R8 release can close (`R8-05`) until every
       spawned security ticket is implemented and verified** (enforced
       mechanically by `verify_architecture.py dag` in `r2_checks.py`).
3. **Define independent pre-release security assurance & red-team scope:**
   - Lock the scope, adversarial test cases, canary-based forensic
     zero-retention audit checklist, and owner decision on external
     penetration testing / independent cryptographic review to be executed in
     `R8-SEC-07` before `R8-05`.

## Verification and acceptance

- All five analysis documents (`R8-SEC-01`..`R8-SEC-05`) are linked from
  `docs/research/index.md` and every finding is either traced to a concrete
  materialized `R8-SEC-IMPL-*` card (or an updated `R8-01`..`R8-04`
  deliverable) or recorded as an explicit owner-accepted residual risk with
  mandatory disclosure in `LEGAL-01`.
- Every materialized `R8-SEC-IMPL-*` card has a verified dependency path from
  `R8-01` (blocking premature implementation), is directly listed in
  `R8-SEC-07`'s `depends_on` list (blocking audit/release bypass), is linked
  from `docs/r2-delivery/README.md`, has zero DAG cycles or unknown
  dependencies, and passes the mechanical `R8-SEC-IMPL-*` check in
  `verify_architecture.py all` (`r2_checks.py`), `next_ticket.py --check`, and
  `linear_plan.py`.
- Explicit owner sign-off is recorded on `R8-SEC-06` before `R8-01` closes.

## Stop conditions

Do not start before `R8-SEC-01`..`R8-SEC-05` are all `Done`. Do not close
`R8-SEC-06` with unaddressed critical/high findings from any analysis, do not
start `R8-02`..`R8-05` before `R8-SEC-06` and `R8-01` are owner-approved, and
do not leave residual security risks undocumented in `R8-01`'s privacy/legal
disclosures.
