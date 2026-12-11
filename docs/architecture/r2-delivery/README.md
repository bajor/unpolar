# R2 and later: deterministic inference, Premium and model publication

**Deferred, 2026-12-06.** R2 starts after the owner's talk in June 2027;
until then no card here runs
([ADR-0055](../adr/0055-inference-only-until-dss-2027.md)). Collection and
fine-tuning are **Premium only**, earliest R2 or later; they are not free R2
features ([ADR-0058](../adr/0058-premium-collection-and-training.md)).
[P2-01](tasks/P2-01-premium-collection-boundary.md) establishes the access
boundary and reconciles deferred cards before implementation. Track D only
publishes existing bundled bytes; it remains separate free release work.
Track DTI delivers deterministic free inference on each device, independently
of Premium, under [ADR-0061](../adr/0061-deterministic-inference-in-r2.md).

**[design choice, 2026-12-01 UTC]** This is an executable planning backlog
for R2 ([ADR-0049](../adr/0049-training-ships-in-r2.md)). It is not evidence
of completed work, and it does not authorize creating a repository, changing
an account, spending money, merging or publishing. It plans the framework the
project uses to prepare data, train, evaluate, record and publish models.
The work is a sequence of loops: the first loop is the smallest one that runs
end to end, and each later loop adds capability to a loop that already runs.
The project's GPU work runs on RunPod, and the models it releases are tested
on the two required floor devices (`floor-mobile` — iPad or iPhone — plus
`floor-mac`, [ADR-0050](../adr/0050-runpod-training-and-device-tests.md),
[ADR-0065](../adr/0065-single-mobile-floor-device.md)).

The [release matrix](../25-roadmap.md#254-releases-after-bootstrap) owns R2's
scope, the [requirements](../02-product-business-architecture.md#stable-requirement-references)
own REQ definitions, the [gate catalog](../20-enforcement.md#203-gate-catalog)
owns enforcement and [section 8](../08-ml-architecture.md) owns the pipeline's
steps. Task IDs are work identifiers, not requirements. Loops L0 and L1 have
cards. Later loops are outlined below and get cards when the loop before them
closes. Beside the loops, track D publishes every model the app bundles on
Hugging Face and links it from the project website; it has cards.

## One pass of the loop

| Step | Where | What runs | Output | Fails when |
|---|---|---|---|---|
| 1. Prepare | Mac | `scrub` and the study's pairs, then the run manifest | Scrubbed corpus, labelled decisions, test pool, manifest with digests and a GPU-hour budget | An input is unapproved, unscrubbed or not named, or a processor is missing from the processing record (LIC-01, RUN-01) |
| 2. Train | Pod | `train`, then `derive` for the iOS model | Fused Mac GGUF, calibration file, iOS model, training and derivation records | basal fails or the budget is spent; the pod is terminated either way |
| 3. Evaluate | Pod | `ops/study evaluate`: both tuples answer the test pool through the framework, then the statistics of 8.9 | Run report with numbers and digests only | An item is left unanswered |
| 4. Record | Mac | The ledger row, and the HIST-01 entry for the repository's own fixtures | One ledger row per run: commit, image, inputs, GPU-hours, price, outputs | A digest does not match |
| 5. Publish | Mac | Run outputs to the private Hugging Face repositories. From L2: `measure`, `check` and `package` on the Mac, then the model-artifact pipeline on the required floor devices | Run folder; from L2 a release and its device results | `check`, a device budget or the owner's approval fails |

```text
Legend: --> output goes to. [Mac] the project's Mac, [pod] a rented
        RunPod GPU, [lab] floor-mobile + floor-mac (section 24.1).

[Mac] prepare --> [pod] train --> [pod] evaluate --> [Mac] record
  scrub, pairs,     train,          answers and        ledger row
  run manifest      derive          statistics             |
      ^                                                    v
      |                                             [Mac] publish
      |                                               run folder; from L2
      |                                               measure, check and
      |                                               package, then [lab]
      |                                                    |
      +------ the next pass changes one input or step -----+
```

## Why the first loops publish runs, not releases

`measure` refuses to run while a measurement constant is unset, and `package`
refuses a trained model without a `noWorse` record computed with the
protected constants
([section 8.9](../08-ml-architecture.md#89-measurement-against-the-original),
[section 8.11](../08-ml-architecture.md#811-open-source-training-framework)).
The constants come from the constants study
([research note, section 7](../research/2026-11-30-measuring-trained-models.md#7-the-constants-study)),
which is itself many training runs. L0 and L1 therefore publish runs, each
with a run report that is not a measurement record. L2 publishes the first
release and sends it through `floor-mobile` and `floor-mac`. Filling in a
constant early to get a release through is forbidden (MEAS-01).

## Loops

| Loop | Goal | Adds | Closes when |
|---|---|---|---|
| L0 | One run, end to end | `scrub`, study pairs, the RunPod runner, `train`, its CUDA qualification, answers and point statistics, the ledger and run publication | One run trained on a pod, derived for iOS, checked on the Mac, with its run report and a ledger row of measured GPU-hours and price |
| L1 | Many runs, compared | Sweeps within a budget, the full measurement function, comparisons between runs, the constants study, the selection split | The owner approves the margins and the minimum number of test pairs, and they are in the protected constants file |
| L2 | The first release, tested on the devices | The dataset-tuned recipe, `measure` with the constants, publication on the Mac, the model-artifact pipeline on the floor devices | A dataset-tuned starting model passes `measure`, `check` and the floor devices and the owner approves it, or its withholding is recorded |
| L3 | The user's own loop | `cluster`, a confirmation of the constants on runs through `cluster`, `training-export` with its preview, the guide's example end to end (TOOL-01), import | A synthetic export trains, measures, packages and imports on a Mac, an iPhone and an iPad |
| L4 | Comparing a user's releases | The comparison with earlier releases in `measure` (MEAS-03), the record and comparison in the app (MEAS-02), suggested filters in the app | The app shows a release's record and comparison and decides nothing by them |
| L5 | Loops on a schedule | A run when the basal tag or a constant changes, the model-artifact pipeline started by a project release, budget alerts from the ledger | A changed basal tag produces a measured candidate with no manual step before the owner's approval |

```text
Legend: --> must close before.

[L0 one run]-->[L1 many runs, constants]-->[L2 first release on devices]
                                                       |
     +-------------------------------------------------+
     v
[L3 the user's loop]-->[L4 comparing releases]-->[L5 scheduled loops]
```

A distilled iOS student is not planned. It needs the owner's decision first
([ADR-0034](../adr/0034-inference-ships-in-r1.md), decision 4).

## When the work runs

**[design choice, amended 2026-12-06 UTC]** P2-01 runs after the talk and
R1's authorized release, before any Premium collection or training card.
It reconciles the deferred collection cards, the training-repository bootstrap
(066b/066e/066f/066h/078d) and mixed sync/settings work, including their
follow-ups and repository pins. Collection in the closed package and the
reusable training framework then run in dependency order. L0-02 still waits
for the qualified shared redaction mechanism, and L0-01 for the training
repository's diagram and history checks. No loop runs beside R1. L2 to L5
are Premium program work in R2 or later, not free product additions. Track D
waits for the existing R1 release and L0-08's publication mechanism; it
publishes prebuilt artifacts without granting free training access.

## How to execute

Apply the R1 [agent protocol](../r1-delivery/agent-protocol.md), with these
differences:

1. Collection and training scope is Premium in R2 or later, after P2-01.
   Shared framework code remains reusable; the free app gains no workflow.
   The app still gains no training code or dependency
   (REL-01), and the framework's commands live in the training repository.
2. A card that starts pods names the GPU-hour budget the owner approved in
   its handoff. The agent never raises a budget, and never creates or changes
   a RunPod or Hugging Face account, key, billing setting or repository
   visibility; the owner does that.
3. A decision card (L0-01, L1-04, and later the dataset-tuned recipe) stops
   at the decision. The agent prepares the evidence and records the owner's
   choice; it does not choose.
4. Inline behavioral specs `<ID>-bdd` are implemented directly inside each
   implementation PR using native behavioral tests (Swift Testing `@Test`,
   Vitest, pytest, XCUITest) under the
   [inline test protocol](../r1-delivery/bdd-follow-ups.md) ([ADR-0064](../adr/0064-architecture-review-hardening.md)
   decision 16) rather than a separate blocking `-bdd` follow-up PR.

## Trail grouping

Each loop, and track D, is one intent trail, and each card is its own branch
change in its repository. Reuse an existing trail with the same intent. Note
that `github.com/bajor/unpolar` `docs/architecture/` is a read-only snapshot synced
from `github.com/bajor/unpolar-architecture` via `architecture.lock.json`
([ADR-0067](../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md));
product-side measurement records live under `performance/measurements/` (not
`docs/architecture/`), and architecture/section-18 updates land in
`unpolar-architecture` first.

| Loop | Tasks | Target repository |
|---|---|---|
| Premium | P2-01 and the reconciled deferred collection cards | `github.com/bajor/unpolar-premium`; public host changes expose inert ports only |
| L0 | L0-01 to L0-09 | `github.com/bajor/unpolar-training`. In `github.com/bajor/unpolar`: L0-02 reconciles product/redaction tests; in `unpolar-architecture`: L0-06 writes a measurement record and updates section 18 (`unpolar` refreshes `architecture.lock.json`) |
| L1 | L1-01 to L1-05 | `github.com/bajor/unpolar-training`. In `unpolar-architecture`: L1-04 writes a measurement record and updates section 18 (`unpolar` refreshes `architecture.lock.json`) |
| D | D-01 and D-02 | `github.com/bajor/unpolar-training` for D-01, `github.com/bajor/unpolar` for D-02; the owner creates the public Hugging Face repositories |
| Determinism | DTI-01 to DTI-03 | `github.com/bajor/unpolar-inference` for characterization and the engine; `github.com/bajor/unpolar` for product integration; free R2 work |

## Ordered tasks

```text
Legend: --> must merge before. Inline X-bdd specs run directly inside each X PR.

[P2-01] --> reconciled training bootstrap and redaction (Premium R2+)
   |
   v
[L0-01]-->[L0-02]-->[L0-03]-->[L0-05]--+
   |                                   v
   +-->[L0-04]--------------------->[L0-06]-->[L0-07]-->[L0-08]
                                                           |
   +-------------------------------------------------------+
   v
[L0-09]-->[L1-01]-->[L1-02]-->[L1-03]-->[L1-04]-->[L1-05]

[065] (R1 released) and [L0-08]
   |
   v
[D-01]-->[D-02]

Not drawn: L0-02 also waits for the reconciled 027-bdd redaction helper.
Card 071 stays in the R1 inference repository; it creates no training repo.
[065] (R1 released) --> [DTI-01] --> [DTI-02] --> [DTI-03]
Track DTI is independent of Premium prerequisites and training loops.
```

### DTI. Deterministic free inference

**[user requirement, 2026-12-08 UTC]** R2, after the talk. The same post,
model, filter and configuration on one device must repeat exactly;
different devices/models may differ. The
[pipeline contract](../35-deterministic-inference.md) owns the scope and
matrix; DEC-03 owns enforcement. This track adds no R1 gate.

- [DTI-01 Locate the first difference in repeated inference](tasks/DTI-01-characterize-inference-repeatability.md)
- [DTI-02 Make the engine repeat exactly and gate it](tasks/DTI-02-deterministic-engine.md)
- [DTI-03 Qualify repeatability through the product handler](tasks/DTI-03-qualify-deterministic-pipeline.md)

### Premium prerequisites

- [P2-01 Enforce the Premium collection and training boundary](tasks/P2-01-premium-collection-boundary.md)
- The [deferred collection cards](../r1-delivery/README.md#deferred-until-after-the-talk),
  with owners and dependencies reconciled by P2-01; collection, minus/undo,
  storage and capture sync remain Premium even if no upload is chosen.
  Capture sync, the work of withdrawn R1 card 083, carries only collected
  data ([ADR-0063](../adr/0063-icloud-syncs-only-collected-data.md)); P2-01
  plans its cards.

### L0. One run, end to end

- [L0-01 Name RunPod and Hugging Face in the corpus processing record](tasks/L0-01-corpus-processing-record.md)
- [L0-02 Scrub the Civil Comments corpus on the Mac](tasks/L0-02-scrub-civil-comments.md)
- [L0-03 Study pairs from the scrubbed corpus](tasks/L0-03-study-pairs.md)
- [L0-04 Run the framework on a RunPod pod](tasks/L0-04-runpod-runner.md)
- [L0-05 Train, export and calibrate the Mac model](tasks/L0-05-train-command.md)
- [L0-06 Qualify training on a pod against the Mac](tasks/L0-06-cuda-qualification.md)
- [L0-07 Answers and point statistics](tasks/L0-07-answers-and-point-statistics.md)
- [L0-08 Run ledger and run publication](tasks/L0-08-ledger-and-run-publication.md)
- [L0-09 Run the first loop end to end](tasks/L0-09-first-loop.md)

### L1. Many runs, compared

- [L1-01 Sweep many runs within one budget](tasks/L1-01-sweeps-within-a-budget.md)
- [L1-02 The full measurement function](tasks/L1-02-full-measurement-function.md)
- [L1-03 Compare runs with each other](tasks/L1-03-compare-runs.md)
- [L1-04 Run the constants study](tasks/L1-04-constants-study.md)
- [L1-05 Choose on a selection split, confirm on the test pool once](tasks/L1-05-selection-split.md)

### D. Bundled models on Hugging Face

- [D-01 Publish every bundled model on Hugging Face](tasks/D-01-publish-bundled-models.md)
- [D-02 Link the public models from the release and the website](tasks/D-02-link-public-models.md)

## Later loops

These are outlines, not cards. Each becomes cards when the loop before it
closes, using what that loop's runs measured.

- **L2.** The dataset-tuned recipe, an owner decision: how a dataset's
  published labels become examples, which identifier the split hashes, and
  which retention suite is independent of the tuning data
  ([section 18](../18-risks-and-unknowns.md)). Then `measure` writing records
  with the protected constants; a publication command on the Mac that runs
  `measure`, `check` and `package` itself (RUN-01); and the model-artifact
  pipeline taking that release from the private repository to the two required
  floor devices (`floor-mobile` and `floor-mac`,
  [ADR-0065](../adr/0065-single-mobile-floor-device.md))
  ([section 24.1](../24-github-actions-automation.md#241-workflows)),
  ending with the owner's approval or rejection of the default. A model the
  app then bundles is published by track D's command before the app release
  that bundles it (MODEL-09).
- **L3.** `cluster` (CAT-01); a sweep that confirms the constants of L1-04
  on runs through `cluster`, whose study runs skipped it, before the first
  personal release; the app's `training-export` with its preview; the
  guide's example in the training repository's CI (TOOL-01); and the import
  of its release on the two required floor devices (`floor-mobile` and `floor-mac`, [ADR-0065](../adr/0065-single-mobile-floor-device.md)).
- **L4.** The comparison with earlier releases inside `measure` (MEAS-03),
  the record and the comparison in the app's model screen (MEAS-02) and
  suggested filters in the app.
- **L5.** Runs started by a new basal tag or a changed constant, the
  model-artifact pipeline started by a project release, and budget alerts
  read from the ledger.

## R2 completion

Use the authoritative [R2 scope](../25-roadmap.md#254-releases-after-bootstrap)
and its [applicable gates](../20-enforcement.md#203-gate-catalog), not a
second definition here. A closed loop is not a released R2. Missing hardware,
an unapproved budget, an open owner decision or an unavailable mandatory
check leaves the affected card blocked.
