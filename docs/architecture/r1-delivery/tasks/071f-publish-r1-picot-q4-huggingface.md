---
id: "071f"
trail: I
repository: github.com/bajor/unpolar-post-training
depends_on: ["071e"]
owner_gate: true
status: Planned
---
# 071f. Publish qualified R1 `pico-t` (`Q4_K_M` + trimmed vocab) on public Hugging Face from Mac

**[user requirement, 2026-12-19 UTC; ADR-0077]** Publish the qualified,
owner-approved R1 iOS `pico-t` artifact (`Q4_K_M` + 40k EN/PL trimmed
vocabulary, plus any owner-approved comparison variants from `071e`) to a
public Hugging Face repository strictly from the Mac, with a complete
Apache-2.0 model card, upstream attribution, derivation record, and verified
anonymous download digests.

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0077](../../adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md) and [ADR-0050](../../adr/0050-runpod-training-and-device-tests.md)
- [Licensing strategy](../../14-licensing-strategy.md#models-and-tools)
- [Task 071e](071e-ios-4bit-quant-and-runtime-qualification.md) and [R3 Task D-01](../../r2-delivery/tasks/D-01-publish-bundled-models.md)

## Deliver

1. Implement `ops/publish-hf` in `github.com/bajor/unpolar-post-training`
   (Mac-only CLI; refuses execution on Linux/RunPod pods so write credentials
   never leave the owner's Mac Keychain, `ADR-0050`):
   - Validates every file to upload against the `071e` qualified manifest
     (exact byte size and SHA-256) and refuses any unverified or mismatched file
     before touching the network;
   - Generates a complete Hugging Face `README.md` (Model Card) directly from
     the verified manifest, `pico-t-derivation-record.json`, and `071b`/`071e`
     benchmark records:
     - **License & Attribution (`LIC-01`):** Apache-2.0, `NOTICE`, explicit
       lineage and links to upstream `Remek/basal-omni-pico` (`f5984597`) and
       `Qwen3.5-0.8B-Base`;
     - **Scope disclosure:** states explicitly that R1 `pico-t` is a
       deterministic weight-preserving post-training derivative (balanced EN+PL
       40k vocabulary trim + single-step BF16 -> `Q4_K_M` quantization) with
       zero weight fine-tuning;
     - **Reproducibility & metrics:** exact SHA-256 and byte sizes of every
       published file (`pico-t-Q4_K_M.gguf`, `pico-t-tokenizer.json`,
       `pico-t-derivation-record.json`, `CALIBRATION.gguf.json`, `basal.json`,
       `chat_template.jinja`), `071b` benchmark metrics (`pl_token_inflation_ratio`,
       `pl_byte_fallback_rate`, `flip_rate_0_7`, `delta_ece`), and `071e` iOS
       device measurements (`phys_footprint`, `ru_majflt`, `p95` ms).
   - Refuses to overwrite existing immutable release tags (each release tags an
     immutable commit revision so earlier app builds stay reproducible).
2. With explicit owner authorization (`owner_gate: true` — owner creates or
   designates the public Hugging Face repository, e.g. under the owner's HF
   namespace), run `ops/publish-hf` from the Mac to publish the qualified R1
   `pico-t` bundle and record the exact public Hugging Face URL, immutable
   commit revision SHA, and file SHA-256 digests.
3. Verify anonymous (unauthenticated, zero-token) HTTPS download of every
   published file from Hugging Face and assert byte-for-byte SHA-256 parity
   with the local qualified artifacts.

## Verification and evidence

- Inline behavioral tests (`071f-bdd`, `@task-071f`, `@REQ-OPEN-SOURCE`,
  `@REQ-COMMERCIAL-USE`, `@REQ-ONE-TRAINING`) against a fake Hugging Face HTTP
  server verifying Mac-only enforcement, SHA-256 mismatch rejection, missing
  license/attribution rejection, and immutable tag behavior under `make check`.
- Real public Hugging Face repository URL, immutable revision SHA, and
  anonymous `curl` + `shasum -a 256` verification log recorded in the task
  handoff for `071g`.

## Stop conditions

Never create or change repository visibility without owner authorization, never
upload from a RunPod pod or pass a Hugging Face write token to a pod
(`ADR-0050`), never publish an unqualified artifact that failed `071e`, and
never omit Apache-2.0 license, `NOTICE`, or `Remek/basal-omni-pico` +
`Qwen3.5-0.8B-Base` attribution (`LIC-01`).

## Acceptance

The qualified R1 `pico-t` (`Q4_K_M` + 40k trimmed vocabulary) bundle and its
complete Apache-2.0 model card are publicly downloadable without a token on
Hugging Face at an immutable revision matching `071e`'s SHA-256 digests.
