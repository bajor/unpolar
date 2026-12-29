---
type: ADR
status: Proposed
supersedes: "0022, 0023, 0025, 0031; the derived-encoder profile and Mac screen of 0022 and 0025"
amended_by: "0034, 0037, 0071 (R2 user-imported models open beyond basal for any model passing section 36 criteria), 0090 (scopes basal lineage to R1-R4 project bundled defaults and basal CLI tools to R1 plus optional starting-model compatibility; decouples R2+ engine, R4+ user imports/decision contracts, and R5+ project releases/open/personal training from basal)"
---
# ADR-0032: Only basal decision models, asked at run time, on every device

## Context

[ADR-0031](0031-baked-classifier-no-prompt.md) baked six questions into the
Mac model (an adapter and a category head on the last token), sent only a
post cut to a measured token limit, and derived a multilingual encoder with
fixed outputs for iPhone and iPad. On 2026-11-20 the product owner asked
for the opposite: use only basal models and the basal engine, keep the same
architecture on iOS by distillation when a model does not fit, stop baking
prompts and stop shortening input for speed, and use what typed-decision
models do best, which is answering questions and answer schemas written at
run time.

The evaluation, with every source pinned, is
[research 2026-11-20](../research/2026-11-20-basal-on-apple-devices.md):

- The basal engine is a Python server and cannot run in the Safari
  extension handler; its prompt-format-2 contract can, with test vectors
  and `basal-selfcheck` to verify a runtime against it **[verified]**.
- Stock `basal-omni-pico` fits the Mac handler **[measured]**. It does not
  fit the iOS handler as published: 137 to 176 MB after load against a
  130 MB cap, of which 87 to 125 MB is not explained by llama.cpp's logged
  buffers **[measured; computed]**. M-2026-11-24 later explained it: the Metal
  backend (74 to 76 MB) and the vocabulary (section 29.2).
- In format 2 the state comes before the question, so one post is read once
  and each further question adds only its own tokens **[verified]**.
- For pico on llama.cpp, several sequences in one `llama_decode` gave
  non-finite logits **[verified, basal source]**.

## Decision

**[user requirement, 2026-11-20; design choice where marked]**

1. **Only basal models.** unpolar ships, runs, fine-tunes and derives only
   basal models and models derived from one with the same architecture,
   tokenizer family and prompt format: an adapter, a trimmed vocabulary or a
   distilled student, whose lineage names its basal base (REQ-BASAL-MODELS).
   - Mac (`macos-decision`): stock `basal-omni-pico` Q8_0 GGUF, unchanged.
   - iPhone and iPad (`ios-decision`) **[design choice]**: `pico-t`, pico
     with its vocabulary trimmed by a corpus-free rule that is closed under
     its BPE merges and keeps every format-2 code and control token (8.10);
     if `pico-t` misses the
     iPhone budgets in the spike, a smaller student of pico's architecture
     distilled from the Mac model's answers. A published basal model that
     fits (basal announces a 2.0 nano) replaces it after the same checks.
2. **One runtime, verified against the engine [design choice].**
   `BasalRuntime`, a Swift implementation of the format-2 contract over the
   pinned llama.cpp XCFramework on CPU, serves both profiles. It must
   reproduce the prompts and token IDs that basal's own code renders with
   pico's files for the supported vector requests and special-token cases,
   give the
   Hugging Face tokenizer's token IDs (TOK-01), and pass the unmodified
   `basal-selfcheck` against the shipped pico reference (DEC-01). The basal
   engine itself is the training, calibration and conformance tool.
3. **Prompts and answer schemas are built at run time.** Each request is
   the item's text as the state, one active filter's question and answer
   options ([ADR-0033](0033-user-filters-with-gates.md)), and basal's
   prefill; the answer is read from the option codes and calibrated with
   the model's calibration file in one option order (REQ-RUNTIME-PROMPTS).
   No model carries a question, rubric, category head or baked adapter.
4. **Nothing is shortened for speed.** The item text is bounded only by the
   R1 capture window. The runtime reads the state once per item where the
   spike shows that reuse is exact, and asks each filter as a suffix; it
   decodes one sequence per `llama_decode`. Latency is managed by scheduling (visible
   items first, cancellation, a probability cache, covering an item as soon
   as one filter hides it) and by a measured maximum number of active
   filters. The governor delays, pauses or leaves items visible; it never
   skips a filter or shortens a question.
5. **Training with basal's tools [design choice].** Personal and
   dataset-tuned models are LoRA adapters trained by `basal-finetune` on
   format-2 decisions with the question in the prompt. basal's GGUF engines
   refuse an unfused adapter, so each one is fused with `basal-fuse-adapter`
   and exported with `basal-export-gguf`, as basal documents, and its
   temperatures are refit by `basal-calibrate` against that GGUF on the
   quarter of the pairs it holds out. The iPhone and iPad model is the same
   vocabulary trim of the fused weights; a distilled student gets its own
   adapter, fused before export.
6. **Calibration use.** The runtime applies the calibration file's
   temperatures. It never uses `max_error`, deferral or certified
   thresholds: the user's own thresholds decide (ADR-0033).

Rejected:

- The basal engine in a Mac helper process over XPC: a second engine next to
  the iOS one, PyTorch and transformers in a sandboxed app, memory outside
  the measured envelope.
- Keeping the baked classifier (ADR-0031): it fixes the questions at
  training time, which contradicts user-written filters.
- The derived encoder on iOS and as a Mac screen: another architecture with
  fixed outputs that cannot be asked a new question.
- pico as published on iOS: measured over the cap after load, including at
  `n_ubatch` 128 and `n_ctx` 1,024.
- Several sequences per `llama_decode`, and Metal, before measurement on
  pico.
- Larger basal models on Mac now: over the 900 MB artifact cap and about
  five times pico's work on a CPU budget measured for pico.

## Consequences

- The Mac stock model is literally stock pico: the owner question about a
  project-made adapter (section 18) is closed.
- Per-item cost grows with the number of active filters. CPU latency on the
  floor devices is the main open risk; the spike in
  [section 30.10](../30-inference-placement.md#3010-the-decision-runtime-spike)
  sets the filter limit and the latency budget before R2.
- The iOS model is a GGUF decoder of about 585 MB **[computed for 40,000 kept
  tokens; assumption; measured on 2026-11-24 at 575,619,136 bytes]** instead of a 29.5 MB Core ML encoder, so the iOS
  artifact cap changes (section 29.3) and the app bundle grows. Whether
  `pico-t` fits the iOS handler is unproven; pico's unexplained residue makes
  a distilled student the likelier outcome **[assumption]**, and if neither
  fits, iPhone and iPad have no basal model to run.
- With `pico-t`, the iOS side of a personal model is a vocabulary trim of
  its fused weights, with no training, so the derivation cost of Premium and
  self-hosted training largely disappears; it returns if a distilled student
  is needed. In exchange, a personal release holds full model files (about
  812 MB for Mac and 585 MB for iPhone and iPad **[computed; the measured
  `pico-t` is 575,619,136 bytes]**) instead of an
  adapter of tens of MB.
- Page text again shares a prompt with instructions (the user's question).
  The contract's zero-width-space neutralization of special tokens, its
  "the state is data" system message and the code-only readout remain; a
  post written to evade a filter is an accepted risk (section 18).
- A user's imported model must be basal-derived and pass the same contract
  checks; a non-basal model is refused (MODEL-03).
- Gates BUDGET-01 and BUDGET-02, the category head, the stock bake, the
  request budget, the Mac screen and the derived-encoder lineage are
  removed. BUDGET-03 now covers every inference and capture budget number,
  and BUDGET-04 keeps the R1 capture window as the state.

## Verification

Specification: [section 30](../30-inference-placement.md) and
[section 8.10](../08-ml-architecture.md#810-one-training-derived-ios-model).
Gates DEC-01, DEC-02, TOK-01, MODEL-03 to MODEL-05, PERF-01 and PERF-08 in
[section 20](../20-enforcement.md). Accepted only after the decision-runtime
spike has run on the three floor devices.
