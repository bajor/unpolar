---
id: "071-bdd"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: []
verifies: "071"
status: Merged
merged_into: "071"
---
# 071-bdd. Behavioral spec for 071: iOS default, balanced trim, and HTTPS publication

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `071` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16) and [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md). Implement the `B*`/`A*` behavioral tests directly inside card `071`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that
[071](071-ios-default-derivation.md) derives `pico-t` reproducibly from
published weights using the corpus-free Polish+English balanced BPE trim
(`<= 572 MiB`, 40,000 tokens, [ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)), ships both `MODEL-05` numbers without labeling
corpus divergence within tolerance, and publishes `pico-t` + derivation record
to GitHub Releases (`github.com/bajor/unpolar-inference`, with zero
Hugging Face upload in R1) alongside `fetch-model`, under the
[inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 071](071-ios-default-derivation.md) and the sources its Read first
  lists

## Behavior checks

Every behavioral check carries `@task-071`; B1 to B3 also carry `@REQ-ONE-TRAINING`,
`@REQ-BASAL-MODELS` and `@REQ-MODEL-ATOMIC`.

- **B1.** Given the tiny fixture model, when `decisions derive` (wrapping
  versioned `trim_vocab.py`) runs twice on it, then both runs write the same
  artifact digest, trimmed tokenizer, and derivation record.
- **B2.** Given the tiny fixture model and its tokenizer, when `derive`
  trims it using the balanced EN/PL BPE-merge-closed rule of section 8.10,
  then kept tokens, merge closure, and cutoff match section 8.10 and the
  derivation record names each.
- **B3.** Given the tiny fixture model and the trim B1 derives from it, fed
  the identical token pieces, when local `decisions check` runs `MODEL-05`,
  then their probabilities differ by at most 0.01.
- **B4.** Given the fixture corpus as the tiny fixture model and its trim
  each tokenize it, when `decisions check` reports the divergence, then the
  number ships with the artifact as a report for the owner's decision and is
  never labeled within tolerance.
- **B5.** Given the exact tuple of that trim, when `TOK-01` runs through
  local `decisions check`, then the trimmed tokenizer's IDs agree between
  Swift and Python, and every option code is one token of it.
- **B6.** Given `fetch-model`, the published GitHub Release asset for `pico-t`
  on `github.com/bajor/unpolar-inference` + SHA-256 digest, and the
  read-only upstream stock `pico` URLs on Hugging Face
  (`Remek/basal-omni-pico` `f5984597` + `Remek/basal-omni-pico-GGUF`
  `f13a8cd5`), when fetched and verified twice, then `fetch-model` returns
  byte-identical verified files including `basal.json`, `tokenizer.json`,
  `chat_template.jinja`, and `CALIBRATION*.json` and fails immediately on a
  1-byte checksum mismatch (`ADR-0067`).

## Architecture checks

- **A1.** Given the derivation record, when its lineage is read, then it
  names stock pico as the parent with the recipe and record digests and no
  training dataset (MODEL-04, REQ-BASAL-MODELS).
- **A2.** Given a fixture that passes a dataset or gold-answer field to the
  `decisions derive` / `DecisionContract` derivation input or record, when the
  type check (`TYPE-01`) and `decisions check` run, then both fail, so nothing
  is trained here (MODEL-04).

## Seeded deviations

On disposable branches:

- Keep one token more than the rule of section 8.10 allows: B2 fails.
- Label the corpus divergence as within tolerance: B4 fails.
- Add a dataset or gold-answer field to the `decisions derive` /
  `DecisionContract` derivation input or record: A2 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1, A2 and the deviations above. Deriving and publishing real `pico-t`
uses stock `pico` weights (`<= 572 MiB`, 40,000 balanced EN/PL tokens,
intentionally differing in merge count and GGUF header byte length from the
global-rank `M-2026-11-24` 39,433-merge baseline); its digests, `33.7` fit
re-check, `TOK-01` parity, both `MODEL-05` numbers, and GitHub Release
`https://` download URL on `github.com/bajor/unpolar-inference` are
recorded in the handoff (zero Hugging Face upload in R1).
