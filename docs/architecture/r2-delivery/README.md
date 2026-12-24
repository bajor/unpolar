# R2 and R3: own engine, custom model import (BYOM), deterministic inference, and R3 open model tuning

**Deferred, 2026-12-06; updated 2026-12-11 ([ADR-0071](../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)),
2026-12-18 ([ADR-0075](../adr/0075-r2-before-the-talk-and-one-rust-engine.md))
and 2026-12-21 ([ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).**
R2 starts after R1's authorized release and ships before the owner's talk in
June 2027; until R1's release no card here runs
([ADR-0055](../adr/0055-inference-only-until-dss-2027.md)). The talk's subject
is the project's own Rust engine of track ENG **[user requirement,
2026-12-18]**.
**HARD R2 PRE-IMPLEMENTATION BLOCKER:**
[BYOM-01](tasks/BYOM-01-custom-model-verification-architecture.md) (finishing
and getting owner approval on the generalized non-basal model verification and
import architecture of
[section 36](../36-custom-model-verification-and-import.md)) **must close
before any R2 implementation card begins**.

Under [ADR-0071](../adr/0071-r2-custom-model-import-and-free-local-collection-export.md),
**R2 is free and open source (Apache-2.0)**, like every release, and includes:
- **Track ENG (`ENG-01`..`ENG-06`):** the project's own engine, which replaces
  llama.cpp in R2 (`ENG-05`, [ADR-0075](../adr/0075-r2-before-the-talk-and-one-rust-engine.md)): modular Rust inference core (`unpolar-core` and `unpolar-admission` as `#![no_std]` + `alloc` under `PURE-01`, `unpolar-tokenizer`, `unpolar-ffi` with flat `extern "C"` `try/catch` + OOM boundary, plus one shared `crates/ggml-sys` parameterized by Cargo features to prevent `ggml_*` symbol collisions), pluggable backend
  adapter crates (`backend-ggml-cpu`, `backend-ggml-metal`, `backend-ggml-cuda`,
  plus `backend-coreml-ane` slot — existing kernels only, none of the project's own), independent
  selectable tokenizer engines with mandatory Single Vocab Ownership, `.uvocab` v1 read-only `mmap` format + `<= 16 MiB` streaming compiler, and 3-tier
  deterministic compatibility checks (`TOK-02`), declarative build configurator
  with post-build `forbidden_links` checks (`BUILD-01`, `UnpolarEngine.xcframework` via `libtool -static`), gated by the physical
  `floor-ipad` Rust memory spike (`ENG-01`, [ADR-0074](../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md)).
  The engine is modular so it can later be built natively for other
  platforms (Windows, Android, Linux) and device classes, and no engine
  configuration of the device pool may regress (`PERF-R2-02`, gate
  `PERF-13`, [ADR-0076](../adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md)).
- **Track FV (`FV-01`..`FV-04`):** Static Arena execution (`verify_plan` +
  `BoundedArenaBackend` + `TrackingSystemAlloc` `0 B` Rust heap alloc during
  `eval_item`), calibrated TCB memory residual contract
  (`contract/hardware-tcb.yaml`, blocking gate `TCB-01`), Rust `Kani` + `Miri` +
  `cargo-fuzz` safety verification (`FORM-02`), 3-model TLA+ state-machine
  checking via `/statechart` (`FORM-01`), and anti-drift repo-local skills
  (`verify-engine-formal`, `verify-product-formal`;
  [ADR-0080](../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md)).
- **Track BYOM (`BYOM-01`..`BYOM-05`):** plugging any user-supplied model (not
  only `basal`) into iOS/iPadOS and macOS if it passes all hard constraints of
  [section 36](../36-custom-model-verification-and-import.md) (`REQ-USER-MODELS`).
- **Track DTI (`DTI-01`..`DTI-03`) & Core ML / ANE (`MLState`) fallback (`ANE-01`):** deterministic free inference on each device ([ADR-0061](../adr/0061-deterministic-inference-in-r2.md)) and an optional Core ML / ANE (`MLState`) fallback backend behind unchanged `DecisionEngine` / `InferencePort` ([ADR-0072](../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)), both explicitly deferred to R2, which ships before the June 2027 talk
  ([ADR-0075](../adr/0075-r2-before-the-talk-and-one-rust-engine.md)).
- **Imported site documents** (`080`–`082a`).

**R3 is the project's open model tuning [user requirement, 2026-12-21]
([ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)):** the Apache-2.0 training framework `github.com/bajor/unpolar-post-training`
(its bootstrap cards `066b`, `066e`, `066f`, `066h`, `066j` and `078d` in the
[R1 backlog](../r1-delivery/README.md#deferred-to-r2-or-r3)), loops `L0`,
`L1`, `L2` and `L5` below, and track D (`D-01`, `D-02`), which publishes every
bundled model and every project release with its run report, measurement
record, datasheet and model card. The user downloads a release file and
imports it; the app downloads no model. No release has Premium, data
collection, export, iCloud sync or personal training: track COL, card
`P2-01` and loops L3 and L4 are withdrawn.

**[design choice, 2026-12-01 UTC]** This is an executable planning backlog
for R2 and R3 ([ADR-0049](../adr/0049-training-ships-in-r2.md), [ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)). It is not evidence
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
| L1 | Many runs, compared | Sweeps within a budget, the full measurement function, comparisons between runs, the constants study, the selection split | The owner approves the margins and the minimum number of test items, and they are in the protected constants file |
| L2 | The first release, tested on the devices and published | The dataset-tuned recipe, `measure` with the constants and the comparison with the project's earlier releases (MEAS-03), publication on the Mac with its run report, measurement record, datasheet and model card (OPEN-01, track D), the guide's example in CI (TOOL-01), the model-artifact pipeline on the floor devices, the record and model card on the app's model screen (MEAS-02) | A dataset-tuned starting model passes `measure`, `check` and the floor devices, the owner approves it and it is public, or its withholding is recorded |
| L3 | Withdrawn ([ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)) | The user's own loop on collected data no longer exists | — |
| L4 | Withdrawn ([ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)) | Comparing a user's releases; the comparison with the project's earlier releases moved to L2 | — |
| L5 | Loops on a schedule | A run when the basal tag or a constant changes, the model-artifact pipeline started by a project release, budget alerts from the ledger | A changed basal tag produces a measured candidate with no manual step before the owner's approval |

```text
Legend: --> must close before.

[L0 one run]-->[L1 many runs, constants]-->[L2 first published release]
                                                       |
                                                       v
                                               [L5 scheduled loops]
```

A distilled iOS student is not planned. It needs the owner's decision first
([ADR-0034](../adr/0034-inference-ships-in-r1.md), decision 4).

## When the work runs

**[design choice, amended 2026-12-06, 2026-12-11 and 2026-12-21 UTC]**
**[BYOM-01](tasks/BYOM-01-custom-model-verification-architecture.md) is the
hard pre-implementation gate for all of R2**
([ADR-0071](../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).
After R1's authorized release, `BYOM-01` completes and
locks [section 36](../36-custom-model-verification-and-import.md) with explicit
owner approval before any R2 implementation track runs, and all of R2 ships
before the June 2027 talk ([ADR-0075](../adr/0075-r2-before-the-talk-and-one-rust-engine.md)). Once `BYOM-01` closes:
- **R2 tracks** run in `github.com/bajor/unpolar-inference` and
  `github.com/bajor/unpolar`: `ENG-01`..`ENG-06`, `BYOM-02`..`BYOM-05` (with
  `077`), `DTI-01`..`DTI-03` (deterministic inference), `ANE-01` and imported
  site documents (`080`–`082a`).
- **R3 tracks** run after R2: the training repository's bootstrap
  (`066b`/`066e`/`066f`/`066h`/`066j`/`078d`), then `L0-01` and the loops
  `L0`, `L1`, `L2`, `L5` in `github.com/bajor/unpolar-post-training`, and track D
  (`D-01`..`D-02`, waiting on `L0-08`'s publication helper). `L0-02` uses the
  training repository's own `scrub` configuration
  ([section 31.3](../31-privacy-consent-and-legal-notices.md#313-project-training-corpora)).
  No loop runs beside R1 or R2.

## How to execute

Apply the R1 [agent protocol](../r1-delivery/agent-protocol.md), with these
differences:

1. No R2 implementation card starts before `BYOM-01` is owner-approved
   ([ADR-0071](../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).
   No R3 card starts before R2 ships. No release has Premium, data
   collection, export or iCloud sync ([ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
   The app gains no training code or dependency
   (REL-01), and the framework's commands live in `github.com/bajor/unpolar-training`.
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
| Perf Gate (R2, start) | PERF-R2-01 (merge-blocking performance regression gate) | `github.com/bajor/unpolar`; runs at the beginning of R2 immediately after `BYOM-01` (`ADR-0073`) |
| Policy Gate (R2, start) | POL-R2-01 (re-enable manual `protected-paths` maintainer approval) | `github.com/bajor/unpolar-architecture` (configures GitHub Environment `protected-paths` across `unpolar`, `unpolar-inference`, `unpolar-sites`, and `unpolar-training`); runs at the beginning of R2 immediately after `BYOM-01` |
| CI Gate (R2, start) | CI-R2-01 (restore mandatory `macos-26` `check-swift` and `check-apple` CI checks) | `github.com/bajor/unpolar-architecture` (coordinates `unpolar-inference` and `unpolar` CI restoration); runs at the beginning of R2 immediately after `BYOM-01` |
| Bombadil (R2 and R3, start) | BMB-R2-01 (does Bombadil drive Safari; if so, plan its tests), BMB-R3-01 (the same check again at the start of R3) | `github.com/bajor/unpolar-architecture`; BMB-R2-01 runs at the beginning of R2 immediately after `BYOM-01`, BMB-R3-01 at the beginning of R3 before `L0-01`; no card waits for either |
| Perf Gate (R2, engine) | PERF-R2-02 (engine configuration matrix, device pool, `engine-perf-matrix` skill, PERF-13) | `github.com/bajor/unpolar-inference`; after ENG-04 and PERF-R2-01, before ENG-05 (`ADR-0076`) |
| ENG (R2, own engine) | ENG-01 (owner-gated physical iPad Rust memory spike) to ENG-05 (owner-gated replacement of llama.cpp), ENG-06 (REL-01 fixture) | `github.com/bajor/unpolar-inference` (ENG-06: `github.com/bajor/unpolar`); shared Rust core on existing kernels, Static Arena + `verify_plan` + `TrackingSystemAlloc` (`ADR-0080`), declarative build configurator (`BUILD-01`), independent tokenizer with Single Vocab Ownership and 3-tier checks (`TOK-02`), and pluggable backend adapters (`ADR-0074`) |
| FV (R2, formal verification & TCB) | FV-01 to FV-04 | `github.com/bajor/unpolar-inference` (`FV-01`..`FV-03`, with `unpolar-performance` TCB split), `github.com/bajor/unpolar` (`FV-04`); Static Arena `verify_plan`, `TrackingSystemAlloc` `0 B` hot path, `contract/hardware-tcb.yaml` + blocking `TCB-01`, `Kani`/`Miri`/`cargo-fuzz` (`FORM-02`), 3-model `TLA+` (`FORM-01`), and anti-drift skills (`ADR-0080`) |
| BYOM (R2, blocker) | BYOM-01 (hard R2 blocker), BYOM-02 to BYOM-05 (+ 077) | `github.com/bajor/unpolar-architecture` (BYOM-01), `github.com/bajor/unpolar-inference` (BYOM-02/03), `github.com/bajor/unpolar` (BYOM-04/05, 077) |
| Determinism (R2) | DTI-01 to DTI-03 | `github.com/bajor/unpolar-inference` for characterization and the engine; `github.com/bajor/unpolar` for product integration |
| L0 (R3) | L0-01 to L0-09 | `github.com/bajor/unpolar-post-training`. In `unpolar-architecture`: L0-06 writes a measurement record and updates section 18 (`unpolar` refreshes `architecture.lock.json`) |
| L1 (R3) | L1-01 to L1-05 | `github.com/bajor/unpolar-post-training`. In `unpolar-architecture`: L1-04 writes a measurement record and updates section 18 (`unpolar` refreshes `architecture.lock.json`) |
| D (R3) | D-01 and D-02 | `github.com/bajor/unpolar-post-training` for D-01, `github.com/bajor/unpolar` for D-02; the owner creates the public Hugging Face repositories |

## Ordered tasks

```text
Legend: --> must merge before. Inline X-bdd specs run directly inside X PR.

[065] (R1 released) --> [BYOM-01] (HARD R2 DESIGN BLOCKER, owner approval)
                           |    \
                           |     +--> [BMB-R2-01] (Bombadil Safari check;
                           |                       nothing waits for it)
                           v
           [PERF-R2-01] + [POL-R2-01] + [CI-R2-01] (R2 start gates)
                           |
     +---------------------+--------------------+
     |                     |                    |
     v                     v                    v
[ENG-01] (iPad spike)  [BYOM-02]-->[BYOM-03]  [DTI-01]-->[DTI-02]
     |                     |                    |
     v                     v                    v
[ENG-02]-->[ENG-03]    [BYOM-04]<--[077]      [DTI-03]
     |                     |
     v                     v
[ENG-04], [ANE-01]     [BYOM-05]

R3, after R2 ships:
[BMB-R2-01] --> [BMB-R3-01] (Bombadil Safari check again, nothing waits)
[066b..078d] (training repository) --> [L0-01]..[L0-09] --> [L1-01]..[L1-05]
                                            |
                                            v
                         [L0-08] + [065] + [BYOM-01] --> [D-01] --> [D-02]

Not drawn: R2 imported sites (080..082a) wait for BYOM-01. Card 071 stays in
R1 inference; it creates no training repo. FV-01..FV-04 are R2 formal checks.
The own engine: FV-01 waits for ENG-01, ENG-02 waits for ENG-01 and FV-01,
FV-02 waits for ENG-02, ENG-04 waits for ENG-03 and FV-02, DTI-01 waits for
ENG-04, PERF-R2-02 waits for ENG-04 and PERF-R2-01, FV-03 waits for ENG-03,
ENG-04, DTI-02, FV-02 and PERF-R2-02, ENG-05 waits for DTI-02, ENG-06,
PERF-R2-02 and FV-03 and replaces llama.cpp, and DTI-03, BYOM-02, ANE-01 and
optimization card O12 wait for ENG-05; ENG-06 keeps any R2 release from
holding llama.cpp. FV-04 waits for BYOM-04 on the product side. Withdrawn by
ADR-0081: COL-01..COL-03 and P2-01.
```

## PERF-R2. Blocking performance regression gate (start of R2)

**[user requirement, 2026-12-17 UTC]** Promotes R1's informational `PERF-09` /
`perf-check` regression reporting into a hard merge-blocking gate at the start
of R2 ([ADR-0073](../adr/0073-r1-informational-perf-regressions-and-ipad-only-perf-check.md)).

- [PERF-R2-01 Enforce merge-blocking performance regressions in `PERF-09` and `perf-check`](tasks/PERF-R2-01-blocking-regression-gate.md)
- [PERF-R2-02 Engine configuration matrix, device pool and the `engine-perf-matrix` skill (PERF-13)](tasks/PERF-R2-02-engine-configuration-performance-matrix.md)
  **[user requirement, 2026-12-18 UTC; extended 2026-12-19 UTC]**: after an
  engine change, every `(configuration × language)` row (`en`, `pl`, ...) of
  every platform in the device pool is measured with its tokenizer against its
  config's limits (`n_ctx`, `storage_char_limit`, `min_post_token_allowance`,
  memory, latency) and compared against its own baseline, and none may regress
  ([ADR-0076](../adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md)).

### POL-R2. Protected-paths manual approval gate (start of R2)

**[user requirement, 2026-12-18 UTC]** Restores `required_reviewers = owner`
on GitHub Environment `protected-paths` across all repositories at the start of
R2 before R2 implementation tracks begin.

- [POL-R2-01 Re-enable manual maintainer approval on GitHub Environment `protected-paths`](tasks/POL-R2-01-reenable-protected-paths-manual-approval.md) **(owner gate)**

### CI-R2. Mandatory `macos-26` CI checks (start of R2)

**[user requirement, 2026-12-18 UTC]** Restores mandatory `macos-26` CI
execution (`check-swift` in `unpolar-inference` and `check-apple` in
`unpolar`) in GitHub Actions at the start of R2 before R2 implementation
tracks begin.

- [CI-R2-01 Restore mandatory `macos-26` CI checks (`check-swift` and `check-apple`) in GitHub Actions](tasks/CI-R2-01-restore-mandatory-macos-ci-checks.md) **(owner gate)**

### BMB. Bombadil Safari check and test plan (start of R2 and of R3)

**[user requirement, 2026-12-22 UTC]** At the start of R2, check whether
[Bombadil](https://github.com/antithesishq/bombadil), a property-based
testing tool for web UIs, drives Safari, and if it does, plan its tests where
they find bugs the existing tests miss. Repeat the check at the start of R3.
On 2026-12-22 Bombadil `v0.9.0` drives Chromium and, experimentally, Firefox
and Ladybird
([WebDriver BiDi page](https://antithesishq.github.io/bombadil/browser/4.4-running-with-webdriver-bidi.html)),
and its full manual has no match for `Safari`, `WebKit` or `safaridriver`
([plain-text export](https://antithesishq.github.io/bombadil/browser/bombadil-manual.txt)) **[verified]**.

- [BMB-R2-01 Check Bombadil's Safari support and plan its tests where they fit](tasks/BMB-R2-01-bombadil-safari-check-and-test-plan.md)
- [BMB-R3-01 Check Bombadil's Safari support again and plan its R3 tests](tasks/BMB-R3-01-bombadil-safari-recheck-and-test-plan.md) (R3)

### ENG. Modular Rust core, pluggable backend adapters, single-ownership tokenizer and build configurator (R2 Free)

**[user requirement, 2026-12-18 UTC]** Evolves `github.com/bajor/unpolar-inference`
in R2 into a shared Rust core with compile-time-selectable pluggable backend
adapters (existing kernels only, none of the project's own), an independent selectable tokenizer
enforcing Single Vocab Ownership and 3-tier deterministic verification
(`TOK-02`), and a declarative build configurator (`BUILD-01`), gated by a
physical `floor-ipad` Safari handler memory spike
([ADR-0074](../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md),
[research 2026-12-18](../research/2026-12-18-r2-modular-rust-engine-and-configurator.md)).
**[user requirement, 2026-12-18 UTC]** The core is the project's own engine
on existing kernels and the talk's subject: it links ggml's backends, not
llama.cpp's model layer, the project writes no kernel, and ENG-05 removes
llama.cpp and `BasalRuntime` in R2, before the talk
([ADR-0075](../adr/0075-r2-before-the-talk-and-one-rust-engine.md)).

- [ENG-01 Physical iOS Safari Extension memory spike for Rust `staticlib` and Single Vocab Ownership](tasks/ENG-01-ios-rust-staticlib-and-tokenizer-memory-spike.md) **(owner gate)**
- [ENG-02 Shared Rust core workspace, declarative build configurator and `BUILD-01` checks](tasks/ENG-02-rust-core-and-declarative-build-configurator.md)
- [ENG-03 Independent selectable Rust tokenizer, Single Vocab Ownership and 3-tier deterministic checks (`TOK-02`)](tasks/ENG-03-independent-tokenizer-and-deterministic-checks.md)
- [ENG-04 Pluggable backend adapter crates (Apple CPU/Metal, Windows/Linux CUDA, ANE slot) and multi-OS build matrix](tasks/ENG-04-pluggable-backend-adapters-apple-and-cuda.md)
- [ENG-05 Replace llama.cpp with the project's own Rust engine on existing kernels](tasks/ENG-05-replace-llama-cpp-with-the-rust-engine.md) **(owner gate)**
- [ENG-06 An R2 release cannot hold llama.cpp (REL-01 fixture)](tasks/ENG-06-r2-release-holds-no-llama-cpp.md)

### FV. Static Arena, calibrated TCB accounting (`TCB-01`), and pragmatic formal verification (`FORM-01`, `FORM-02`, R2 Free)

**[user requirement, 2026-12-21 UTC]** Adds deterministic Static Arena
execution (`verify_plan`, `BoundedArenaBackend`, `TrackingSystemAlloc` `0 B`
Rust heap alloc during `eval_item`), calibrated TCB residual validation
(`contract/hardware-tcb.yaml`, blocking gate `TCB-01`), `Kani` + `Miri` +
`cargo-fuzz` safety verification (`FORM-02`), 3-model TLA+ state-machine
checking via `/statechart` (`FORM-01`), and anti-drift verification skills
([ADR-0080](../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md)).

- [FV-01 Pin formal verification skills, `contract/hardware-tcb.yaml` schema, and `FORM-02` CI wiring](tasks/FV-01-formal-verification-adr-tcb-schema-and-skills.md)
- [FV-02 Static Arena `verify_plan`, `TrackingSystemAlloc` (`0 B` hot path), and `FORM-02` Kani/Miri for FFI and Arena](tasks/FV-02-static-arena-verify-plan-zero-alloc-and-ffi-kani.md)
- [FV-03 `.uvocab` v1 `Kani`/`Miri`/`cargo-fuzz`, `EngineSessionIsolation.tla`, blocking `TCB-01`, and `verify-engine-formal` skill](tasks/FV-03-uvocab-kani-fuzz-dti-tla-tcb01-and-engine-skill.md)
- [FV-04 Product TLA+ state machines (`ByomJetsamProbe`, `ModelActivationRollback`) and `verify-product-formal` skill](tasks/FV-04-product-tla-jetsam-probe-activation-sync-and-skill.md)

### BYOM. Custom non-basal model verification and import (R2 Free — Blocker first)

**[user requirement, 2026-12-11 UTC]** Turns `unpolar` into a tool where any
user can plug in any custom model (not only `basal`) on iOS/iPadOS and macOS,
strictly provided it passes the device, memory, file-size, context, latency,
safety and decision-contract criteria of
[section 36](../36-custom-model-verification-and-import.md)
([ADR-0071](../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).
`BYOM-01` is a **hard pre-implementation blocker for R2**.

- [BYOM-01 Complete and approve the custom-model verification and import architecture](tasks/BYOM-01-custom-model-verification-architecture.md) **(HARD R2 BLOCKER)**
- [BYOM-02 Generalized non-basal decision contract, static validator and `decisions qualify` CLI](tasks/BYOM-02-generalized-decision-contract-and-cli.md)
- [BYOM-03 Isolated crash-safe on-device qualification probe](tasks/BYOM-03-on-device-qualification-probe.md)
- [BYOM-04 Custom model import UX, provenance disclosure, filter fit check and atomic rollback](tasks/BYOM-04-custom-model-import-ui-and-rollback.md) (builds on [077](../r1-delivery/tasks/077-model-import-and-rollback.md))
- [BYOM-05 Floor-device qualification of reference non-basal custom models and negative suites](tasks/BYOM-05-qualify-reference-non-basal-models.md)

### DTI. Deterministic free inference

**[user requirement, 2026-12-08 UTC]** R2, after R1 and `BYOM-01`, before the talk ([ADR-0075](../adr/0075-r2-before-the-talk-and-one-rust-engine.md)). The same post,
model, filter and configuration on one device must repeat exactly;
different devices/models may differ. The
[pipeline contract](../35-deterministic-inference.md) owns the scope and
matrix; DEC-03 owns enforcement. This track adds no R1 gate.

- [DTI-01 Locate the first difference in repeated inference](tasks/DTI-01-characterize-inference-repeatability.md)
- [DTI-02 Make the engine repeat exactly and gate it](tasks/DTI-02-deterministic-engine.md)
- [DTI-03 Qualify repeatability through the product handler](tasks/DTI-03-qualify-deterministic-pipeline.md)

### ANE. Core ML / ANE (`MLState`) fallback backend (R2 Free)

**[design choice, Deferred to R2, which ships before the June 2027 talk ([ADR-0075](../adr/0075-r2-before-the-talk-and-one-rust-engine.md))]** Pluggable Core ML / ANE
(`MLState`) fallback engine behind `DecisionEngine` / `InferencePort`
([ADR-0072](../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)).
Adds no R1 gate and keeps `InferencePort` unchanged.

- [ANE-01 Core ML / ANE (`MLState`) fallback backend behind `DecisionEngine`](tasks/ANE-01-coreml-ane-mlstate-backend.md)
### Withdrawn tracks

Track COL (`COL-01`..`COL-03`) and card `P2-01` are withdrawn ([ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)); their
files keep the earlier design as a record.

### L0. One run, end to end (R3)

- [L0-01 Name RunPod and Hugging Face in the corpus processing record](tasks/L0-01-corpus-processing-record.md)
- [L0-02 Scrub the Civil Comments corpus on the Mac](tasks/L0-02-scrub-civil-comments.md)
- [L0-03 Study items from the scrubbed corpus](tasks/L0-03-study-pairs.md)
- [L0-04 Run the framework on a RunPod pod](tasks/L0-04-runpod-runner.md)
- [L0-05 Train, export and calibrate the Mac model](tasks/L0-05-train-command.md)
- [L0-06 Qualify training on a pod against the Mac](tasks/L0-06-cuda-qualification.md)
- [L0-07 Answers and point statistics](tasks/L0-07-answers-and-point-statistics.md)
- [L0-08 Run ledger and run publication](tasks/L0-08-ledger-and-run-publication.md)
- [L0-09 Run the first loop end to end](tasks/L0-09-first-loop.md)

### L1. Many runs, compared (R3)

- [L1-01 Sweep many runs within one budget](tasks/L1-01-sweeps-within-a-budget.md)
- [L1-02 The full measurement function](tasks/L1-02-full-measurement-function.md)
- [L1-03 Compare runs with each other](tasks/L1-03-compare-runs.md)
- [L1-04 Run the constants study](tasks/L1-04-constants-study.md)
- [L1-05 Choose on a selection split, confirm on the test pool once](tasks/L1-05-selection-split.md)

### D. Public models on Hugging Face (R3)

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
  pipeline taking that release to the two required
  floor devices (`floor-mobile` and `floor-mac`,
  [ADR-0065](../adr/0065-single-mobile-floor-device.md))
  ([section 24.1](../24-github-actions-automation.md#241-workflows)),
  ending with the owner's approval or rejection of the default. Every release
  is published with its run report, measurement record, datasheet and model
  card (OPEN-01); a model the app then bundles is published by track D's
  command before the app release that bundles it (MODEL-09).
- **L3 and L4** are withdrawn ([ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)); the comparison with the project's
  earlier releases and the app's record and model card moved to L2.
- **L5.** Runs started by a new basal tag or a changed constant, the
  model-artifact pipeline started by a project release, and budget alerts
  read from the ledger.

## R2 and R3 completion

Use the authoritative [R2 and R3 scope](../25-roadmap.md#254-releases-after-bootstrap)
and its [applicable gates](../20-enforcement.md#203-gate-catalog), not a
second definition here. A closed loop is not a released R3. Missing hardware,
an unapproved budget, an open owner decision or an unavailable mandatory
check leaves the affected card blocked.
