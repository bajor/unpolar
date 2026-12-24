---
id: "071d"
trail: I
repository: github.com/bajor/unpolar-post-training
depends_on: ["071c"]
status: Planned
---
# 071d. Implement single-step BF16-to-`Q4_K_M` quantization and 40k vocab trim on RunPod

**[user requirement, 2026-12-19 UTC; ADR-0077]** Derive iOS `pico-t` candidates
(`Q4_K_M`, `Q5_K_M`, and `Q8_0` reference) in one clean step from upstream
full-precision BF16 safetensors (`Remek/basal-omni-pico` `f5984597`) on
`runpod.com` with zero double quantization and zero weight fine-tuning.

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0077](../../adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md)
- [ADR-0050](../../adr/0050-runpod-training-and-device-tests.md)
- [One training, derived iOS model](../../08-ml-architecture.md#810-one-training-derived-ios-model)
- [Task 071](071-ios-default-derivation.md) and [Task 071c](071c-post-training-repository-and-runpod-runner.md)

## Deliver

1. Implement a deterministic, pure-core Python post-training recipe in
   `github.com/bajor/unpolar-post-training` (`post_training derive-bf16`) that
   starts from digest-verified upstream **`Remek/basal-omni-pico` (`f5984597`,
   BF16 safetensors, Apache-2.0)** — never requantizing an existing `Q8_0` GGUF:
   - **Step 1 (Balanced EN+PL vocabulary trim on BF16/F16):** apply the exact
     corpus-free, BPE-merge-closed `40,000`-token rule of
     [section 8.10](../../08-ml-architecture.md#810-one-training-derived-ios-model)
     (all `256` byte tokens, `33` control tokens, `255` format-2 codes,
     EN/PL-only Polish-diacritic quota from `071`/`071b` + parent BPE merge
     closure, remaining budget filled in merge-rank order with ASCII/Latin
     subwords + parent merges), slicing full-precision BF16/F16 rows of
     `token_embd.weight` (preserving tied embeddings / `lm_head` alignment and
     exact GGUF tokenizer metadata) and writing `pico-t-BF16.gguf` (intermediate,
     never shipped), `pico-t-tokenizer.json`, and
     `pico-t-derivation-record.prequal.json`.
   - **Step 2 (Single-step quantization 16-bit -> 4/5/8-bit):** run pinned
     `llama-quantize` (`llama.cpp` `b12110`) directly from `pico-t-BF16.gguf`
     to produce three comparable artifacts sharing the exact `40,000`-token
     vocabulary:
     - `pico-t-Q4_K_M.gguf` (primary 4-bit iOS candidate; mixed k-quant
       super-blocks with `Q6_K`/`Q5_K` protection on sensitive tensors);
     - `pico-t-Q5_K_M.gguf` (5-bit fallback candidate);
     - `pico-t-Q8_0.gguf` (8-bit reference on the identical trimmed BF16 base,
       used to measure pure quantization drift in `071e` and verify parity with
       `071`).
   - Support an optional, explicitly logged `imatrix` mode strictly on
     `LIC-01`-approved Apache-2.0 text (never private or scraped data), so
     `071e` can compare plain `Q4_K_M` vs `imatrix` `Q4_K_M` if plain `Q4_K_M`
     is borderline on `flip_rate_0_7 <= 2.0%` or `delta_ece <= 0.02`.
2. Wire `post_training derive-bf16` into an `ops/runpod/` job manifest
   (`ops/runpod/jobs/r1-picot-bf16-to-q4.yaml`), execute the real job on
   `runpod.com` (recording container digest, pod class, duration, cost, and
   output SHA-256s in the run ledger), pull the resulting `pico-t-{Q4_K_M,Q5_K_M,Q8_0}.gguf`,
   `pico-t-tokenizer.json`, and derivation record to the Mac, and verify pod
   termination.
3. Verify byte-size bounds (`<= 572 MiB` iOS cap for every candidate),
   exact tokenizer/GGUF header consistency (40,000 tokens, exact format-2 code
   IDs, zero orphaned BPE merges), and deterministic repeatability (two runs on
   identical inputs produce identical `pico-t-tokenizer.json` and
   `derivation_recipe_sha256`).

## Verification and evidence

- Host unit tests (`071d-bdd`, `@task-071d`, `@REQ-ONE-TRAINING`,
  `@REQ-BASAL-MODELS`, `@REQ-COMMERCIAL-USE`) on a tiny synthetic safetensors +
  BPE fixture verifying merge closure, tied-embedding slicing, GGUF metadata
  parity, and manifest generation without downloading real weights in CI.
- Real RunPod execution ledger row (`ops/runpod/ledger/`) recording exact
  `Remek/basal-omni-pico` `f5984597` input digest, `llama.cpp` `b12110` image
  digest, pod duration/cost, pod termination proof, and measured file sizes +
  SHA-256 digests of `pico-t-Q4_K_M.gguf`, `pico-t-Q5_K_M.gguf`, and
  `pico-t-Q8_0.gguf` pulled onto the Mac.

## Stop conditions

Never quantize from `Q8_0` (`double quantization`) when BF16 `f5984597` is
available, never train or modify weights via gradients, never commit GGUF or
safetensors blobs to git (`HYG-01`), and never leave a RunPod pod running or
stopped-but-unterminated. If upstream `Remek/basal-omni-pico` `f5984597`
safetensors layout differs from `convert_hf_to_gguf.py`'s expectation for
Qwen3.5 Gated DeltaNet, document the exact blocker and `STOP` rather than
silently hacking tensor names.

## Acceptance

Reproducible RunPod execution produces SHA-256-verified `pico-t-Q4_K_M.gguf`,
`pico-t-Q5_K_M.gguf`, and `pico-t-Q8_0.gguf` from BF16 `f5984597` on the
identical 40k EN+PL tokenizer, recorded in the run ledger and ready on the Mac
for `071e`.
