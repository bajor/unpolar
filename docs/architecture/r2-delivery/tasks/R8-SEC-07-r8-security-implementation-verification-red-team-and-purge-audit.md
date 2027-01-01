---
type: Issue
id: "R8-SEC-07"
trail: R8-SEC
release: R8
repository: github.com/bajor/unpolar-premium
depends_on: ["R8-SEC-06", "R8-02", "R8-03", "R8-04"]
owner_gate: true
status: Deferred
---
# R8-SEC-07. R8 security implementation closure, adversarial red-team, attestation, and forensic zero-retention audit (`EPH-01`, `SEC-01`)

**[user requirement, 2026-12-31 UTC; Sketch / Deferred to R8; HARD R8 PRE-RELEASE SECURITY GATE; [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)]**
Open-ended verification and adversarial audit gate that closes **every
`R8-SEC-IMPL-*` ticket materialized by `R8-SEC-06`** alongside `R8-02`,
`R8-03`, and `R8-04`, proving end-to-end before
[R8-05](R8-05-r8-end-to-end-parity-privacy-and-release-qualification.md) that
user data reaches the R8 worker securely, is accessible only to the training
job, and leaves zero recoverable bytes after completion, withholding, failure,
crash, or GDPR Art. 7(3) cancellation (`REQ-EPHEMERAL-TRAINING-TRANSFER`,
`EPH-01`, `PAID-01`, `SEC-01`).

> **Dynamic backlog expansion note:** When
> [R8-SEC-06](R8-SEC-06-r8-security-synthesis-and-implementation-backlog-expansion.md)
> materializes the concrete `R8-SEC-IMPL-*` tickets derived from
> `R8-SEC-01`..`R8-SEC-05`, `R8-SEC-06` appends every `R8-SEC-IMPL-*` card ID
> to this card's `depends_on` list so `R8-SEC-07` cannot execute until all
> security implementation work is `Done`.

## Read first

- [Task R8-SEC-01](R8-SEC-01-r8-security-threat-model-and-payment-data-unlinkability.md)
  through [Task R8-SEC-06](R8-SEC-06-r8-security-synthesis-and-implementation-backlog-expansion.md)
- [Task R8-01](R8-01-r8-design-gate-payment-rail-privacy-and-ephemeral-service.md),
  [Task R8-02](R8-02-r8-headless-containerized-r7-pipeline-parity.md),
  [Task R8-03](R8-03-r8-ephemeral-managed-training-orchestrator-and-purge.md),
  and [Task R8-04](R8-04-r8-app-one-time-checkout-consented-upload-and-delivery.md)
- [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)
- [EPH-01, PAID-01, PRIV-03, SEC-01, OSS-01 and LEGAL-01 in the gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Traceability closure of every `R8-SEC-IMPL-*` control (`R8-SEC-06`):**
   - Verify every security requirement, invariant, and follow-up ticket spawned
     from `R8-SEC-01`..`R8-SEC-05` and locked in `R8-SEC-06` is `Done` across
     `unpolar-post-training`, `unpolar-premium`, and `unpolar`, with zero open
     critical or high security findings.
2. **End-to-end cryptographic, attestation & isolation adversarial verification:**
   - **Transit & bidirectional delivery proof (`R8-SEC-02`):** verify with live
     packet/proxy inspection at the TLS-terminating edge, orchestrator, and
     delivery object store that neither uploaded user pairs/filters nor the
     returned personalized model bundle appear in plaintext; verify tampered or
     replayed envelopes, stale or mismatched enclave attestations, mismatched
     consent digests, **orchestrator-substituted client return keys**, and
     **returned models/reports produced by a different worker or job** all fail
     closed before upload, decryption, or import.
   - **Cross-service unlinkability proof (`R8-SEC-01`):** audit **all**
     service boundaries together — billing/payment records, control-plane /
     orchestrator state and logs, refund/withholding reconciliation records,
     and compute worker inputs/logs — verifying that the combined records
     **cannot deterministically join a payment identity or receipt to a
     specific training job (encrypted or plaintext), user export, or delivered
     model** outside the reconciliation data explicitly permitted by
     `R8-SEC-01` and `R8-SEC-06`, while clearly distinguishing permitted
     unlinkable refund reconciliation from disclosed residual correlation
     risks.
   - **Training-only isolation, operator exclusion & egress proof (`R8-SEC-03`):**
     verify reproducible worker-image build digest matches published Apache-2.0
     source (`OSS-01`), verify **every host/stage processing plaintext user
     data or unencrypted personalized weights satisfies the `R8-SEC-06`
     operator-exclusion guarantee during execution** (zero interactive operator
     access `SSH`/`exec`/debug shell and verified TEE/enclave attestation on
     every plaintext host), verify default-deny outbound firewall + IMDS block
     rejects every non-allowlisted egress attempt (TCP/UDP/DNS/IPv6/external
     LLM API), and verify zero cross-job data visibility (including GPU VRAM).
3. **Chaos, derived-artifact deletion & forensic zero-retention audit (`R8-SEC-04`):**
   - Execute synthetic runs seeded with unique high-entropy canary tokens
     across `disliked_post`, `random_previous_ok_post`, `active_filters_snapshot`,
     and vocabulary-trimming inputs across all **eight** termination/failure
     modes:
     (a) normal completion + client download,
     (b) `MEAS-04` / teacher withholding,
     (c) GDPR Art. 7(3) mid-run user cancellation,
     (d) forced worker OOM / `SIGKILL` crash,
     (e) orchestrator disconnect triggering the dead-man's-switch TTL watchdog,
     (f) uncollected output-bundle TTL expiry,
     (g) **client disconnect / aborted partial upload before worker start**
         (verifying pre-worker ingress-buffer owner cleanup), and
     (h) **simulated abrupt host/VM power loss** (verifying RAM-only /
         ephemeral-key cryptographic erasure across cold reboot).
   - Require **two independent proofs** for every mode above:
     1. **Inventoried derived-artifact & cryptographic-erasure proof:** verify
        every inventoried derived or encrypted artifact (LoRA checkpoints,
        merged/trimmed GGUF weights, calibration files, scratch volumes,
        encrypted output objects, and object-store replicas/versions — none of
        which need contain literal input canary bytes) is absent from all
        storage/buckets/snapshots, or cryptographically unrecoverable because
        its volatile encryption key has been destroyed/zeroized.
     2. **Canary-token plaintext scan (defense-in-depth):** forensically scan
        host/worker disks, swap, cloud snapshots, object storage,
        proxy/orchestrator/worker logs, crash directories, and subsequent
        worker RAM/GPU-VRAM allocations for **zero surviving canary bytes**,
        plus valid content-free `purge_audit_record` entries for every case.
4. **Adversarial ML, input-fuzzing & abuse testing + independent review (`R8-SEC-05`, `R8-SEC-06`):**
   - Execute malicious upload fixtures (zip bombs, malformed JSON, ReDoS
     inputs, `pickle`/unsafe-deserialization regression checks, teacher
     prompt-injection payloads, receipt-replay / concurrent-redemption races,
     and refund-oracle abuse fixtures) confirming fail-closed behavior.
   - Complete the independent pre-release security review / penetration test
     scoped in `R8-SEC-06`, resolve every critical/high finding, and archive a
     sanitized security audit summary in `unpolar-architecture` (zero secrets,
     zero private IPs, zero user data) for owner sign-off.

## Verification and acceptance

- Every `R8-SEC-IMPL-*` card materialized by `R8-SEC-06` is `Done`.
- Derived-artifact/key-destruction proof and zero-canary forensic purge audit
  both pass across all eight termination/failure/expiry modes (`EPH-01`),
  edge/orchestrator/storage plaintext-absence and bidirectional return-channel
  authentication checks pass, cross-service unlinkability and per-host
  operator-exclusion checks pass, reproducible-build and attestation checks
  pass, adversarial ML/input/abuse fixtures pass, and the independent security
  audit report is archived with explicit owner sign-off before `R8-05` runs.

## Stop conditions

Do not start before `R8-SEC-06`, `R8-02`, `R8-03`, `R8-04`, and every
`R8-SEC-IMPL-*` card materialized by `R8-SEC-06` are `Done`. Any surviving
recoverable derived artifact (including any undeleted delivery object or any
retained ciphertext lacking verified destruction of its ephemeral volatile
key), any surviving canary byte, plaintext leak to edge/orchestrator/logs/storage,
accepted substituted return key or cross-worker/cross-job output, broken
attestation or operator-exclusion check on any plaintext host, non-allowlisted
outbound egress, or unresolved critical/high audit finding blocks `R8-SEC-07`
and `R8-05` unconditionally.
