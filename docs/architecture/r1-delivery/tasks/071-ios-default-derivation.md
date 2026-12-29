---
id: "071"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["072", "026c"]
owner_gate: true
status: Done
completed_at: 2026-12-29
completed_commit: "7a145e84810fa65921a281226ec77c2e9530278f"
completed_ref: "https://entire.com/gh/bajor/-/trails/297/changes/unpolar-inference/38"
---
# 071. Produce the iOS default and report its divergence

**[design choice]** The iOS default is a conversion of the Mac model's published weights, and how far its answers move is reported rather than assumed.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Release scope](../../25-roadmap.md#254-releases-after-bootstrap) and [ADR-0034](../../adr/0034-inference-ships-in-r1.md)
- [One training, derived iOS model](../../08-ml-architecture.md#810-one-training-derived-ios-model)
- [MODEL-05 in the gate catalog](../../20-enforcement.md#203-gate-catalog)
- [M-2026-11-24](../../measurements/2026-11-24-decision-runtime-spike/index.md)

## Deliver

1. Implement the deterministic, corpus-free, BPE-merge-closed Polish+English
   balanced vocabulary trim in this repository (`github.com/bajor/unpolar-inference`,
   `decisions derive` wrapping versioned `trim_vocab.py` with typed
   `DerivationRecord` validated by `TYPE-01`, moved from the training
   repository on 2026-12-06 by
   [ADR-0055](../../adr/0055-inference-only.md) and defined in
   [section 8.10](../../08-ml-architecture.md#810-one-training-derived-ios-model)):
   keep all 256 byte tokens, 33 control tokens, 255 format-2 codes, Polish-diacritic
   tokens (`ąćęłńóśźżĄĆĘŁŃÓŚŹŻ`) restricted to tokens whose letters belong
   strictly to the EN/PL alphabet ([ADR-0053](../../adr/0053-english-and-polish-filters.md),
   bounded by an explicit deterministic quota sweep — e.g. `4k/6k/8k/10k`
   checked locally against EN+PL `33.7` token fit as a fast filter and
   `MODEL-05` corpus divergence, before card `071b` runs the authoritative
   `<= 1.25x` Polish token-inflation / `<= 1.0%` byte-fallback and quantization
   gates on the committed 200–300 post Apache-2.0 PL+EN dataset — so foreign `ó`
   tokens from Spanish/Vietnamese do not crowd out Polish/English ASCII subwords)
   plus parent BPE merge closure,
   and fill the remaining budget up to 40,000 tokens in merge-rank order with
   ASCII/Latin English subwords and parent merges (`<= 572 MiB` cap, [ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md), zero
   external corpus needed under `LIC-01`), slice Q8_0 embedding rows, and write
   the trimmed tokenizer, and derivation record for `pico-t` (card [071b](071b-picot-quantization-and-vocab-benchmark.md)
   then separates vocab-trim drift of `pico-t Q8_0` vs macOS `basal-omni-pico Q8_0`
   from quantization drift of `Q5_K_M`/`Q4_K_M` vs `pico-t Q8_0` on the committed
   200–300 post Apache-2.0 PL+EN golden set and publishes the winning release
   variant; PyTorch/CPU FP32
   reference fixture generation for `O07` non-BLAS validation stays deferred to
   post-R1 `O07` / `unpolar-post-training`, keeping PyTorch/safetensors out of R1
   `unpolar-inference`; R1 `MODEL-05` verifies `pico-t` directly against GGUF
   `pico` / `basal-serve`). Stock R1
   `pico-t` carries its primary's stock calibration temperatures (no refit
   corpus in R1).
2. Produce `pico-t` from stock pico, record its exact digests, kept-token count
   (40,000), merge-closed merge count and byte size (`<= 572 MiB`; note that the
   balanced subset intentionally differs in merge count and GGUF header byte
   length from the global-rank `M-2026-11-24` baseline of 39,433 merges /
   575,619,136 bytes), re-run the `33.7` Polish/English token-fit check on the
   balanced tokenizer, and re-run task 068's TOK-01 parity check on `pico-t`.
   **[user requirement, 2026-12-19 UTC, Option A]** There is no automatic
   fallback to the global-rank `pico-t` (`1.47x` Polish token inflation in
   `M-2026-12-09`, which fails `071b`'s `<= 1.25x` gate): `071` runs the local
   balanced EN/PL sweep using `33.7` as a fast local filter; if no sweep point
   passes local `33.7` EN+PL fit and `MODEL-05` exact-pieces checks (or later
   fails `071b`'s authoritative `<= 1.25x` Polish token-inflation / `<= 1.0%`
   byte-fallback gate on `bench/fixtures/picot-golden-pl-en.jsonl`), record the
   full sweep table (token inflation, byte-fallback, `33.7` EN/PL fit, and
   `MODEL-05` divergence for every tested quota) and `STOP` for an owner
   decision before publishing `pico-t` in `071b` or advancing to `078`.
3. Report two MODEL-05 numbers with the artifact: the difference on identical
   token pieces, which must be within tolerance, and the divergence over the
   fixture corpus as each model tokenizes it, which is measured here first and
   used to set and record the owner's corpus divergence acceptance threshold
   (never pre-guessed in `026c` before measurement evidence).
4. **[user requirement, 2026-12-19 UTC, Option A — post-benchmark publication]**
   Do **not** publish an immutable GitHub Release asset in `071` before `071b`
   evaluates `Q8_0`/`Q5_K_M`/`Q4_K_M` on the authoritative 200–300 post
   Apache-2.0 golden set: `071` writes the local derived `pico-t-Q8_0.gguf`,
   trimmed tokenizer (`pico-t-tokenizer.json`), pre-qualification derivation
   record (`pico-t-derivation-record.prequal.json`, whose `parent_base_sha256`
   records `basal_base_sha256` + stock basal digests before `078` finalizes Mac
   `tuple_sha256`, [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)),
   and canonical calibration bundle (`CALIBRATION.gguf.json` from
   `Remek/basal-omni-pico-GGUF` `f13a8cd5` + `basal.json`,
   `chat_template.jinja`, `CALIBRATION.json` from `Remek/basal-omni-pico`
   `f5984597`) as local build outputs for `071b`, and extends `069`'s
   `fetch-model` helper in `github.com/bajor/unpolar-inference` so tasks
   `078`/`078a` fetch digest-pinned stock `pico` read-only from upstream
   Hugging Face and the winning `pico-t` GitHub Release asset (published by
   card [071b](071b-picot-quantization-and-vocab-benchmark.md) under immutable
   tag `picot-<base-rev>-<recipe-short-sha>-r1`, zero Hugging Face upload in
   R1) without waiting on product tasks (product task `071a` fetches both in
   `github.com/bajor/unpolar` via its own
   `tools/repo fetch-artifact --from-lock perf/bundled-models.lock.json`).
   (Task `078` computes real qualified `build.binary_sha256`, envelope values,
   `engine_load_increment_bytes`, and Mac `tuple_sha256`, then writes the
   final `pico-t-derivation-record.json` with `parent_tuple_sha256` and
   publishes the final `ios-decision` and `macos-decision` manifests under a
   new immutable release tag per [section 32.4](../../32-secure-training-model-delivery.md#324-signed-release-and-trust).)

## Verification and evidence

MODEL-05 and TOK-01 on the exact tuple, run directly by `decisions check` in
this repository. **[measured baseline, M-2026-11-24]** Expect 0.000e+00 on
identical pieces; measure and report the reduced Polish/English corpus
divergence achieved by the Polish+English balanced selection against the
earlier 0.320 (Polish) / 0.384 (English) global-rank baseline.

## Stop conditions

Do not present the corpus divergence as within tolerance, do not train anything
here, and do not fall back automatically to the global-rank `pico-t` or loosen
`071b`'s `<= 1.25x` Polish token-inflation / `<= 1.0%` byte-fallback gates. If no
deterministic sweep point passes EN+PL `33.7` fit, `MODEL-05` corpus divergence,
`<= 1.25x` Polish inflation, and `<= 1.0%` Polish byte-fallback simultaneously,
write the full sweep table (inflation, byte-fallback, `33.7` fit, and `MODEL-05`
divergence for every tested quota) and `STOP` for an owner decision before
advancing to `078` (matching `071b`'s stop condition). If the artifact misses
the required mobile floor (`iPad Air M3`, ADR-0065) budgets, stop: a distilled
student needs a product-owner decision.

## Acceptance

`pico-t` is reproducible from published weights with a derivation record, and both MODEL-05 numbers ship with it.
