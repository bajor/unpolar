---
id: "072-bdd"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: []
verifies: "072"
status: Merged
merged_into: "072"
---
# 072-bdd. Behavioral spec for 072: Engine decisions and state reuse

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `072` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `072`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
merged task [072](072-inference-port-and-state-reuse.md) decides an item's
filters on one serial session from one decoded state, matches a whole decode
within tolerance, and completes `decisions check`, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 072](072-inference-port-and-state-reuse.md) and the sources its Read
  first lists

## Behavior checks

Every behavioral check carries `@task-072`; B1 to B3 also carry
`@REQ-RUNTIME-PROMPTS`.

- **B1.** Given a tiny fixture model and an item asked one multi-question
  domain filter (up to 3 questions on iOS/iPadOS, up to 9 on macOS), when the
  `DecisionEngine` decides it, then it decodes the state once and asks each
  question in order until early exit or end of filter.
- **B2.** Given the same item, when each filter's probabilities from the
  reused state are compared with the same prompt decoded from its first
  token, then they differ by at most 0.01 (MODEL-05).
- **B3.** Given a fixture model that does not support copying a sequence,
  when the engine decides the item, then it decodes each prompt whole and
  still returns one decision per filter.
- **B4.** Given a second item, and a load, requested while an item is being
  decided, when the session runs, then each starts only after the current
  one ends, and each `llama_decode` holds one sequence.
- **B5.** Given a fixture release, when `decisions check` runs, then it runs
  MODEL-05, DEC-01, TOK-01 and the host load increment, and reports each.
- **B6.** Given a dense non-EN/PL Unicode post whose tokenized sequence exceeds
  `n_ctx`, when evaluated through `DecisionEngine` / `BasalRuntime`, then state
  tokens are deterministically capped within `BUDGET-04`/`DEC-02` without
  crashing `llama_decode`.
- **B7.** Given a diacritic-free post evaluated under both English and Polish
  enabled questions in one batch, when `withStateSession` runs lazily per
  contiguous resolved `(postDigest, language, modelTuple)` run in `seq 0` under
  `n_seq_max = 2`, then at most 1 state prefill occurs per contiguous language
  run (`2` prefills for `[EN, EN, PL, PL]`; `3` prefills for interleaved
  `[EN, PL, EN]` preserving question order) instead of one per question.

## Architecture checks

- **A1.** Given a prepared tuple whose settings fall outside its envelope,
  when the engine is asked to load it, then the load is refused (PERF-08).
- **A2.** Given a clean checkout of this repository's tag alone, when
  `decisions check` runs, then it runs every device check that needs no
  device lab, with no product or training checkout present
  ([ADR-0037](../../adr/0037-inference-repository.md)).
- **A3.** Given the iOS profile, when the engine decides an item with state
  reuse, then its runtime settings keep `n_rs_seq` at 0 (PERF-08), and a
  fake llama.cpp boundary receives no call that saves or restores a
  sequence state.

## Seeded deviations

On disposable branches:

- Decode the state once per filter instead of once per item: B1 fails.
- Put two sequences in one `llama_decode`: B4 fails.
- Leave TOK-01 out of `decisions check`: B5 fails.
- Disable deterministic token capping on dense non-EN/PL Unicode: B6 fails.
- Re-prefill the shared prefix on every question in a same-language or
  contiguous `[EN, EN, PL, PL]` batch instead of caching lazily per contiguous
  `(postDigest, language, modelTuple)` run: B7 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B7, A1 to A3 and the deviations above. The handoff records B2's comparison
on the floor devices as having no observation point yet, because the device
harness `bench/` is repaired only by task 078; 078-bdd B7 checks it on each
floor device.
