---
id: "071"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["072", "026c"]
owner_gate: true
status: Planned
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
   [ADR-0055](../../adr/0055-inference-only-until-dss-2027.md) and defined in
   [section 8.10](../../08-ml-architecture.md#810-one-training-derived-ios-model)):
   keep all 256 byte tokens, 33 control tokens, 255 format-2 codes, Polish-diacritic
   tokens (`ąćęłńóśźżĄĆĘŁŃÓŚŹŻ`) restricted to tokens whose letters belong
   strictly to the EN/PL alphabet ([ADR-0053](../../adr/0053-english-and-polish-filters.md),
   bounded by an explicit deterministic quota sweep — e.g. `4k/6k/8k/10k`
   verified simultaneously against EN+PL `33.7` token fit and `MODEL-05` corpus
   divergence — so foreign `ó` tokens from Spanish/Vietnamese do not crowd out
   Polish/English ASCII subwords) plus parent BPE merge closure,
   and fill the remaining budget up to 40,000 tokens in merge-rank order with
   ASCII/Latin English subwords and parent merges (`<= 572 MiB` cap, [ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md), zero
   external corpus needed under `LIC-01`), slice Q8_0 embedding rows, and write
   the trimmed tokenizer, and derivation record for `pico-t` (card [071b](071b-picot-quantization-and-vocab-benchmark.md)
   then benchmarks `pico-t` `Q8_0`/`Q5_K_M`/`Q4_K_M` against macOS `basal-omni-pico` `Q8_0`
   on the PL/EN golden set; PyTorch/CPU FP32
   reference fixture generation for `O07` non-BLAS validation stays deferred to
   post-R1 `O07` / `unpolar-training`, keeping PyTorch/safetensors out of R1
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
   (The measured global-rank `pico-t` stays the documented fallback if balanced
   trim degrades corpus divergence.)
3. Report two MODEL-05 numbers with the artifact: the difference on identical
   token pieces, which must be within tolerance, and the divergence over the
   fixture corpus as each model tokenizes it, which is measured here first and
   used to set and record the owner's corpus divergence acceptance threshold
   (never pre-guessed in `026c` before measurement evidence).
4. Publish `pico-t`, its pre-qualification derivation record, its trimmed tokenizer, and the canonical calibration file
   (`calibration_path: CALIBRATION.gguf.json` from `Remek/basal-omni-pico-GGUF`
   `f13a8cd5`, alongside upstream `basal.json`, `chat_template.jinja`, and
   `CALIBRATION.json` from `Remek/basal-omni-pico` `f5984597`) as a GitHub
   Release asset (`<= 2 GB`) in `github.com/bajor/unpolar-inference`
   under the immutable asset tag `picot-<base-rev>-<recipe-short-sha>-r1`
   (using disjoint asset names `pico-t-Q8_0.gguf`, `pico-t-tokenizer.json`,
   and `pico-t-derivation-record.prequal.json` whose `parent_base_sha256`
   records `basal_base_sha256` + stock basal digests before `078` finalizes
   Mac `tuple_sha256`, [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md),
   owner decision 2026-12-10: no Hugging Face upload in R1 because R1 has no
   project-trained models), and extend `069`'s `fetch-model` helper in
   `github.com/bajor/unpolar-inference` so tasks `078`/`078a` fetch digest-pinned
   stock `pico` read-only from upstream Hugging Face and `pico-t` from
   `github.com/bajor/unpolar-inference` without waiting on product
   tasks (product task `071a` fetches both in `github.com/bajor/unpolar` via its own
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

Do not present the corpus divergence as within tolerance, and do not train anything here. If the artifact misses the required mobile floor (`iPad Air M3`, ADR-0065) budgets, stop: a distilled student needs a product-owner decision.

## Acceptance

`pico-t` is reproducible from published weights with a derivation record, and both MODEL-05 numbers ship with it.
