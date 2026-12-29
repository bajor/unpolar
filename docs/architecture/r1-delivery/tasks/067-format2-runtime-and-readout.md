---
id: "067"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["069"]
status: Done
completed_at: 2026-12-27
completed_commit: "6b00a9b7dd4f9c7f47f30b8a7085965c9722988e"
completed_ref: "https://entire.com/gh/bajor/-/trails/249/changes/unpolar-inference/32"
---
# 067. Implement the format-2 runtime and its readout

**[design choice]** The runtime reproduces basal's contract and is verified against the engine, not trusted.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Release scope](../../25-roadmap.md#254-releases-after-bootstrap), [ADR-0034](../../adr/0034-inference-ships-in-r1.md) and [ADR-0037](../../adr/0037-inference-repository.md)
- [Shared design](../../30-inference-placement.md#302-shared-design)
- [DEC-01 in the gate catalog](../../20-enforcement.md#203-gate-catalog)
- [basal evaluation, section 3.4](../../research/2026-11-20-basal-on-apple-devices.md#3-can-the-basal-engine-run-on-the-devices)

## Deliver

1. Implement `BasalRuntime` in DecisionKit: the chat template and system
   message, the language rule, the zero-width-space neutralization of special
   tokens, the option codes and their single-token check at load, the float32
   readout of the code logits at the last position, the calibration temperatures,
   the `noul`, `choice` and `score` answers, canonical `<= n_batch` (512 tokens)
   prefill chunking (`llama_decode` fails above `n_batch`), and deterministic
   once-per-item state-token capping (`BUDGET-04` / `DEC-02`) to `maxStateTokens`
   (supplied to `withStateSession`, using `min_post_token_allowance` = `600`
   in standalone `contract/profiles.yaml` — i.e., `max_empty_state_prompt_tokens`
   = `424` on `ios-decision` and `1448` on `macos-decision`, preventing context
   overflow on 350-token Polish 5-answer filters) when dense
   Unicode exceeds `n_ctx`. Format-2
   rules are pure functions; the llama.cpp calls are an adapter.
2. Vendor the DEC-01 golden prompts from the pinned basal tag into
   `contract/basal-format2/` and add the
   special-token, Polish NFD and both-language cases.
3. Implement `decisions serve`, the macOS command that serves
   `GET /v1/models` and `POST /v1/systemone` on `127.0.0.1` for
   `basal-selfcheck` on the local Metal-capable Mac (using `069`'s read-only
   `fetch-model` stock `pico` fetch and pre-qualification feasibility envelope
   until `078` locks the measured `contract/profiles.yaml` envelope).

## Verification and evidence

DEC-01: the golden prompts match basal's own renderer exactly for each shipped model's files, and the unmodified `basal-selfcheck` at the pinned tag passes with its default gate against the shipped stock `pico` reference on the local Metal-capable Mac (`device-lab` CI enforcement activates in `078`/`078a` after `017b`). Calibration, answer assembly, and `<= n_batch` prefill chunking (>512-token fixtures: 588 tokens on iOS, >1,024 tokens on macOS) have unit tests against FORMAT2 sections 5 to 7.

## Stop conditions

A prompt that differs from basal's by one token fails the task. Do not adjust the golden files to match the implementation.

## Acceptance

`BasalRuntime` reproduces basal's prompts and answers on the floor Mac, proven by the golden prompts and by `basal-selfcheck`.
