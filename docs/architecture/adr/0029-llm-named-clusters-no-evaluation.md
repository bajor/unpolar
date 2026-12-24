---
type: ADR
status: Partly superseded
supersedes: "0018"
amended_by: "0033, 0034, 0047, 0081 (no clusters of a user's marks or suggested filters)"
---
# ADR-0029: Categories from LLM-named clusters; no model evaluation

**Changed on 2026-11-20 by [ADR-0033](0033-user-filters-with-gates.md):**
users write filters (a question, the answers that hide an item and a
threshold), so "nobody writes criteria or sets thresholds", the six stock
categories and the yes-above-one-half rule below are replaced. Clusters are
matched to the user's filters or offered as suggested filters by basal
decisions instead of being named by an LLM, and a personal adapter refits
its calibration ([ADR-0032](0032-basal-runtime-prompts.md)). No quality
evaluation, no model comparison and no annotation of collected rows stand.

**Changed on 2026-11-30 by [ADR-0047](0047-measured-training-and-premium-model-history.md):**
the owner reversed "no evaluation of a new model" for the models the pipeline
trains. Each is measured against the starting model it was trained from, and
is released only when the measurement shows it is no worse. "No quality evaluation" in the
Decision below, the clause "no quality gate" of the derivation record and
the consequence "a model can be wrong in ways nobody measures" are replaced
for trained models. What stands: nobody labels data, no benchmark steward,
annotator or human-labeled holdout exists, no release depends on a
comparison with the model a device runs, and the stock models are not
measured. Since [ADR-0048](0048-compare-with-earlier-releases.md) the
pipeline also compares a new model with the user's earlier releases, one of
which may be the model a device runs, and reports the result; that
comparison decides nothing.

## Context

Section 8 required an independent benchmark steward, three annotators per
language, a frozen human-labeled holdout, approved thresholds and fitted
calibration before any model release. Users wrote and confirmed filter
criteria, and a labeler labeled each collected item against them. Premium
offered a model only when it measured better than the one the device ran.
The 2026-11-13 review found that R1 could not ship its iOS model, because
derivation waited on thresholds, a holdout and annotators that nobody owned.

On 2026-11-14 the product owner decided:

- No evaluation of a new model and no comparison with the current one.
  Nobody labels data.
- The user collects all their data, and nothing is removed unless the user
  removes it: everything at once, one row at a time, or, for data uploaded to
  Premium, by asking Premium.
- An open-source Python framework clusters the collected data, drops clusters
  with few rows, has an LLM name each remaining cluster, and trains a model
  for those categories. The user receives the model and the categories, with
  no parameters to set.
- The model answers yes or no per category; any yes hides the item from the
  user (covers, dims or blurs it).
- The framework is public, and the app tells users it exists and how to use
  it. Every accepted model, Premium's included, fits the same device limits,
  and the framework accounts for them.

The owner also chose: keep the stock pico model and its derived iOS model for
R1; personal models keep the Mac-then-derive structure
([ADR-0025](0025-one-training-derived-ios-model.md)); the naming LLM runs
locally as a pinned open-weights model.
**[user requirement, amended 2026-11-17]** Only the timing above is superseded
by the [release matrix](../25-roadmap.md#254-releases-after-bootstrap): R1 collects,
R2 consumes prebuilt models and R3 adds the training framework.

## Decision

**[user requirement, 2026-11-14; design choice where marked]**

- **No quality evaluation.** No benchmark steward, annotators, holdout,
  thresholds, calibration, quality metrics or model comparison. Gates ML-01,
  PROMO-01 and PRIV-02, `local-training compare` and `PromotionDecision` are
  removed. User-written criteria and their revisions are removed.
- **Categories.** Stock pico keeps its six built-in categories. A personal
  model's categories come from `local-training cluster`: embed the collected
  rows, cluster them, drop clusters below a fixed minimum size, and have
  `Remek/basal-omni-1.1-max` (Apache-2.0, already the approved labeler) name
  each remaining cluster on the user's machine.
- **Yes or no without a threshold [design choice].** A category's answer is
  yes when the model gives the category a probability above one half; for
  an intensity question that probability is the total of the scores above 0.
  The rule is fixed in the decision contract, the same on every platform,
  and nobody tunes it. No calibration is fitted, because fitting one needs
  labeled held-out data.
- **"No" examples [user requirement, 2026-11-14, revised the same day].**
  Each minus also collects one OK sample: a random item the user scrolled
  past without marking it. A marked row is a yes example for its category,
  its OK sample a no example for every category, and training uses complete
  pairs only, so yes and no examples are equal in number. This replaces the
  first version of this decision (rows of other clusters plus synthetic text
  filtered by the naming LLM), which used no signal from the user about what
  they accept.
- **Device checks stay.** Caps, runtime envelope, numerical validity after
  conversion, lineage, signature and the app's load and latency self-checks
  (MODEL-01 to MODEL-05, PERF-08) apply to every model, whoever made it. The
  derivation's agreement report becomes a derivation record: lineage and the
  Mac screen level, no quality gate.
- **Retention.** Collected rows are removed only by the user. Premium keeps
  uploaded data and the models it produced for a user until that user asks
  for their removal.

## Consequences

- Section 2 changes REQ-SYSTEM-LABELING, REQ-PERSONAL-OPTIN,
  REQ-DATA-VISIBILITY and REQ-USER-MODELS. REQ-PREMIUM-SAME-TOOLS replaces
  the former requirement that Premium offer only models that measure better.
- A model can be wrong in ways nobody measures. Mitigations: covered items
  stay revealable (REQ-REVEAL-PRECEDENCE), each device can roll back or
  return to its starting model, and the app lists the categories a model
  detects. Accepted risk ([section 18](../18-risks-and-unknowns.md)).
- A topic the user marked only a few times falls into a dropped cluster and
  gets no category until the user marks more.
- LLM names can be vague or overlap. The user changes them only by marking
  more and retraining.
- Naming needs a machine that can run a 12B model locally, about 9.8 GB of
  weights at Q6_K **[assumption: user hardware]**.
- Keeping Premium data until the user asks must be justified in the Premium
  DPIA under the storage-limitation principle (GDPR article 5(1)(e))
  **[assumption]**.
- Supersedes [ADR-0018](0018-independent-model-assurance.md).

## Verification

TOOL-01 runs the guide's example end to end on fixtures: cluster, name with a
fixture LLM, train, derive, check, package and import. `TrainingRun` and
`DerivationRun` input types have no label, criteria or threshold field
(TYPE-01). MODEL-01 to MODEL-05 and PERF-08 in
[section 20](../20-enforcement.md).
