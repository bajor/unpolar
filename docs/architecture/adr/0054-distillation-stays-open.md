---
type: ADR
status: Proposed
amends: "section 33.3 (the distilled student as a fallback that needs a Polish corpus)"
---
# ADR-0054: Distillation stays open, including from larger open models

## Context

The iPhone and iPad model is `pico-t`, the Mac model's weights with a
trimmed vocabulary. If it misses the iOS budgets, section 8.10 names a
fallback: a smaller student of pico's architecture, distilled from the Mac
model's answers
([section 8.10](../08-ml-architecture.md#810-one-training-derived-ios-model)).
Section 33.3 says that student "needs a Polish corpus that does not exist",
and section 18 explains why: no approved Polish corpus exists, and basal
models cannot write a synthetic one because they do not write text
([section 18](../18-risks-and-unknowns.md)). The R1 deep dive of 2026-12-03
listed the student among the rejected alternatives.

**[user requirement, 2026-12-05]** The owner does not reject distillation,
and asked to consider distilling from larger open-source models.

## Decision

1. **Distillation is not rejected [design choice].** It stays the iOS
   fallback of section 8.10, and it becomes an R2 study, because it is a
   training step and REL-01 keeps training out of R1
   ([ADR-0049](0049-training-ships-in-r2.md)).
2. **The study covers larger open models in two roles.** As a teacher whose
   answers the student learns, and as a writer of a synthetic English and
   Polish corpus, which would remove the corpus blocker of section 18. A model
   enters either role only through the commercial-use register
   ([section 14](../14-licensing-strategy.md#commercial-use-register)), with
   a license that allows using its outputs to train another model, as
   published and without anybody's approval.
3. **The student stays a basal model.** It keeps pico's architecture,
   tokenizer family and prompt format, and its lineage names its basal base
   (REQ-BASAL-MODELS). A teacher is an input to its training, not a model the
   app runs.
4. **A teacher other than the Mac model is the owner's decision.** Today the
   iOS model is derived from the Mac model, so both answer from one training
   (REQ-ONE-TRAINING). A larger teacher can make the iOS model answer
   differently from the Mac model, so the study reports that difference, and
   REQ-ONE-TRAINING changes only when the owner decides on its result.

## Consequences

- Section 33.3 and the section 18 row on Polish text name this record; the
  roadmap's fallback wording stays, because the student still waits for an
  owner decision before it is built.
- No license register entry, corpus or teacher is approved by this record;
  each one is classified when the study names it.

## Alternatives

- **Reject the student and keep `pico-t` only.** Leaves iOS with no route
  when `pico-t` misses a budget, other than shipping collection without
  inference ([ADR-0034](0034-inference-ships-in-r1.md)).
- **Distill only from the Mac model.** Keeps one training, but stays blocked
  on a Polish corpus that no approved source provides.
