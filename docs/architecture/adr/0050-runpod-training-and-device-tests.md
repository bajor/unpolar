---
type: ADR
status: Proposed
amended_by: "0055 (RunPod training deferred to R2+), 0065 (one required mobile floor device: floor-mobile plus floor-mac), 0067 (split local device-lab readiness 017a from Buildkite device-lab workers 017b), 0076 (a pod may run the inference repository's CUDA engine configurations under decisions 3 to 6, reported only), 0081 (RunPod training runs in R3)"
---
# ADR-0050: The project trains on RunPod and tests on a Mac, an iPhone and an iPad

**Amended on 2026-12-06–10 by [ADR-0055](0055-inference-only-until-dss-2027.md), [ADR-0065](0065-single-mobile-floor-device.md), and [ADR-0067](0067-live-architecture-orchestrator-and-pre-r1-hardening.md):**
RunPod training defers to R2+, qualification requires only two floor devices (`floor-mobile` + `floor-mac`, not three), and `017a` qualifies local readiness while `017b` qualifies Buildkite `device-lab`.

**Amended on 2026-12-18 by [ADR-0076](0076-r2-engine-platforms-and-per-configuration-performance-matrix.md):**
decision 3 gains a second runner, in the inference repository, that runs
only the engine performance matrix's CUDA configurations on a pod; their
results are reported and never decide (decision 5).

## Context

The framework's Linux commands (`cluster`, `train`, `derive` and `measure`)
run on any Linux machine with a GPU, and an Apple silicon Mac runs every
command ([section 8.11](../08-ml-architecture.md#811-open-source-training-framework),
rule 4). The architecture says where users and Premium run them, but not
where the project runs its own work in R2: the constants study that sets the
measurement's margins
([research note, section 7](../research/2026-11-30-measuring-trained-models.md#7-the-constants-study)),
dataset-tuned starting models and the defaults it derives. That work is many
training runs on approved public data, so it needs GPU time, not a device.

On 2026-12-01 the owner compared renting GPUs with buying one. The estimate
**[assumption: prices from a web search on 2026-12-01, which RunPod's own
pages disagree on; throughput unmeasured]**: an RTX 4090 pod costs about
$0.34 an hour on Community Cloud and $0.69 on Secure Cloud, pico (0.8B)
fits one 24 GB card for LoRA and for full fine-tuning, and a month of heavy
experimenting at 150 to 200 GPU-hours costs about $50 to $140. A bought card
pays back only at about 120 GPU-hours a month or more against Secure Cloud,
and about 350 against Community Cloud, over two years.

**[user requirement, 2026-12-01]** The owner decided: "we will use RunPod,
and we will test on the Mac, the iPhone and the iPad".

## Decision

1. **The project's GPU work runs on rented RunPod pods.** This covers the
   framework's Linux commands for the project's own runs: the constants
   study, dataset-tuned starting models and project defaults. The project
   buys no GPU. Users and Premium keep the hardware rule 4 of section 8.11
   gives them.
2. **The project tests every model it releases on a Mac, an iPhone and an
   iPad.** `check`
   and `package` run on the project's Mac, as rule 4 requires. A project
   release reaches the app only through the product repository's
   model-artifact pipeline, which runs the floor iPhone, the floor iPad and
   the floor Mac ([section 24.1](../24-github-actions-automation.md#241-workflows),
   [model-artifact pipeline](../specs/model-artifact.example.yml)). These are
   the floor devices of
   [section 29.5](../29-device-performance.md#295-device-coverage); no device
   is added.
3. **The runner moves files and runs the public commands or the study's
   evaluation, nothing else [design choice].** It lives in the training
   repository as `ops/runpod/`. It starts a pod from an image that the
   protected `ops/runpod/image.lock.json` on the repository's `main` lists by
   digest; each image holds the framework at one commit and the basal engine
   at its pinned tag. It uploads only the inputs a run manifest names and
   runs a public `local-training` command or the study's evaluation,
   `ops/study evaluate`, which calls the framework's answering and statistics
   functions and computes no measurement statistic itself; `ops` only counts
   and tabulates the framework's results. It pulls the outputs with their
   digests and terminates the pod in every outcome: a stopped pod keeps its
   volume disk and is billed for it
   **[verified, [RunPod storage types](https://docs.runpod.io/pods/storage/types),
   2026-12-01]**. `local-training` never imports `ops` and runs the same way
   without it, so the project still has no private training path (TOOL-01,
   REQ-USER-MODELS).
4. **A pod receives no user data and no write credential [design choice].**
   It receives approved corpora with their scrub records (LIC-01), inputs
   built on the Mac from such a corpus whose manifest names it (study pairs,
   and a dataset-tuned recipe's examples once that recipe exists), published
   weights, fixtures and outputs of the project's earlier runs, by digest. The project never receives a user's data
   ([section 31.1](../31-privacy-consent-and-legal-notices.md#311-what-the-developer-receives)),
   so no export or snapshot can reach a pod. Publication happens from the
   Mac, after `check`, so a pod holds no token that can write anywhere.
5. **A release never depends on a pod's honesty [design choice].** Pods are
   machines of a third party. Experiment runs may measure on a pod, and the
   project may choose Community Cloud for them. The `measure` run whose
   record a project release carries runs on the project's Mac, from the
   pulled artifacts, before `check` and `package`.
6. **Every run has a budget and a ledger row [design choice].** A run
   manifest declares its GPU type and a GPU-hour budget, and the runner
   terminates the pod when the budget is spent. The run ledger records each run's
   inputs, commit, image digest, GPU type, hours, price, outputs and where
   they are stored. Run outputs, the ledger and releases are kept in the
   project's private Hugging Face repositories, a source the app can already
   import from ([section 2.2](../02-product-business-architecture.md#22-the-boundary-that-lets-both-modes-share-one-app)).
   Weights never enter git (HYG-01).

RUN-01 in [section 20](../20-enforcement.md#203-gate-catalog) enforces
decisions 3 to 6 in the training repository: the runner's tests cover the
pod, the image and the ledger, and the publication command runs the
release's `measure`, `check` and `package` on the Mac itself.

## Consequences

1. Civil Comments holds public comments, which may contain personal data
   after the scrub, and section 31.9 does not assume that what is derived
   from them is anonymous. Processing the corpus on RunPod and storing the
   run outputs on Hugging Face make both processors, so the processing
   record of
   [section 31.9](../31-privacy-consent-and-legal-notices.md#319-processing-authority-and-external-admission)
   names them, their Article 28 terms and their international access before
   the first upload (section 31.3, DATA-01).
2. basal's guide tested `basal-finetune` end to end only on a Mac
   ([section 8.1](../08-ml-architecture.md#81-models-and-evidence-limits)).
   The first R2 work qualifies it on a pod against a Mac run before any
   result depends on it.
3. The cost figures above are assumptions. The ledger replaces them with
   measured hours and prices, and it shows when buying a card would pay off.
4. The final `measure` of a release runs on the Mac and takes longer than on
   a pod **[assumption: hours, unmeasured]**.

## Alternatives

- **Buy a GPU now.** Rejected by the owner: at the expected use it costs
  more than renting, and the ledger will show if that changes.
- **Train everything on the Mac.** Not chosen: the constants study alone is
  many runs, and a Mac is needed for `scrub`, `check`, `package` and the
  device lab.
- **Let pods publish releases.** Rejected: the release would then depend on
  a third party's machine and a write token on it.
