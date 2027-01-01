---
type: Issue
id: "R8-SEC-04"
trail: R8-SEC
release: R8
repository: github.com/bajor/unpolar-architecture
depends_on: ["R8-SEC-01"]
status: Deferred
---
# R8-SEC-04. R8 security analysis: zero-retention lifecycle, cryptographic erasure, volatile execution, and forensic non-recoverability (`EPH-01`)

**[user requirement, 2026-12-31 UTC; Sketch / Deferred to R8; [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)]**
Analyzes how to guarantee — and forensically prove — **strict zero post-run
retention** across every terminal and abnormal path (successful run, `MEAS-04`
or teacher withholding, runtime error, OOM kill, kernel panic, orchestrator
crash, host power loss, and mid-run GDPR Art. 7(3) user cancellation) so zero
bytes of user pairs, active filter snapshots, scrubbed intermediates,
vocabulary-selection/frequency tables, temporary weights, or expired model
bundles survive in RAM, GPU VRAM, local disks, snapshots, logs, or backups
(`REQ-EPHEMERAL-TRAINING-TRANSFER`, `EPH-01`). **Authors draft follow-up R8
implementation tickets (`R8-SEC-IMPL-*`)** for materialization in `R8-SEC-06`.

## Read first

- [Task R8-SEC-01](R8-SEC-01-r8-security-threat-model-and-payment-data-unlinkability.md)
- [Task R8-01](R8-01-r8-design-gate-payment-rail-privacy-and-ephemeral-service.md),
  [Task R8-03](R8-03-r8-ephemeral-managed-training-orchestrator-and-purge.md),
  and [Task R8-05](R8-05-r8-end-to-end-parity-privacy-and-release-qualification.md)
- [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)
- [Section 9: Erasure, retention and undo](../../09-data-architecture.md#erasure-retention-and-undo)
- [Section 36.2.2: Export-tailored vocabulary trimming in R7/R8](../../36-custom-model-verification-and-import.md#3622-export-tailored-vocabulary-trimming-in-r7r8-personal-fine-tuning)
- [EPH-01 and PRIV-03 in the gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Zero-retention & cryptographic-erasure analysis (`docs/research/r8-security-04-zero-retention-and-cryptographic-erasure.md`):**
   - **Volatile-only execution & cryptographic shredding (storage layer):**
     - Analyze running all user-derived files (encrypted/decrypted export,
       scrubbed dataset, attributed pairs, vocabulary frequency tables, LoRA
       checkpoints, merged GGUF, calibration outputs) strictly on **RAM-backed
       `tmpfs`/`ramfs` with swap completely disabled (`swapoff`, zero swap
       partitions/files)** vs per-job ephemeral **LUKS/dm-crypt RAM-key
       scratch volumes** (where zeroizing the volatile in-RAM volume key
       instantly crypto-shreds all scratch blocks even across SSD wear-leveling
       or abrupt host power loss, where `rm`/`shred` alone are insufficient on
       flash/NVMe media).
     - Explicitly verify zero persistent volume mounts, zero cloud block-storage
       auto-snapshots, zero backup agents, and zero `/tmp` / `/var/tmp`
       persistence outside the volatile/crypto-shredded workspace.
   - **GPU VRAM / HBM & host RAM sanitization:**
     - Analyze GPU memory persistence risks across jobs (uninitialized VRAM
       allocations leaking prior job weights/activations/token embeddings):
       specify explicit device-buffer zeroization on exit/error, Confidential
       GPU hardware memory encryption with per-session ephemeral keys, and
       mandatory full GPU reset (`nvidia-smi --gpu-reset` / VM teardown +
       hypervisor memory scrubbing) between jobs.
   - **Eliminating hidden retention sinks (logs, core dumps, telemetry, caches):**
     - Lock OS/runtime controls preventing accidental retention: `RLIMIT_CORE=0`,
       `fs.suid_dumpable=0`, disabled `systemd-coredump`/Apport/crash reporters,
       structured content-free worker stdout/stderr (allowlisted numeric
       progress/reason codes only — zero post text, filter text, vocab tokens,
       or stack-frame local dumps), disabled PyTorch/CUDA/NCCL verbose tensor
       or crash dumps, load-balancer/reverse-proxy body-free access logs with
       zero query-string secrets, and `Cache-Control: no-store` on delivery
       endpoints.
   - **Fail-safe Dead-Man's-Switch & GDPR Art. 7(3) mid-run cancellation:**
     - Design an independent worker/hypervisor-side hard wall-clock TTL
       watchdog (dead-man's-switch) that forcibly wipes ephemeral keys and
       destroys the worker VM/enclave even if the orchestrator crashes, hangs,
       or suffers a network partition.
     - Explicitly assign **pre-worker ingress cleanup ownership** for aborted
       or partial client uploads (client disconnect before worker launch or
       watchdog creation) — enforcing streaming-only / volatile-RAM buffering
       with immediate abort cleanup and hard short idle timeouts so partial
       uploads never linger in edge or staging storage.
     - Analyze **abrupt host/VM power loss** (distinct from process `SIGKILL`)
       confirming volatile RAM-only / ephemeral-key crypto-shredding leaves
       zero recoverable plaintext or key material on cold reboot.
     - Specify the exact cancellation state machine for GDPR Art. 7(3)
       mid-run withdrawal (latency SLA from user tap -> worker SIGKILL ->
       key zeroization -> VM destruction -> purge audit emission) and what
       happens if cancellation races with job completion or download.
   - **Bounded delivery TTL & verifiable purge proof:**
     - Analyze the shortest practical TTL for the client-encrypted output
       bundle (`R8-SEC-02`) to handle mobile network drops without holding
       data indefinitely, immediate object deletion upon verified client
       download receipt (plus TTL sweeper + storage-provider lifecycle rule as
       defense-in-depth), and a signed, content-free `purge_audit_record`
       (timestamps, job-hash, storage-location purge receipt, VM termination ID,
       zero PII) plus a **two-part forensic verification methodology**:
       1. **Independent derived-artifact & key-destruction proof:** verify
          every inventoried derived/encrypted object (LoRA checkpoints, merged
          or trimmed GGUF, calibration files, scratch volumes, encrypted output
          bundles, and object-store replicas/versions — none of which need
          contain literal input canary strings) is absent from all storage and
          snapshots, or cryptographically unrecoverable because its ephemeral
          key has been destroyed.
       2. **Canary-token plaintext scan (defense-in-depth):** seed unique
          canary strings across posts, filters, and vocab inputs, induce normal
          exit, `MEAS-04` withhold, cancel, OOM/`SIGKILL`, aborted partial
          upload, and abrupt host loss, then scan disks, object storage, logs,
          metrics, and subsequent worker RAM/VRAM allocations for zero canary
          matches.
2. **Spawn follow-up R8 implementation & verification tickets (`R8-SEC-IMPL-*`):**
   - Produce concrete draft follow-up R8 ticket specs (target repo, code/infra
     changes, chaos/forensic test suites) for:
     - RAM-only `tmpfs` / ephemeral-key LUKS crypto-shred workspace & zero-swap
       enforcement,
     - GPU VRAM zeroization + per-job VM/GPU teardown & cross-job VRAM canary
       isolation test,
     - core-dump/crash-reporter/log-sink suppression & structured content-free
       log schema enforcement,
     - independent dead-man's-switch watchdog & GDPR Art. 7(3) instant
       abort-and-purge state machine,
     - bounded-TTL encrypted delivery sweeper + content-free purge audit
       record, and
     - automated chaos/crash/OOM/cancel canary-scraping forensic purge suite.

## Verification and acceptance

- `docs/research/r8-security-04-zero-retention-and-cryptographic-erasure.md`
  exists (linked from `docs/research/index.md`), addresses RAM, GPU VRAM,
  NVMe/SSD wear-leveling, crash/OOM/power-loss, logs/core dumps, dead-man's
  switch, GDPR Art. 7(3) cancellation, bounded delivery TTL, and canary-based
  forensic verification, and includes concrete draft `R8-SEC-IMPL-*` ticket
  specifications for `R8-SEC-06`.
- `verify_architecture.py all` passes with zero errors.

## Stop conditions

Do not start before `R8-SEC-01` closes. Do not rely solely on `rm` over
unencrypted persistent disks as a zero-retention mechanism, do not allow core
dumps or raw user-text debug logs in production workers, and do not leave any
crash/cancellation path without an unconditional teardown and purge guarantee.
