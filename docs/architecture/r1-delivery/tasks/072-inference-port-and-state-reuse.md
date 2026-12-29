---
id: "072"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["070"]
status: Done
completed_at: 2026-12-27
completed_commit: "613a9b3c586af61c67d513c8b66eb16a7cbc8282"
completed_ref: "https://entire.com/gh/bajor/-/trails/262/changes/unpolar-inference/36"
---
# 072. Decide items through the engine and reuse the state

**[design choice]** One engine interface, one serial session per loaded model, and the item's state decoded once per item.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Release scope](../../25-roadmap.md#254-releases-after-bootstrap), [ADR-0034](../../adr/0034-inference-ships-in-r1.md) and [ADR-0037](../../adr/0037-inference-repository.md)
- [Filters at inference](../../30-inference-placement.md#305-filters-at-inference)
- [Shared design](../../30-inference-placement.md#302-shared-design)

## Deliver

1. Implement the `DecisionEngine` interface on `BasalRuntime`: load a prepared
   tuple within its envelope, expose a scoped prefix-session API
   (`withStateSession(stateText: String, maxStateTokens: Int, modelTuple: ModelTuple) { session in ... session.ask(question: PromptQuestion) -> FilterObservation }`
   without consumer `BoundedItem`/`SiteId` or fixed `language:` parameters;
   inside the session, format 2 resolves EN/PL per `(stateText, question)` and
   maintains the active prefix in `seq 0` under `n_seq_max = 2`, re-prefilling
   `seq 0` on each EN↔PL language transition — at most 1 prefill per contiguous
   language run; 1 prefill when all questions share a language)
   on one serial session (one load or one item at a time, one
   sequence per `llama_decode`, canonically chunking prefills over `n_batch` = 512)
   so the caller (`content-filtering` via `model-management`) can evaluate
   `FilterGate.covers` after each question and exit early on the first match
   without re-prefilling the item state and while keeping `DecisionKit`
   policy-free ([ADR-0066](../../adr/0066-three-ios-nine-macos-questions.md)),
   enforce `BUDGET-04` / `DEC-02` deterministic **once-per-item** state-token
   capping before `seq 0` prefill when dense Unicode exceeds `n_ctx` (so
   recurrent memory never needs a mid-filter partial rollback between questions),
   report the footprint, and unload.
2. Decode the template, system message and state once per item and continue each
   question from it by copying the sequence (`llama_memory_seq_cp`); fall back
   to decoding each prompt whole when a model does not support it.
3. Complete `decisions check` with the device checks that need the runtime
   (MODEL-05, DEC-01, TOK-01 and the host load increment), routing host-side
   `ios-decision` and `TOK-01` checks on headless CI through Metal-free
   `decisions-reference` (`GGML_METAL=OFF`), so that the product and the
   training repository can run it on any release.

## Verification and evidence

MODEL-05's state-reuse case: a reused state's probabilities are within 0.01 of the same prompt decoded from its first token. **[measured, M-2026-11-24]** 0.000e+00 on the Mac and 3.6e-03 on the floor iPad. A deterministic test counts one state decode per item across a multi-question domain filter (up to 3 questions on iOS/iPadOS, up to 9 on macOS), plus >512-token (`588` iOS / `>1,024` macOS) chunked prefill and dense-Unicode once-per-item cap tests across multi-question sessions.

## Stop conditions

Do not use a saved sequence state on iOS: **[measured]** its `24.0 MiB` (`25.2 MB`) buffer takes the floor iPad over the `124 MiB` cap ([ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)). Do not set `n_rs_seq`.

## Acceptance

One decoded state serves every filter of an item, the readout matches a whole decode within tolerance, and `decisions check` runs every device check that does not need the device lab.
