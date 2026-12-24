---
type: ADR
status: Proposed
amends: "0029 (no evaluation of trained models), 0027 (Premium delivers without comparing), 0033 (decision 8), 0025 (a derived model passes only the device checks), 0036 (the framework's command list)"
amended_by: "0048 (comparison with the user's earlier releases), 0055 (deferred until after DSS 2027), 0058 (Premium-only in R2+, no free self-hosted workflow), 0064 (HateCheck prediction caching / DPIA gate), 0071 (restores free R2 self-export for standalone training; moves Premium model history to R3), 0081 (no personal or Premium models; measurement covers the project's releases)"
---
# ADR-0047: Measure trained models against their original; Premium keeps a model history

**Changed on 2026-11-30 by [ADR-0048](0048-compare-with-earlier-releases.md):**
the owner also wants to know whether a new model performs better than the
user's previous one or their best one. `measure` now measures the user's
earlier releases on the same test pairs and reports, for each statistic,
whether the new model is better, worse or not distinguishable. Three
statements below are replaced. In decision 7, "never rank, recommend"
becomes "never activate, preselect, hide, remove or withhold" a delivered
release, and "without ranking" in Verification goes with it: the app shows
the comparison and marks the previous and the best release. In the table of
readings, "ranks nothing" no longer holds, and the reading of "the original
one" stands for the release rule by the owner's choice. Among the rejected
options, "measuring every kept release again on the newest test pairs" is
adopted. The release rule, the statistics, the split and the constants
stand.

## Context

Since [ADR-0029](0029-llm-named-clusters-no-evaluation.md) (2026-11-14) no
model was evaluated or compared. That decision removed a design that could
not be delivered: [ADR-0018](0018-independent-model-assurance.md) required a
benchmark steward, three annotators per language and a frozen human-labeled
holdout, and the Premium rule of 2026-11-12 offered a model only when it
measured better than the model the device ran. The review of 2026-11-13
found that R1 could not ship its iOS model, because derivation waited on
thresholds, a holdout and annotators that nobody owned.

The cost of removing all of it is recorded in
[section 18](../18-risks-and-unknowns.md): a trained model that covers too
much or too little is still released, and nothing tells the user or the
pipeline.

**[user requirement, 2026-11-30]** The product owner said that planning no
measurement in Premium and in the training pipeline was wrong. The pipeline
should measure, with objective metrics, and not ship a model that degraded
over the original one. In Premium the user should be able to change among
the models trained for them in the past, even one that had lower metrics.

What makes this possible without the removed design
([research note of 2026-11-30](../research/2026-11-30-measuring-trained-models.md)):

- Every minus already stores a pair: the marked item and one item the user
  scrolled past on the same site (section 2.0). The mark is a label the
  user's own behaviour produced before any training.
- **[verified, basal at `50ce7997`]** basal's pinned tools already split
  labelled lines by group, keep a quarter out of training and refit the
  temperatures on it. Their guide warns that "a model adapted on a narrow set
  can answer worse outside it".
- The license register already approves Multilingual HateCheck, a public
  test suite with published labels that has been unused since 2026-11-14;
  its row named Polish and English
  ([section 14](../14-licensing-strategy.md#commercial-use-register)).

## Decision

**[user requirement, 2026-11-30; design choice where marked]** The design is
in [section 8.9](../08-ml-architecture.md#89-measurement-against-the-original)
and [section 8.10](../08-ml-architecture.md#810-one-training-derived-ios-model)
rule 8. This record keeps the decisions and their reasons.

1. **Every trained model is measured against its original.** The original is
   the starting model the run trained from, on the same profile: the Mac
   candidate against the starting Mac model, the iPhone and iPad candidate
   against the iPhone and iPad model of the same starting model. Both are
   measured as the tuples a device would run, the exported GGUF with its own
   calibration file.
2. **The statistics are objective and need no annotator.** They use only
   labels that existed before the run: the user's mark against the OK sample
   collected with it, and the published labels of the retention suite.
   Three statistics gate a release **[design choice]**: separation (the
   chance that a marked row gets a higher hide probability than an OK
   sample), the decision at the user's own hiding answers and threshold
   (balanced accuracy), and separation on the retention suite. The first two
   keep the order of two models, in expectation, even though some OK samples
   are items the user would have marked; precision has no such guarantee.
3. **Test pairs never shape or train a model.** A fixed share of the pairs
   is set aside before clustering, matching, the wording of a suggestion,
   training, the temperature refit and any distillation. A pair is a test
   pair by a hash of the `group_id` of its own marked row alone, so the same
   pairs are test pairs in every later run and no later model trains on
   them. Pairs that hold a row of a test OK sample's group, or a copy of a
   test row, are kept out with them **[design choice]**.
4. **A model is released only when the measurement shows it is no worse.**
   The verdict is `noWorse` when the one-sided 95% lower bound of the change,
   candidate minus original, is at or above minus a fixed margin for every
   gated statistic, and `unproven` otherwise. The burden of proof is on the
   candidate: a model the pipeline cannot show to have held up is withheld,
   even one that measured slightly better on a test set too small to show
   it. A run with too few test pairs has no verdict and releases nothing
   **[design choice]**. When the Mac model is withheld there is no release.
   When only the iPhone and iPad model is withheld, what the release holds
   follows 8.10 rule 4.
5. **One rule for every producer.** The measurement is the open framework's
   `measure` command, and `package` refuses a trained model without a
   `noWorse` record computed with the protected constants. The project, a
   self-hosted user and Premium run the same command with the same
   constants. No option, input or environment variable changes the
   statistics, the split, the seed or a margin, and nothing releases a
   withheld model.
6. **The app shows the record and never decides by it.** A release lists
   each trained model's measurement record by digest. Import validates a
   listed record's digest and shape like any listed blob. The app shows it,
   and shows a model without one as not measured. Which models a device
   admits is unchanged: admission never depends on a record's values or on
   its presence (REQ-USER-MODELS).
7. **Premium keeps a model history.** Premium delivers only releases whose
   models passed the measurement, keeps every release it delivered and lists
   them in the app with their records. The user can activate any of them on
   each device, including one that measured lower than another or than the
   model the device runs. Premium and the app never rank, recommend,
   activate or hide a delivered release by its measurements. A withheld
   model was never delivered: Premium deletes its weights when the run ends
   and keeps the run report, so the app can say why there was no release.
8. **R1 is unchanged.** Stock pico and `pico-t` of the stock base are
   originals. Nothing is trained to produce them, so nothing gates them, and
   no R1 gate, experiment or task depends on this decision. The measurement
   starts with the training framework in R3.

### How the owner's words were read

Each row is a reading this record had to choose. The product owner confirms
or changes each one ([section 18](../18-risks-and-unknowns.md)).

| Words | Reading chosen | Alternative, and what it would change |
|---|---|---|
| "the original one" | The starting model the run trained from | The personal model delivered before. Each release would then have to beat the last one, a newer model could never measure lower than an older one, and the second half of the request would have nothing to allow |
| "degraded" | Not shown, at 95% confidence, to have lost less than a margin. A model that measured slightly better on a small test set can therefore be withheld too | Shown to be worse at 95% confidence. With few test pairs almost nothing could be shown, so almost every model would be released. Or measured lower without any interval, which blocks or releases by chance when the test set is small |
| "in premium and in training pipeline" | The open framework, so self-hosted runs too | Premium only. Premium would then have a capability that self-hosting lacks, against REQ-PREMIUM-SAME-TOOLS and [ADR-0027](0027-free-app-closed-premium-service.md) |
| "models that you trained in the past (even if it had lower metrics)" | Releases Premium delivered; lower than another delivered release | Also the models that were withheld. Premium would keep withheld weights and offer them, so "not shipped" would mean "not offered first" |
| "metrics" visible to the user | The app shows each record and ranks nothing | The app marks the best release or sorts by a statistic. Records of two runs are measured on different test pairs, so a ranking would compare unlike numbers |

### Options rejected

- **Bring back annotators or a human-labeled holdout.** It is what blocked
  R1 on 2026-11-13, nobody owns it, and it breaks "nobody labels collected
  data".
- **Gate on `basal-finetune`'s own before and after accuracy.** It is
  computed on the quarter that then fits the temperatures, on the weights
  before export, and against gold answers that the Mac model chose itself
  (8.8 step 6).
- **Compare with the model the device runs** (the rule of 2026-11-12). The
  pipeline does not hold a model the user imported, and the owner now wants
  older and lower-measuring releases to stay available.
- **Precision.** No result protects it when the negatives are unlabeled
  items, and correcting it needs the share of markable items among the OK
  samples, which nobody knows. Plain accuracy on the pairs is the chosen
  balanced accuracy, because each pair holds one row of each kind.
- **A closed-form interval for each statistic.** Published intervals exist
  for two areas under the curve and for two paired proportions. They do not
  cover a mean over filters with grouped rows, so one paired bootstrap is
  used, with a minimum number of test pairs below which nothing is released.
- **k-fold cross-validation.** It trains the model several times for one
  release, and none of the measured models is the one released.
- **A gate in the app at import.** A device cannot check a producer's
  claim, and refusing a model for its record would break REQ-USER-MODELS.
- **Measuring every kept release again on the newest test pairs.** No kept
  release trained on a test pair, because test pairs are fixed by their own
  identifiers. An older release may still have trained on a pair that a
  newer test pair now keeps out through its OK sample's group or a copy, so
  the numbers would be close to fair and not strictly so. It is not built: nothing
  requires comparable numbers across runs yet.

## Consequences

- Section 2 changes REQ-SYSTEM-LABELING and REQ-PREMIUM-SAME-TOOLS and adds
  REQ-MEASURED-RELEASE and REQ-PREMIUM-MODEL-HISTORY. Rule 1 of this
  repository's `AGENTS.md` changes with them.
- The share of a user's pairs that trains the model falls from three
  quarters to at most three fifths, less the pairs kept out with the test
  pairs. How even the split is depends on what the export puts under one
  `group_id`, which section 32.3 has to define before R3. A user with little data may get no release although training
  helped, because a small test set gives a wide bound and all three
  statistics must pass **[assumption: pass rates unmeasured]**.
- The margins and the minimum number of test pairs have no value yet. The ML
  owner sets them in the constants study before R3, and `measure` refuses to
  run until then. The product owner approves the margins, because they
  define "worse".
- The measurement shows agreement with the user's own marks, not truth, and
  inherits the weaknesses of the pairs: an OK sample the user never read, a
  cluster matched to the wrong filter, a dropped cluster
  ([section 8.9](../08-ml-architecture.md#89-measurement-against-the-original)).
- The rule compares and sets no floor. A model that is no worse than an
  original which answers the user's filter badly passes.
- Weights a user made outside the pipeline have no record and are shown as
  not measured. The gate governs what the pipeline releases, not what a user
  may run.
- The measurement of a dataset-tuned starting model is specified with its
  recipe, which does not exist yet. Until then the pipeline releases none.
- The release schema gains an optional `measurement_record_sha256` per
  profile. Premium's future job states gain `measuring` and `withheld`, and
  its future protocol gains the list and removal of delivered releases
  ([section 32.3](../32-secure-training-model-delivery.md#323-version-1-dataset-and-provider-protocol)).
- The retention suite is HateCheck in English and Multilingual HateCheck in
  Polish. The register named only the multilingual repository for both
  languages; that repository holds no English, so the English repository is
  now named as well **[verified, 2026-11-30]**, which is a new approval for
  the owner to confirm. The suite asks one kind of question, so a pass does
  not show that other abilities survived.
- A measurement record is a statistic of the user's own data. It is handled
  as sensitive data, holds numbers and digests only, and travels inside the
  release. In R1 to R3 the developer receives none (REQ-NO-COLLECTION).
  Premium's DPIA must also justify keeping every delivered release
  ([section 31.1](../31-privacy-consent-and-legal-notices.md#311-what-the-developer-receives)).
- Each bound holds for one run. A self-hosted user who trains again on the
  same snapshot runs a second test; Premium runs one job for one snapshot
  and recipe.
- This record follows 8.10 rule 4 for a release that holds only the Mac
  model. Section 32.5 still says that project and Premium runs publish only
  paired releases, an inconsistency the review of 2026-11-14 listed as F09;
  it is not resolved here.

## Verification

MEAS-01 and MEAS-02 in [section 20](../20-enforcement.md#203-gate-catalog).
MEAS-01 runs in the training repository: property tests of the split and of
the pure verdict, a test that `measure` has no option for a score, margin,
seed or split, `package` refusing a model without a `noWorse` record, and
the guide's example, in which a normal run must end `noWorse` and a run
trained on swapped labels must end `unproven` with no release. Its check of
project releases runs in the product's model-artifact pipeline. MEAS-02
covers the record's shape at import, the app showing it without ranking or
deciding by it, and the activation of an older release by explicit choice. TRACE-01 requires tagged tests for the two new requirement IDs.
