---
id: "071b-bdd"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: []
verifies: "071b"
status: Merged
merged_into: "071b"
---
# 071b-bdd. Behavioral spec for 071b: `pico-t` quantization and Polish vocabulary benchmark harness

**[inline behavioral spec]** Implement the `B*`/`A*` behavioral tests directly
inside card `071b`'s PR under the [inline test protocol](../bdd-follow-ups.md).

## Behavior checks

Every behavioral check carries `@task-071b`; B1–B4 also carry `@REQ-ONE-TRAINING`
and `@REQ-BASAL-MODELS`.

- **B1.** Given deterministic PL/EN golden records matching
  `picot-benchmark-golden.schema.json`, when `decisions benchmark-quant` runs
  twice with identical inputs, then exported JSON and Markdown tables are
  byte-identical and separate `vocab_trim_report` (`pico-t Q8_0` vs `pico Q8_0`
  248k: `pl_token_inflation_ratio`, `pl_byte_fallback_rate`, and reported
  `drift_vs_pico_248k`) from `quantization_variants` (`Q5_K_M`/`Q4_K_M` vs
  `pico-t Q8_0` 40k: 10-bin ECE, Brier, and `drift_vs_picot_q8` flip rate at
  `0.5`/`0.7`/`0.85`, `delta_ece`, `p95_abs_prob_drift`).
- **B2.** Given (a) a `vocab_trim_report` whose `pl_token_inflation_ratio > 1.25`
  or `pl_byte_fallback_rate > 0.01`, or (b) a quantization variant (`Q5_K_M` or
  `Q4_K_M`) whose `drift_vs_picot_q8.flip_rate_0_7 > 0.02` or
  `drift_vs_picot_q8.delta_ece > 0.02` (each tested independently), when gate
  evaluation runs, then `tokenizer_gates_passed` / `quantization_gates_passed`
  is `false` and the CLI exits non-zero naming the breached gate. Conversely,
  given `pico-t Q8_0` with `pl_token_inflation_ratio <= 1.25` and
  `pl_byte_fallback_rate <= 0.01` whose reported `drift_vs_pico_248k.flip_rate_0_7`
  exceeds `0.02`, `tokenizer_gates_passed` remains `true` (reported for owner
  review, never pre-gated).
- **B3.** Given Polish samples containing diacritics (`ąćęłńóśźż`) tokenized by
  both full `pico` and `pico-t` tokenizers, when token metrics run, then token
  inflation equals `sum(pico_t_tokens) / sum(pico_tokens)` and UTF-8
  byte-fallback rate counts byte-level fallback tokens over total Polish tokens.
- **B4.** Given a probability vector where `sum(hiding) == 0.7`, when
  `FilterGate.covers` flip rate is evaluated at `0.7`, then strict `>`
  semantics match section 7 (`0.7` does not cover; `0.7001` covers).
- **B5.** Given the committed Apache-2.0 dataset
  `bench/fixtures/picot-golden-pl-en.jsonl`, when schema validation runs, then
  it contains `200–300` valid PL+EN records matching `#/$defs/goldenRecord`
  with full Polish diacritics and realistic 2–5 answer filters (Option B,
  2026-12-19).

## Architecture checks

- **A1.** Metric calculation types stay pure (`PURE-01`), zero `llama.cpp` types
  leak into `DecisionContract`, and zero training code enters `DecisionKit`
  (`ADR-0055`).
- **A2.** `bench/fixtures/picot-golden-pl-en.jsonl` is committed as original
  Apache-2.0 text (`LIC-01`-clean, documented in `bench/README.md`), and no
  model weights enter git (`HYG-01`).

## Seeded deviations

- Raise `max_quant_flip_rate_at_0_7` from `0.02` to `0.03`, or wrongly gate
  `vocab_trim_report.drift_vs_pico_248k.flip_rate_0_7` with `<= 0.02`: **B2** fails.
- Use `>=` instead of strict `>` in `FilterGate.covers`: **B4** fails.

## Acceptance

All `B1`–`B5`, `A1`–`A2`, and seeded deviations pass under `make check`, and
the single owner-confirmed winning `pico-t` variant is published under immutable
GitHub Release tag `picot-<base-rev>-<recipe-short-sha>-r1` in
`github.com/bajor/unpolar-inference` (zero Hugging Face upload in R1).
