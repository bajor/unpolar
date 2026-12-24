---
id: "071d-bdd"
trail: I
repository: github.com/bajor/unpolar-post-training
depends_on: []
verifies: "071d"
status: Merged
merged_into: "071d"
---
# 071d-bdd. Behavioral spec for 071d: BF16 vocab trim and single-step `Q4_K_M` quantization on RunPod

**[inline behavioral spec]** Implement the `B*`/`A*` behavioral tests directly
inside card `071d`'s PR under the [inline test protocol](../bdd-follow-ups.md).

## Behavior checks

Every behavioral check carries `@task-071d`; B1–B3 also carry
`@REQ-ONE-TRAINING`, `@REQ-BASAL-MODELS`, and `@REQ-COMMERCIAL-USE`.

- **B1.** Given a tiny synthetic BF16 safetensors model + BPE tokenizer fixture
  with EN/PL diacritics, byte tokens, control tokens, and format-2 codes, when
  `post_training derive-bf16` runs twice, then both runs produce identical
  `pico-t-tokenizer.json`, merge-closed BPE tables with zero dangling parent
  merges, exact preserved format-2 code IDs, and matching
  `derivation_recipe_sha256`.
- **B2.** Given a request to quantize from a pre-quantized `Q8_0` input instead
  of BF16/F16, when `post_training derive-bf16` validates its source manifest,
  then it rejects the input with a double-quantization error.
- **B3.** Given the RunPod job manifest `ops/runpod/jobs/r1-picot-bf16-to-q4.yaml`
  run against the fake RunPod API, then it uploads zero user data and zero write
  tokens, enforces `image.lock.json` and `budget_hours`, records output SHA-256
  digests, and terminates the pod on both success and failure.

## Architecture checks

- **A1.** Vocabulary selection and merge-closure logic are pure functions with
  zero GPU/network I/O; zero model weights enter git (`HYG-01`); zero training
  or gradient-update code enters R1 (`ADR-0055`, `ADR-0077`).

## Seeded deviations

- Drop one parent BPE merge or shift a format-2 code token ID: **B1** fails.
- Pass a `Q8_0` GGUF as the source of `derive-bf16`: **B2** fails.

## Acceptance

All `B1`–`B3`, `A1`, and seeded deviations pass under `make check`, and the
real RunPod run ledger row records exact sizes and SHA-256 digests of the
derived BF16 -> `Q4_K_M`/`Q5_K_M`/`Q8_0` artifacts.
