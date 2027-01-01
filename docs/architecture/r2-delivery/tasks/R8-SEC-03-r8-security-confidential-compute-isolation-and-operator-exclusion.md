---
type: Issue
id: "R8-SEC-03"
trail: R8-SEC
release: R8
repository: github.com/bajor/unpolar-architecture
depends_on: ["R8-SEC-01"]
status: Deferred
---
# R8-SEC-03. R8 security analysis: confidential compute, single-tenant worker isolation, reproducible builds, and operator exclusion (`EPH-01`)

**[user requirement, 2026-12-31 UTC; Sketch / Deferred to R8; [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)]**
Analyzes how to technically guarantee that decrypted user data is accessible
**exclusively to the single-user training job** — excluding co-tenants, the
orchestrator, cloud/infrastructure operators, and `unpolar`'s own developers
(no SSH, no debug shell, no live inspection, no outbound leaks) — and how to
reconcile the R8 worker architecture with `OSS-01` public auditability and
`section 8.11`'s macOS/Linux split (`REQ-EPHEMERAL-TRAINING-TRANSFER`,
`REQ-PAID-PARITY-OPEN-PIPELINE`, `REQ-OPEN-SOURCE`, `EPH-01`). **Authors draft
follow-up R8 implementation tickets (`R8-SEC-IMPL-*`)** for materialization in
`R8-SEC-06`.

## Read first

- [Task R8-SEC-01](R8-SEC-01-r8-security-threat-model-and-payment-data-unlinkability.md)
- [Task R8-01](R8-01-r8-design-gate-payment-rail-privacy-and-ephemeral-service.md),
  [Task R8-02](R8-02-r8-headless-containerized-r7-pipeline-parity.md),
  and [Task R8-03](R8-03-r8-ephemeral-managed-training-orchestrator-and-purge.md)
- [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)
- [Section 8.11: Open-source training framework](../../08-ml-architecture.md#811-open-source-training-framework)
- [EPH-01, PAID-01, OSS-01 and LIC-01 in the gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Compute-isolation & operator-exclusion analysis (`docs/research/r8-security-03-confidential-compute-and-isolation.md`):**
   - **Confidential Computing (TEE + Confidential GPU) vs hardened ephemeral
     isolation trade-off study:**
     - Evaluate hardware-attested Confidential VMs + Confidential GPUs (e.g.,
       AMD SEV-SNP / Intel TDX + NVIDIA H100/H200/B200 Confidential Computing
       with GPU attestation and encrypted PCIe/NVLink bounce buffers) against
       dedicated single-tenant ephemeral bare-metal / Firecracker / Kata
       microVMs: security guarantees against host/cloud/developer insiders,
       latency & training-time overhead (`[assumption]` until benchmarked),
       provider availability & EU/GDPR Chapter V hosting regions, GPU cost per
       run (input to `R8-01` unit economics), and client-verifiable remote
       attestation format.
   - **Single-enclave Linux pipeline vs two-stage Linux GPU + macOS split:**
     - `section 8.11` rule 4 places `scrub`, `check`/`decisions qualify`, and
       `package` on macOS for R6 project releases. Passing plaintext user data
       or unencrypted personalized weights from an attested Linux Confidential
       GPU enclave to a non-TEE macOS host weakens operator exclusion and
       doubles the zero-retention attack surface.
     - Analyze running the entire R8 user-data pipeline (`scrub` with
       `PRIV-01`-verified portable Linux redaction, `ATTR-01` local
       `labeling_teacher`, dense LoRA/merge/calibration/vocab-trim, `MEAS-04`
       local `verification_teacher`, Rust Linux `decisions qualify`, and
       client-key-encrypted `package`) inside **one single isolated Linux
       enclave** so zero user plaintext ever leaves the attested compute unit.
       Establish the hard invariant that **every host or stage that handles
       plaintext user data or unencrypted personalized weights MUST satisfy the
       same operator-exclusion guarantee during execution** (post-run wipe
       alone does not prevent live operator inspection): a non-TEE macOS host
       is disallowed for plaintext or unencrypted weights unless an equivalent
       attested operator-exclusion mechanism is proven, and R8 is blocked if
       no supported topology satisfies operator exclusion.
   - **Reproducible builds & verifiable binary provenance (`OSS-01` + `PAID-01`):**
     - Define how anyone (and the user's app via attestation measurement
       pinning) can independently rebuild the exact Apache-2.0
       `unpolar-post-training` + `unpolar-premium` worker image (deterministic
       rootfs / OCI build, `dm-verity` read-only rootfs, SLSA Level 3
       provenance, published expected enclave measurement digests) to verify
       that no closed code, logging backdoor, or external LLM API call was
       injected into the live training worker.
   - **Strict operator lockout & OS/runtime hardening:**
     - Zero SSH/SSM/kubectl-exec/serial-console interactive shells on live
       worker instances; immutable read-only rootfs; disabled `ptrace`,
       `perf_event_open`, kernel module loading, and debugfs; least-privilege
       unprivileged user + `seccomp-bpf` + LSM (AppArmor/SELinux) profiles;
       strict single-job lifecycle (one VM/enclave boot = at most one job,
       never reused across users).
   - **Multi-layer default-deny egress & pre-staged artifact isolation:**
     - Enforce default-deny outbound networking at **both** hypervisor/VPC
       firewall and guest `nftables`/eBPF layers (allowlisting strictly the
       single internal orchestrator callback socket for ciphertext/status;
       blocking public internet, DNS exfiltration, IPv6 leaks, and cloud
       instance metadata endpoints IMDS `169.254.169.254` / `fd00:ec2::254`).
     - Verify read-only mounting and SHA-256 verification of all pre-staged
       artifacts (base weights, `labeling_teacher`, `verification_teacher`,
       `MEAS-04` suites, `decisions qualify` binary, `scrub` config) before
       decrypting user input.
2. **Spawn follow-up R8 implementation & verification tickets (`R8-SEC-IMPL-*`):**
   - Produce concrete draft follow-up R8 ticket specs (target repo, IaC /
     image-build / enclave-attestation / egress-enforcement deliverables, and
     negative escape/egress/tamper test fixtures) for:
     - Confidential Compute / single-tenant ephemeral worker IaC & provisioning,
     - deterministic reproducible worker-image build & measurement publication,
     - single-enclave portable Linux `scrub`/`qualify`/`package` parity path
       (if recommended over macOS split),
     - operator-lockout & kernel/seccomp/dm-verity hardening checks, and
     - multi-layer default-deny egress + IMDS-block verification harness.

## Verification and acceptance

- `docs/research/r8-security-03-confidential-compute-and-isolation.md` exists
  (linked from `docs/research/index.md`), compares Confidential GPU TEEs vs
  hardened ephemeral microVMs with explicit security, region, and cost
  trade-offs, resolves the Linux-enclave vs macOS-hop security boundary,
  specifies reproducible-build attestation and operator lockout, and includes
  concrete draft `R8-SEC-IMPL-*` ticket specifications for `R8-SEC-06`.
- `verify_architecture.py all` passes with zero errors.

## Stop conditions

Do not start before `R8-SEC-01` closes. Do not permit interactive operator
shells on workers handling live user data, do not admit any plaintext-handling
host/stage that cannot satisfy operator exclusion during execution (block R8
instead of silently relaxing operator exclusion), do not reuse a worker
instance across two users' jobs, and do not permit outbound public internet or
external third-party LLM API egress from the training worker.
