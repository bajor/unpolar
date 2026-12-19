---
type: Architecture View
status: Proposed
---
# 8. Models: filters, training and device checks

**[user requirement, 2026-12-06 UTC; amended 2026-12-11 UTC by ADR-0071]**
R1 is inference-only (`basal` defaults; [ADR-0055](adr/0055-inference-only-until-dss-2027.md)).
R2 is 100% free and open source (explicit opt-in collection, private iCloud
capture sync, local self-export and custom model import including **non-basal**
models passing [section 36](36-custom-model-verification-and-import.md), gated
by hard R2 blocker `BYOM-01`); all paid Premium features (managed cloud
fine-tuning and delivered-model history) move to **R3 or later**
([ADR-0058](adr/0058-premium-collection-and-training.md),
[ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).

**Deferred, 2026-12-06.** R1 trains nothing; training, clustering and measurement wait for R2, which ships after R1 and before the owner's talk in June 2027
**[user requirement, 2026-12-17]** ([ADR-0075](adr/0075-r2-before-the-talk-and-one-rust-engine.md)). The vocabulary trim of 8.10 that produces
`pico-t` stays in R1, in the inference repository
([ADR-0055](adr/0055-inference-only-until-dss-2027.md)).

**[user requirement, 2026-11-14, amended 2026-11-20 and 2026-11-30]** Nobody
labels collected data
([ADR-0029](adr/0029-llm-named-clusters-no-evaluation.md)). The user writes
the filters the model is asked
([ADR-0033](adr/0033-user-filters-with-gates.md)). The pipeline measures
every model it trains against the original it was trained from and releases
only a model that passes that measurement (8.9, REQ-MEASURED-RELEASE,
[ADR-0047](adr/0047-measured-training-and-premium-model-history.md)). On the
same test pairs it compares the new model with the user's earlier releases
and reports the result, which decides nothing (REQ-MODEL-COMPARISON,
[ADR-0048](adr/0048-compare-with-earlier-releases.md)). A
device accepts a model when it passes the device checks (8.5), whoever made
it, and the user judges it by using it (8.2). Its answers are predictions,
not objective annotations or factual verdicts.

**[design choice]** R1 consumes prebuilt artifacts and owns their validation
([ADR-0034](adr/0034-inference-ships-in-r1.md));
the production recipes below start in R2. The named candidates are not verified
R1 defaults ([release prerequisite](25-roadmap.md#254-releases-after-bootstrap)).

## 8.1 Models and evidence limits

**[user requirement, 2026-11-20; amended for R2 imports 2026-12-11 by ADR-0071; design choice where marked]**
Project-shipped R1/R2 defaults and project-trained models use basal models
(REQ-BASAL-MODELS, [ADR-0032](adr/0032-basal-runtime-prompts.md)); from R2
(after `BYOM-01`), user-imported models open to any architecture passing
[section 36](36-custom-model-verification-and-import.md) (`REQ-USER-MODELS`).
Macs run stock `basal-omni-pico` (`macos-decision`): the primary model, and
the only model that is trained or fine-tuned. iPhone and iPad run a model
derived from it with the same architecture (`ios-decision`, 8.10): `pico-t`,
pico with a trimmed vocabulary, or a distilled student if the spike requires
one **[design choice]**. Off the device, the basal engine fine-tunes and
calibrates (`basal-finetune`, `basal-calibrate`) and is the oracle the app's
runtime is checked against (DEC-01). No step needs a larger basal model: the
12B cluster-naming LLM of the previous design is removed (8.8). Every model
and dataset the project uses comes from the commercial-use register
([section 14](14-licensing-strategy.md#commercial-use-register)). A starting
model on iOS is the derived model of the same starting model on Mac.
Profiles, evidence and rejected options:
[section 30](30-inference-placement.md).

**[verified, upstream documentation only]** The pinned basal fine-tuning guide
trains a LoRA adapter on labelled decisions in the model's own prompt format,
with the loss on the option codes, drops the calibration because "the adapter
changes how confident the model is", and recommends refitting it with
`basal-calibrate` on the held-out lines; it was tested end to end only with
basal-omni-pico on a Mac
([FINETUNE.md at `50ce7997`](https://github.com/rkinas/basal/blob/50ce7997520b336e214d6f916aa3e0e4ed83cdc7/docs/FINETUNE.md)).
basal's GGUF engines refuse an adapter at run time: the adapter is fused into
the weights with `basal-fuse-adapter` and converted with `basal-export-gguf`
([SERVING.md at `50ce7997`](https://github.com/rkinas/basal/blob/50ce7997520b336e214d6f916aa3e0e4ed83cdc7/docs/SERVING.md)).
**[design choice]** unpolar follows that route, fuses and exports every
adapter before any device runs it, refits the temperatures on the exported
model because the user's thresholds compare against these probabilities (8.3),
and measures the exported model itself rather than reading those tools'
accuracy reports (8.9).

Each profile model's on-device runtime (llama.cpp through `BasalRuntime`, from
the pinned inference repository,
[ADR-0037](adr/0037-inference-repository.md)) must be demonstrated on device;
a Python, MLX or GGUF release alone does not prove iOS support.

## 8.2 What decides whether a model is used

**[user requirement, 2026-11-14, amended 2026-11-30]** There is still no
benchmark steward, no annotator and no human-labeled holdout: nobody labels
anything for unpolar. Three things decide, each with its own owner:

- **Device checks** (8.5) decide whether a model can run: size, memory,
  runtime envelope, conformance with basal's contract, numerical validity
  after conversion, lineage and signature. The app runs them on every model,
  whoever made it.
- **The measurement** (8.9) decides whether the pipeline releases a model it
  trained: it must be shown to be no worse than its original on pairs kept
  out of training and on a public test suite. The framework runs it, for the
  project, a self-hosted user and Premium alike. Import validates the digest
  and shape of a record a release lists, like any listed blob, and the app
  shows it; a model is never admitted or refused for a record's values or
  for lacking one (REQ-USER-MODELS).
- **The user decides** whether a model and a filter are useful: a covered
  item can always be revealed (REQ-REVEAL-PRECEDENCE), the app says which
  filter covered it, "Try it" shows a filter's answers in memory on typed or
  pasted text in R1 (plus the user's own collected rows once R2 Free opt-in
  collection ships, [ADR-0055](adr/0055-inference-only-until-dss-2027.md),
  [ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)), and each device can roll back
  or return to its starting model (section 10).

The app is honest about all three: it shows the filters a model was trained
on and its measurement record (8.7), and says that results can be wrong
(section 31.5). `basal-finetune` and `basal-calibrate` print accuracy figures
of their own; the framework does not gate on them, because they are computed
on the part that fits the temperatures and before the model is exported
(8.8, 8.9).

What the measurement cannot show, and the consequences, are recorded once in
[section 18](18-risks-and-unknowns.md).

## 8.3 Filters and the cover decision

1. **User filters [user requirement, 2026-11-20].** The user writes each
   filter: a question, its answers, the answers that hide an item and a
   threshold (REQ-USER-FILTERS). How filters become requests is defined once
   in [section 30.5](30-inference-placement.md#305-filters-at-inference);
   the types are in [section 7](07-module-catalog-contracts.md).
2. **Starter library [design choice].** Example filters the user can add
   and edit, none active by default: the three shipped starter templates
   *(1) Political outrage / polarization*, *(2) Promotional / sponsored push*,
   *(3) Hostile / abusive replies*, written as questions in Polish and English
   ([section 30.7](30-inference-placement.md#307-fitness-for-the-task),
   [ADR-0067](adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)).
   False or misleading information is not an example: the model sees only the post.
3. **Suggested filters.** Personal training (8.8) may return suggestions:
   a question, the cluster size behind it and the release it came from. A
   suggestion is active only after the user adds it to a domain, or replaces
   that domain's filter with it, and the user may edit it first.
4. **Decision rule [user requirement, 2026-11-20].** For each asked filter
   the model gives a calibrated probability per answer; the filter covers the
   item when the probabilities of its hiding answers add up to more than its
   threshold. The temperatures come from the model's calibration file; a
   personal model carries its own refit file (8.8). The rule is part of
   the decision contract (30.4) and the same on every platform.
5. **Presentation.** When any filter covers an item, unpolar covers it
   (dims or blurs it), shows which filter covered it, and the user can
   reveal it (section 2.0). Model confidence does not establish factual
   accuracy.

## 8.4 Dataset provenance

1. For every dataset and corpus the project uses, record source URL, immutable
   revision or content digest, collection method, consent or privacy basis,
   license text, redistribution and training limits, language and known
   biases ([section 14](14-licensing-strategy.md)).
2. Keep private personal data out of public seeds and CI. Ordinary PRs use
   synthetic pipeline fixtures.

Public availability and a dataset-card license field are not sufficient rights
approval. Candidate seeds from the old draft are unapproved until their exact
revision and terms pass [section 14](14-licensing-strategy.md).

## 8.5 Device checks

Every model, whether the project, Premium or a user made it, passes the same
checks before a device runs it (REQ-USER-MODELS):

| Check | Gate |
|---|---|
| Artifact within its profile cap | MODEL-01, MODEL-02 |
| Right profile, decision contract (`basal.json` format 2 for project/R1 models; generalized declarative contract of [section 36](36-custom-model-verification-and-import.md) for R2 BYOM imports), manifest, digests and provenance (Ed25519 signature for project releases in R2 under MODEL-06) | MODEL-03, MODEL-06, DEC-02 |
| Lineage of a derived model | MODEL-04 |
| Converted model numerically valid on fixture inputs; a trimmed model matches its source on prompts whose tokenization uses only kept merges | MODEL-05 |
| The app's runtime renders basal's prompts and gives basal's answers | DEC-01 |
| The tokenizer used in training, distillation and on the device is the one the model ships; Swift and Python give the same token IDs | TOK-01 |
| Shapes inside the runtime envelope; one sequence per `llama_decode` | PERF-08 |
| The longest prompt of the allowed filters fits the context; no prompt text, question list or category head shipped | DEC-02 |
| Load increment, peak footprint and latency within the device budgets | PERF-01, the app's load guard and first-run latency check ([section 29](29-device-performance.md)) |

Gate definitions: [section 20](20-enforcement.md).
The inference repository owns these checks and publishes them as the
versioned model import contract in its `contract/` directory, with the
`decisions check` command that runs them
([ADR-0037](adr/0037-inference-repository.md)). The product's
`tools/repo check-models` and `check-artifact` and the training repository's
`local-training check` all run `decisions check` from the tag they pin and
never reimplement it (TOOL-01, MODEL-08,
[ADR-0036](adr/0036-separate-training-repository.md)). The app runs the same
`ModelAdmission` on the device, from the DecisionKit version it was built
with. A producer report never replaces the app's validation, load guard or
first-run latency check, and importing a model requires no report at all.

## 8.6 Local inference and model distribution

Inference rules have their homes elsewhere: filters and requests in
[section 30.5](30-inference-placement.md#305-filters-at-inference),
scheduling and the runtime in
[section 30.2](30-inference-placement.md#302-shared-design), cache identity
in [section 9](09-data-architecture.md#cache-identity-and-lifetime) and
failure behavior in
[section 30.6](30-inference-placement.md#306-lifecycle-fallback-and-recovery).
Four rules belong here:

1. No heuristic answers for the model: the active filter of the item's
   domain is asked about every item, except an item without readable text, which stays visible.
2. Nothing silently widens what is read beyond the approved capture scope.
3. Without an active personal model, the selected starting model runs.
4. When the starting model is unavailable, inference is explicitly
   unavailable and nothing is dimmed.

Models are distributed as one release file by user-selected file, AirDrop,
iCloud Drive or an approved source. Model choices stay on the device where
they were made and never sync; no sync activates or stops a model (8.10
rule 6, [ADR-0063](adr/0063-icloud-syncs-only-collected-data.md)).
Device-specific runtime and quantization compatibility is rechecked before
local activation. Compatible model import and standalone `local-training`
outside the app work without a Premium endpoint, account or subscription
(REQ-FREE); R2 Free adds opt-in collection, capture sync and local self-export,
while managed provider HTTPS upload and cloud training require Premium in R3 or
later ([ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).

## 8.7 Model release record

Record the model GGUF, tokenizer, chat template, calibration file and runtime
digests, the basal lineage (the base GGUF and, for a fused model, the adapter
fused into it), the trained filters (each question the adapter was trained on,
with its count of pairs), the suggested filters,
recipe and seed, dataset and cluster manifests, license approvals, device
evidence, signing trust, rollback target and user-visible override behavior.

Every model also has a **performance record**: its device cost against the
budgets (section 29): artifact bytes, load increment, peak footprint and
per-item latency for a fixture filter set. It holds no quality numbers. The
release lists it by digest, and the app shows it in the model history.

Every model the pipeline trained also has a **measurement record** (8.9),
which the release lists by digest and the app shows next to the performance
record. It holds numbers and digests only, never a row's text or a model's
answer to one row:

| Part | Content |
|---|---|
| Identity | Metrics version, the candidate's and the original's tuple hashes, the profile, the framework tag and the basal tag |
| Inputs | Snapshot digest, test split digest, the count of test pairs per trained filter, the count of pairs kept out with the test pairs, and the retention suite's digest and case counts |
| Constants | Test share, minimum test pairs, confidence level, resample count, seed and each margin, as the run used them, the digest of the constants file they came from and the digest of the split rule |
| Statistics | For each gated statistic, overall and per trained filter or language: the original's value, the candidate's value, the difference, its lower bound and the margin |
| Diagnostics | Cover shares, Brier score and calibration error of both models (8.9), not gated |
| Verdict | `noWorse`, or `unproven` with the statistics that failed |
| Comparisons | For each earlier release the run was given (8.9): its release digest and creation time; when it was compared, its tuple hash, its value on each gated statistic, the difference, the 5th and 95th percentiles and the label `better`, `worse` or `cannotTell`, with the previous release and the best earlier release marked; otherwise the reason it was not compared. Not gated |

A model nobody measured (a basal model as published, `pico-t` of the stock
base, or a user's import without a record) has none, and the app shows it as
not measured.

## 8.8 Personal training from clustered marks

**[user requirement, 2026-11-14 and 2026-11-20; design choice where
marked]** The framework (8.11), not a person, runs these steps, on the user's
hardware or in Premium:

1. **Input.** Every complete pair eligible when the snapshot was exported: a
   marked row and its OK sample (section 2.0), excluding removed, undone or due
   rows at export time (section 10, which
   has already removed every OK sample whose text hash matches a marked row),
   already redacted (31.2). A pair with a removed or pending row is not used.
   The snapshot also carries the filters the user kept in the export preview,
   one record each (32.3). Verify every batch of the [indexed snapshot](32-secure-training-model-delivery.md#323-version-1-dataset-and-provider-protocol)
   before the run starts. Batches are transfer units, not separate training
   windows. A missing batch or insufficient resources fails explicitly, never by
   silently training on a subset. Rows are data, never instructions: they
   enter a model only as a format-2 state, which the contract treats as data
   (30.4).
2. **Split [design choice].** Before anything else reads the rows, the
   framework sets the test pairs aside (8.9). A test pair takes no part in
   clustering, matching, the wording of a suggestion, training, the
   temperature refit or a distillation. Which pairs are test pairs depends
   only on their own identifiers, never on a seed or on the run.
3. **Cluster.** Remove exact and near duplicates, embed each marked row with
   the Mac model (the mean of its last hidden layer over the state's tokens
   **[design choice]**) and cluster the embeddings. Clusters below the
   minimum size are dropped; their pairs train nothing. The clustering method
   and minimum size are framework constants, the same for every user and for
   Premium, and recorded in the release record **[design choice; values not
   set]**.
4. **Match [design choice].** For each kept cluster the Mac model answers one
   `choice` question with a fixed-size sample of the cluster as the state:
   which of the user's filters these posts match, with each distinct
   question as one option, so a question the user wrote for two domains is
   asked once, and "none of these" as the last. The most probable option
   wins, and the cluster's filters are every filter that asks that question,
   each with its own answers and hiding answers
   ([ADR-0042](adr/0042-site-filters-with-answer-choices.md)).
5. **Suggest [design choice].** A cluster that matches no filter becomes a
   suggested filter. Its candidate phrases are the cluster's highest-scoring
   n-grams by class-based TF-IDF
   ([Grootendorst 2022](https://arxiv.org/abs/2203.05794)), and the Mac model
   chooses, in one `choice` question over the sample, the phrase that best
   names what the posts share. The suggestion is "Does this post contain: the
   phrase?" with the yes/no/maybe answers and the default threshold. No model
   writes text, and nobody reviews suggestions before the user sees them.
6. **Examples [user requirement, 2026-11-14, adapted 2026-11-20].** Each
   marked row in a kept cluster is a yes example for each of its cluster's
   filters (matched or suggested), and its OK sample is a no example for the
   same filters. Only complete pairs are used, so yes and no examples are
   equal in number for every filter (CAT-01, PAIR-01). Each example is one
   labelled format-2 decision in basal's JSONL, with that filter's question
   and options in the prompt.
   The gold answer of a yes example is the hiding answer the Mac model finds
   most probable for that row, and of a no example the non-hiding answer it
   finds most probable for its OK sample **[design choice]**; for a
   yes/no/maybe filter that is yes, and no or maybe.
   Each test pair is then given a cluster by the clustering method's own rule
   for a row it did not cluster **[design choice]**. A test pair of a kept
   cluster becomes test decisions for that cluster's filters: the same
   prompts, with no gold answer, labelled only by which row of the pair was
   marked. A test pair that is given no cluster, or a dropped one, is not
   measured.
7. **Train.** `basal-finetune` on the examples of step 6, starting from the
   user's starting model: a LoRA adapter on the decoder's linear layers, the
   loss on the option codes, both option orders, and its default held-out
   quarter split by pair, which is the calibration part. No category head and
   nothing baked: the question stays in every prompt, so the adapter improves
   answers to the user's questions and the model can still be asked new ones.
   **[design choice]** The settings `train` passes to basal's tools come only
   from the training repository's protected constants file (20.7, TOOL-01).
8. **Fuse, export and calibrate [design choice].** `basal-finetune` already
   writes the merged weights next to the adapter (`basal-fuse-adapter` does
   the same for an adapter that arrives alone), and basal's GGUF engines
   refuse an unfused adapter (8.1). `basal-export-gguf --outtype q8_0` writes
   the Mac GGUF from those merged weights; its default F16 output would be
   about `1.4 GiB` **[computed: 774.23 MiB / 1.0625 x 2 bytes]**, over the `858 MiB`
   Mac cap. `fused_adapter_sha256` records the adapter that was merged. `basal-calibrate` then refits the temperatures on the held-out
   quarter against that GGUF served by `basal-serve --mode gguf`, and the
   release ships that file. Its accuracy and threshold reports are not the
   measurement and are discarded (8.2).
9. **Derive.** The iPhone and iPad model follows 8.10.
10. **Measure.** `measure` asks each trained model and its original the test
    pairs and the retention suite, and writes each model's measurement record
    and verdict (8.9). Only a model whose verdict is `noWorse` is released.
    It asks the earlier releases it was given the same items and writes the
    comparison into the record, which changes no verdict.
11. **Check and package.** `check` runs the device checks (8.5); `package`
    writes one release with the models that passed both, the trained and
    suggested filters and the release record (8.7, 8.10 rule 6).
12. **Too little data.** When no cluster reaches the minimum size, the
    held-out quarter is below the framework's minimum for refitting
    temperatures, or the test pairs are below the minimum for measuring
    **[design choice; values not set]**, the framework writes no release and
    reports how many complete pairs it found. It never asks the user to label
    anything.

Import is staged, and activation is explicit on each device. Disabling
adaptation restores the starting model. New exports contain currently retained
eligible pairs and the current filters. A run consumes its complete snapshot,
not later device changes; an adapter's trained filters change only by
training again, and it can still be asked any filter (REQ-PERSONAL-OPTIN).
Self-hosted runs and Premium use the same steps and constants
(REQ-PREMIUM-SAME-TOOLS).

## 8.9 Measurement against the original

**[user requirement, 2026-11-30; design choice where marked]** Every model
the pipeline trains is measured against its original before release, and
only a model shown to be no worse is released (REQ-MEASURED-RELEASE,
[ADR-0047](adr/0047-measured-training-and-premium-model-history.md)). The
sources behind each choice, and the options rejected, are in the
[research note of 2026-11-30](research/2026-11-30-measuring-trained-models.md).
Device cost is measured separately, as before (8.5,
[section 29](29-device-performance.md)).

**Terms.**

- *Candidate*: a model the run trained, as the tuple a release would ship:
  the exported GGUF with its own calibration file.
- *Original*: the starting model the run trained from, on the same profile.
  The Mac candidate's original is the starting Mac tuple, and the iPhone and
  iPad candidate's original is the iPhone and iPad tuple of the same starting
  release: for stock basal, pico and `pico-t`. When the starting release
  holds no iPhone and iPad tuple, as a user's imported Mac model may not, the
  original is the model the run's own derivation recipe makes from the
  starting Mac tuple, calibrated the same way as the candidate. An original
  is not gated, because nothing was trained to produce it.
- *Passes the measurement*: has the verdict `noWorse` (below). A model that
  fails it is *withheld*: it is in no release.
- *Objective*: computed by a fixed, published procedure from labels that
  existed before the run and that no person and no model assigned for it.
- *Hide probability*: for one item and one filter, the sum of the calibrated
  probabilities of the filter's hiding answers, the number the cover decision
  compares with the threshold (8.3).

Both tuples answer through `basal-serve --mode gguf` with their own
calibration files, so the measurement reads the probabilities a device would
compare with the user's threshold, not training-time weights (8.10 rule 1).

**Statistics [design choice].**

| Statistic | Asked on | What it says | Gates a release |
|---|---|---|---|
| Separation | Test pairs | The chance that the model gives a marked row a higher hide probability than an OK sample of the same filter, which is the area under the ROC curve; a tie counts half | Yes |
| Decision at the user's settings | Test pairs | With the filter's hiding answers and threshold as exported, or a suggested filter's own hiding answers and the default threshold: the mean of the share of marked rows covered and the share of OK samples left visible (balanced accuracy) | Yes |
| Retention | Retention suite | Separation on a public test suite that nothing is trained on, against the suite's published labels | Yes |
| Diagnostics | Test pairs | Share of marked rows covered, share of OK samples covered, Brier score of the hide probability and expected calibration error in 10 bins | No |

Separation does not depend on the threshold, which the user can change
without training again; the decision statistic is what the user sees at the
settings they exported. Both keep the order of two models, in expectation,
when some OK samples are items the user would have marked had they read
them; precision has no such guarantee (research note, section 3). Each is
computed for every trained filter and averaged over the filters, weighted by
their test pairs.

**Test pairs [design choice].**

1. The unit is the group: all pairs whose marked rows carry one `group_id`
   ([section 32.3](32-secure-training-model-delivery.md#323-version-1-dataset-and-provider-protocol)).
   A group is a test group when a hash of that `group_id` and the
   framework's fixed salt falls below the test share, and its pairs are the
   test pairs. The rule reads no seed, no other row and nothing about the
   run, so a test pair of one snapshot is a test pair of every later
   snapshot to the same destination that still holds it, and no later model
   of that user trains on it. A whole group is on one side, so nothing is
   lost by keeping a group together.
2. Kept out with the test pairs, and not measured: every other pair that
   holds a row with the `group_id` of a test pair's OK sample, and every
   other pair that holds a row whose stored text is an exact or near
   duplicate of a test pair's row, marked row or OK sample, by the duplicate
   rule of 8.8 step 3. No test row has a group member or a copy among the
   rows a model learns from. The record counts the pairs kept out this way.
3. Test pairs and the pairs of item 2 reach neither clustering,
   `basal-finetune`, `basal-calibrate` nor a distillation (8.10 rule 2).
   `basal-finetune` divides the rest into the training part and its held-out
   quarter, which refits the temperatures (8.8 steps 7 and 8). The parts are
   disjoint.
4. Each test pair is asked the filters of the cluster it is given (8.8 step
   6). A test pair that is given no cluster, or a dropped one, is not
   measured. A trained filter that no test pair is asked is not measured
   either, and the record says so.

How even the split is, and how many pairs item 2 keeps out, depends on what
the export puts under one `group_id`. Section 32.3 calls it an opaque
grouping key and does not say; it has to before R2
([section 18](18-risks-and-unknowns.md)).

**Dataset-tuned starting models.** The same statistics apply to held-out
items of the approved datasets such a model is tuned on, with the datasets'
published labels in place of the marks. How those labels become examples,
which identifier the split hashes, and which retention suite is independent
of the tuning data belong to the dataset-tuned recipe, which is not
specified yet ([section 18](18-risks-and-unknowns.md)). Until it is, the
pipeline releases no dataset-tuned model. **[design choice]** The constants
study trains the same way, on pairs built from Civil Comments' published
labels ([research note, section 7](research/2026-11-30-measuring-trained-models.md#7-the-constants-study)).
Neither path reads a user's rows, and CAT-01 governs only a user's examples.

**Retention suite [design choice].** The English HateCheck functional tests
(3,728 cases) and the Polish tests of Multilingual HateCheck (3,815 cases):
sentences their authors wrote for testing, each with a published label,
hateful or non-hateful, under CC BY 4.0 **[verified, 2026-11-30]**
([register](14-licensing-strategy.md#commercial-use-register); research
note, section 4). Each case is asked one fixed yes or no question in its own
language, and the statistic is the mean of the two languages' separation.
The question texts and the suite's digests are part of the metrics version.
Only `measure` reads the suite: it never trains or calibrates a model (MEAS-01).
**[design choice, ADR-0064]** Immutable HateCheck probabilities are cached by
`(model_tuple_hash, retention_suite_digest)` so each release is scored once
rather than O(N_releases) times; card `L1-04` evaluates statistical power of
the three 95% lower bounds before locking constants ([section 18](18-risks-and-unknowns.md)).
Its authors describe it as a diagnostic complementing tests on real posts: a
drop shows damaged ability; a pass does not show answers to other questions.

**Verdict [design choice].** For each gated statistic the framework takes the
difference, candidate minus original, on the same items, and the one-sided
95% lower bound of that difference from a paired bootstrap. It draws the
test groups with replacement, all pairs of a group together and each pair
keeping every filter it is asked. For the suite it draws templates within
each language, all cases of a template together and a case without a
template on its own, because cases of one template are not independent. It
recomputes both models' statistic on every draw and takes the 5th percentile
of the differences. A model's verdict is one of:

- `noWorse`: every gated statistic's lower bound is at or above minus
  that statistic's margin.
- `unproven`: at least one lower bound is below it; the verdict names which.
  The model may have measured lower or higher than its original: what failed
  is the proof.

A run that cannot be measured (8.8 step 12) ends as too little data, with no
verdict and no record. The three statistics must all pass, each at the 95%
level, and that needs no correction for testing three times, because the
release requires every one of them (research note, section 5). The burden of
proof is on the candidate.
With few test pairs the bound is wide, so the candidate must measure clearly
better to pass. With many, it passes unless it lost more than the margin.

Example **[computed, with a normal approximation in place of the bootstrap;
hypothetical inputs]**: a run has 200 test pairs. Against the original, the
candidate decides 50 pairs better by one row and 10 pairs worse by one row,
so the decision statistic rises by 0.100 with a standard error of 0.018, and
the lower bound is +0.070: the model passes with any margin. Had it decided
15 pairs better and 13 worse, the rise would be 0.005 and the lower bound
-0.017: the model passes with a margin of 0.02 and is withheld with a margin
of 0.01.

**Constants [design choice].** The same for every user, the project and
Premium, protected in the training repository and copied into every record:

| Constant | Value |
|---|---|
| Metrics version | 1 |
| Confidence of each lower bound | 95%, one-sided, the level basal's own tools use for their bounds |
| Bootstrap resamples and seed | 10,000 and one fixed seed |
| Test share | One fifth of the groups. When groups are alike in size, at most three fifths of the pairs train and one fifth refits the temperatures **[computed: 0.8 x 0.75 and 0.8 x 0.25]**, less the pairs kept out with the test pairs |
| Split rule | The hash function, the salt and the test share. Its digest is in every record, and a release whose record names another split rule is not compared with a new model (below) |
| Minimum test pairs of a run | Not set |
| Margin of each gated statistic | Not set |

The unset values come from the constants study (research note, section 7),
which the ML owner runs on approved public data before R2 ships. `measure`
reads the constants only from the protected constants file of its own tag
and refuses to run while one is unset. The command has no option, input or
environment variable for a constant, the split or the seed, so a run cannot
be repeated with other settings until it passes. Every record carries the
digest of the constants and suite it was computed with, and `package`
refuses a record whose digest is not that of the protected file. Tests pass
fixture constants and a synthetic fixture suite to the function the command
wraps, and their records cannot be packaged (MEAS-01).

**Outcome.**

| Mac model | iPhone and iPad model | Release |
|---|---|---|
| Passes the measurement and the device checks | Passes both | Both models |
| Passes both | Fails either | What 8.10 rule 4 decides for a missing iPhone and iPad model. A starting model is not released, because it must be complete on every device (REQ-MODEL-CHOICE) |
| Fails either | Any | None |

Every run writes a run report: the measurement record of each model it
measured, passed or failed, or the reason it ended as too little data. A
release lists only the records of the models it holds.

The framework has no override: the release of a run never holds a withheld
model. A user whose model was withheld keeps the model they run and can train
again after collecting more. What a device accepts is unchanged (8.5):
admission at import never depends on a record's values or on its presence
(MEAS-02). Weights a user made outside the pipeline have no record, and the
app shows them as not measured.

**Comparison with the user's earlier releases [user requirement,
2026-11-30; design choice where marked].** The owner also wants to know
whether a new model performs better than the user's previous one or their
best one (REQ-MODEL-COMPARISON,
[ADR-0048](adr/0048-compare-with-earlier-releases.md)). The verdict does not
say that: every run trains from the starting model again (8.8 step 7), so
the original is never the model trained before. The owner chose on
2026-11-30 that the comparison is reported and decides nothing.

1. **Earlier releases.** `measure` takes zero or more earlier releases of
   the same user: in Premium every delivered release it still keeps, in a
   self-hosted run the release files the user passes. It checks each one's
   blobs against the digests its manifest lists and does not verify its
   signature. A release is compared, for a profile, when it holds a model of
   that profile whose measurement record names the split rule of this run.
   Any other is listed as not compared, with one reason of a fixed set:
   `noRecord`, `otherSplitRule`, `noModelOfProfile`, `blobMismatch` or
   `notServed` **[design choice]**.
2. **After the verdict.** `measure` computes the verdict first and compares
   afterwards, newest release first. A release that cannot be read or
   served, or whose model leaves an item unanswered, is `notServed`. No
   failure in this step fails `measure` or changes anything in the record
   outside its Comparisons part, and that part is computed the same way
   whatever the verdict.
3. **Same items [design choice].** Each compared model answers the test
   decisions and the retention suite of this run through `basal-serve
   --mode gguf` with its own calibration file, like the candidate. The Mac
   candidate is compared with Mac tuples and the iPhone and iPad candidate
   with iPhone and iPad tuples. The questions are the filters of this
   snapshot, which is what the user would get by activating that release
   today.
4. **Label [design choice].** For each gated statistic the framework takes
   the difference, candidate minus earlier release, on the bootstrap draws
   of the verdict and reads its 5th and 95th percentiles. The label is
   `better` when the 5th percentile is above zero, `worse` when the 95th is
   below zero, and `cannotTell` otherwise. There is no margin. The
   percentile rule is symmetric, so exchanging the two models exchanges
   `better` and `worse`.
5. **Previous and best.** The *previous release* is the compared release
   with the latest creation time in its manifest. The *best earlier
   release* is the compared release with the highest separation on this
   run's test pairs, and the newer one on a tie **[the statistic: owner's
   choice, 2026-11-30; the rest: design choice]**. Releases with equal
   creation times are ordered by release digest. Both are per profile. The
   framework does not check that a passed release is older than the run.
6. **Record.** Every measurement record has a Comparisons part (8.7), empty
   when the run was given no earlier release. The run report holds it for a
   withheld candidate too.
7. **No effect.** The verdict, the gated statistics and what `package`
   accepts are the same for any set of earlier releases, including none
   (MEAS-03). A model that is `worse` than its previous release on every
   statistic is still released when its verdict is `noWorse`, and the app
   shows both facts.

Example **[computed, with a normal approximation in place of the bootstrap;
hypothetical inputs]**: with the 200 test pairs of the example above, a
candidate that decides 50 pairs better and 10 worse than the previous
release has percentiles of +0.070 and +0.130 on the decision statistic and
is `better`. With 15 better and 13 worse they are -0.017 and +0.027, so
`cannotTell`. With 10 better and 50 worse they are -0.130 and -0.070, so
`worse`.

What the comparison does not show:

- Each direction is tested one-sided at 95%, like the verdict. When two
  models are equal on a statistic, each wrong label appears in about 5 runs
  in 100 and one of the two in about 10 **[computed from the rule]**. A run
  with several earlier releases, three statistics and two profiles makes
  many such tests and nothing corrects for their number, so some labels are
  wrong by chance. They inform and decide nothing.
- A release trained from an export to the same destination, with this split
  rule, never trained on a test pair of this run, because test pairs are
  fixed by their own identifiers. It may have trained on a row linked to a
  newer test pair: a pair that the newer test pair now keeps out (item 2 of
  the test pairs), or an OK sample the user marked later. That usually
  raises the earlier release's values and can lower them **[assumption:
  size unmeasured]**.
- `group_id` values differ across destinations (32.3). A release trained
  from an export to another destination, or on other data, may have trained
  on today's test pairs. `measure` cannot detect either, because a snapshot
  carries no identifier of its destination scope
  ([section 18](18-risks-and-unknowns.md)).
- The best earlier release is the highest of several measured values, and
  the highest of several noisy values overstates. The comparison with the
  best therefore leans against the candidate, more so with more releases
  (research note, section 9).
- An earlier release trained before a filter existed, or before its wording
  changed, is asked a question it was not trained on.
- With few test pairs most labels are `cannotTell` **[assumption]**. Two
  earlier releases are shown with their values and no label between them:
  only the candidate is compared with each.
- Every compared release is served again in every run, so the cost of
  `measure` grows with the history **[assumption: unmeasured]**.

**What the measurement does not show.**

- It measures agreement with what the user marked and scrolled past, not
  whether an answer is true (8.3).
- An OK sample is an item the user did not mark, not one they approved. The
  more OK samples the user would have marked, the more a measured difference
  understates the true one, so a margin stands for a larger true loss
  (research note, section 3).
- It compares with the original and sets no floor: a model that is no worse
  than an original which answers the filter badly passes.
- With few test pairs the bootstrap bound is itself less reliable, which is
  why a minimum is a constant and the constants study checks the bound at
  that minimum (research note, sections 5 and 7).
- The filter a test pair is asked comes from the cluster it is given and
  from the Mac model's own match of that cluster (8.8 steps 4 and 6). Pairs
  of dropped clusters, and filters no test pair is asked, are not measured.
- The verdict is for the model as a whole. One filter can lose while the
  mean over the filters holds; the record shows each filter's values.
- Stored rows hold placeholders where the live model reads names (31.2), so
  a measured value is not the value on a live page.
- The retention suite asks one kind of question in templated sentences.
- Each bound holds for one run, and every run of a user is tested on the
  same growing set of test pairs. Over many runs, as when Premium trains
  again and again or a self-hosted user trains twice on one snapshot, the
  chance that some run passes by luck grows. Premium runs one job for one
  snapshot and recipe (32.3); nothing limits the number of snapshots.

These limits are accepted in [section 18](18-risks-and-unknowns.md).

## 8.10 One training, derived iOS model

**[design choice]** For each model choice (stock, dataset-tuned, personal) the
system trains exactly one model: the Mac profile model, called the primary
model ([section 30.4](30-inference-placement.md#304-macos-profile-macos-decision)).
The iPhone and iPad model is the derived model. It keeps pico's architecture,
tokenizer family and format-2 contract, so it is asked the same filters
(REQ-ONE-TRAINING, [ADR-0025](adr/0025-one-training-derived-ios-model.md),
[ADR-0032](adr/0032-basal-runtime-prompts.md)). The derived model never reads
a gold answer. The spike (30.10) chooses one of two kinds once:

- **Trim (first choice, ADR-0064).** No external corpus is needed (complying
  with `LIC-01`, which excludes available Polish web corpora). `pico-t` keeps
  all 256 byte tokens, 33 control tokens, 255 format-2 codes, and a
  deterministic, corpus-free, BPE-merge-closed Polish+English balanced Latin
  subset up to 40,000 total tokens (`<= 572 MiB` cap, [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)): select tokens containing Polish diacritics (`ąćęłńóśźżĄĆĘŁŃÓŚŹŻ`) whose letters belong strictly to the EN/PL alphabet ([ADR-0053](adr/0053-english-and-polish-filters.md), bounded by an explicit cap so foreign `ó` tokens from Spanish/Vietnamese do not crowd out Polish/English ASCII subwords) from `pico`'s BPE vocabulary plus its parent BPE merge closure, then fill the remaining budget up to 40,000 tokens in merge-rank order with ASCII/Latin English subwords and parent merges (**[user requirement, 2026-12-19 UTC]** the owner confirmed this quota rule's shape in card `026c`; task `071` picks the quota number from its deterministic sweep, and balanced EN/PL `pico-t` verified in tasks `071` and `071b` via `decisions derive` + `decisions benchmark-quant`). Card `071b` benchmarks `pico-t` quantized variants (`Q8_0`, `Q5_K_M`, `Q4_K_M`) against macOS `basal-omni-pico` (`Q8_0`) on a bilingual PL/EN golden set ([picot-benchmark-golden.schema.json](specs/picot-benchmark-golden.schema.json); real 200–300 post drop-in at `bench/fixtures/picot-golden-pl-en.jsonl`), enforcing in code: `FilterGate.covers` Flip Rate `<= 2.0%` at `0.7` (reported at `0.5`, `0.7`, `0.85` plus p95 abs drift), `Delta ECE <= 0.02` (10-bin ECE + Brier), Polish Token Inflation `<= 1.15x`, and Polish UTF-8 Byte-Fallback `<= 5%`. Q8_0 slices whole rows of `token_embd.weight` without requantizing (bit-identical on identical token pieces). Runs once per primary; no iOS training.
- **Distill (fallback).** When `pico-t` misses the required mobile floor (`floor-mobile`) budgets: a student
  with fewer layers of pico's architecture (keeping the 3:1 ratio of
  linear-attention to attention layers), initialized from pico's layers and
  the trimmed embedding, trained to reproduce the Mac model's raw code
  distributions (before its temperatures) on format-2 prompts. It ships the
  teacher's calibration file, so the temperatures are applied once.
- **A trim preserves answers only where the pieces survive [measured,
  M-2026-11-24].** The arithmetic is exact, and the segmentation is not. At a
  40,000-token cut-off no realistic prompt tokenizes identically: none of ten
  Polish and none of ten English fixtures, because Polish needs 1.39 to 1.45
  times more tokens and English 1.027 times. On those prompts the calibrated
  probabilities move by up to 0.320 (Polish) and 0.384 (English), so the
  derived model answers the user's own filters differently from the primary it
  came from. A larger kept set narrows the gap (100,000 tokens cuts the Polish
  inflation to 1.16 times) and does not fit the caps
  ([section 29.3](29-device-performance.md#293-budgets-and-hard-caps)).
- **Calibration of a trim (ADR-0064).** In R1 (`No corpus`, [ADR-0055](adr/0055-inference-only-until-dss-2027.md)),
  stock `pico-t` ships with its primary's stock temperatures (no refit corpus
  in R1; `ADR-0060` help omits refit-calibration claims). From R2, trained
  `pico-t` refits its calibration file on its own GGUF and records its digest.
  MODEL-05 keeps exact-pieces correctness and reports corpus divergence
  ([section 20](20-enforcement.md#203-gate-catalog)); owner sets acceptable
  divergence for stock `pico-t`. Trained `pico-t` is measured against the
  original iOS model (8.9).

```text
Legend: --> produces or feeds; [ ] artifact or data; ( ) pipeline step.
Only step 1 reads gold answers. Step 4 learns only from step 3 answers.

[labelled format-2 decisions: approved datasets or matched clusters (8.8)]
     |
     v
(1) train the primary: basal-finetune, fuse, export, calibrate
    (stock: none)
     |
     v
[primary: stock or fused pico GGUF + calibration file, ships on Mac]
     |
     +-----------------------------+
     v                             v
(2) trim the vocabulary       (3) the primary answers a question bank
    (once per primary)            over an unlabeled corpus
     |                            (only when a student is needed)
     v                             v
[pico-t of the primary]       (4) distill the student on those answers,
     |                            then prune and quantize if needed
     |                             |
     +-------------+---------------+
                   v
(5) export, run the device checks, write the derivation record
                   |
                   v
[derived artifact: ios-decision, derived_from = primary digest]
```

| Step | Work | Signal | Output |
|---|---|---|---|
| 1 Train | Stock: none, stock pico. Dataset-tuned: `basal-finetune` on approved labelled datasets. Personal: `basal-finetune` on the matched pairs (8.8). Then `basal-export-gguf --outtype q8_0` on the merged weights and `basal-calibrate` against that GGUF on the held-out split | Gold answers | Fused Mac GGUF and calibration file |
| 2 Trim | Apply the trim rule above to the primary's tokenizer, close the kept set under its merges, and rewrite the tokenizer and the GGUF embedding; once per primary | None | `pico-t` GGUF and its trimmed tokenizer |
| 3 Answer | Student only. The shipped primary tuple answers a question bank over the corpus: for a personal derivation the user's trained and suggested filters, plus the starter library and generic decision questions **[design choice]** | None | Answer corpus manifest pinned to the primary digest |
| 4 Distill | Student only. Train the student to reproduce the primary's raw code distributions per prompt (KL divergence, before temperatures), then prune layers if over the latency budget and quantize to Q8_0, each with a recovery pass on the same loss | Primary answers | Student GGUF |
| 5 Export and record | Run the device checks (rule 3). Write the derivation record: parent tuple hash (for R1, pre-qualification `basal_base_sha256` in `071` finalized to qualified Mac `tuple_sha256` in `078`), recipe digest, trim rule version or answer corpus digest, tokenizer digest and the digest of the calibration file it ships | None | Derived artifact and derivation record |

Rules:

1. **Answer with the shipped artifact.** Step 3 runs the exact Mac tuple
   (the exported GGUF and its calibration file) through
   `basal-serve --mode gguf`, not training-time float weights, so the student
   reproduces what Mac users see. An answer corpus whose primary digest
   differs from the declared parent is rejected.
2. **Corpora.** Only a student needs a corpus. It is unlabeled text approved
   in the license register
   ([section 14](14-licensing-strategy.md#commercial-use-register)): Civil
   Comments for English, scrubbed of personal data. No approved Polish source
   exists, and the synthetic corpus cannot be produced because basal models
   do not write text (section 14). A personal derivation adds the user's own
   collected rows, except the test pairs and the pairs kept out with them
   (8.9), which stay on user hardware or in Premium. Start at
   100,000 items **[assumption]**.
3. **Device checks and measurement.** A derived artifact passes the device
   checks (8.5) and records its lineage (MODEL-04). `pico-t` must also match
   pico on prompts whose tokenization uses only kept merges (MODEL-05), which
   is a conversion check.
   A model derived from a trained primary is measured like that primary: on
   the same test pairs and retention suite, against the original of its own
   profile (8.9). It is not measured against its teacher; how far it moved
   from the teacher is MODEL-05's report.
4. **Personal derivation.**
   - *With `pico-t`* (default): step 2 trims the user's fused Mac GGUF. No
     training runs; the trimmed file passes the device checks before release.
   - *With a student*: steps 3 and 4 distill a student adapter from the
     user's fused primary over the user's rows and filters; it is fused into
     the student and exported before release, under the same iOS caps.

   A derivation that fails the device checks, or whose model fails the
   measurement against the original iPhone and iPad model (8.9), produces no
   iOS model. A
   self-hosted or Premium run then writes a release with only the Mac model
   and says why; iPhone and iPad keep the model they run. For a new starting
   model (stock or dataset-tuned) the project ships no release, because every
   starting model must be a complete choice on every device
   (REQ-MODEL-CHOICE).
5. **Independent Mac and iOS models [user requirement, 2026-11-12]
   (REQ-USER-MODELS).** In distillation terms the primary is the *teacher* and
   a derived model is its *student*. The user chooses the Mac model and the
   iPhone and iPad model separately. Any basal-derived model is allowed if it
   passes the app-owned device checks (8.5, MODEL-03), also exposed through
   the R2 toolkit. A user's iPhone and iPad model need not be derived from
   their Mac model. The project's and Premium's iPhone and iPad models are
   always derived from a trained Mac model (REQ-ONE-TRAINING). Each device
   asks its own filters, which never sync
   ([ADR-0056](adr/0056-filters-stay-on-their-device.md)); a Mac model and an iPhone and iPad model chosen separately
   answer them separately.
6. **Release file and model choices [design choice].**
   - *Manifest and signature.* A release is one manifest, `release.json`, and
     its detached signature, `release.sig`. It holds a Mac model, an iPhone
     and iPad model, or both. The manifest lists every file with its SHA-256
     and size, each model's tuple hash (model GGUF, tokenizer, chat
     template, calibration file and runtime), the basal lineage, and the
     trained and suggested filters. Each model states its `derivation`:
     `none` for a basal model as published or a fused Mac model, `trim` or
     `student` for a derived one, which also records `derived_from` (its
     teacher's tuple hash) and the derivation record digest, so the signature
     shows which training it came from. Project
     releases are signed with the project key; a user signs their own
     releases with a key they enrolled in the app (8.7). Signature format,
     trust and the wire schema:
     [section 32.4](32-secure-training-model-delivery.md#324-signed-release-and-trust).
   - *One file.* For file, AirDrop and iCloud Drive transfer, a release is one
     uncompressed tar file: `release.json` and `release.sig` first, then one
     entry per listed file, named by its SHA-256. The containing app verifies
     the signature before it reads anything else, then extracts only its own
     platform's entries and checks each digest. An entry that is not listed, a
     duplicate or a link fails the import. An iPhone never stores the Mac
     weights. Model files the apps already ship (stock pico on Mac, `pico-t`
     on iPhone and iPad) are listed by digest and not repeated. A personal or
     dataset-tuned release holds full fused files: a Mac GGUF of about `774 MiB`
     and an iPhone and iPad GGUF of about `549 MiB` **[computed from the measured
     `pico-t` file, 575,619,136 bytes, M-2026-11-24]**, and each device keeps its active
     and previous models.
   - *Model choices.* Each device records the active release digest, tuple
     hash and generation. It validates and activates the chosen model
     locally. A conflicting save is re-read and shown to the user. Choice
     metadata stays on the device ([ADR-0059](adr/0059-r2-capture-sync-and-free-model-import.md)).
   - *When.* R1 ships with prebuilt defaults. R2 opens compatible import,
     choice and rollback to everyone
     ([section 25.4](25-roadmap.md#254-releases-after-bootstrap)).
7. **Cost.** With `pico-t` the iOS side of a personal model is a
   vocabulary trim of its fused weights, with no training **[assumption: a
   conversion of minutes]**. Training is `basal-finetune` on pico, which
   basal ran on a Mac in about 4 GB of unified memory **[verified,
   FINETUNE.md]**; its time for a user's pair count is unmeasured. A student
   distillation is dominated by step 3. `basal-serve --mode gguf` decodes
   each pico prompt from its first token (basal `engine.py`, `GGUFBackend`;
   [research 2026-11-20, 3.4](research/2026-11-20-basal-on-apple-devices.md#34-what-can-run-the-runtime-contract)),
   so 100,000 items with 5
   questions each, of 40 template tokens, a 150-token state and a 40-token
   question, are 115 million prompt tokens: about 40 hours at the roughly
   800 tokens per second the floor Mac CPU prefilled with one sequence
   **[computed from M-2026-11-11; assumption: lengths and question count]**.
   A self-hosted GPU is expected to be faster **[assumption]**. The 12B
   naming pass of the previous design is gone. Premium runs the same steps;
   only a student makes derivation a per-user cost **[assumption]**.
8. **Premium uses the same tools and keeps a model history [user
   requirement, 2026-11-14, amended 2026-11-30] (REQ-PREMIUM-SAME-TOOLS,
   REQ-PREMIUM-MODEL-HISTORY).** Premium (R3 or later,
   [section 25.4](25-roadmap.md#254-releases-after-bootstrap)) runs the
   framework (8.11) pinned by tag, with the same steps, constants,
   measurement and device checks as a self-hosted run:
   1. Each run trains on everything the user uploaded so far (8.8), derives
      the iPhone and iPad model (rule 4), measures both against the
      original and compares both with every delivered release Premium still
      keeps (8.9).
   2. Premium delivers a release only with models that passed the
      measurement, with its trained and suggested filters and its
      measurement records. When the Mac model is withheld, the run delivers
      nothing: Premium deletes the withheld weights when the run ends and
      keeps the run report, which the app shows with the reason. Premium adds
      no measurement, margin or override of its own.
   3. The user activates a delivered release explicitly on each device
      (section 2.0) and can roll back on the device as before
      ([section 10](10-critical-data-flows.md#train-validate-activate-and-roll-back)).
   4. Premium keeps the data a user uploaded, the releases it delivered to
      that user and the reports of its runs, until the user asks from the
      app for their removal.
   5. **Model history.** The app lists every release Premium delivered to
      the user and still keeps, newest first, each with its date, trained
      filters and measurement records. From the report of the newest run
      that measured a model it also shows, for each profile, how each kept
      release measured on that run's test pairs, which earlier release is
      the previous and which measured best, and the label of that run's
      model, delivered or withheld, against each (8.9,
      REQ-MODEL-COMPARISON). The user can download and activate any of them
      on each device, including one that measured lower than another or
      than the model the device runs, and can remove one release or all of
      them. Removing one release leaves the digest and values that later
      records and run reports hold about it, until those are removed too.
      Premium and the app never activate, preselect, hide, remove or
      withhold a delivered release by a measurement or a comparison, and
      the list stays ordered by date. Values from the records of two
      different runs were measured on different test pairs, and the app
      says so next to them **[design choice]**. A withheld model was never
      delivered and is not in the history.

   A user running the open framework outside unpolar keeps their own
   release files and can import them again. This is artifact compatibility,
   not free product collection or training access
   ([ADR-0058](adr/0058-premium-collection-and-training.md)).

**Why the iOS model keeps pico's architecture.** The owner requires the same
architecture on every device and questions asked at run time (ADR-0032).
The earlier encoder could not be asked a new question. The trim removes only
what a basal readout never needs on Polish and English text, and structured
pruning with distillation is the published route when more must go
([research 2026-11-20, 4.4](research/2026-11-20-basal-on-apple-devices.md#44-options-for-ios)).

## 8.11 Open-source training framework

**[user requirement, 2026-11-12, 2026-11-14, 2026-11-20, 2026-11-25 and
2026-11-30]** Anyone can train and derive unpolar models with the same
framework and checks the project and Premium use, including the measurement
against the original (REQ-USER-MODELS, REQ-MEASURED-RELEASE,
REQ-PREMIUM-SAME-TOOLS). The
framework is `local-training`, a Python package under Apache-2.0 in its own
public repository, `github.com/bajor/unpolar-training`
([ADR-0036](adr/0036-separate-training-repository.md)), which calls the basal
engine's own `basal-finetune`, `basal-calibrate` and `basal-serve` pinned by
tag. The project builds its own releases with it and Premium runs it pinned by
tag, so there is one pipeline, not a public copy of a private one. The complete
framework starts in R2 (standalone Apache-2.0 CLI and R3+ Premium backend)
([section 25.4](25-roadmap.md#254-releases-after-bootstrap)). The free app
provides no export, training guide or launcher. R1's vocabulary trim and its
checks run only in the inference repository, not this deferred framework.

| Command | What it does | Output |
|---|---|---|
| `local-training scrub` | Removes links, e-mail addresses, phone numbers, postal addresses, handles and the personal names Apple's name tagger finds from a corpus with the app's redaction configuration (`NSDataDetector`, the handle pattern and `NLTagger`), through a Swift helper on macOS ([section 31.3](31-privacy-consent-and-legal-notices.md#313-project-training-corpora)) | Scrubbed corpus and scrub record |
| `local-training cluster` | Sets the test pairs aside, deduplicates and embeds the remaining marked rows, clusters them, drops small clusters, matches each kept cluster to one of the exported filters or writes a suggested filter by basal decisions, writes the labelled format-2 decisions, and gives each test pair its cluster (8.8 steps 2 to 6) | Labelled decisions for training, the test decisions, trained and suggested filter lists, cluster manifest |
| `local-training train` | Runs `basal-finetune` on the labelled decisions for training from the starting model, then `basal-export-gguf --outtype q8_0` on its merged weights and `basal-calibrate` against that GGUF on the held-out split (8.8 steps 7 and 8); for a dataset-tuned starting model the same on approved datasets | Fused Mac GGUF, calibration file and training record |
| `local-training derive` | Trims the vocabulary of a primary (the stock base once, and each fused primary), or distills a student, full or as a student adapter fused before export (8.10) | Derived artifact and derivation record, or a failure report |
| `local-training measure` | Serves each trained model and its original with `basal-serve --mode gguf`, asks both the test decisions and the retention suite, and computes the statistics, lower bounds and verdict (8.9); it serves the earlier releases it is given in the same way and writes the comparison with each, which changes no verdict; it reads no other input and has no setting | The run report, with one measurement record per trained model, bound to both tuple hashes and holding the comparison |
| `local-training check` | Runs the device checks on a release: MODEL-01, MODEL-04, MODEL-05, TOK-01, DEC-01 and DEC-02 through `decisions check`, built for macOS from the inference tag the lock pins, with the runtime envelope (PERF-08) and the host load increment (8.5) | Check report bound to the release's tuple hashes and the contract version |
| `local-training package` | Writes and signs `release.json` with the user's enrolled key, including the trained and suggested filters and each trained model's measurement record digest, and builds the release file (8.10 rule 6); it refuses a model that `train` produced, or that `derive` made from one, without a `noWorse` record for its tuple and its original's, computed with the protected constants | One release file to import |

Rules:

1. **Same checks as ours, pinned.** `check` runs the checks the inference
   repository publishes (8.5), which the project's pipelines also run, from
   the tag recorded in `model-import.lock.json`: the lock names that tag, the
   contract `VERSION` and a tree hash per contract path, `check` builds
   `decisions` from it, and `package` refuses a release without a passing
   report from it. The REQ table the framework's own tests are checked against
   comes from the product commit in `product.lock.json`. MODEL-08 fails a
   missing, stale or edited pin, so a run cannot be checked against an old
   contract or requirement set. `check` omits only the device lab, which a user
   cannot run. Importing an artifact never requires the framework, the lock or
   a report, and always repeats the app's own checks (MODEL-03).
2. **Device limits built in [user requirement, 2026-11-14].** Every model the
   framework writes fits the devices it targets: `derive` trims, prunes and
   quantizes until the iOS model fits the iOS caps (8.10), `train` writes a
   fused model only for a basal base whose profile envelope is measured, and
   `package` refuses a model without a passing check report. Premium uses the
   same commands and limits.
3. **Release contents** follow 8.10 rules 5 and 6: a release holds the models
   that pass `check` and, when they were trained, `measure` (8.9). A model
   the framework did not train, such as `pico-t` of the stock base, needs no
   record. The app never requires one to import a model (MODEL-03).
4. **The user's data stays with the user.** The framework runs on hardware the
   user controls and sends nothing anywhere; basal's tools run on the same
   machine. An Apple silicon Mac runs every command; `check` and `package`
   build the pinned inference repository, which Swift Package Manager fetches.
   A Linux machine with a GPU runs `cluster`, `train`, `derive` and `measure`;
   `scrub`, `check` and `package` need macOS, because they use Apple's data
   detector and
   name tagger and the same decision runtime as the app, built for macOS **[design choice]**. Examples captured by the app
   arrive already redacted (31.2). A user with only a Linux GPU therefore runs
   the four Linux commands there, then copies the model files and
   measurement records, their own data, to a Mac of theirs for `check` and
   `package`. Premium's pipeline does the same: its Linux GPU runs `cluster`,
   `train`, `derive` and `measure`, and a macOS step runs `check` and
   `package` (REQ-PREMIUM-SAME-TOOLS). The training
   repository's own CI follows the same split: its Apple-only tests carry the
   pytest marker `apple`, run only on the `macos` queue and are excluded from
   the Linux run (TOOL-01, [section 20.7](20-enforcement.md#207-the-training-repository)).
   **[user requirement, 2026-12-01; amended 2026-12-10 by ADR-0065]** The project
   runs its own Linux commands on rented RunPod GPUs and tests the models it
   releases on the two required floor devices (`floor-mobile` — iPad Air M3 or
   optional iPhone Air — plus `floor-mac`). **[design choice]** A pod gets no user data, and a
   release's `measure` runs on the Mac
   ([ADR-0050](adr/0050-runpod-training-and-device-tests.md)).
5. **Licenses.** LIC-01 governs the project's inputs, including the basal
   engine and the basal base models, over each repository's own register
   (section 14). For a user run, `check` records every
   input's declared license in the release manifest; the user is responsible
   for what they train on (Terms of Use, 31.6).
6. **In the app [user requirement, 2026-11-14; superseded by ADR-0058 on
   2026-12-06].** Under [ADR-0058](adr/0058-premium-collection-and-training.md),
   the free app provides **no** export, self-hosted training guide, or job
   launcher (`FREE-01` / `REL-01`). The external `unpolar-training` repository's
   public `README.md` and guide (item 7) remain the sole home for self-hosted
   training instructions (`cluster`, `train`, `measure`, `check`, `package`,
   `derive`), stating that a trained model is released only when measurement
   shows it is no worse than the original.
7. **Guide.** The training repository's `README.md` walks through one example
   end to end: cluster a small public example set against fixture filters,
   match and suggest, fine-tune and calibrate stock pico, measure, check,
   package and import. TOOL-01 runs that example in that repository's CI on a
   tiny fixture model in basal's format, so the guide cannot go stale. Its
   measurement step runs with fixture constants through the function the
   `measure` command wraps; a separate test covers the command itself
   (MEAS-01). A second run of the example passes the first run's release to
   that step and shows the comparison (MEAS-03). It states that the
   whole pipeline needs this repository, the pinned inference repository and a
   Mac, and that importing a model needs neither.
