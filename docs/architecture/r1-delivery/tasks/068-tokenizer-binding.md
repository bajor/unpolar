---
id: "068"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["067"]
status: Done
completed_at: 2026-12-27
completed_commit: "b789a0700d17ec58dbfc8fbfaf3576083e67467f"
completed_ref: "https://entire.com/gh/bajor/-/trails/252/changes/unpolar-inference/33"
---
# 068. Bind one tokenizer to each model tuple

**[design choice]** A model is trained, derived and run with one tokenizer, so the tuple names it and nothing else is accepted.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Release scope](../../25-roadmap.md#254-releases-after-bootstrap) and [ADR-0034](../../adr/0034-inference-ships-in-r1.md)
- [TOK-01 in the gate catalog](../../20-enforcement.md#203-gate-catalog)
- [One tokenizer per tuple](../../30-inference-placement.md#302-shared-design)

## Deliver

1. Make the tokenizer files named in the tuple the only tokenizer used with that
   model, in validation, on the host and on the device, by bytes and digest.
2. Add the parity check: `llama_tokenize` token IDs (via Metal-free
   `decisions-reference` / `LlamaReference` on headless `macos-26` so
   `vocab_only=true` never triggers `ggml_metal_device_init`) equal the Hugging
   Face tokenizer's in Python AND the pure-Swift BPE counter below for stock
   `pico` (fetched via `069`'s read-only `fetch-model`) and fixture tokenizers
   over the fixture corpus (including NFD, ZWSP, emojis, and Polish diacritics;
   task 071 re-runs this same check on `pico-t` once derived), and every
   format-2 option code is one token of it.
3. Reject a tuple whose tokenizer bytes do not match the manifest digest.
4. Expose a lightweight pure-Swift BPE prompt-token counter API on `DecisionKit`
   implementing the full Qwen3.5 tokenizer pipeline (`normalizer`, `added_tokens`
   matching before pre-tokenization, exact Qwen2/3.5 regex pre-tokenizer, and
   byte-level BPE merges) verified 1:1 against both Hugging Face Python and
   `decisions-reference` `llama_tokenize` (`TOK-01`, zero GGUF weights file and
   zero Metal shader initialization, so `swift test` and headless `macos-26`
   succeed without GPU). Load the vocabulary lazily off-MainActor in the
   containing app (or via a compact prebuilt binary vocab table derived at
   `071`/`071a`, avoiding the `+118–135 MB` `NSJSONSerialization` RAM spike of
   parsing 20 MB `tokenizer.json` measured in `M-2026-11-26`), so the app's
   `PromptFitPort` (tasks 072a, 073 and 074) can compute exact rendered format-2
   token overhead and post-token allowance for live editor counters and mandatory
   filter-save validation ([ADR-0064](../../adr/0064-architecture-review-hardening.md)
   decision 6).

## Verification and evidence

TOK-01: a seeded change of one vocabulary entry or one ID fails both the Swift and the Python side. **[measured, M-2026-11-24]** The parity held for pico and for `pico-t` on the Mac and the floor iPad, so the check is expected to pass on the first run; investigate rather than relax it if it does not.

## Stop conditions

Do not ship a model whose tokenizer is resolved by name, path or search order rather than by digest.

## Acceptance

Every shipped tuple names its tokenizer by digest, and the two implementations agree token for token.
