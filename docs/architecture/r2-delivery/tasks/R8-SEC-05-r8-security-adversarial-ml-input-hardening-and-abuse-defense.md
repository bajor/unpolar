---
type: Issue
id: "R8-SEC-05"
trail: R8-SEC
release: R8
repository: github.com/bajor/unpolar-architecture
depends_on: ["R8-SEC-01"]
status: Deferred
---
# R8-SEC-05. R8 security analysis: adversarial ML, malicious-input hardening, supply-chain integrity, and payment/compute abuse defense (`EPH-01`, `PAID-01`)

**[user requirement, 2026-12-31 UTC; Sketch / Deferred to R8; [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)]**
Analyzes how a malicious uploader, crafted export payload, compromised
dependency, or payment/refund abuser could attack the R8 training pipeline,
self-hosted teacher models, or hosted orchestrator — because an RCE, sandbox
escape, prompt-injection bypass, or supply-chain compromise inside R8 would
directly defeat isolation and zero-retention (`REQ-EPHEMERAL-TRAINING-TRANSFER`,
`REQ-PAID-PARITY-OPEN-PIPELINE`, `EPH-01`, `PAID-01`). **Authors draft
follow-up R8 implementation tickets (`R8-SEC-IMPL-*`)** for materialization in
`R8-SEC-06`.

## Read first

- [Task R8-SEC-01](R8-SEC-01-r8-security-threat-model-and-payment-data-unlinkability.md)
- [Task R8-02](R8-02-r8-headless-containerized-r7-pipeline-parity.md)
  and [Task R8-03](R8-03-r8-ephemeral-managed-training-orchestrator-and-purge.md)
- [ADR-0082](../../adr/0082-dense-models-only-no-moe.md),
  [ADR-0087](../../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md),
  and [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)
- [EPH-01, PAID-01, ATTR-01, MEAS-04, TOOL-01 and LIC-01 in the gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Adversarial-input, ML-security, supply-chain & abuse analysis (`docs/research/r8-security-05-adversarial-input-supply-chain-and-abuse.md`):**
   - **Untrusted upload & parser hardening:**
     - Analyze every parser touching user-controlled bytes inside the
       orchestrator and worker: envelope framing, decompression (zip-bomb /
       decompression-ratio caps), strict `r6-local-export.schema.json` JSON
       parsing (duplicate keys, deep nesting, oversized strings/arrays, invalid
       UTF-8), `local-training scrub` regex/NER ReDoS bounds, tokenizer /
       vocabulary-trimming corner cases, GGUF export/qualification, and
       **complete ban on unsafe deserialization** (forbidding Python `pickle` /
       `torch.load(..., weights_only=False)` / untrusted Jinja template
       execution on user-controlled fields; enforcing `safetensors` and
       schema-validated JSON/GGUF).
   - **Prompt injection & adversarial attacks against self-hosted teachers:**
     - Analyze how adversarial strings embedded inside `disliked_post`,
       `random_previous_ok_post`, or `active_filters_snapshot` could attempt
       to hijack `labeling_teacher` (`ATTR-01`) or `verification_teacher`
       (`MEAS-04`) to force invalid JSON/labels, evade quarantine, bypass
       `MEAS-04` withholding, or trigger unbounded teacher generation loops
       (compute DoS).
     - Specify structural prompt-boundary isolation, strict token/generation
       caps, deterministic grammar/JSON-schema constrained decoding or
       fail-closed parser quarantine, and adversarial prompt-injection test
       corpora.
   - **Supply-chain & pre-staged artifact integrity:**
     - Analyze attack vectors across Python/Rust dependencies, CUDA/ROCm
       driver layers, base dense weights, `labeling_teacher` and
       `verification_teacher` weights, `MEAS-04` eval suites, and the pinned
       `decisions qualify` binary: enforce pinned lockfiles with hash checking,
       SBOM + vulnerability scanning, digest-verified immutable OCI layers,
       zero runtime network fetches, and strict enforcement of `ATTR-01`'s
       external-LLM-SDK denylist in the worker image.
   - **Payment, receipt-replay, refund-oracle & compute-quota abuse:**
     - Analyze replay attacks, race conditions on concurrent job creation per
       one-time payment/token, refund/credit farming (submitting deliberately
       malformed or low-quality pairs to force `insufficient_pairs` / `MEAS-04`
       withholding after consuming GPU minutes), and resource-exhaustion DoS
       (hard per-job CPU, RAM, VRAM, disk/tmpfs, and wall-clock cgroup quotas).
     - **Respect the E2E encryption boundary (`R8-SEC-02`) during admission:**
       the untrusted edge/orchestrator may validate **only** the unlinkable
       redemption token, outer ciphertext envelope framing/byte-size bounds,
       and rate/quota limits (zero plaintext visibility). Plaintext
       `r6-local-export.schema.json` validation and minimum-pair checks MUST
       stay strictly inside the attested boundary — either in a lightweight
       attested CPU admission stage prior to GPU allocation (if designed in
       `R8-SEC-02`/`R8-SEC-03`), or as a fail-fast pre-training check inside
       the attested GPU worker immediately upon decryption before loading
       teacher or training weights (aborting and purging within seconds).
   - **Client-side output admission defense (compromised server defense-in-depth):**
     - Analyze what happens if the R8 server were somehow compromised and
       returned a malicious GGUF/manifest: confirm `ModelArtifactSource`
       (`MODEL-03`, `BYOM-02`, `BYOM-03`, `ADR-0082` dense-only, zero
       executable code, crash-safe on-device probe) treats even R8-delivered
       bundles as untrusted input on the client device.
2. **Spawn follow-up R8 implementation & verification tickets (`R8-SEC-IMPL-*`):**
   - Produce concrete draft follow-up R8 ticket specs (target repo, code/CI
     controls, fuzzing/negative test fixtures) for:
     - upload/parser hardening, `pickle`-ban static check, and `r6-local-export`
       / envelope fuzzing (`unpolar-post-training` & `unpolar-premium`),
     - teacher prompt-injection isolation, output-token caps & adversarial
       fixture suite (`unpolar-post-training`),
     - worker supply-chain hash-lock, SBOM & pre-staged artifact integrity gate
       (`unpolar-post-training` & `unpolar-premium`), and
     - edge token/outer-envelope admission, attested-boundary fail-fast
       plaintext schema/pair validation, idempotent receipt/token redemption &
       anti-abuse quota controls (`unpolar-premium`).

## Verification and acceptance

- `docs/research/r8-security-05-adversarial-input-supply-chain-and-abuse.md`
  exists (linked from `docs/research/index.md`), covers untrusted parsers,
  unsafe deserialization bans, teacher prompt-injection defenses, supply-chain
  integrity, payment/compute abuse controls, client-side defense-in-depth, and
  concrete draft `R8-SEC-IMPL-*` ticket specifications for `R8-SEC-06`.
- `verify_architecture.py all` passes with zero errors.

## Stop conditions

Do not start before `R8-SEC-01` closes. Do not allow `pickle` or arbitrary
deserialization on user or untrusted model data, do not expose plaintext user
exports to the untrusted edge/orchestrator for pre-admission checks, do not
weaken `MEAS-04` or `MODEL-03` client admission checks for R8 bundles, and do
not start GPU training before token/outer-envelope checks at the edge and
attested-boundary plaintext admission checks succeed.
