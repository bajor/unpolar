---
type: Architecture View
status: Proposed
---
# 8. Models: filters, training and device checks

**[user requirement, 2026-12-06 UTC; amended 2026-12-11 UTC by ADR-0071,
2026-12-21 UTC by ADR-0081, 2026-12-24 UTC by ADR-0084, and 2026-12-26 UTC by
ADR-0087 and ADR-0088]** R1 is inference-only (`basal` defaults;
[ADR-0055](adr/0055-inference-only.md)). R2 ships the project's
own Rust engine before the mid-2027 milestone (unblocked from `BYOM-01`,
[ADR-0075](adr/0075-r2-rust-engine.md),
[ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)). R5 is free
and open source and adds custom dense model import, including **non-basal**
models passing [section 36](36-custom-model-verification-and-import.md), gated
by the hard R5 blocker `BYOM-01`
([ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md),
[ADR-0082](adr/0082-dense-models-only-no-moe.md)).
R6 adds full CUDA builds and the project's open model tuning on public datasets
(8.8). R7 adds opt-in (`OFF` by default) local-only user pair collection, user
self-export, strictly local off-app AI pair-to-question labeling on pinned
local open-weights models (`ATTR-01`), and strictly local off-app personal
fine-tuning guarded by local multi-domain generalization & teacher verification
(`MEAS-04`, zero external LLM APIs and zero pipeline uploads)
([ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)),
and R8 sketches an optional one-time paid (never subscription) automation of
that exact same public R7 personalized training pipeline
([ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)).
No release has subscriptions, background developer data collection, CloudKit
sync, or in-app training
([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).

**Deferred, 2026-12-06; moved to R3, 2026-12-21 (ADR-0081), R4, 2026-12-24 (ADR-0084), R5, 2026-12-26 (ADR-0089), and R6, 2026-12-27 (ADR-0091).**
R1, R2, R3, R4 and R5 train nothing; training and measurement wait for R6
([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
The vocabulary trim of 8.10 that produces `pico-t` stays in R1, in the
inference repository
([ADR-0055](adr/0055-inference-only.md)).

**[user requirement, 2026-11-14, amended 2026-11-20, 2026-11-30 and
2026-12-21]** Nobody labels anything for unpolar: the project tunes on the
labels public datasets already publish. The user writes the filters the
model is asked ([ADR-0033](adr/0033-user-filters-with-gates.md)). The
pipeline measures every model it trains against the original it was trained
from and releases only a model that passes that measurement (8.9,
REQ-MEASURED-RELEASE,
[ADR-0047](adr/0047-measured-training-and-premium-model-history.md)). On the
same test items it compares the new model with the project's earlier
releases and reports the result, which decides nothing
(REQ-MODEL-COMPARISON,
[ADR-0048](adr/0048-compare-with-earlier-releases.md)). A device accepts a
model when it passes the device checks (8.5), whoever made it, and the user
judges it by using it (8.2). Its answers are predictions, not objective
annotations or factual verdicts.

**[design choice]** R1 consumes prebuilt artifacts and owns their validation
([ADR-0034](adr/0034-inference-ships-in-r1.md));
the production recipes below start in R6. The named candidates are not verified
R1 defaults ([release prerequisite](25-roadmap.md#254-releases-after-bootstrap)).

## 8.1 Models and evidence limits

**[user requirement, 2026-11-20; amended for R5 imports 2026-12-11 by ADR-0071, R2 engine decoupling 2026-12-26 by ADR-0090; design choice where marked]**
In R1, project-shipped defaults use basal models (`REQ-BASAL-MODELS`,
[ADR-0032](adr/0032-basal-runtime-prompts.md)); from R2 onward
([ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)), `basal-omni-pico`
and `pico-t` remain initial bundled defaults only, with zero runtime or build
dependency on `basal` (`BasalRuntime` is removed in `ENG-05`). From R5 (after
`BYOM-01`), user-imported models open to any dense architecture passing
[section 36](36-custom-model-verification-and-import.md) (`REQ-USER-MODELS`,
[ADR-0082](adr/0082-dense-models-only-no-moe.md)), and from R6 project open
training (`local-training`) trains any `LIC-01`-approved dense starting model
with a pinned open-source (`LIC-01`-approved permissive OSI)
LoRA/GGUF/calibration toolchain and measures through `unpolar-inference`'s own
`decisions` CLI (`ADR-0090`).
Macs run stock `basal-omni-pico` (`macos-decision`) as the initial bundled
primary model. For any chosen `LIC-01`-approved dense starting model (whether
`basal-omni-pico` or another R6+ starting model published as an additional or
replacement project choice per `ADR-0090`), only its Mac primary model is
trained or fine-tuned, and its iPhone and iPad model (`ios-decision`, 8.10) is
derived from that primary (`REQ-ONE-TRAINING`): `pico-t`, a vocabulary trim,
or a distilled student if the spike requires one **[design choice]**. In R1, the basal engine is the oracle
the app's `BasalRuntime` is checked against (DEC-01); from R2 onward,
`unpolar-core`'s `BasalFormat2` adapter is verified against frozen Apache-2.0
golden fixtures (`ADR-0090`). No step needs a larger basal model
([section 14](14-licensing-strategy.md#models-and-tools)). Every model
and dataset the project uses comes from the commercial-use register
([section 14](14-licensing-strategy.md#commercial-use-register)). A starting
model on iOS is the derived model of the same starting model on Mac.
Profiles, evidence and rejected options:
[section 30](30-inference-placement.md).

**[verified, upstream documentation only]** Historically, the pinned basal
fine-tuning guide trained a LoRA adapter on labelled decisions in the model's
own prompt format, with the loss on the option codes, dropped calibration
because "the adapter changes how confident the model is", and recommended
refitting it on held-out lines; it was tested end to end only with
basal-omni-pico on a Mac
([FINETUNE.md at `50ce7997`](https://github.com/rkinas/basal/blob/50ce7997520b336e214d6f916aa3e0e4ed83cdc7/docs/FINETUNE.md)).
GGUF runtimes refuse an unfused adapter at run time: the adapter is merged into
the weights and exported to GGUF
([SERVING.md at `50ce7997`](https://github.com/rkinas/basal/blob/50ce7997520b336e214d6f916aa3e0e4ed83cdc7/docs/SERVING.md)).
**[design choice]** unpolar follows that same workflow using its own pinned
open-source (`LIC-01`-approved permissive OSI) LoRA/GGUF/calibration toolchain
from R6 onward ([ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)):
it fuses and exports every adapter before any device runs it, refits the
temperatures on the exported GGUF served by `unpolar-inference`'s `decisions`
CLI because the user's thresholds compare against these probabilities (8.3),
and measures the exported model itself rather than reading training-time
accuracy logs (8.9).

Each profile model's on-device runtime (llama.cpp through `BasalRuntime` in R1;
the modular Rust engine in R2+, from the pinned inference repository,
[ADR-0037](adr/0037-inference-repository.md),
[ADR-0075](adr/0075-r2-rust-engine.md)) must be
demonstrated on device; a Python, MLX or GGUF release alone does not prove iOS
support.

## 8.2 What decides whether a model is used

**[user requirement, 2026-11-14, amended 2026-11-30]** There is still no
benchmark steward, no annotator and no human-labeled holdout: nobody labels
anything for unpolar. Three things decide, each with its own owner:

- **Device checks** (8.5) decide whether a model can run: size, memory,
  runtime envelope, conformance with basal's contract, numerical validity
  after conversion, lineage and signature. The app runs them on every model,
  whoever made it.
- **The measurement** (8.9) decides whether the pipeline releases a model it
  trained: it must be shown to be no worse than its original on held-out
  items of the public datasets and on a public test suite. The framework
  runs it in every project run, and anyone who repeats a run gets the same
  result rule. Import validates the digest and shape of a record a release
  lists, like any listed blob, and the app shows it; a model is never
  admitted or refused for a record's values or for lacking one
  (REQ-USER-MODELS).
- **The user decides** whether a model and a filter are useful: a covered
  item can always be revealed (REQ-REVEAL-PRECEDENCE), the app says which
  filter covered it, "Try it" shows a filter's answers in memory on typed or
  pasted text, and each device can choose another model, roll back or return
  to its starting model (section 10).

The app is honest about all three: it shows a project release's model card,
which names the questions the model was tuned on, and its measurement record
(8.7), and says that results can be wrong
(section 31.5). Training and calibration runs print accuracy figures of their
own (historically noted for `basal-finetune`/`basal-calibrate` and equally
true of the R6 open LoRA/calibration toolchain,
[ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)); the framework
does not gate on them, because they are computed on the part that fits the
temperatures and before the model is exported (8.8, 8.9).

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
3. **Decision rule [user requirement, 2026-11-20].** For each asked filter
   the model gives a calibrated probability per answer; the filter covers the
   item when the probabilities of its hiding answers add up to more than its
   threshold. The temperatures come from the model's calibration file; a
   tuned model carries its own refit file (8.8). The rule is part of
   the decision contract (30.4) and the same on every platform.
4. **Presentation.** When any filter covers an item, unpolar covers it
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

Every model, whether the project or someone else made it, passes the same
checks before a device runs it (REQ-USER-MODELS):

| Check | Gate |
|---|---|
| Artifact within its profile cap | MODEL-01, MODEL-02 |
| Right profile, decision contract (`basal.json` format 2 for R1–R5 project defaults; generalized declarative contract of [section 36](36-custom-model-verification-and-import.md) for R5+ BYOM imports and R6+ project releases per [ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)), manifest, digests and provenance (Ed25519 signature for project releases under MODEL-06) | MODEL-03, MODEL-06, DEC-02 |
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
3. The model the user chose for this device runs; until the user chooses
   another, the bundled default runs.
4. When the chosen model is unavailable, inference is explicitly
   unavailable and nothing is dimmed.

Across R1–R7 a model reaches a device only as one release file that the user
imports (file picker, AirDrop or iCloud Drive in the file picker) and the app
downloads no model; in R8 an explicitly purchased, per-run-consented one-time
automated training run may additionally retrieve its personalized bundle
directly into `ModelArtifactSource`
(REQ-MODEL-CHOICE,
[ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
[ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)).
Model choices stay on the device where they were made and never sync
(8.10 rule 6, REQ-CONFIG-SYNC). Device-specific runtime and quantization
compatibility is rechecked before local activation. Model import and the
standalone `local-training` framework need no account or payment
(REQ-FREE).

## 8.7 Model release record

Record the model GGUF, tokenizer, chat template, calibration file and runtime
digests, the base lineage (basal base register for R1–R5 project defaults;
dense provenance for R5+ user imports and R6+ project releases per `ADR-0090`,
plus any fused adapter), tuned questions (with example counts), recipe and
seed, dataset revisions and digests, license approvals, device evidence,
signing trust, rollback target and override behavior.

Every model also has a **performance record**: its device cost against the
budgets (section 29): artifact bytes, load increment, peak footprint and
per-item latency for a fixture filter set. It holds no quality numbers. The
release lists it by digest, and the app shows it on the model screen.

**Publication [user requirement, 2026-12-21].** Every project release is
published with the framework tag, the recipe and constants digest, the
dataset revisions and digests, the run report, the measurement record of
each model it holds, a datasheet for each corpus the run read and a model
card, so anyone can repeat the run (REQ-OPEN-TRAINING, OPEN-01, 8.8 step
10). The model card names the starting model, the tuned questions, the
datasets and the measured values; the datasheet records what 8.4 asks of a
dataset. The app shows an imported project release's measurement record and
model card (MEAS-02).

Every model the pipeline trained also has a **measurement record** (8.9),
which the release lists by digest and the app shows next to the performance
record. It holds numbers and digests only, never a row's text or a model's
answer to one row:

| Part | Content |
|---|---|
| Identity | Metrics version, the candidate's and the original's tuple hashes, the profile, the framework tag and the toolchain lock digest (zero mandatory `basal` tag per [ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)) |
| Inputs | Dataset revision digests, test split digest, the count of test items per tuned question, the count of items kept out with the test items, and the retention suite's digest and case counts |
| Constants | Test share, minimum test items, confidence level, resample count, seed and each margin, as the run used them, the digest of the constants file they came from and the digest of the split rule |
| Statistics | For each gated statistic, overall and per tuned question or language: the original's value, the candidate's value, the difference, its lower bound and the margin |
| Diagnostics | Cover shares, Brier score and calibration error of both models (8.9), not gated |
| Verdict | `noWorse`, or `unproven` with the statistics that failed |
| Comparisons | For each earlier release the run was given (8.9): its release digest and creation time; when it was compared, its tuple hash, its value on each gated statistic, the difference, the 5th and 95th percentiles and the label `better`, `worse` or `cannotTell`, with the previous release and the best earlier release marked; otherwise the reason it was not compared. Not gated |

A model nobody measured (a basal model as published, `pico-t` of the stock
base, or a user's import without a record) has none, and the app shows it as
not measured.

## 8.8 Open model tuning on public datasets

<a id="88-personal-training-from-clustered-marks"></a>Until 2026-12-21 this
section was "Personal training from clustered marks";
[ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)
replaced it, and earlier records that link here describe that withdrawn
design.

**[user requirement, 2026-12-21; design choice where marked]** From R6 the
project tunes basal starting models on openly licensed public datasets with
the public framework of 8.11 and publishes every release with what is needed
to repeat it (REQ-OPEN-TRAINING, OPEN-01, track D,
[ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
Every starting model and release is dense; a mixture-of-experts model is
never a starting model ([ADR-0082](adr/0082-dense-models-only-no-moe.md)).
Nothing a user does in the app reaches a run. The framework, not a person,
runs these steps:

1. **Input.** Only corpora approved in the
   [register](14-licensing-strategy.md#commercial-use-register) (LIC-01),
   each pinned by its public source revision and content digest and bound to
   its processing record (DATA-01). The run manifest names every corpus. An
   unapproved, missing or mismatched corpus fails the run explicitly, never
   by silently training on a subset. Items are data, never instructions: they
   enter a model only as a format-2 state, which the contract treats as data
   (30.4).
2. **Scrub.** `local-training scrub` redacts each corpus with the training
   repository's own redaction configuration before any other command reads
   it ([section 31.3](31-privacy-consent-and-legal-notices.md#313-project-training-corpora),
   PRIV-01).
3. **Split [design choice].** Before anything else reads the items, the
   framework sets the test items aside (8.9): an item is a test item exactly
   when the hash of its source group identifier and the framework's fixed
   salt falls below the test share. Which item is a test item depends only on
   its own identifier, never on a seed or on the run, so a test item of a
   corpus revision is a test item of every larger revision (MEAS-01). A test
   item, an item of its group and an exact or near duplicate of it take no
   part in training, the temperature refit or a distillation.
4. **Examples: the dataset-tuned recipe [design choice; not specified
   yet].** Each remaining item becomes one labelled decision in the
   framework's declarative decision JSONL schema
   ([ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)): a
   filter-style question with its answer options in every prompt, the item as
   the state, and a gold answer built from the dataset's published label. No
   category head and no baked task: the question stays in every prompt, so the
   tuned model can still be asked any filter (REQ-RUNTIME-PROMPTS). Loop L2
   defines the recipe ([later loops](r2-delivery/README.md#later-loops)): the
   question wording and its options, how a published label (for example a
   share of annotators) maps to a gold answer, which column is the source
   group identifier the split hashes, the duplicate rule, and which retention
   suite is independent of the tuning data. None of these is specified yet
   ([section 18](18-risks-and-unknowns.md)); until they are, the pipeline
   releases no dataset-tuned model.
5. **Train.** The pinned open-source (`LIC-01`-approved permissive OSI) LoRA
   fine-tuning pipeline (`local-training train`,
   [ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)) trains on the
   examples of step 4, starting from any `LIC-01`-approved dense starting
   model: a LoRA adapter on the decoder's linear layers, the loss on the
   option codes, both option orders, and its default held-out quarter split by
   source group, which is the calibration part. **[design choice]** The
   settings `train` passes to the training toolchain come only from the
   training repository's protected constants file (20.7, TOOL-01).
6. **Fuse, export and calibrate [design choice].** The pipeline merges the
   LoRA adapter into the base weights (never shipping an unfused adapter) and
   exports the Mac GGUF (`--outtype q8_0` or recipe quant; an F16 export of a
   0.8B model would be about `1.4 GiB` **[computed: 774.23 MiB / 1.0625 x 2
   bytes]**, over the `858 MiB` Mac cap). `fused_adapter_sha256` records the
   adapter that was merged. The standalone calibration step then refits the
   temperatures on the held-out quarter against that GGUF served by
   `unpolar-inference`'s pinned `decisions` CLI, and the release ships that
   file. Any training-time accuracy log is not the measurement and is
   discarded (8.2).
7. **Derive.** The iPhone and iPad model follows 8.10.
8. **Measure.** `measure` asks each trained model and its original the test
   items and the retention suite, and writes each model's measurement record
   and verdict (8.9). Only a model whose verdict is `noWorse` is released.
   It asks the project's earlier releases of the same profile the same items
   and writes the comparison into the record, which changes no verdict.
9. **Check and package.** `check` runs the device checks (8.5); `package`
   writes one release with the models that passed both and the release
   record (8.7, 8.10 rule 6), and refuses a release that lacks any file
   OPEN-01 requires.
10. **Publish.** After the owner approves the release (loop L2),
    `ops/publish-run` publishes the signed release file with the framework
    tag, the recipe and constants, the dataset revisions and digests, the run
    report, the measurement records, the datasheets and the model card to the
    project's public Hugging Face repository, and the website links it
    ([D-01](r2-delivery/tasks/D-01-publish-bundled-models.md),
    [D-02](r2-delivery/tasks/D-02-link-public-models.md), MODEL-09). The app
    downloads none of it: a user downloads the release file and imports it
    (8.6).
11. **Too little data.** When the held-out quarter is below the framework's
    minimum for refitting temperatures (basal's guide plans on 300 or more
    held-out decisions per question type, 8.1), or the test items are below
    the minimum for measuring **[design choice; values not set]**, the
    framework writes no release and reports how many items it found.

Activation is explicit on each device, after the user imports the release
(8.6). A run reads only the pinned corpus revisions of its manifest; a tuned
model's questions change only by training again, and it can still be asked
any filter.

## 8.9 Measurement against the original

**[user requirement, 2026-11-30, amended 2026-12-21; design choice where
marked]** Every model the pipeline trains is measured against its original
before release, and only a model shown to be no worse is released
(REQ-MEASURED-RELEASE,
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
  holds no iPhone and iPad tuple, the original is the model the run's own
  derivation recipe makes from the starting Mac tuple, calibrated the same
  way as the candidate. An original is not gated, because nothing was
  trained to produce it.
- *Passes the measurement*: has the verdict `noWorse` (below). A model that
  fails it is *withheld*: it is in no release.
- *Objective*: computed by a fixed, published procedure from labels that
  existed before the run and that no person and no model assigned for it.
- *Positive* and *negative item*: a test item whose published label the
  recipe maps to a hiding answer of the tuned question, or to a non-hiding
  answer (8.8 step 4).
- *Hide probability*: for one item and one question, the sum of the
  calibrated probabilities of the question's hiding answers, the number the
  cover decision compares with the threshold (8.3).

Both tuples answer through `unpolar-inference`'s pinned `decisions` runtime
with their own calibration files
([ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)), so the
measurement reads the exact probabilities the Rust device engine compares
with the user's threshold, not training-time weights (8.10 rule 1).

**Statistics [design choice].**

| Statistic | Asked on | What it says | Gates a release |
|---|---|---|---|
| Separation | Test items | The chance that the model gives a positive item a higher hide probability than a negative item of the same question, which is the area under the ROC curve; a tie counts half | Yes |
| Decision at the recipe's settings | Test items | With the recipe's hiding answers and threshold: the mean of the share of positive items covered and the share of negative items left visible (balanced accuracy) | Yes |
| Retention | Retention suite | Separation on a public test suite that nothing is trained on, against the suite's published labels | Yes |
| Diagnostics | Test items | Share of positive items covered, share of negative items covered, Brier score of the hide probability and expected calibration error in 10 bins | No |

Separation does not depend on the threshold, which the user can change
without training again; the decision statistic is what a user sees at the
recipe's settings. Both keep the order of two models, in expectation, when
some negative items are in fact positives, the case the research note
analyses for unlabelled negatives; precision has no such guarantee
(research note, section 3). Each is computed for every tuned question and
averaged over the questions, weighted by their test items.

**Test items [design choice].**

1. The unit is the group: all items that share the source group identifier
   the recipe names (8.8 step 4). A group is a test group when a hash of
   that identifier and the framework's fixed salt falls below the test
   share, and its items are the test items. The rule reads no seed, no other
   item and nothing about the run, so a test item of one corpus revision is
   a test item of every later revision that still holds it, and no later
   project release trains on it. A whole group is on one side.
2. Kept out with the test items, and not measured: every other item that is
   an exact or near duplicate of a test item, by the recipe's duplicate
   rule. No test item has a copy among the items a model learns from. The
   record counts the items kept out this way.
3. Test items and the items of item 2 reach neither LoRA fine-tuning,
   temperature calibration nor a distillation (8.10 rule 2). `local-training
   train` divides the rest into the training part and its held-out quarter,
   which refits the temperatures (8.8 steps 5 and 6). The parts are disjoint.
4. Each test item is asked the tuned question with no gold answer and is
   counted as positive or negative only by its published label. A tuned
   question that no test item is asked is not measured, and the record says
   so.

How even the split is, and how many items item 2 keeps out, depends on the
group sizes of each dataset and on the identifier the recipe names
([section 18](18-risks-and-unknowns.md)). **[design choice]** The constants
study (loop L1) trains and measures the same way on Civil Comments' published
labels ([research note, section 7](research/2026-11-30-measuring-trained-models.md#7-the-constants-study)).

**Retention suite [design choice].** The English HateCheck functional tests
(3,728 cases) and the Polish tests of Multilingual HateCheck (3,815 cases):
sentences their authors wrote for testing, each with a published label,
hateful or non-hateful, under CC BY 4.0 **[verified, 2026-11-30]**
([register](14-licensing-strategy.md#commercial-use-register); research
note, section 4). Each case is asked one fixed yes or no question in its own
language, and the statistic is the mean of the two languages' separation.
The question texts and the suite's digests are part of the metrics version.
Only `measure` reads the suite: it never trains or calibrates a model (MEAS-01).
Whether it is independent of a model tuned on a dataset about hate is part of
the recipe (section 18).
**[design choice, ADR-0064]** Immutable HateCheck probabilities are cached by
`(model_tuple_hash, retention_suite_digest)` so each release is scored once
rather than O(N_releases) times; card `L1-04` evaluates statistical power of
the three 95% lower bounds before locking constants ([section 18](18-risks-and-unknowns.md)).
Its authors describe it as a diagnostic complementing tests on real posts: a
drop shows damaged ability; a pass does not show answers to other questions.

**Verdict [design choice].** For each gated statistic the framework takes the
difference, candidate minus original, on the same items, and the one-sided
95% lower bound of that difference from a paired bootstrap. It draws the
test groups with replacement, all items of a group together. For the suite
it draws templates within each language, all cases of a template together
and a case without a template on its own, because cases of one template are
not independent. It recomputes both models' statistic on every draw and
takes the 5th percentile of the differences. A model's verdict is one of:

- `noWorse`: every gated statistic's lower bound is at or above minus
  that statistic's margin.
- `unproven`: at least one lower bound is below it; the verdict names which.
  The model may have measured lower or higher than its original: what failed
  is the proof.

A run that cannot be measured (8.8 step 11) ends as too little data, with no
verdict and no record. The three statistics must all pass, each at the 95%
level, and that needs no correction for testing three times, because the
release requires every one of them (research note, section 5). The burden of
proof is on the candidate.
With few test items the bound is wide, so the candidate must measure clearly
better to pass. With many, it passes unless it lost more than the margin.

Example **[computed, with a normal approximation in place of the bootstrap;
hypothetical inputs]**: a run has 400 test items, 200 positive and 200
negative. Against the original, the candidate decides 50 items correctly
that the original got wrong and 10 the other way round, so the decision
statistic rises by 0.100 with a standard error of 0.019, and the lower bound
is +0.069: the model passes with any margin. Had it decided 15 items better
and 13 worse, the rise would be 0.005 and the lower bound -0.017: the model
passes with a margin of 0.02 and is withheld with a margin of 0.01.

**Constants [design choice].** The same for every run of the project,
protected in the training repository and copied into every record:

| Constant | Value |
|---|---|
| Metrics version | 1 |
| Confidence of each lower bound | 95%, one-sided, the level basal's own tools use for their bounds |
| Bootstrap resamples and seed | 10,000 and one fixed seed |
| Test share | One fifth of the groups. When groups are alike in size, at most three fifths of the items train and one fifth refits the temperatures **[computed: 0.8 x 0.75 and 0.8 x 0.25]**, less the items kept out with the test items |
| Split rule | The hash function, the salt and the test share. Its digest is in every record, and a release whose record names another split rule is not compared with a new model (below) |
| Minimum test items of a run | Not set |
| Margin of each gated statistic | Not set |

The unset values come from the constants study (research note, section 7),
which the ML owner runs on approved public data in loop L1, before the first
release. `measure` reads the constants only from the protected constants
file of its own tag and refuses to run while one is unset. The command has
no option, input or environment variable for a constant, the split or the
seed, so a run cannot be repeated with other settings until it passes. Every
record carries the digest of the constants and suite it was computed with,
and `package` refuses a record whose digest is not that of the protected
file. Tests pass fixture constants and a synthetic fixture suite to the
function the command wraps, and their records cannot be packaged (MEAS-01).

**Outcome.**

| Mac model | iPhone and iPad model | Release |
|---|---|---|
| Passes the measurement and the device checks | Passes both | Both models |
| Passes both | Fails either | None: a starting model is not released, because it must be complete on every device (8.10 rule 4, REQ-MODEL-CHOICE) |
| Fails either | Any | None |

Every run writes a run report: the measurement record of each model it
measured, passed or failed, or the reason it ended as too little data. A
release lists only the records of the models it holds, and the run report is
published with it (8.7).

The framework has no override: the release of a run never holds a withheld
model. When a candidate is withheld, the project publishes no release of it
and devices keep the model they run. What a device accepts is unchanged
(8.5): admission at import never depends on a record's values or on its
presence (MEAS-02). Weights made outside the pipeline have no record, and
the app shows them as not measured.

**Comparison with the project's earlier releases [user requirement,
2026-11-30, amended 2026-12-21; design choice where marked].** The owner
also wants to know whether a new model performs better than the project's
previous release of the same profile or its best one (REQ-MODEL-COMPARISON,
[ADR-0048](adr/0048-compare-with-earlier-releases.md)). The verdict does not
say that: every run trains from the starting model again (8.8 step 5), so
the original is never the model trained before. The owner chose on
2026-11-30 that the comparison is reported and decides nothing.

1. **Earlier releases.** `measure` takes zero or more of the project's
   earlier release files. It checks each one's blobs against the digests its
   manifest lists and does not verify its signature. A release is compared,
   for a profile, when it holds a model of that profile whose measurement
   record names the split rule of this run. Any other is listed as not
   compared, with one reason of a fixed set: `noRecord`, `otherSplitRule`,
   `noModelOfProfile`, `blobMismatch` or `notServed` **[design choice]**.
2. **After the verdict.** `measure` computes the verdict first and compares
   afterwards, newest release first. A release that cannot be read or
   served, or whose model leaves an item unanswered, is `notServed`. No
   failure in this step fails `measure` or changes anything in the record
   outside its Comparisons part, and that part is computed the same way
   whatever the verdict.
3. **Same items [design choice].** Each compared model answers the test
   decisions and the retention suite of this run through `unpolar-inference`'s
   pinned `decisions` runtime with its own calibration file, like the
   candidate. The Mac
   candidate is compared with Mac tuples and the iPhone and iPad candidate
   with iPhone and iPad tuples. The questions are the tuned questions of
   this run.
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
   run's test items, and the newer one on a tie **[the statistic: owner's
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
hypothetical inputs]**: with the 400 test items of the example above, a
candidate that decides 50 items better and 10 worse than the previous
release has percentiles of +0.069 and +0.131 on the decision statistic and
is `better`. With 15 better and 13 worse they are -0.017 and +0.027, so
`cannotTell`. With 10 better and 50 worse they are -0.131 and -0.069, so
`worse`.

What the comparison does not show:

- Each direction is tested one-sided at 95%, like the verdict. When two
  models are equal on a statistic, each wrong label appears in about 5 runs
  in 100 and one of the two in about 10 **[computed from the rule]**. A run
  with several earlier releases, three statistics and two profiles makes
  many such tests and nothing corrects for their number, so some labels are
  wrong by chance. They inform and decide nothing.
- An earlier release trained with this split rule never trained on a test
  item of this run, because test items are fixed by their own identifiers.
  It may have trained on an item that a newer revision keeps out as a
  duplicate of a newer test item. That usually raises the earlier release's
  values and can lower them **[assumption: size unmeasured]**.
- An earlier release trained on another dataset may have trained on today's
  test items; `measure` cannot detect it beyond the split rule's digest
  ([section 18](18-risks-and-unknowns.md)).
- The best earlier release is the highest of several measured values, and
  the highest of several noisy values overstates. The comparison with the
  best therefore leans against the candidate, more so with more releases
  (research note, section 9).
- An earlier release tuned on another question, or on another wording of
  it, is asked a question it was not trained on.
- With few test items most labels are `cannotTell` **[assumption]**. Two
  earlier releases are shown with their values and no label between them:
  only the candidate is compared with each.
- Every compared release is served again in every run, so the cost of
  `measure` grows with the history **[assumption: unmeasured]**.

**What the measurement does not show.**

- It measures agreement with the datasets' published labels, not whether an
  answer is true (8.3), and not how the model answers the filters a user
  writes in their own words.
- A published label is someone else's judgement, with its own noise and
  biases (8.4). The more negative items are in fact positives, the more a
  measured difference understates the true one, so a margin stands for a
  larger true loss (research note, section 3).
- It compares with the original and sets no floor: a model that is no worse
  than an original which answers the question badly passes.
- With few test items the bootstrap bound is itself less reliable, which is
  why a minimum is a constant and the constants study checks the bound at
  that minimum (research note, sections 5 and 7).
- Only the tuned questions and the retention suite are measured. A user's
  other questions are not.
- The verdict is for the model as a whole. One question can lose while the
  mean over the questions holds; the record shows each question's values.
- A scrubbed corpus holds placeholders where the live model reads names
  (31.3), so a measured value is not the value on a live page.
- The retention suite asks one kind of question in templated sentences.
- Each bound holds for one run, and every run on one corpus revision is
  tested on the same test items. Over many runs, as in a sweep or the
  scheduled runs of loop L5, the chance that some run passes by luck grows,
  and nothing limits the number of runs.

These limits are accepted in [section 18](18-risks-and-unknowns.md).

## 8.10 One training, derived iOS model

**[design choice]** For each model choice (stock or dataset-tuned) the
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
  subset up to 40,000 total tokens (`<= 572 MiB` cap, [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)): select tokens containing Polish diacritics (`ąćęłńóśźżĄĆĘŁŃÓŚŹŻ`) whose letters belong strictly to the EN/PL alphabet ([ADR-0053](adr/0053-english-and-polish-filters.md), bounded by an explicit cap so foreign `ó` tokens from Spanish/Vietnamese do not crowd out Polish/English ASCII subwords) from `pico`'s BPE vocabulary plus its parent BPE merge closure, then fill the remaining budget up to 40,000 tokens in merge-rank order with ASCII/Latin English subwords and parent merges (**[user requirement, 2026-12-19 UTC]** the owner confirmed this quota rule's shape in card `026c`, chose Option A for card `071` — no automatic fallback to the `1.47x` global-rank `pico-t`; local sweep with `33.7` fast filter, writing the full sweep table and stopping for an owner decision if no point passes — and adopted Decisions 1A, 2A, 3B for `071b`). Card `071b` runs on a committed author-written Apache-2.0 200–300 post PL+EN dataset (`bench/fixtures/picot-golden-pl-en.jsonl`, Option B, `LIC-01`-clean) matching [picot-benchmark-golden.schema.json](specs/picot-benchmark-golden.schema.json), separates **vocab-trim drift** (`pico-t Q8_0` 40k vs macOS `basal-omni-pico Q8_0` 248k: single authoritative owner of hard tokenizer gates `PL Token Inflation <= 1.25x` and `PL UTF-8 Byte-Fallback <= 1.0%` (updated 2026-12-24 UTC from `1.15x` / `5%` after `unpolar-models-metrics` measured `1.21x` / `0.00%` within `n_ctx = 1,024` and `min_post_token_allowance = 600`), while reporting `FilterGate.covers` Flip Rate at `0.5`/`0.7`/`0.85`, p95 abs drift, 10-bin ECE/`Delta ECE`, and Brier for the owner's `071`/`071b` acceptance decision) from **quantization drift** (`pico-t Q5_K_M`/`Q4_K_M` vs `pico-t Q8_0` 40k: hard gates `Flip Rate <= 2.0%` at `0.7` and `Delta ECE <= 0.02`; `071b` defaults to `pico-t Q8_0` as fastest on ARM64 CPU and excludes double-quantized `Q8_0 -> Q4_K_M`), and publishes the single owner-confirmed winning `pico-t` GitHub Release asset before `078`/`071a` (Option A). In late R1 ([ADR-0077](adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md), cards `071c`–`071g`), `github.com/bajor/unpolar-post-training` runs the single-step BF16 (`Remek/basal-omni-pico` `f5984597`) 40k vocab trim + `Q4_K_M`/`Q5_K_M`/`Q8_0` quantization on `runpod.com` (zero double quantization, zero weight training), qualifies 4-bit iOS inference (`071e` under the same `071b` and `078p` gates), publishes the qualified `pico-t` publicly on Hugging Face from the Mac (`071f`), and switches the iOS R1 bundle (`071g`). Q8_0 slices whole rows of `token_embd.weight` without requantizing (bit-identical on identical token pieces). Runs once per primary; no iOS training.
- **Distill (fallback).** When `pico-t` misses the required mobile floor (`floor-mobile`) budgets: a student
  with fewer layers of pico's architecture (keeping the 3:1 ratio of
  linear-attention to attention layers), initialized from pico's layers and
  the trimmed embedding, trained to reproduce the Mac model's raw code
  distributions (before its temperatures) on format-2 prompts. It ships the
  teacher's calibration file, so the temperatures are applied once.
- **A trim preserves answers only where the pieces survive, and tokenizer choice per language drives character capacity and prefill cost [measured, M-2026-11-24 and M-2026-12-09].** The arithmetic is exact, and the segmentation is not. At a 40,000-token cut-off no realistic prompt tokenizes identically: none of ten Polish and none of ten English fixtures, because Polish needs 1.39 to 1.45 times more tokens and English 1.027 times (`1.47x` on the 1,200-char Polish post, derived from `M-2026-12-09` table 2.2: `551` `pico-t` vs `374` `pico` tokens). On those prompts calibrated probabilities move by up to 0.320 (Polish) and 0.384 (English), so the derived model answers filters differently from its primary. Higher token inflation also consumes more of `n_ctx` per character (`901/1,024` tokens for a 1,200-char PL post + 5-answer filter vs `452/1,024` EN in `M-2026-12-09`) and lengthens state prefill (`142` tokens = `279 ms` vs `762` tokens = `1,318 ms` in `M-2026-11-24`; **[assumption]** roughly proportional at `551` tokens, unmeasured separately). A 100,000-token trim cuts Polish inflation to 1.16x but exceeds the caps ([section 29.3](29-device-performance.md#293-budgets-and-hard-caps)).
- **Calibration of a trim (ADR-0064).** In R1 (`No corpus`, [ADR-0055](adr/0055-inference-only.md)),
  stock `pico-t` ships with its primary's stock temperatures (no refit corpus
  in R1; `ADR-0060` help omits refit-calibration claims). From R6, trained
  `pico-t` refits its calibration file on its own GGUF and records its digest.
  MODEL-05 keeps exact-pieces correctness and reports corpus divergence
  ([section 20](20-enforcement.md#203-gate-catalog)); owner sets acceptable
  divergence for stock `pico-t`. Trained `pico-t` is measured against the
  original iOS model (8.9).

```text
Legend: --> produces or feeds; [ ] artifact or data; ( ) pipeline step.
Only step 1 reads gold answers. Step 4 learns only from step 3 answers.

[labelled format-2 decisions from approved public datasets (8.8)]
     |
     v
(1) train the primary: open LoRA train, merge, export GGUF, calibrate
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
| 1 Train | Stock: none, stock default. Dataset-tuned: pinned open-source (`LIC-01`-approved permissive OSI) LoRA fine-tuning on approved labelled datasets (8.8), adapter merge + GGUF export (`--outtype q8_0` or recipe quant), and temperature calibration against that GGUF served by `unpolar-inference`'s `decisions` CLI on the held-out split ([ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)) | Gold answers | Fused Mac GGUF and calibration file |
| 2 Trim | Apply the trim rule above to the primary's tokenizer, close the kept set under its merges, and rewrite tokenizer metadata and `token_embd.weight` (plus untied `output.weight` when present, via one shared old-to-new ID map; contract in R5, CLI generalized in R6 per [section 36.2.1](36-custom-model-verification-and-import.md#3621-vocabulary-size-constraints-and-vocabulary-trimming-ios-and-other-platforms) for `ios-decision` and optionally other mobile/desktop profiles such as `android-decision`); once per primary | None | `pico-t` (or trimmed profile) GGUF and its trimmed tokenizer |
| 3 Answer | Student only. The shipped primary tuple answers a question bank over the corpus: the questions the primary was tuned on, plus the starter library and generic decision questions **[design choice]** | None | Answer corpus manifest pinned to the primary digest |
| 4 Distill | Student only. Train the student to reproduce the primary's raw code distributions per prompt (KL divergence, before temperatures), then prune layers if over the latency budget and quantize to Q8_0, each with a recovery pass on the same loss | Primary answers | Student GGUF |
| 5 Export and record | Run the device checks (rule 3). Write the derivation record: parent tuple hash (for R1, pre-qualification `basal_base_sha256` in `071` finalized to qualified Mac `tuple_sha256` in `078`), recipe digest, trim rule version or answer corpus digest, tokenizer digest and the digest of the calibration file it ships | None | Derived artifact and derivation record |

Rules:

1. **Answer with the shipped artifact.** Step 3 runs the exact Mac tuple
   (the exported GGUF and its calibration file) through `unpolar-inference`'s
   pinned `decisions` runtime ([ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)),
   not training-time float weights, so the student reproduces what Mac users
   see. An answer corpus whose primary digest differs from the declared parent
   is rejected.
2. **Corpora.** Only a student needs a corpus. It is unlabeled text approved
   in the license register
   ([section 14](14-licensing-strategy.md#commercial-use-register)): Civil
   Comments for English, scrubbed of personal data. No approved Polish source
   exists, and the synthetic corpus cannot be produced because basal models
   do not write text (section 14). A corpus that a tuning run read loses its
   test items and the items kept out with them (8.9). Start at
   100,000 items **[assumption]**.
3. **Device checks and measurement.** A derived artifact passes the device
   checks (8.5) and records its lineage (MODEL-04). `pico-t` must also match
   pico on prompts whose tokenization uses only kept merges (MODEL-05), which
   is a conversion check.
   A model derived from a trained primary is measured like that primary: on
   the same test items and retention suite, against the original of its own
   profile (8.9). It is not measured against its teacher; how far it moved
   from the teacher is MODEL-05's report.
4. **Derivation of a tuned primary.**
   - *With `pico-t`* (default): step 2 trims the fused Mac GGUF. No
     training runs; the trimmed file passes the device checks before release.
   - *With a student*: steps 3 and 4 distill a student adapter from the
     fused primary over the approved corpus and its questions; it is fused
     into the student and exported before release, under the same iOS caps.

   A derivation that fails the device checks, or whose model fails the
   measurement against the original iPhone and iPad model (8.9), produces no
   iOS model, and the project then ships no release of that starting model,
   because every starting model must be a complete choice on every device
   (REQ-MODEL-CHOICE). iPhone and iPad keep the model they run.
5. **Independent Mac and iOS models [user requirement, 2026-11-12]
   (REQ-USER-MODELS).** In distillation terms the primary is the *teacher* and
   a derived model is its *student*. The user chooses the Mac model and the
   iPhone and iPad model separately. Any admitted dense model (`basal`-derived
   in R1–R3; any compliant dense model from R5+ per `ADR-0082`/`ADR-0090`) is
   allowed if it passes the app-owned device checks (8.5, MODEL-03), also
   exposed through `decisions check`. A user's iPhone and iPad model need not
   be derived from their Mac model. The project's iPhone and iPad models are
   always derived from a trained Mac model (REQ-ONE-TRAINING). Each device
   asks its own filters, which never sync
   ([ADR-0056](adr/0056-filters-stay-on-their-device.md)); a Mac model and an
   iPhone and iPad model chosen separately answer them separately.
6. **Release file and model choices [design choice].**
   - *Manifest and signature.* A release is one manifest, `release.json`, and
     its detached signature, `release.sig`. It holds a Mac model, an iPhone
     and iPad model, or both. The manifest lists every file with its SHA-256
     and size, each model's tuple hash (model GGUF, tokenizer, chat
     template, calibration file and runtime), the base lineage (basal register
     for R1–R5 project defaults; dense provenance for R5+ user imports and R6+
     project releases per `ADR-0090`), and the tuned questions. Each model states its `derivation`: `none` for an
     admitted published base or fused Mac model, `trim` or `student` for a
     derived one, which also records `derived_from` (its teacher's tuple hash)
     and the derivation record digest, so the signature shows which training it
     came from. Project releases are signed with the project key, which ships
     in the app; a release signed with any other key is admitted only under the
     trust rules of section 32.4. Signature format, trust and wire schema:
     [section 32.4](32-secure-training-model-delivery.md#324-signed-release-and-trust).
   - *One file.* For import from the file picker, by AirDrop or from iCloud
     Drive in the file picker, a release is one
     uncompressed tar file: `release.json` and `release.sig` first, then one
     entry per listed file, named by its SHA-256. The containing app verifies
     the signature before it reads anything else, then extracts only its own
     platform's entries and checks each digest. An entry that is not listed, a
     duplicate or a link fails the import. An iPhone never stores the Mac
     weights. Model files the apps already ship (stock pico on Mac, `pico-t`
     on iPhone and iPad) are listed by digest and not repeated. A
     dataset-tuned release holds full fused files: a Mac GGUF of about `774 MiB`
     and an iPhone and iPad GGUF of about `549 MiB` **[computed from the measured
     `pico-t` file, 575,619,136 bytes, M-2026-11-24]**, and each device keeps its active
     and previous models.
   - *Model choices.* Each device records the active release digest, tuple
     hash and generation. It validates and activates the chosen model
     locally. A conflicting save is re-read and shown to the user. Choice
     metadata stays on the device and never syncs (REQ-CONFIG-SYNC,
     [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
   - *When.* R1 ships with prebuilt defaults, R2 replaces `llama.cpp` with the
     project's own Rust engine, R5 opens compatible dense import, choice and
     rollback to everyone, and R6 adds the project's tuned releases ([section 25.4](25-roadmap.md#254-releases-after-bootstrap)).
7. **Cost.** With `pico-t` the iOS side of a tuned model is a
   vocabulary trim of its fused weights, with no training **[assumption: a
   conversion of minutes]**. Order-of-magnitude reference: LoRA training on a
   0.8B model (as benchmarked by `basal-finetune` on pico on a Mac) uses about
   4 GB of unified memory **[verified, FINETUNE.md]**; time for a given corpus
   size under the open R6 LoRA toolchain ([ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md))
   is unmeasured until `L0-06`. A student distillation is dominated by step 3.
   In the historical `basal-serve --mode gguf` estimate (decoding each prompt
   from its first token, [research 2026-11-20, 3.4](research/2026-11-20-basal-on-apple-devices.md#34-what-can-run-the-runtime-contract)),
   100,000 items with 5
   questions each, of 40 template tokens, a 150-token state and a 40-token
   question, are 115 million prompt tokens: about 40 hours at the roughly
   800 tokens per second the floor Mac CPU prefilled with one sequence
   **[computed from M-2026-11-11; assumption: lengths and question count]**.
   A rented GPU is expected to be faster **[assumption]**.
8. **Legacy Premium history withdrawn** by
   [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md):
   subscription Premium and cloud-hosted model history do not exist. A device
   keeps the releases the user imported (including any R7 DIY or R8 one-time
   paid personalized model imported through `ModelArtifactSource`,
   [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md))
   and can activate any of them locally (rule 6).

**Why the iOS model keeps pico's architecture.** The owner requires the same
architecture on every device and questions asked at run time (ADR-0032).
The earlier encoder could not be asked a new question. The trim removes only
what a basal readout never needs on Polish and English text, and structured
pruning with distillation is the published route when more must go
([research 2026-11-20, 4.4](research/2026-11-20-basal-on-apple-devices.md#44-options-for-ios)).

## 8.11 Open-source training framework

**[user requirement, 2026-11-12, 2026-11-14, 2026-11-20, 2026-11-25,
2026-11-30, 2026-12-21 and 2026-12-26]** Anyone can repeat the project's
training and derivation with the same framework and checks the project uses,
including the measurement against the original (REQ-OPEN-TRAINING,
REQ-MEASURED-RELEASE, REQ-USER-MODELS). The framework is `local-training`, a
Python package under Apache-2.0 in its own public repository,
`github.com/bajor/unpolar-post-training`
([ADR-0036](adr/0036-separate-training-repository.md),
[ADR-0077](adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md),
[ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)), decoupled from
external `basal` CLI tools: it trains any `LIC-01`-approved dense starting
model using a pinned open-source (`LIC-01`-approved permissive OSI)
LoRA/GGUF/calibration toolchain and evaluates exported GGUFs through
`unpolar-inference`'s own `decisions` CLI (`macos-decision` on macOS, `R4-02`
`linux-decision` / `ENG-R6-01` `linux-cuda` CLI on Linux). The
project builds its releases with it, so there is one pipeline and it
is public. The framework starts in R6
([section 25.4](25-roadmap.md#254-releases-after-bootstrap),
[ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
The app provides no training guide or launcher. R1's vocabulary trim and its
checks run only in the inference repository, not in this framework.

| Command | What it does | Output |
|---|---|---|
| `local-training scrub` | Removes links, e-mail addresses, phone numbers, postal addresses, handles and the personal names Apple's name tagger finds from a corpus with the training repository's own redaction configuration (`NSDataDetector`, the handle pattern and `NLTagger`), through a Swift helper on macOS ([section 31.3](31-privacy-consent-and-legal-notices.md#313-project-training-corpora), PRIV-01) | Scrubbed corpus and scrub record |
| `local-training train` | Sets the test items aside (8.9), runs the pinned open-source (`LIC-01`-approved permissive OSI) LoRA fine-tuning pipeline from any `LIC-01`-approved dense starting model on the labelled decisions of the dataset-tuned recipe, merges and exports the fused GGUF (`--outtype q8_0` or recipe quant), and fits temperature calibration against that GGUF served by `unpolar-inference`'s `decisions` CLI on the held-out split (8.8 steps 3 to 6, [ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)) | Fused Mac GGUF, calibration file, the test decisions and the training record |
| `local-training derive` | Trims the vocabulary of a primary (stock base once and each fused primary; CLI generalized in R6 for any `LIC-01`-approved dense model, tied or untied `output.weight` via one shared old-to-new ID map, targeting `ios-decision` and optionally `android-decision` or constrained desktop profiles per [section 36.2.1](36-custom-model-verification-and-import.md#3621-vocabulary-size-constraints-and-vocabulary-trimming-ios-and-other-platforms)), or distills a student, full or as a student adapter fused before export (8.10) | Derived artifact and derivation record, or a failure report |
| `local-training measure` | Serves each trained model and its original with `unpolar-inference`'s pinned `decisions serve` / `decisions` runtime (same Rust engine as on device, [ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)), asks both the test decisions and the retention suite, and computes the statistics, lower bounds and verdict (8.9); it serves the project's earlier releases it is given in the same way and writes the comparison with each, which changes no verdict; it reads no other input and has no setting | The run report, with one measurement record per trained model, bound to both tuple hashes and holding the comparison |
| `local-training check` | Runs the device checks on a release: MODEL-01, MODEL-04, MODEL-05, TOK-01, DEC-01 and DEC-02 through `decisions check`, built for macOS from the inference tag the lock pins, with the runtime envelope (PERF-08) and the host load increment (8.5) | Check report bound to the release's tuple hashes and the contract version |
| `local-training package` | Writes and signs `release.json` with the key it is given (the project's release key for a project release, section 32.4), including the tuned questions and each trained model's measurement record digest, and builds the release file (8.10 rule 6); it refuses a model that `train` produced, or that `derive` made from one, without a `noWorse` record for its tuple and its original's, computed with the protected constants, and a release that lacks any file OPEN-01 requires | One release file to import, with the files it is published with (8.7) |

How the labelled decisions of the recipe are built, and by which command, is
part of the dataset-tuned recipe, which is not specified yet (8.8 step 4).

Rules:

1. **Same checks as ours, pinned.** `check` runs the checks the inference
   repository publishes (8.5), which the project's pipelines also run, from
   the tag recorded in `model-import.lock.json`: the lock names that tag, the
   contract `VERSION` and a tree hash per contract path, `check` builds
   `decisions` from it, and `package` refuses a release without a passing
   report from it. The REQ table the framework's own tests are checked against
   comes from the product commit in `product.lock.json`. MODEL-08 fails a
   missing, stale or edited pin, so a run cannot be checked against an old
   contract or requirement set. `check` omits only the device lab, which
   someone repeating a run outside the project cannot run. Importing an
   artifact never requires the framework, the lock or a report, and always
   repeats the app's own checks (MODEL-03).
2. **Device limits built in [user requirement, 2026-11-14].** Every model the
   framework writes fits the devices it targets: `derive` trims, prunes and
   quantizes until the iOS model fits the iOS caps (8.10), `train` writes a
   fused model only for an approved dense starting model whose profile envelope
   is measured ([ADR-0082](adr/0082-dense-models-only-no-moe.md),
   [ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)), and
   `package` refuses a model without a passing check report.
3. **Release contents** follow 8.10 rules 5 and 6: a release holds the models
   that pass `check` and, when they were trained, `measure` (8.9). A model
   the framework did not train, such as `pico-t` of the stock base, needs no
   record. The app never requires one to import a model (MODEL-03).
4. **Where the commands run.** The framework sends nothing anywhere by
   itself; all training and evaluation tools run on the same machine. An Apple silicon Mac runs
   every command; `check` and `package` build the pinned inference
   repository, which Swift Package Manager fetches. A Linux machine with a
   GPU runs `train`, `derive` and `measure`; `scrub`, `check` and `package`
   need macOS, because they use Apple's data detector and name tagger and the
   same decision runtime as the app, built for macOS **[design choice]**.
   Someone with only a Linux GPU runs the three Linux commands there, then
   copies the model files and measurement records to a Mac for `check` and
   `package`. The training repository's own CI follows the same split: its
   Apple-only tests carry the pytest marker `apple`, run only on the `macos`
   queue and are excluded from the Linux run (TOOL-01,
   [section 20.7](20-enforcement.md#207-the-training-repository)).
   **[user requirement, 2026-12-01; amended 2026-12-10 by ADR-0065]** The project
   runs its own Linux commands on rented RunPod GPUs and tests the models it
   releases on the two required floor devices (`floor-mobile` — iPad Air M3 or
   optional iPhone Air — plus `floor-mac`). **[design choice]** A pod gets
   only scrubbed approved corpora, and a release's `measure` runs on the Mac
   ([ADR-0050](adr/0050-runpod-training-and-device-tests.md)).
5. **Licenses.** LIC-01 governs the project's inputs, including the pinned
   training toolchain and dense starting models, over each repository's own
   register (section 14). Someone who repeats or changes a run outside the
   project gets every input's declared license recorded in the release manifest
   by `check`, and is responsible for what they train on.
6. **In the app [user requirement, 2026-11-14; amended by ADR-0081, ADR-0086, ADR-0087 and ADR-0088].**
   The app never bundles a training runtime or local training dependency
   (`FREE-01`, `REL-01`). In R1–R6 the app provides no data export; from R5
   (`BYOM-07`, `D-03`, [ADR-0086](adr/0086-in-app-ai-authoring-prompts-and-url-freshness.md))
   it may copy a static local AI prompt pointing to the public repository
   guides (`URL-01`); in R7 (`R7-04`,
   [ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md))
   the user-only Data Collection UI adds local self-export of opted-in pairs
   plus a local AI prompt pointing to the R7 `unpolar-post-training` guide;
   and in R8 (sketch, `R8-04`,
   [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md))
   the Data Collection UI optionally offers a one-time paid (never
   subscription) automation that submits the previewed R7 export bundle (after
   explicit per-run consent) to an external ephemeral worker running the exact
   same public `unpolar-post-training` R7 pipeline (`R8-02`, `PAID-01`,
   `EPH-01`). The training repository's public `README.md` and guides (item 7
   and `R7-07`) remain the authoritative home for training instructions
   (`scrub`, `train`, `derive`, `measure`, `check`, `package`, and R7/R8
   `attribute` / `measure-generalization` / `finetune-user`), stating that a
   trained model is released or packaged only when measurement shows it is no
   worse than the original.
7. **Guide.** The training repository's `README.md` walks through one example
   end to end: scrub a small public example set, fine-tune and calibrate a
   dense starting model on it with a fixture question, measure, check, package
   and import. TOOL-01 runs that example in that repository's CI on a tiny
   fixture model conforming to an admitted declarative decision contract
   ([ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)), so the guide
   cannot go stale. Its
   measurement step runs with fixture constants through the function the
   `measure` command wraps; a separate test covers the command itself
   (MEAS-01). A second run of the example passes the first run's release to
   that step and shows the comparison (MEAS-03). It states that the
   whole pipeline needs this repository, the pinned inference repository and a
   Mac, and that importing a model needs neither.
