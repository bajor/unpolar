---
type: ADR
status: Superseded
superseded_by: "0032"
supersedes: "0030; the Jev-type inference contract of section 30.4 (2026-11-11); the Swift prompt port in ADR-0022"
---
# ADR-0031: Bake the task into the Mac model; send only the post

**Superseded on 2026-11-20 by [ADR-0032](0032-basal-runtime-prompts.md):**
the model is asked the user's own filters at run time in basal's prompt
format 2 ([ADR-0033](0033-user-filters-with-gates.md)), so no question,
adapter or category head is baked into it, the post is not cut to a
performance budget, and the request budget and its gates are removed. The
text below is kept as the rejected approach; links to the sections it
specified now lead to the current views, which replace them.

## Context

[ADR-0030](0030-prompt-budget.md) shipped each Mac model with a prompt budget,
because a request held the post, a rubric prefix and one question per category
(basal's prompt format 2, FORMAT2). That request was estimated at 750 to 1,400
tokens for six categories **[estimate]**, with about 105 tokens per question
**[unmeasured]**, and it differed for every personal model. The shared context
holds 2,048 slots, so 8 parallel sequences get 256 tokens each, and 8 such
requests did not fit. Prefill ran at about 730 to 840 tokens per second at
every measured shape, so request length, not sequence count, sets latency.

On 2026-11-14 the product owner asked whether the task can be trained into
the model, so that it has one purpose and needs no prompt, and to refactor
everything to it if it works.

Evidence **[verified, sources read 2026-11-14]**:

- A fixed prompt can be moved into the weights by distillation, after which
  the model runs without it; with long fixed prompts this saved up to 280
  times the inference FLOPs ([Choi et al. 2022](https://arxiv.org/abs/2206.11349);
  [ACL 2023 Findings version](https://preview.aclanthology.org/setup/2023.findings-acl.533)).
- Context distillation internalizes instructions and examples into the
  parameters ([Snell, Klein and Zhong 2022](https://arxiv.org/abs/2209.15189)).
- A causal LLM fine-tuned with a classification head on its last-token
  representation outperformed the instruction-tuned approach in F1 in
  version 1, and matched fine-tuned BERT baselines with 10 to 30 times fewer
  trainable parameters in version 3; instruction tuning was brittle to
  prompt phrasing ([Yousefiramandi and Cooney](https://arxiv.org/abs/2512.12677v1)).
  The same head design on LLaMA-2 is [LS-LLaMA](https://arxiv.org/abs/2310.01208).
- llama.cpp returns pooled embeddings for any model, including last-token
  pooling ([PR #7477](https://cdn04132025.gitlink.org.cn/replica/llama.cpp/commit/80ea089d771f0c2d97afa8bead80ded412f600d7),
  read on a mirror of the commit).

## Decision

**[user requirement, 2026-11-14; design choice where marked]**

- **No prompt ships.** A request is the model's fixed wrapper tokens and the
  post cut to its first tokens. It holds no rubric, question, category text
  or instruction
  ([section 30.10](../30-inference-placement.md)).
- **Readout: a category head on the last token [design choice].** llama.cpp
  returns the hidden state at the request's last token (pooling `last`); the
  app multiplies it by the model's category head, a matrix of categories
  times hidden size shipped in the release and computed with Accelerate. One
  pass gives one probability per category. Nothing is generated.
- **Training by kind.** Personal and dataset-tuned models: a LoRA adapter and
  the head, trained on request-shaped inputs and their yes and no examples.
  Stock: one project run scores the unlabeled corpus with stock pico and the
  FORMAT2 prompt as a training-time teacher, then trains an adapter and a
  six-output head that reproduce those probabilities from the post alone. No
  labels. FORMAT2 never ships.
- **The budget stays, as a request budget.** Post token limit, wrapper
  tokens, request token limit, parallel sequences and measured pass latency,
  part of the model tuple hash and swapped with the model
  (the request-budget requirement, removed on 2026-11-20). No number is set before the measurement spike
  ([30.10.5](../30-inference-placement.md)).
- **Store one bounded prefix.** **[design choice, amended 2026-11-17]** The
  [capture window](../09-data-architecture.md#capture-window) is independent of
  model choice, so R1 collection works before inference exists.
- **Page text cannot forge control tokens.** Posts are tokenized with
  special-token parsing off; this replaces the FORMAT2 escaping.
- **iOS** is unchanged: the encoder already reads only the post. Derivation
  scores the corpus with the baked Mac model.

Rejected:

- Shipping the prompt (ADR-0030): every request repeats the rubric and every
  question, and the post gets the leftover room.
- Caching the rubric prefix: it removes the rubric from the cost but not the
  question tokens, and whether the unified cache shares it is unmeasured.
- One answer slot per category read from option-code logits: the request
  still grows by one token per category, and reading logits at several
  positions per sequence in one pass is unmeasured for pico on llama.cpp. The
  head has published evidence and needs only last-token pooling.

## Consequences

- A request no longer depends on the number of categories: the overhead is
  the wrapper, and every other token is the post. A category costs one head
  row at inference, so the number of categories is not limited. Non-post
  tokens must stay under half of every request. The per-category accounting
  is in [section 30.10.2](../30-inference-placement.md).
- Derivation scoring reads only the post: about 4.2 hours for 100,000 items
  of 128 tokens instead of 25 to 46 hours **[computed from the measured 840
  tokens/s]**. The stock bake's teacher pass still costs 25 to 46 hours, once
  per stock release.
- Page text no longer sits next to instructions at inference, which removes
  prompt injection from the app's attack surface. The Swift FORMAT2 port is
  dropped; only the Python bake step uses FORMAT2.
- The Mac "stock" model is stock pico plus a project-made adapter and head,
  so it is not literally "stock basal without additional unpolar fine-tuning"
  (section 2.0). The owner confirms or reverses this
  ([section 18](../18-risks-and-unknowns.md)).
- How closely the baked stock model reproduces the prompted teacher cannot be
  checked, because ADR-0029 forbids comparing models. Accepted risk unless
  the owner allows a one-time, non-gating check.
- A user's Mac model must meet the baked contract; a model that needs a
  prompt is not importable until training bakes its task in. The framework
  starts from pico, a Jev-type model, so the base stays the same.
- The stored text is the cut text, so later training sees at most what each
  model saw, and less of a user's text is stored.
- **[assumption]** llama.cpp `b12110` serves last-token pooling for pico with
  a LoRA adapter, and embeddings mode costs no more than the measured logits
  pass. Both are measured in the spike before any number is set.

## Verification

Specification: [section 30.10](../30-inference-placement.md).
Gates BUDGET-01 to BUDGET-04 in [section 20](../20-enforcement.md); MODEL-03
rejects a Mac model whose head, template and category list disagree;
MODEL-05 checks that the native head reproduces the framework's head outputs
on fixtures.
