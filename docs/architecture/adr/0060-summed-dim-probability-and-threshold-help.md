---
type: ADR
status: Proposed
amends: "0033 (decision 6, threshold help), 0042 (per-question hiding-set validation) and 0045 (decision 8, validation of every Mac question)"
amended_by: "0064 (R1 stock pico-t help says answer probabilities from the model, without claiming refit calibration)"
---
# ADR-0060: Sum the dim answers and explain the threshold in the editor

## Context

**[user requirement, 2026-12-07]** The owner considered deciding by the
highest-confidence answer, then chose to keep the previous rule: sum the
probabilities of the answers switched to dim, and compare the sum with a
threshold the user sets while defining the filter. An information button
beside that control explains the rule. Every question must have at least
one dim answer and one non-dim answer.

**[verified, document inspection]** The sum and threshold already belong to
`FilterGate.covers` in [section 7](../07-module-catalog-contracts.md#common-contract-vocabulary).
[ADR-0042](0042-site-filters-with-answer-choices.md) already requires a
non-empty proper hiding subset, and [card 074](../r1-delivery/tasks/074-filter-editor-and-try-it.md)
already has dim switches and a threshold control. The missing parts are
the threshold's explanation and explicit validation of every question in a
multi-question Mac filter.

## Decision

**[user requirement, 2026-12-07; design choice where marked]**

1. **Keep the sum, not the winning answer.** The cover rule stays in
   `FilterGate.covers` (section 7). The runtime still returns the complete
   calibrated answer distribution. There is no highest-answer shortcut.
   Each question has its own hiding set and threshold; the Mac's questions
   are not pooled. Any asked question whose gate fires covers the item, as
   [ADR-0045](0045-one-filter-per-domain.md) already specifies.
2. **Explain the threshold where it is set.** Every question's threshold
   control has an information button, an `i` in a circle, available by hover
   or keyboard focus on the Mac and by tap on iPhone and iPad. VoiceOver
   exposes its name and explanation. **[design choice, amended by ADR-0064]** The help says that
   the confidence scores are answer probabilities from the model (without
   claiming refit calibration for R1 stock `pico-t`),
   that only answers with dim switched on are added, and that an item dims
   only when their sum is strictly greater than the threshold. It says that
   a higher threshold requires a larger sum and dims fewer or the same
   items for unchanged answers, and that confidence is not proof of truth.
   Existing threshold bounds, step and default stay unchanged (section 7
   and [budget example](../specs/budgets.example.yaml)).
3. **Validate each question, not the filter in aggregate.** Its hiding
   `AnswerId`s must be a non-empty proper subset of its own answers.
   `FilterDefinition` owns this construction check. All add, edit, replace,
   suggestion and Mac question commands use it. The editor may hold an
   invalid draft so the user can move dim from one answer to another, but
   saving any invalid question rejects the whole filter revision, names the
   question and rule, and changes no saved state.

**Illustrative help example [design choice, hypothetical probabilities]:**
three answers have scores 0.50, 0.25 and 0.25. The first two have dim on,
so their sum is 0.75. With a threshold of 0.70 the item dims; with a
threshold of 0.75 it does not. No individual dim answer has to exceed the
threshold. The UI localizes the explanation in English and Polish.

Rejected:

- **Only the highest-confidence answer decides.** The owner withdrew this
  option. It ignores the combined probability of several answers the user
  selected for the same action.
- **A fixed or hidden threshold.** The user explicitly wants to set it in
  the filter editor and understand its effect there.
- **One dim/non-dim check for the whole Mac filter.** A valid first
  question would let an invalid second or third question be saved.

## Consequences

- No model, runtime, cache key, threshold limit or release scope changes.
  Changing the threshold or dim switches still reuses cached probabilities.
- The sum is meaningful for the mutually exclusive answers of one `choice`
  question, not as a sum of confidence scores from unrelated questions.
  Its usefulness on real posts remains **[assumption, unmeasured]**; reveal
  and "Try it" remain available, and confidence is not factual accuracy.
- The editor has one construction rule, not a second UI implementation of
  the hiding-set validation. No product code is added in this repository.

## Verification

FILTER-01 in [section 20](../20-enforcement.md#203-gate-catalog) binds the
construction and sum rule to `make check`, and its SMK-01 editor journeys
to the Buildkite step. Cards [073](../r1-delivery/tasks/073-filters-and-filter-gates.md)
and [074](../r1-delivery/tasks/074-filter-editor-and-try-it.md), with their
follow-ups, specify the cases. Acceptance requires the combined-score and
equality cases, accessible threshold help in both languages, zero new
inference after changing the threshold, and rejection of an empty or full
hiding set in each Mac question without a partial save.
