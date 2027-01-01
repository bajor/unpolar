---
type: Issue
id: "R8-05"
trail: R8-APP
release: R8
repository: github.com/bajor/unpolar
depends_on: ["R8-03", "R8-04", "R8-SEC-07"]
owner_gate: true
status: Deferred
---
# R8-05. R8 end-to-end parity, zero-retention purge audit, legal sign-off, and release qualification (`PAID-01`, `EPH-01`, `LEGAL-01`, `APP-01`)

**[user requirement, 2026-12-26 UTC; Sketch / Deferred to R8; [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)]**
End-to-end release qualification and owner sign-off gate for Release **R8**,
verifying free-vs-paid pipeline parity, zero-retention purge, zero background
egress for non-paying users, and finalized R8 legal/App-Privacy/App-Review
compliance before shipping R8.

## Read first

- [Task R8-SEC-06](R8-SEC-06-r8-security-synthesis-and-implementation-backlog-expansion.md)
  and [Task R8-SEC-07](R8-SEC-07-r8-security-implementation-verification-red-team-and-purge-audit.md)
  (security backlog closure, red-team, and forensic zero-retention audit)
- [Task R8-01](R8-01-r8-design-gate-payment-rail-privacy-and-ephemeral-service.md),
  [Task R8-02](R8-02-r8-headless-containerized-r7-pipeline-parity.md),
  [Task R8-03](R8-03-r8-ephemeral-managed-training-orchestrator-and-purge.md),
  and [Task R8-04](R8-04-r8-app-one-time-checkout-consented-upload-and-delivery.md)
- [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)
- [PAID-01, EPH-01, FREE-01, OSS-01, LEGAL-01, SEC-01, REL-01 and APP-01 in the gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **End-to-end synthetic qualification (`PAID-01`, `EPH-01`, `FREE-01`, `SEC-01`):**
   - Run the complete R8 journey on synthetic EN+PL fixtures from R7 opt-in
     local pair collection -> target-profile selection (`ios-decision` with
     export-tailored vocabulary trimming per
     [section 36.2.2](../../36-custom-model-verification-and-import.md#3622-export-tailored-vocabulary-trimming-in-r7r8-personal-fine-tuning)
     and `macos-decision`) + preview + per-run consent -> sandbox one-time
     payment -> encrypted upload -> `R8-03` ephemeral worker executing pinned
     `R8-02` public image -> delivery -> `ModelArtifactSource` verification ->
     atomic activation and rollback on required floor devices (`floor-mobile` +
     `floor-mac`), confirming DIY R7 (`--scrub`) vs R8 parity on the trimmed
     `ios-decision` artifact (`canonical_vocab_sha256` and `MODEL-03`).
   - Run the seeded negative journeys: (a) non-paying user exercises all R1–R7
     features with zero network traffic (`FREE-01`, `SEC-01`), (b) declined
     per-run consent transmits zero bytes (`EPH-01`), (c) `meas04_degraded`,
     `teacher_verification_failed`, or `meas04_and_teacher_failed` run is
     withheld with refund/credit notice and zero retained user data, (d) worker
     egress-allowlist audit confirms default-deny outbound firewall blocks
     every connection outside the internal orchestrator/inter-stage allowlist
     (zero public internet / zero third-party LLM API calls during local
     teacher data labeling, training, and fine-tuned model verification,
     `EPH-01`), and (e) post-completion, post-cancel, and post-TTL purge audits
     confirm zero surviving user pairs, active filter snapshots, attributed
     intermediates, intermediate vocabulary-selection/frequency tables, or
     intermediate weights in service storage or logs (`EPH-01`).
2. **Legal, Apple App Privacy, and App Review package (`LEGAL-01`, `APP-01`):**
   - Commit the owner-signed
     `platform/apple/shared/legal/r7-release-assessment.yaml`, updated R8 Terms
     of Use, Privacy Policy, `app-privacy.yaml`, `PrivacyInfo.xcprivacy`, and
     App Review notes covering the optional one-time paid automation (Apple App
     Review 3.1.1 / 5.1.1, GDPR Art. 6/9, Art. 28 processors, and zero
     subscriptions).
3. **Owner release authorization:**
   - Confirm [R8-SEC-07](R8-SEC-07-r8-security-implementation-verification-red-team-and-purge-audit.md)
     passed with every materialized `R8-SEC-IMPL-*` card closed, record full
     verification evidence (`PAID-01`, `EPH-01`, `FREE-01`, `OSS-01`,
     `SEC-01`, `LEGAL-01`, `REL-01`, `APP-01`), and obtain explicit owner
     authorization before publishing R8.

## Verification and acceptance

- All R1–R8 gates pass with zero errors, synthetic DIY-vs-R8 parity,
  worker egress-allowlist (`EPH-01`), and zero-retention purge audits are
  archived, and owner sign-off is recorded on `R8-05`.

## Stop conditions

Do not ship R8 without green `R8-SEC-07` security audit sign-off, signed
`r7-release-assessment.yaml`, verified zero-retention purge and default-deny
egress-allowlist local-teacher execution (`EPH-01`), confirmed offline DIY R7
parity (`PAID-01`), and explicit owner authorization.
