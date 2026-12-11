---
type: ADR
status: Proposed
amends: "0029 (criteria, thresholds, categories and cluster naming)"
amended_by: "0039 (site scope and the filter limit), 0042 (answer types, the scale rule and the answer limit), 0047 (decision 8: trained models are measured against their original), 0060 (decision 6: threshold help)"
---
# ADR-0033: Users write filters: a question, hiding answers and a threshold

**Amended on 2026-11-27 by [ADR-0039](0039-filters-attach-to-sites.md) and on 2026-11-29 by [ADR-0042](0042-site-filters-with-answer-choices.md):** filters belong to sites, at most 10 per site, and each filter is now one question with 2 to 5 answers the user edits, asked as one basal `choice` question; the answer types and the scale rule below are removed. The text below is kept as decided then.

**Amended on 2026-11-30 by [ADR-0047](0047-measured-training-and-premium-model-history.md):** decision 8 kept "no model is evaluated for quality or compared with another" from ADR-0029. Since 2026-11-30 the training pipeline measures each model it trains against its original and releases only a model it can show to be no worse, and it reports how the model compares with the user's earlier releases ([ADR-0048](0048-compare-with-earlier-releases.md)). "Try it" still scores nothing, and nobody annotates collected rows.

## Context

**Amended on 2026-12-07 by [ADR-0060](0060-summed-dim-probability-and-threshold-help.md):** the sum-and-threshold rule stays; each question's threshold control explains it through accessible help in the editor.

[ADR-0029](0029-llm-named-clusters-no-evaluation.md) let only the system
produce categories: stock pico had six built-in ones, a personal model's came
from LLM-named clusters of the user's marks, and an item was covered when a
category's probability was above one half. Nobody wrote criteria or set
thresholds. On 2026-11-20 the product owner asked for a screen where the
user writes the questions and categories the model is asked, together with
gates for what they do not want to see. Example: "Russian propaganda?" with
the answers yes, no and maybe; when the probability of yes is above the
user's threshold the post is not shown. The user may have up to N such
filters, every post is evaluated against each, and a post that hits any of
them is not shown.

basal answers exactly this shape: a question with typed answer options,
each returned with a calibrated probability
([research 2026-11-20](../research/2026-11-20-basal-on-apple-devices.md),
section 7).

## Decision

**[user requirement, 2026-11-20; design choice where marked]**

1. **A filter** is a question in the user's words, its answers, the answers
   that hide an item and a threshold. Answer types **[design choice]**:
   yes/no/maybe (default, basal `choice`), yes/no (`noul`), the user's own
   categories, 2 to 10 (`choice`), or a scale of levels (`score`).
2. **The filter gate.** A filter covers an item when the calibrated probability of
   its hiding answers is above its threshold. For a scale, the hiding answers
   are the levels at or above the one the user picks. The default threshold
   is 0.8, and the user chooses any value from 0.05 to 0.95 in steps of 0.05
   **[design choice]**.
3. **Any filter covers.** Every visible item on a site that is on is asked
   every active filter, in the user's order. The item is covered as soon as
   one filter gate fires, and the rest are still asked, so a later threshold
   change applies without inference. The app shows which filter covered an
   item, and it stays revealable (REQ-REVEAL-PRECEDENCE).
4. **At most N active.** `max_active_filters` is one value in
   `perf/budgets.yaml`, set by the decision-runtime spike so that the worst
   case meets the per-item latency budget on the floor iPhone. The design
   target is 10 **[design choice]**. More filters may be saved; only N can be
   on at once.
5. **The user starts with no filter.** The app offers example filters (the
   six former stock categories, written as questions) only as templates the
   user adds and edits; none is preset or active by default. A suggested
   filter from personal training (8.8) is active only after the user adds it.
6. **Writing a filter [design choice].** A guided editor: the question,
   the answer type, the answers that hide, the threshold, and "Try it": the
   app runs the filter on the user's own collected rows, on the device, and
   shows each row with its probability so the user can choose the
   threshold. No basal model writes text, so the app helps with templates
   and examples, not with generated wording. Limits checked while typing:
   question at most 300 characters and each answer at most 60. Every model
   that can be activated holds the longest allowed prompt (DEC-02), so a
   filter within the limits always fits.
7. **Thresholds use calibrated probabilities.** The runtime applies the
   model's calibration file (ADR-0032). A personal model carries its own
   file, refit by `basal-calibrate`, because fine-tuning changes how
   confident the model is.
8. **What stays from ADR-0029.** No model is evaluated for quality or
   compared with another; "Try it" shows answers on the user's own rows and
   scores nothing. Nobody annotates collected rows: minus and undo stay the
   only content feedback, and a minus never creates or edits a filter.
9. **Personal training matches clusters to filters [design choice].** The
   framework clusters the marked rows and asks the Mac model, over a sample
   of each cluster, which of the user's filters it fits, with "none of
   these" as an option. A cluster that fits a filter trains that filter's
   question; one that fits none becomes a suggested filter worded from the
   cluster's own phrases by another basal decision. The cluster-naming LLM
   is removed.
10. **Filters are sensitive user data.** They can reveal political opinions,
    so they are stored, synced and exported like captures
    (REQ-SENSITIVE-BY-DEFAULT), in the user's private configuration sync
    from R3, and an export preview shows the filters it sends.

Rejected:

- The fixed rule "yes above one half": it gives the user no control over
  how sure the model must be.
- Generating question wording with an LLM: basal models do not generate
  text, and the owner chose basal models only.
- Turning on example or suggested filters automatically: the authors or the
  system would impose a filter (REQ-AGENCY).
- `multi`, `act` and `tool` questions: `multi` is one yes/no prompt per
  label, which separate filters already give; the others need actions or
  costs that a filter does not have.
- Filters scoped to one site: not requested; every active filter applies on
  every site that is on. A later change can add it.
- Labeling a mark with a filter when the user presses minus: it is a manual
  annotation step, which section 2.0 excludes.

## Consequences

- Section 2 adds REQ-USER-FILTERS and changes REQ-SYSTEM-LABELING,
  REQ-PERSONAL-OPTIN, REQ-SENSITIVE-BY-DEFAULT and REQ-DATA-VISIBILITY. The
  sentence "nobody writes criteria or sets thresholds" no longer holds; the
  user writes and sets them, and nobody else does.
- `filter-settings` owns filter definitions and revisions;
  `content-filtering` applies the gates in its pure presentation policy;
  the inference cache keeps probabilities per question, so a threshold change
  needs no new inference.
- A vague or loaded question gives vague answers. The app says that results
  can be wrong (section 31.5); the user sees which filter covered an item and
  can change or delete it.
- A filter can be aimed at one political side; it changes only the user's own
  view (section 2.0).
- Personal training needs the user's filters, so an export carries them, and
  its preview shows them.

## Verification

Gates FILTER-01, CAT-01, PAIR-01, PRIV-03 and SMK-01 journeys in
[section 20](../20-enforcement.md). Contracts `FilterDefinition`,
`FilterTransition` and `EvaluatePresentation` in
[section 7](../07-module-catalog-contracts.md).
