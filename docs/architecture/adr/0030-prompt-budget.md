---
type: ADR
status: Superseded
superseded_by: "0031"
---
# ADR-0030: Every Mac model ships with a prompt budget

**Superseded on 2026-11-14 by
[ADR-0031](0031-baked-classifier-no-prompt.md):** the rubric and questions
are baked into the model, so a request has no prompt. The budget stays, now as
a request budget. The text below is kept as the rejected approach. ADR-0031 was itself superseded on 2026-11-20 by
[ADR-0032](0032-basal-runtime-prompts.md): questions are asked at run time
and the request budget is removed.

## Context

The Mac model reads a formatted request: the post, the rubric prefix and one
question per category. Several requests run in one pass and share one context
of `n_ctx` slots (2,048 in the measured envelope). The envelope allowed 8
sequences of up to 512 tokens, which needs 4,096 slots. The 2026-11-14 review
also found that the 152 ms per item figure came from 8 x 128 tokens of
synthetic text, while a real request with six questions is estimated at 750 to
1,400 tokens. Prefill ran at about 730 to 840 tokens per second at every
measured shape, so request length, not sequence count, sets latency.

Each personal model has its own categories, so its prompt, and the room left
for the post, differ from every other model's.

## Decision

**[user requirement, 2026-11-14; design choice where marked]**

- Each Mac model release carries a prompt budget: post token limit, prompt
  overhead, request token limit, parallel sequences and measured pass latency.
  It is part of the model tuple hash and activates and rolls back with the
  model (the request-budget requirement, removed on 2026-11-20, [section 30.10](../30-inference-placement.md)).
- The item text is cut to its first tokens. Training, derivation scoring,
  inference and benchmarks use the same cut, so a model trains on the shape it
  runs on.
- The complete formatted request is tokenized and checked. A request over the
  limit is cut further or the item is left visible; nothing over the limit
  reaches the runtime.
- The budget is computed from the category list when the release is packaged.
  A list too long for the profile keeps its largest clusters, and the release
  record lists the rest **[design choice]**.
- No budget number is set before a measurement spike
  ([section 30.10.5](../30-inference-placement.md)).
  Until then values are null and release builds fail.
- Capture and extraction read at most a byte cap of each item, which also
  stores less of the user's text **[design choice]**.

Rejected: a global post limit for all models (ignores that categories change
the prompt); cutting only at capture (the stored text would depend on one
tokenizer); checking request length only in tests (a runtime path could still
send an over-long request); setting numbers from the earlier synthetic
measurement.

## Consequences

- A model with many categories gets a shorter post limit, fewer parallel
  sequences, or loses its smallest clusters. The app shows the categories the
  model detects (8.3).
- The tail of a long post is never seen by the model. Spam or promotion
  placed at the end of a long post can be missed **[assumption; unmeasured,
  and no quality evaluation by ADR-0029]**. Accepted, recorded in
  [section 18](../18-risks-and-unknowns.md).
- The Mac profile cannot ship until the spike has run on the floor Mac.
- Request length is the main latency control, so PERF-01 measures complete
  requests at the budget's limit.

## Verification

Specification: [section 30.10](../30-inference-placement.md).
Gates PROMPT-01 to PROMPT-03 in [section 20](../20-enforcement.md); PERF-01
and MODEL-03 extended there.
