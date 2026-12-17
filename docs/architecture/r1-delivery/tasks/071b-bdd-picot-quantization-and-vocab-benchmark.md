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

- **B1.** Given deterministic synthetic PL/EN golden records matching
  `picot-benchmark-golden.schema.json`, when `decisions benchmark-quant` runs
  twice with identical inputs, then exported JSON and Markdown tables are
  byte-identical and include 10-bin ECE, `delta_ece`, Brier score,
  `FilterGate.covers` flip rate at `0.5`/`0.7`/`0.85`, `p95_abs_prob_drift`,
  `pl_token_inflation_ratio`, and `pl_byte_fallback_rate`.
- **B2.** Given a variant whose `flip_rate_0_7 > 0.02`, `delta_ece > 0.02`,
  `pl_token_inflation_ratio > 1.15`, or `pl_byte_fallback_rate > 0.05` (each
  tested independently), when gate evaluation runs, then `gates_passed` is
  `false` and the CLI exits non-zero naming the breached gate.
- **B3.** Given Polish samples containing diacritics (`ąćęłńóśźż`) tokenized by
  both full `pico` and `pico-t` tokenizers, when token metrics run, then token
  inflation equals `sum(pico_t_tokens) / sum(pico_tokens)` and UTF-8
  byte-fallback rate counts byte-level fallback tokens over total Polish tokens.
- **B4.** Given a probability vector where `sum(hiding) == 0.7`, when
  `FilterGate.covers` flip rate is evaluated at `0.7`, then strict `>`
  semantics match section 7 (`0.7` does not cover; `0.7001` covers).

## Architecture checks

- **A1.** Metric calculation types stay pure (`PURE-01`), zero `llama.cpp` types
  leak into `DecisionContract`, and zero training code enters `DecisionKit`
  (`ADR-0055`).
- **A2.** `bench/README.md` documents the `bench/fixtures/picot-golden-pl-en.jsonl`
  drop-in path for the real 200–300 post PL+EN set, and no model weights enter
  git (`HYG-01`).

## Seeded deviations

- Raise `max_flip_rate_at_0_7` from `0.02` to `0.03`: **B2** fails.
- Use `>=` instead of strict `>` in `FilterGate.covers`: **B4** fails.

## Acceptance

All `B1`–`B4`, `A1`–`A2`, and seeded deviations pass under `make check`.
