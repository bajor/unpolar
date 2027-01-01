---
type: Issue
id: "R8-SEC-02"
trail: R8-SEC
release: R8
repository: github.com/bajor/unpolar-architecture
depends_on: ["R8-SEC-01"]
status: Deferred
---
# R8-SEC-02. R8 security analysis: end-to-end cryptographic ingress, attestation-bound encryption, and encrypted personalized-model delivery (`EPH-01`)

**[user requirement, 2026-12-31 UTC; Sketch / Deferred to R8; [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)]**
Analyzes how user export bundles travel safely from the user's device to the
exact ephemeral training worker — and how the resulting personalized model
bundle and verification report return safely to the originating device — so
that TLS-terminating proxies, CDNs, API gateways, orchestrators, and temporary
delivery storage never observe plaintext user data or unencrypted personalized
weights (`REQ-EPHEMERAL-TRAINING-TRANSFER`, `EPH-01`). **Authors draft
follow-up R8 implementation tickets (`R8-SEC-IMPL-*`)** for materialization in
`R8-SEC-06`.

## Read first

- [Task R8-SEC-01](R8-SEC-01-r8-security-threat-model-and-payment-data-unlinkability.md)
- [Task R8-01](R8-01-r8-design-gate-payment-rail-privacy-and-ephemeral-service.md)
  and [Task R8-04](R8-04-r8-app-one-time-checkout-consented-upload-and-delivery.md)
- [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)
- [Section 32.2: Consent, transport and storage](../../32-secure-training-model-delivery.md#322-consent-transport-and-storage)
- [EPH-01, PRIV-03 and SEC-01 in the gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Cryptographic transit & delivery analysis (`docs/research/r8-security-02-e2e-cryptographic-ingress-and-delivery.md`):**
   - **Beyond TLS 1.3 — application-layer end-to-end envelope encryption:**
     evaluate HPKE (`RFC 9180`, e.g., X25519 + HKDF-SHA256 + ChaCha20-Poly1305
     or AES-256-GCM using Apple CryptoKit / Rust `hpke`) so the app encrypts
     the `r6-local-export.schema.json` bundle directly to a **per-job
     ephemeral public key generated inside the isolated training worker**
     (bound to the worker's attestation evidence from `R8-SEC-03`), ensuring
     edge proxies, load balancers, API servers, and the orchestrator only ever
     handle opaque ciphertext.
   - **Client-side verification before upload:** specify how the iOS/macOS app
     verifies the worker's fresh attestation quote/measurement + ephemeral
     public key + non-reusable challenge nonce *before* encrypting and
     uploading a single byte of user data, and how it fails closed on stale
     quotes, mismatched PCR/image measurements, or certificate/pin mismatches.
   - **Bidirectionally authenticated encrypted personalized-model return channel
     (protecting output weights & proving origin):**
     personalized fine-tuned weights and reports are derived from GDPR Art. 9
     user data and can leak training examples via membership inference or
     extraction. Analyze generating a **per-job ephemeral client keypair**
     stored strictly in App Group `Sensitive/` (`PRIV-03`, cleared on
     completion/cancellation/`041a` reset) with **two mandatory cryptographic
     bindings** so an untrusted orchestrator can neither steal nor forge
     outputs:
     1. **Client return-key authentication (upload -> worker):** the client's
        ephemeral return public key MUST be bound inside the authenticated
        upload envelope encrypted to the attested worker (and covered by the
        same job AAD/transcript), so the worker authenticates the return key
        as belonging to that exact upload and rejects any return key supplied
        or substituted out-of-band by the orchestrator.
     2. **Worker output authentication (worker -> client):** before emitting
        the finished model bundle + Generalization & Local-Teacher
        Verification Report to the short-TTL delivery store, the worker
        encrypts them to that authenticated client return public key **and**
        cryptographically authenticates the output as produced by that exact
        attested worker for that exact job (e.g., signed by the worker's
        attestation-bound ephemeral signing key or authenticated HPKE /
        transcript MAC over `(job_id, upload_ciphertext_digest, output_digest,
        attestation_nonce)`), so neither the orchestrator, object storage, nor
        any CDN can read the personalized weights or substitute outputs from a
        different worker or job.
   - **Transport, metadata minimization & anti-replay hardening:**
     - TLS 1.3 minimum with strict cipher policy, certificate transparency /
       pinning strategy (without bricking clients on key rotation), and zero
       proxy/CDN caching (`Cache-Control: no-store`).
     - Strict authenticated associated data (`AAD`) binding job ID, protocol
       version, SHA-256 plaintext digest, requested target profiles, and fresh
       per-run consent digest so ciphertext cannot be replayed across jobs,
       swapped between users, or downgraded.
     - Zero user data, filter names, or bundle filenames in URLs, query
       strings, HTTP headers, multipart metadata, or error responses.
     - Streaming chunked encryption/decryption bounds to prevent iOS/macOS
       client OOM and server pre-auth memory exhaustion (`PRIV-03`,
       bounded `Content-Length`, strict pre-decryption framing validation).
2. **Spawn follow-up R8 implementation & verification tickets (`R8-SEC-IMPL-*`):**
   - Produce concrete draft follow-up R8 ticket specs (target repo, API/wire
     contract additions to `r7-training-job.schema.json`, CryptoKit/Rust
     interoperability test vectors, negative/tampering/replay/MITM fixtures)
     for:
     - client-side attestation verifier & HPKE upload encryptor (`unpolar`),
     - worker-side ephemeral keygen, attestation binding, decryptor, and
       client-key output encryptor (`unpolar-premium` / `unpolar-post-training`),
     - orchestrator opaque-ciphertext relay & zero-plaintext-access test
       harness (`unpolar-premium`), and
     - cryptographic protocol fuzzing & cross-language test vectors.

## Verification and acceptance

- `docs/research/r8-security-02-e2e-cryptographic-ingress-and-delivery.md`
  exists (linked from `docs/research/index.md`), specifies the complete
  ingress and return cryptographic envelope (including worker authentication of
  the client return key inside the encrypted upload envelope and client
  authentication of the returned model/report as outputs of that exact attested
  worker and job), AAD binding, attestation-key verification flow,
  failure/rotation semantics, and concrete draft `R8-SEC-IMPL-*` ticket
  specifications for `R8-SEC-06`.
- `verify_architecture.py all` passes with zero errors.

## Stop conditions

Do not start before `R8-SEC-01` closes. Do not design custom/unreviewed
cryptographic primitives (use standard audited constructions such as RFC 9180
HPKE / AEAD), do not leave personalized output weights readable by the
orchestrator or delivery storage without an explicit owner-approved exception,
and do not allow uploads when attestation or digest verification fails.
