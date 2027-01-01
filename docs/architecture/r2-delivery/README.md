# R2, R3, R4, R5, R6, R7 and R8: own Rust engine, Apple-first engine optimization, cross-platform/browsers, BYOM, open model tuning, local opt-in collection, and R8 paid automation

**Deferred, 2026-12-06; updated 2026-12-11 ([ADR-0071](../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)),
2026-12-18 ([ADR-0075](../adr/0075-r2-rust-engine.md)),
2026-12-21 ([ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)),
2026-12-24 ([ADR-0083](../adr/0083-withdraw-deterministic-inference.md),
[ADR-0084](../adr/0084-r2-engine-first-type-design-and-hardening.md)),
2026-12-26 ([ADR-0086](../adr/0086-in-app-ai-authoring-prompts-and-url-freshness.md),
[ADR-0087](../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md),
[ADR-0088](../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md),
[ADR-0089](../adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md)),
2026-12-27 ([ADR-0091](../adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md),
[ADR-0093](../adr/0093-r3-add-firefox-desktop-and-android-companion.md),
[ADR-0094](../adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md)),
and 2026-12-28 ([ADR-0095](../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)).**
Post-R1 delivery is split into seven clean releases
([ADR-0084](../adr/0084-r2-engine-first-type-design-and-hardening.md),
[ADR-0087](../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md),
[ADR-0088](../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md),
[ADR-0089](../adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md),
[ADR-0091](../adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md),
[ADR-0093](../adr/0093-r3-add-firefox-desktop-and-android-companion.md),
[ADR-0095](../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)):
- **R2 (Engine-first, before the mid-2027 milestone):** R2 start gates
  (`PERF-R2-01`, `POL-R2-01`, `CI-R2-01`, `DEAD-R2-01`, `ARCH-SYNC-R2-01`,
  optional `BMB-R2-01`), the project's own Rust engine (`ENG-01`, `ENG-02`,
  `ENG-02a`, `ENG-03` with `tok-bpe-bytelevel`, `ENG-04` GGUF loader + Apple
  adapters + Linux `cargo check`, `ENG-04b` Qwen3.5 hybrid graph + sliced
  `lm_head` + `GraphProvider` + `DebugTap`, `ENG-04c` layer-by-layer `DebugTap`
  parity verification, `ENG-CLI-01`..`ENG-CLI-03` dev-only `unpolar-dev` CLI
  tools, `ENG-05`, `ENG-05b` `unpolar` cutover, `ENG-06`), engine formal
  verification (`FV-01`..`FV-03`, correctness-first CI + split `ASan`/`UBSan`/`TSan`),
  formal same-model classification parity (`CLASS-R2-01`, gate `CLASS-01` +
  `verify-engine-classification` skill,
  [ADR-0096](../adr/0096-r2-r3-formal-engine-classification-parity-verification.md)),
  `PERF-R2-02`, autonomous hill-climbing guardrails (`OPT-GUARD-R2-01`,
  `RULESET-R2-01`, `OPT-GUARD-01`, [ADR-0094](../adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md)),
  cross-host physical device reachability preflight (`DEV-REACH-R2-01`,
  `DEV-REACH-01`, [ADR-0095](../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)),
  engine optimizations (`O12a`–`O12d`, `O12`, `O14`, `O15`), and R2 release
  closure (`REL-R2-01`; [ADR-0085](../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)).
  **Unblocked from `BYOM-01`:** starts immediately after R1 releases
  (`065`) and freezes its full Mac + iPad + iPhone performance baseline
  (`B0-R1-065a`) on `unpolar-performance` (`065a`). Governed by
  [`r2-delivery-contract.yaml`](../specs/r2-delivery-contract.yaml) and
  [`HANDOFF.md`](HANDOFF.md).
- **R3 (Apple-First Engine Optimization from `open-source-inference-engines` —
  after `REL-R2-01`, gated by `R3-01`):** dedicated exclusively to
  systematically optimizing `github.com/bajor/unpolar-inference` based on
  techniques cataloged in `github.com/bajor/open-source-inference-engines` —
  developed and screened in parallel on `linux-opt-host` (`execution_host:
  linux-opt-host`, `R3-00a` `next-ticket-r3`, `R3-00b` pre-triage & `N = 4`
  OSIE completion, `R3-02`..`R3-05`), and authoritatively verified and shipped
  **strictly on Apple Mac (`floor-mac` Metal/CPU) and iPad (`floor-mobile`
  `iPad Air M3` ARM64 CPU + `078p`)** (`execution_host: floor-mac`, `R3-01`,
  `R3-06` Metal, `R3-07b` Apple `PERF-13` promotion + `git bisect` + 3-repo
  docs, `R3-08` release sign-off and performance report & R4 unlock; `OPT-01`,
  `OPT-GUARD-01`, `DEV-REACH-01`, [section 38](../38-r4-engine-optimization.md),
  [ADR-0091](../adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md),
  [ADR-0094](../adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md),
  [ADR-0095](../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)).
  Zero Windows/Android variants tested in R3 (preserving `MOD-01` and
  `x86_64-unknown-linux-gnu` hygiene); zero BYOM, Core ML ANE, imported sites,
  training, collection, or paid code.
- **R4 (Chrome & Firefox Desktop + Android Cross-Platform Limits, Native
  Builds, and Vulkan/Android Optimization — after `R3-08`, gated by `R4-01`):**
  inherits R3's already-optimized engine to research limits, build native
  versions for desktop Google Chrome (`Windows 11 x64`, `macOS Apple Silicon`,
  `Linux x86_64`) and Firefox across every platform where Firefox supports
  extensions (`Windows 11 x64`, `macOS Apple Silicon`, `Linux x86_64`, and
  `Android arm64` companion app + authenticated `127.0.0.1` loopback;
  alongside R1–R3 `iOS/iPadOS × Safari` and `macOS × Safari`; `Android ×
  Chrome`, `iOS/iPadOS × Firefox`, `Edge`, `Windows 10`, and Flatpak/Snap Linux
  Chrome excluded; `R4-01`..`R4-08`, `PLAT-01`, `OPT-01`, `DEV-REACH-01`), and
  executes the Windows/Linux Vulkan (`coopmat`) + Android `arm64` CPU
  optimization pass (`R4-05`), closing in `R4-08` (unlocking R5). An owner
  deferral of Android in `R4-01` removes `"R4-06"` from `R4-05` and `"R4-07"`
  from `R4-08`, never blocking desktop delivery or R5 unlock. Zero BYOM,
  imported sites, training, collection, or paid code.
- **R5 (BYOM and Core ML ANE — after R4 `R4-08`):** gated by the hard R5
  pre-implementation design blocker
  [BYOM-01](tasks/BYOM-01-custom-model-verification-architecture.md)
  ([section 36](../36-custom-model-verification-and-import.md)), covering
  `BYOM-02`..`BYOM-07`, `077`, `FV-04`, `ANE-01`, `tok-unigram-spm` /
  `tok-wordpiece` when a BYOM model needs them, and Bombadil Safari recheck
  (`BMB-R5-01`). Imported site documents (`080`–`082a`), removable defaults
  with Restore defaults, and Sites UI `(i)` AI instructions (`URL-01`) moved to
  R1 per [ADR-0098](../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md).
- **R6 (Open model tuning & full CUDA builds):** full `windows-cuda` and
  `linux-cuda` engine builds (`ENG-R6-01`), the Apache-2.0 training framework `github.com/bajor/unpolar-post-training`
  (`066b`, `066e`, `066f`, `066h`, `066j`, `078d`), loops `L0`, `L1`, `L2`,
  `L5`, and track D (`D-01`, `D-02`, `D-03`).
- **R7 (Opt-in local pair collection, AI attribution & generalization guard —
  after R6, gated by `R7-01`):** explicit opt-in (`OFF` by default) local-only
  user pair collection (`R7-01`..`R7-04`: subtle dislike icon with undo, random
  previous OK post + active filter snapshot, cap `N` store, user-only Data
  Collection UI with readiness indicator at `>= M_min`, local self-export, and
  Data UI "Copy AI instructions" under `URL-01`), strictly local off-app AI
  pair-to-question labeling on pinned local `labeling_teacher` (`R7-05`,
  `ATTR-01`), and strictly local off-app personal fine-tuning with multi-domain
  generalization & local `verification_teacher` guard (`R7-06`, `R7-07`,
  `MEAS-04`, zero external LLM APIs and zero pipeline uploads) in
  `github.com/bajor/unpolar-post-training`
  ([ADR-0087](../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)).
- **R8 — sketch (Security-first optional one-time paid automated personalized
  training — after R7, gated by `R8-SEC-06` and `R8-01`):** optional
  **one-time pay-per-run** (never a subscription, zero paywalling of core or
  R1–R7 DIY capabilities) convenience automation of the exact same public R7
  export + personalized fine-tuning pipeline, anchored by its core **R8
  security analysis -> dynamic implementation backlog -> verification track
  (`R8-SEC-01`..`R8-SEC-07`)**: five foundational security analyses
  (`R8-SEC-01`..`R8-SEC-05`) that author concrete follow-up implementation
  tickets (`R8-SEC-IMPL-*`), materialized and wired into the R8 DAG by owner
  gate `R8-SEC-06` before `R8-01` locks pricing/schemas/DPIA, followed by
  `R8-02`..`R8-04` (+ materialized `R8-SEC-IMPL-*` cards), adversarial red-team
  & forensic zero-retention audit gate `R8-SEC-07`, and `R8-05` release
  sign-off (`PAID-01`, `EPH-01`,
  [ADR-0088](../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)).
Until R1's release no card here runs
([ADR-0055](../adr/0055-inference-only.md)). R2 focuses on the project's own Rust engine of track ENG **[user requirement,
2026-12-18]**.

Under [ADR-0071](../adr/0071-r2-custom-model-import-and-free-local-collection-export.md),
[ADR-0084](../adr/0084-r2-engine-first-type-design-and-hardening.md),
[ADR-0087](../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)
and [ADR-0088](../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md),
**all R1–R7 releases and core app features are 100% free and open source
(Apache-2.0)**, and R8 sketches only an optional one-time paid automation of
the identical R7 DIY workflow (zero subscriptions):
- **R2 — Track ENG (`ENG-01`..`ENG-06`, `ENG-02a`, `ENG-04b`, `ENG-04c`, `ENG-05b`):** the project's own engine, which replaces
  llama.cpp in R2 (`ENG-05`, [ADR-0075](../adr/0075-r2-rust-engine.md)): modular Rust inference core (`unpolar-core` and `unpolar-admission` as `#![no_std]` + `alloc` under `PURE-01`, `unpolar-arena` decoupled from `ggml-sys` for `Kani`/`Miri`, `unpolar-tokenizer`, `unpolar-ffi` with flat `extern "C"` `try/catch` + ObjC++ `@try/@catch` + OOM boundary + `unpolar_engine_diagnostics`/`unpolar_engine_warmup`, thin contract crate `crates/unpolar-ggml-spi` [`GgmlBackendProvider`], dedicated `crates/unpolar-ggml-runtime` behind `ModelExecutor` with `GraphProvider` and feature-gated `DebugTap`, dev-only `crates/unpolar-testkit` + `cargo xtask dev-check --module`, plus one shared `crates/ggml-sys` parameterized by Cargo features with `<= 5` `ggml.patches[]` + mandatory `verify_test`, all enforced by blocking crate-DAG gate **`MOD-01`** `cargo xtask check-modularity`), pluggable backend
  adapter crates (`backend-ggml-cpu`, `backend-ggml-metal`, plus `backend-ggml-cuda` in R6 and `backend-coreml-ane` slot in R5 — existing kernels only, none of the project's own), independent
  selectable tokenizer engines (`tok-bpe-bytelevel` in R2) with mandatory Single Vocab Ownership, `.uvocab` v1 read-only `mmap` format + `<= 16 MiB` streaming compiler + pre-compiled `.uvocab` release provisioning, and 3-tier
  deterministic compatibility checks (`TOK-02`), declarative build configurator
  with post-build `forbidden_links` checks (`BUILD-01`, `UnpolarEngine.xcframework` via `cargo xtask assemble-xcframework` + SwiftPM `UnpolarEngine` `linkerSettings` + per-slice `PrivacyInfo.xcprivacy`, [ADR-0085](../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)), gated by the physical
  `floor-ipad` Rust memory spike (`ENG-01`, [ADR-0074](../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md)).
  The engine is modular so it can later be built natively for other
  platforms (Windows, Linux) and device classes, and no engine
  configuration of the device pool may regress (`PERF-R2-02`, gate
  `PERF-13`, [ADR-0076](../adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md)).
- **R2 — Engine Formal Verification (`FV-01`..`FV-03`):** Static Arena execution (`verify_plan` +
  `ArenaSlicer` + `BoundedArenaBackend` + `TrackingSystemAlloc` `0 B` Rust heap alloc + bounded-delta C/C++ `libmalloc` guard during
  `eval_item`), calibrated TCB memory residual contract
  (`formal/hardware-tcb.yaml` kept outside `contract/` under `POL-01`, blocking gate `TCB-01`), correctness-first Rust `Kani` + `Miri` +
  `cargo-fuzz` safety verification (`FORM-02`), `EngineSessionIsolation.tla` on `ubuntu-latest` (`FORM-01`), and anti-drift `verify-engine-formal` skill (per-module `module_tree_sha256`)
  ([ADR-0080](../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md), [ADR-0084](../adr/0084-r2-engine-first-type-design-and-hardening.md)).
- **R5 — Track BYOM (`BYOM-01`..`BYOM-06`, `077`, `FV-04`):** plugging any user-supplied model (not
  only `basal`) into iOS/iPadOS and macOS if it passes all hard constraints of
  [section 36](../36-custom-model-verification-and-import.md) (`REQ-USER-MODELS`);
  dense models only, no mixture of experts (`BYOM-06`,
  [ADR-0082](../adr/0082-dense-models-only-no-moe.md)), plus product TLA+ models (`FV-04`).
- **R5 — Core ML / ANE (`MLState`) fallback (`ANE-01`):** an optional Core ML / ANE (`MLState`) fallback backend behind unchanged `DecisionEngine` / `InferencePort` ([ADR-0072](../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)), explicitly deferred to R5 ([ADR-0084](../adr/0084-r2-engine-first-type-design-and-hardening.md)). Track `DTI` (`DTI-01`..`DTI-03`) is withdrawn ([ADR-0083](../adr/0083-withdraw-deterministic-inference.md)). Imported site documents (`080`–`082a`) moved to R1 per [ADR-0098](../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md).

**R6 is full CUDA builds and the project's open model tuning [user requirement, 2026-12-21; amended 2026-12-24]
([ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
[ADR-0084](../adr/0084-r2-engine-first-type-design-and-hardening.md)):** full `windows-cuda`/`linux-cuda` engine builds (`ENG-R6-01`), the Apache-2.0 training framework `github.com/bajor/unpolar-post-training`
(its bootstrap cards `066b`, `066e`, `066f`, `066h`, `066j` and `078d` in the
[R1 backlog](../r1-delivery/README.md#deferred-to-r5-or-r6)), loops `L0`,
`L1`, `L2` and `L5` below, and track D (`D-01`, `D-02`), which publishes every
bundled model and every project release with its run report, measurement
record, datasheet and model card. The user downloads a release file and imports it; R1–R7 download no model.
No release has subscriptions, background developer telemetry/collection,
iCloud sync, or in-app training: legacy track COL (`COL-01`..`COL-03`),
card `P2-01` and loops L3 and L4 remain withdrawn; R7 ([ADR-0087](../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md))
introduces the free, local-only opt-in pair collection, AI attribution, and
generalization-guarded fine-tuning track (`R7-01`..`R7-07`), and R8 ([ADR-0088](../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md))
sketches an optional one-time paid automation of that exact R7 pipeline
anchored by its security analysis and verification track (`R8-SEC-01`..`R8-SEC-07`
+ dynamically spawned `R8-SEC-IMPL-*` cards, plus `R8-01`..`R8-05`).

**[design choice, 2026-12-01 UTC]** This is an executable planning backlog
for R2–R8 ([ADR-0049](../adr/0049-training-ships-in-r2.md), [ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), [ADR-0084](../adr/0084-r2-engine-first-type-design-and-hardening.md)). It is not evidence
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
| 5. Publish | Mac | Scratch pod run outputs to private Hugging Face storage (temporary raw run artifacts only, never closed source code or closed releases, consistent with `REQ-OPEN-SOURCE`/`OSS-01`). From L2: `measure`, `check` and `package` on the Mac, then the model-artifact pipeline on the required floor devices | Run folder; from L2 a public release and its device results | `check`, a device budget or the owner's approval fails |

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
| L5 | Loops on a schedule | A run when a starting-model / toolchain-lock revision or a constant changes ([ADR-0090](../adr/0090-decouple-from-basal-from-r2-onward.md)), the model-artifact pipeline started by a project release, budget alerts from the ledger | A changed starting-model or toolchain-lock revision produces a measured candidate with no manual step before the owner's approval |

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

**[design choice, amended 2026-12-06, 2026-12-11, 2026-12-21, and 2026-12-24 UTC]**
Per [ADR-0084](../adr/0084-r2-engine-first-type-design-and-hardening.md),
post-R1 delivery is split into **R2 (Engine-first)**, **R5 (BYOM, ANE, imported
sites)**, and **R6 (open model tuning and full CUDA builds)**:
- **R2 tracks** start immediately after R1's authorized release (`065`)
  and mandatory full Mac + iPad + iPhone R1 performance baseline publication on
  `unpolar-performance` ([065a](../r1-delivery/tasks/065a-r1-full-device-performance-baseline-before-r2.md)),
  **without waiting for `BYOM-01`**, and ship before the mid-2027 milestone
  ([ADR-0075](../adr/0075-r2-rust-engine.md)): R2 start
  gates (`PERF-R2-01`, `POL-R2-01`, `CI-R2-01`, `DEAD-R2-01`, `ARCH-SYNC-R2-01`,
  `BMB-R2-01`), `ENG-01`, `ENG-02`, `ENG-02a`, `ENG-03` (`tok-bpe-bytelevel`),
  `ENG-04` (GGUF loader + Apple adapters + Linux `cargo check`), `ENG-04b`
  (Qwen3.5 hybrid graph + sliced `lm_head` + `GraphProvider` + `DebugTap`),
  `ENG-04c` (layer-by-layer `DebugTap` switchover parity), `ENG-05`, `ENG-05b`
  (`unpolar` cutover), `ENG-06`, `FV-01`..`FV-03`, `PERF-R2-02`,
  `OPT-GUARD-R2-01` (`OPT-GUARD-01` hill-climbing guardrails), `RULESET-R2-01`
  (GitHub Branch Rulesets & Linux cgroups v2), `DEV-REACH-R2-01` (`DEV-REACH-01`
  cross-host physical device reachability preflight), optimization cards
  `O12a`–`O12d`, `O12`, `O14`, `O15`, and R2 release closure (`REL-R2-01`).
- **R3 tracks** wait for R2 closure (`REL-R2-01`, `RULESET-R2-01`,
  `DEV-REACH-R2-01`): Linux supervisor `R3-00a` -> pre-triaged parallel OSIE
  completion `R3-00b` -> owner approval of
  **[R3-01](tasks/R3-01-r3-engine-optimization-catalog-and-profiling-gate.md)**
  (the hard pre-implementation catalog & Apple profiling gate for R3):
  Linux-screened `R3-02`..`R3-05` + Mac-only `R3-06` (`OPT-01`, `OPT-GUARD-01`,
  `DEV-REACH-01`) -> `R3-07b` (authoritative Apple `Mac` + `iPad` `PERF-13`
  frontier promotion + 3-repo docs; zero Windows/Android variants in R3) ->
  `R3-08` (release sign-off and performance report & R4 unlock).
- **R4 tracks** wait for R3 closure (`R3-08`) and owner approval of
  **[R4-01](tasks/R4-01-r4-cross-platform-browser-limits-and-hardware-floor-study.md)**
  (the hard pre-implementation design & limits gate for R4):
  `R4-02`..`R4-07` (`PLAT-01`, including `R4-05` Windows/Linux Vulkan & Android
  `arm64` CPU optimization pass) -> `R4-08` (unlocking R5). An owner deferral
  of Android in `R4-01` removes `"R4-06"` from `R4-05` and `"R4-07"` from
  `R4-08`, leaving `R4-06`/`R4-07` `Deferred` outside R4 closure without
  blocking desktop delivery or R5 unlock.
- **R5 tracks** wait for R4 closure (`R4-08`) and owner approval of
  **[BYOM-01](tasks/BYOM-01-custom-model-verification-architecture.md)** (the
  hard pre-implementation gate for R5):
  `BYOM-02`..`BYOM-07` (with `077`), `FV-04`, `ANE-01`, optional
  `tok-unigram-spm`/`tok-wordpiece` if needed by a BYOM model, and Bombadil
  recheck (`BMB-R5-01`). Imported site documents (`080`–`082a`) shipped in R1
  ([ADR-0098](../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)).
- **R6 tracks** run after R5: full `windows-cuda` and `linux-cuda` engine
  builds (`ENG-R6-01`), the training
  repository's bootstrap (`066b`/`066e`/`066f`/`066h`/`066j`/`078d`), then
  `L0-01` and the loops `L0`, `L1`, `L2`, `L5` in
  `github.com/bajor/unpolar-post-training`, and track D (`D-01`..`D-02`,
  waiting on `L0-08`'s publication helper). `L0-02` uses the training
  repository's own `scrub` configuration
  ([section 31.3](../31-privacy-consent-and-legal-notices.md#313-project-training-corpora)).
  No loop runs beside R1, R2, R3, R4 or R5.

## How to execute

Apply the R1 [agent protocol](../r1-delivery/agent-protocol.md), with these
differences:

1. R2 engine-first cards start immediately after R1 releases (`065`) and
   completes the mandatory full Mac + iPad + iPhone R1 performance baseline on
   `unpolar-performance` ([065a](../r1-delivery/tasks/065a-r1-full-device-performance-baseline-before-r2.md)),
   without waiting for `BYOM-01` ([ADR-0084](../adr/0084-r2-engine-first-type-design-and-hardening.md)).
   Track progress in [`docs/r2-delivery/HANDOFF.md`](HANDOFF.md) under
   [`docs/specs/r2-delivery-contract.yaml`](../specs/r2-delivery-contract.yaml).
   No R3 implementation card (`R3-02`..`R3-08`) starts before `REL-R2-01`
   closes and `R3-01` is owner-approved ([ADR-0091](../adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md),
   [ADR-0095](../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)).
   Every R3 optimization card enforces `DEV-REACH-01` (`execution_host:
   linux-opt-host` for `R3-00a`/`R3-00b`/`R3-02`..`R3-05` vs `floor-mac` for
   `R3-01`/`R3-06`/`R3-07b`/`R3-08`; Apple Mac + iPad verification only, zero
   Windows/Android variants in R3).
   No R4 implementation card (`R4-02`..`R4-08`) starts before `R3-08` closes
   and `R4-01` is owner-approved ([ADR-0089](../adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md),
   [ADR-0093](../adr/0093-r3-add-firefox-desktop-and-android-companion.md),
   [ADR-0095](../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)).
   Deferring Android in `R4-01` removes `"R4-06"` from `R4-05`'s `depends_on`
   and `"R4-07"` from `R4-08`'s `depends_on` and leaves `R4-06`/`R4-07`
   `Deferred` outside R4 closure (never falsely marked `Done`), so it never
   blocks `R4-05`, `R4-08`, or desktop delivery.
   Design-only card `BYOM-01` (`unpolar-architecture`, `depends_on: ["065a"]`)
   may be drafted and owner-approved early, while no R5 implementation card
   (`BYOM-02`..`BYOM-07`, `077`, `ANE-01`, `FV-04`, `BMB-R5-01`)
   starts before both `R4-08` and `BYOM-01` close
   ([ADR-0071](../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).
   No R6 card starts before R5 ships, no R7 card starts before R6 ships
   and `R7-01` is owner-approved, and no R8 implementation card starts before
   R7 ships, `R8-SEC-01`..`R8-SEC-06` close (materializing the `R8-SEC-IMPL-*`
   security backlog), and `R8-01` is owner-approved. No release has subscriptions, background
   developer telemetry/collection, iCloud sync, or in-app training, and R1–R7
   have zero paid/billing/upload code
   ([ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
   [ADR-0087](../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md),
   [ADR-0088](../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)).
   The app gains no training code or dependency
   (REL-01), and the framework's commands live in `github.com/bajor/unpolar-post-training`.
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
| Perf Gate (R2, start) | PERF-R2-01 (merge-blocking performance regression gate) | `github.com/bajor/unpolar`; runs at the beginning of R2 immediately after R1 `065a` (`ADR-0073`, `ADR-0084`) |
| Policy Gate (R2, start) | POL-R2-01 (re-enable manual `protected-paths` maintainer approval) | `github.com/bajor/unpolar-architecture` (configures GitHub Environment `protected-paths` across `unpolar`, `unpolar-inference`, `unpolar-sites`, and `unpolar-post-training`); runs at the beginning of R2 immediately after R1 `065a` (`ADR-0084`) |
| CI Gate (R2, start) | CI-R2-01 (restore mandatory `macos-26` `check-swift` and `check-apple` CI checks) | `github.com/bajor/unpolar-architecture` (coordinates `unpolar-inference` and `unpolar` CI restoration); runs at the beginning of R2 immediately after R1 `065a` (`ADR-0084`) |
| Dead Code (R2, start) | DEAD-R2-01 (`verify-dead-code` skill and first removal of dead code) | `github.com/bajor/unpolar-architecture` (coordinates `unpolar`, `unpolar-inference`, `unpolar-sites` and `unpolar-post-training`); runs at the beginning of R2 immediately after R1 `065a` and gates `ENG-02` / `ENG-05` (`ENG-01` does not wait on it) |
| Engine Arch Sync (R2, start) | ARCH-SYNC-R2-01 (`verify-engine-arch-sync` skill syncing `unpolar-inference` -> `unpolar-performance`) | `github.com/bajor/unpolar-inference`; runs at the beginning of R2 immediately after R1 `065a` and gates `ENG-02a` / `ENG-05` (`ENG-01` does not wait on it; `ADR-0084`, `ADR-0085`, gate `ARCH-SYNC-01`) |
| Bombadil (R2 and R5, start) | BMB-R2-01 (does Bombadil drive Safari; if so, plan its tests), BMB-R5-01 (the same check again at the start of R5 alongside imported sites `080`–`082a`) | `github.com/bajor/unpolar-architecture`; BMB-R2-01 runs at the beginning of R2 immediately after R1 `065a`, BMB-R5-01 at the beginning of R5 after R2 ships; no card waits for either |
| Perf Gate (R2, engine & guardrails) | PERF-R2-02 (engine configuration matrix, `PERF-13`), OPT-GUARD-R2-01 (autonomous hill-climbing guardrails `OPT-GUARD-01`), RULESET-R2-01 (GitHub Branch Rulesets on `main`/`opt/**`, `tools/check_rulesets.py`, Linux cgroups v2 `MemoryMax=10G`, owner gate), and DEV-REACH-R2-01 (cross-host physical device reachability & Mac-vs-Linux `execution_host` preflight `DEV-REACH-01`) | `github.com/bajor/unpolar-inference` (`PERF-R2-02`, `OPT-GUARD-R2-01`) and `github.com/bajor/unpolar-architecture` (`RULESET-R2-01`, `DEV-REACH-R2-01`); gating `REL-R2-01` and `R3-00a` (`ADR-0076`, `ADR-0084`, `ADR-0085`, `ADR-0094`, `ADR-0095`) |
| ENG (R2, own engine; R6 CUDA) | ENG-01 (owner-gated physical iPad Rust memory spike) to ENG-05b (`unpolar` cutover), ENG-02a (Rust type-level design & typestates), ENG-04b (Qwen3.5 hybrid graph, sliced `lm_head`, `GraphProvider` & `DebugTap`), ENG-04c (layer-by-layer `DebugTap` switchover parity), ENG-CLI-01..ENG-CLI-03 (dev-only `unpolar-dev` CLI + `verify-engine-dev` skill via `create-verification-skill`/`maintain-verification-skill`: doctor/fixtures/GGUF/arena planner, `.uvocab`/tokenizer tracer/prompt-fit, graph/eval/profile/`debug-tap-diff`), ENG-06 (REL-01 fixture); R6: ENG-R6-01 (full `windows-cuda`/`linux-cuda` builds) | `github.com/bajor/unpolar-inference` (ENG-05b, ENG-06: `github.com/bajor/unpolar`); two-level `ModelExecutor` + `unpolar-ggml-spi` + `unpolar-ggml-runtime` on existing kernels, pragmatic type-level design (`ENG-02a`), two-domain Static Arena + dual-threshold integer `verify_plan` + TLS fail-open `TrackingSystemAlloc` + backend-aware `libmalloc` guard (`ADR-0080`, `ADR-0084`, `ADR-0085`), versioned cross-platform `unpolar-ffi` C ABI, declarative build configurator with `ggml.patches[]` (`<= 5` + `verify_test`, `BUILD-01`), dev-only `unpolar-testkit` + `dev-check`, independent `tok-bpe-bytelevel` tokenizer with 256 B `.uvocab` v1 + Single Vocab Ownership (`TOK-02`), and Apple backend adapters + Linux portability check |
| FV (R2 engine; R5 product) | FV-01 to FV-03 and CLASS-R2-01 (R2 engine); FV-04 (R5 product) | `github.com/bajor/unpolar-inference` (`FV-01`..`FV-03`, `CLASS-R2-01`, with `unpolar-performance` TCB split), `github.com/bajor/unpolar` (`FV-04`); two-domain Static Arena `verify_plan` + `unpolar-arena`, TLS fail-open `TrackingSystemAlloc` + bounded-delta `libmalloc` guard, `formal/hardware-tcb.yaml` + blocking `TCB-01`, parametric small-`N` `Kani`/`Miri`/split `ASan`/`UBSan`/`TSan`/`cargo-fuzz` (`FORM-02`), 3-model `TLA+` (`FORM-01`), formal same-model classification parity (`CLASS-01` + `verify-engine-classification`, [ADR-0096](../adr/0096-r2-r3-formal-engine-classification-parity-verification.md)), and anti-drift skills (`ADR-0080`, `ADR-0084`, `ADR-0085`, `ADR-0096`) |
| Release Closure (R2) | REL-R2-01 (R2 sign-off, distribution channel, exit gates, R3 unlock) | `github.com/bajor/unpolar`; runs after `ENG-05b` and `O15` (`owner_gate: true`) |
| R3-CORE (R3, Apple-first engine opt core) | R3-00a (Linux supervisor `next-ticket-r3` & host provisioning, `[L]`), R3-00b (OSIE pre-triage & `N=4` parallel analysis completion, `[L]`), R3-01 (hard R3 catalog freeze & Apple profiling gate, `[M]`, owner approval), R3-02..R3-05 (CPU GEMM/ISA, 18-layer GDN/fusions, memory/zero-init/KV-GDN, P-core threadpool/prefix/prefetch screened on Linux, `[L]`), R3-07b (authoritative Apple Mac + iPad physical `PERF-13` + `078p` frontier promotion, bisect & 3-repo docs, `[M]`, owner gate), R3-08 (R3 Apple release sign-off, performance report, `unpolar-performance` & R4 unlock, `[M]`, owner gate) | `github.com/bajor/unpolar-architecture` (R3-00a, R3-01), `github.com/bajor/open-source-inference-engines` (R3-00b), `github.com/bajor/unpolar-inference` (R3-02..R3-05, R3-07b), `github.com/bajor/unpolar` (R3-08) |
| R3-BACKENDS (R3, Apple Metal opt) | R3-06 (macOS Apple Metal GDN fusions, command pipelining & shader cache on `floor-mac`, `[M]`) | `github.com/bajor/unpolar-inference` (R3-06) |
| R4-PLAT (R4, limits, engine & Vulkan/Android opt) | R4-01 (hard R4 Chrome/Firefox/Android limits & floor gate, owner approval), R4-02 (Windows/Linux native engine builds inheriting R3 engine), R4-06 (Android `arm64` CPU `16 KiB` engine profile), R4-05 (Windows/Linux Vulkan `coopmat`/cache & Android `arm64` CPU optimization pass), R4-08 (R4 release sign-off, CWS/AMO/desktop/Android distribution, `unpolar-performance` & R5 unlock, owner gate) | `github.com/bajor/unpolar-architecture` (R4-01), `github.com/bajor/unpolar-inference` (R4-02, R4-05, R4-06), `github.com/bajor/unpolar` (R4-08) |
| R4-EXT (R4, Chrome/Firefox & Android apps) | R4-03 (desktop Chrome & Firefox MV3 extensions, `unpolar-host` & `PLAT-01`), R4-04 (Windows/Linux/macOS desktop Chrome & Firefox installers & E2E), R4-07 (Android companion app, authenticated `127.0.0.1` loopback, Firefox for Android MV3 extension & `floor-android` E2E) | `github.com/bajor/unpolar` (reusing bundled `@unpolar/sites` from `github.com/bajor/unpolar-sites`) |
| BYOM (R5, blocker first) | BYOM-01 (hard R5 blocker), BYOM-02 to BYOM-07 (+ 077) | `github.com/bajor/unpolar-architecture` (BYOM-01), `github.com/bajor/unpolar-inference` (BYOM-02/03/06), `github.com/bajor/unpolar` (BYOM-04/05/07, 077) |
| ANE (R5) | ANE-01 (Core ML ANE fallback; imported sites `080`–`082a` moved to R1 per ADR-0098) | `github.com/bajor/unpolar-inference` (ANE-01) |
| L0 (R6) | L0-01 to L0-09 | `github.com/bajor/unpolar-post-training`. In `unpolar-architecture`: L0-06 writes a measurement record and updates section 18 (`unpolar` refreshes `architecture.lock.json`) |
| L1 (R6) | L1-01 to L1-05 | `github.com/bajor/unpolar-post-training`. In `unpolar-architecture`: L1-04 writes a measurement record and updates section 18 (`unpolar` refreshes `architecture.lock.json`) |
| D (R6) | D-01, D-02 and D-03 | `github.com/bajor/unpolar-post-training` for D-01, `github.com/bajor/unpolar` for D-02 and D-03; the owner creates the public Hugging Face repositories |
| R7-COL (R7) | R7-01 (hard R7 design gate, owner approval) to R7-04 | `github.com/bajor/unpolar-architecture` (R7-01), `github.com/bajor/unpolar` (R7-02..R7-04: opt-in toggle, subtle dislike icon + random previous OK post + active filter snapshot, bounded cap `N` store, user-only Data Collection UI with readiness indicator at `>= M_min`, local self-export + "Copy AI instructions" under `URL-01`) |
| R7-FT (R7) | R7-05 to R7-07 | `github.com/bajor/unpolar-post-training` (R7-05 strictly local off-app AI pair-to-question labeling `ATTR-01`, R7-06 multi-domain generalization & local teacher verification guard `MEAS-04`, R7-07 E2E strictly local off-app personal fine-tuning workflow + `decisions qualify` + offline import — zero external LLM APIs and zero pipeline uploads) |
| R8-SEC (R8, sketch — crux of R8) | R8-SEC-01..R8-SEC-05 (five security analyses that spawn follow-up `R8-SEC-IMPL-*` tickets), R8-SEC-06 (owner gate: synthesis & backlog expansion), materialized `R8-SEC-IMPL-*` cards, and R8-SEC-07 (owner gate: security closure, red-team & forensic zero-retention audit) | `github.com/bajor/unpolar-architecture` (`R8-SEC-01`..`R8-SEC-06`), `github.com/bajor/unpolar-premium` (`R8-SEC-07`), and target repos assigned to each `R8-SEC-IMPL-*` card materialized in `R8-SEC-06` |
| R8-SVC (R8, sketch) | R8-01 (hard R8 design/pricing/legal gate, owner approval) to R8-03 | `github.com/bajor/unpolar-architecture` (R8-01), `github.com/bajor/unpolar-post-training` (R8-02 pinned headless parity runner `PAID-01`), `github.com/bajor/unpolar-premium` (R8-03 ephemeral managed automation backend & zero-retention purge `PAID-01`/`EPH-01`; external service, never a build dependency of `unpolar`) |
| R8-APP (R8, sketch) | R8-04 to R8-05 (owner release gate) | `github.com/bajor/unpolar` (R8-04 isolated `paid-training` one-time checkout, per-run GDPR Art. 9 transfer consent, TLS upload & `ModelArtifactSource` handoff; R8-05 E2E parity, purge audit & release qualification) |

## Ordered tasks

```text
Legend: --> must merge before. Inline X-bdd specs run directly inside X PR.

R2 (Engine-first before mid-2027 -- unblocked from BYOM-01, ADR-0084/0085):
[065] (R1 released) -> [065a] (full R1 Mac+iPad+iPhone B0-R1-065a baseline)
   |
   +--> [PERF-R2-01] + [POL-R2-01] + [CI-R2-01] --> [ENG-01] --> [FV-01]
   +--> [DEAD-R2-01] (gates ENG-02, ENG-05)
   +--> [ARCH-SYNC-R2-01] (gates ENG-02a, ENG-05)
   +--> [ENG-06] (REL-01 fixture; gates ENG-05 and ENG-05b)
   +--> [BMB-R2-01] (optional; no R2 card waits on it)
                                |
                                v
   [ENG-01]+[FV-01]+[DEAD-R2-01] -> [ENG-02] (MOD-01 + BUILD-01)
                                       |
   [ENG-02]+[ARCH-SYNC-R2-01] ----> [ENG-02a] -> [FV-02]
                                       |            |
                                       v            v
                                   [ENG-03]     [ENG-04]
                                       \          /
                                        v        v
                                        [ENG-04b]
                                        /       \
                                       v         v
        [PERF-R2-02] (owner gate) -> [FV-03]  [ENG-04c] (DebugTap parity)
        [PERF-R2-02] -> [DEV-REACH-R2-01]    \       /
                                    \         v     v
                                     +---> [CLASS-R2-01] (CLASS-01 parity)
                                              /     \
      [DEAD/ARCH-SYNC/PERF-R2-02/FV-03/ENG-04c/CLASS-R2-01/ENG-06] -> [ENG-05]
      [PERF-R2-02] + [FV-03] + [CLASS-R2-01] ---------> [OPT-GUARD-R2-01]
      [OPT-GUARD-R2-01] -----------------------------> [RULESET-R2-01] (owner)
                                                            |
                    [ENG-05] + [ENG-06] -----------------> [ENG-05b]
                    [ENG-05] + [OPT-GUARD-R2-01] -> [O12a..O12d] -> [O12]
                    [O12] + [ENG-05b] + [078c] -> [O14] -> [O15]
                    [ENG-05b]+[O15]+[OPT-GUARD]+[RULESET]+[DEV-REACH]
                                                       --> [REL-R2-01]
   R2 dev-only CLI helpers (parallel, non-blocking for ENG-05/REL-R2-01):
   [ENG-02a]+[FV-02]+[ENG-04] ------> [ENG-CLI-01] (doctor/gguf/arena)
   [ENG-CLI-01]+[ENG-03] -----------> [ENG-CLI-02] (uvocab/tok/prompt-fit)
   [ENG-CLI-02]+[ENG-04b]+[ENG-04c] -> [ENG-CLI-03] (graph/eval/profile/tap)
   |
   +--> R3 (Apple-first engine opt from OSIE, ADR-0091/0094/0095;
        [L]=linux-opt-host, [M]=floor-mac; zero Win/Android variants in R3):
        [REL-R2-01]+[RULESET]+[DEV-REACH] -> [L R3-00a] (next-ticket-r3)
                                                |
                                                v
                                             [L R3-00b] (OSIE N=4 completion)
                                                |
                                                v
                                             [M R3-01] (HARD R3 CATALOG GATE)
                                                |
                      +--> [L R3-02] (CPU GEMM, panel dequant, ISA dispatch)
                      +--> [L R3-03] (18-layer GDN CPU prefill & fusions)
                      +--> [L R3-04] (memory, zero-init, KV/GDN compression)
                      +--> [L R3-05] (P-core pool, prefix reuse, prefetch)
                      +--> [M R3-06] (macOS Metal GDN & command pipelining)
                                |
           [R3-02..R3-06] ------+--> [M R3-07b] (Apple Mac+iPad ONLY PERF-13
                                                 + 078p, promote/r3-*->main,
                                                 bisect & 3-repo docs, owner)
                                        |
                                        v
                                     [M R3-08] (Apple sign-off and report,
                                                owner gate -> unlocks R4)
   |
   +--> R4 (Chrome + Firefox desktop & Android + Vulkan/Android opt, ADR-0095):
        [R3-08] -> [R4-01] (HARD R4 LIMITS & DESIGN GATE, owner approval)
                      |
                      +--> [R4-02] (Windows/Linux native engine + PERF-13)
                      +--> [R4-03] (Chrome+Firefox MV3 + unpolar-host)
                      +--> [R4-06] (Android arm64 CPU 16KB engine)
                              |
              [R4-02]+[R4-03] +--> [R4-04] (Win/Lin/Mac desktop builds/E2E)
              [R4-02]+[R4-06] +--> [R4-05] (Win/Lin Vulkan + Android opt pass)
              [R4-03]+[R4-06] +--> [R4-07] (Android app + loopback + FF E2E)
                                      |
         [R4-04]+[R4-05]+[R4-07] -----+--> [R4-08] (R4 closure, owner gate ->
                                                    unlocks R5; R4-01 Android
                                                    deferral never blocks R4)
   |
   +--> R5 (BYOM and Core ML ANE, after R4 ships; imported sites in R1):
        [BYOM-01] (HARD R5 DESIGN BLOCKER, owner approval) + [R4-08]
           |
           +--> [BYOM-02] -> [BYOM-03] -> [BYOM-04] (<- [077]) -> [BYOM-05]
           +--> [BYOM-06] (waits BYOM-02; gates BYOM-05, BYOM-07)
           +--> [FV-04] (waits BYOM-04)
           +--> [ANE-01]
           +--> [BYOM-04] + [BYOM-06] + [081] -> [BYOM-07] (URL-01)
        [BMB-R2-01] + [R4-08] --> [BMB-R5-01] (Bombadil Safari check again)

R6 (open model tuning and full CUDA builds, after R5 ships):
[ENG-04b]+[ENG-05b]+[BYOM-05]+[ANE-01]+[082a]+[FV-04] -> [ENG-R6-01]
[066b..078d] (training repository) --> [L0-01]..[L0-09] --> [L1-01]..[L1-05]
                                            |
                                            v
                         [L0-08] + [065a] + [BYOM-01] --> [D-01] --> [D-02]
                         [BYOM-07] + [D-02] ------------> [D-03] (URL-01)

R7 (opt-in local pair collection, AI attribution & gen guard, after R6):
[D-03] + [ENG-R6-01] --> [R7-01] (HARD R7 DESIGN GATE, owner approval)
                             |
   +-------------------------+-------------------------+
   v                                                   v
[R7-02] -> [R7-03]                                 [L1-05] + [R7-01]
              |                                         |
              |                                         v
              |                                     [R7-05] (ATTR-01)
              |                                         |
              |                                         v
              |                                     [R7-06] (MEAS-04)
              |                                         |
              |                                         v
              |                                     [R7-07] (guide tag)
              |                                         |
              +---------------> [R7-04] <---------------+
                                (export + URL-01)

R8 (sketch: security-first optional one-time paid auto training, after R7):
[R7-04] + [R7-07] --> [R8-SEC-01] (threat model & payment/data unlinkability)
                           |
    +--------------+-------+-------+--------------+
    v              v               v              v
[R8-SEC-02]    [R8-SEC-03]     [R8-SEC-04]    [R8-SEC-05]
(E2E crypto)   (TEE/enclave)   (0-retention)  (abuse/adv ML)
    |              |               |              |
    +--------------+-------+-------+--------------+
                           v
                      [R8-SEC-06] (OWNER GATE: security synthesis &
                           |       materialize R8-SEC-IMPL-* cards)
                           v
                       [R8-01] (HARD R8 DESIGN GATE: pricing, schemas, DPIA)
                           |
         +-----------------+-----------------+
         v                 |                 v
      [R8-02]              |         [R8-SEC-IMPL-*] (spawned by R8-SEC-01..06
      (R7 parity)          |          and wired into R8-02..04 & R8-SEC-07)
         |                 |                 |
         v                 v                 |
      [R8-03] --------> [R8-04]              |
      (ephemeral svc)   (app client)         |
         \                 |                 /
          +----------------+----------------+
                           v
                      [R8-SEC-07] (OWNER GATE: security impl verification,
                           |       red-team & forensic zero-retention audit)
                           v
                       [R8-05] (E2E parity, legal & release sign-off)

Not drawn: imported sites (080..082a) moved to R1 per ADR-0098. Card 071
stays in R1 inference; late R1 071c creates unpolar-post-training solely for
BF16 trim + Q4 quantization (ADR-0077). O11/O13 may run on the Rust engine
post-cutoff. ENG-06 keeps any R2 release from holding llama.cpp.
Withdrawn: COL-01..COL-03 and P2-01 (ADR-0081); DTI-01..DTI-03 (ADR-0083).
```

## PERF-R2. Blocking performance regression gate (start of R2)

**[user requirement, 2026-12-17 UTC]** Promotes R1's informational `PERF-09` /
`perf-check` regression reporting into a hard merge-blocking gate at the start
of R2 ([ADR-0073](../adr/0073-r1-informational-perf-regressions-and-ipad-only-perf-check.md)).

- [PERF-R2-01 Enforce merge-blocking performance regressions in `PERF-09` and `perf-check`](tasks/PERF-R2-01-blocking-regression-gate.md) **(owner gate)**
- [PERF-R2-02 Engine configuration matrix, device pool and the `engine-perf-matrix` skill (PERF-13)](tasks/PERF-R2-02-engine-configuration-performance-matrix.md) **(owner gate)**
  **[user requirement, 2026-12-18 UTC; extended 2026-12-19 UTC]**: after an
  engine change, every `(configuration × language)` row (`en`, `pl`, ...) of
  every platform in the device pool is measured with its tokenizer against its
  config's limits (`n_ctx`, `storage_char_limit`, `min_post_token_allowance`,
  memory, latency) and compared against its own baseline, and none may regress
  ([ADR-0076](../adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md)).
- [OPT-GUARD-R2-01 Autonomous performance hill-climbing guardrails (`OPT-GUARD-01`), `opt-hillclimb` skill, `cargo xtask opt-trial`, and anti-tamper hooks/CI](tasks/OPT-GUARD-R2-01-autonomous-perf-hillclimbing-guardrails.md)
  **[user requirement, 2026-12-27 UTC]**: equips `unpolar-inference` in R2 with
  worktree-isolated 4-tier trial verification, anti-tamper pre-commit/pre-push
  hooks and CI checks, exclusive serialized `bench-lock`, Pareto
  non-degradation, and the protected `opt-hillclimb` skill before `O12`, R3,
  and R4 ([ADR-0094](../adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md)).
- [RULESET-R2-01 Configure GitHub Branch Rulesets for `OPT-GUARD-01` on `unpolar-inference`, add automated ruleset drift audit, and verify Linux cgroups v2 delegation](tasks/RULESET-R2-01-opt-guard-branch-rulesets-and-linux-cgroups.md) **(owner gate)**
  **[user requirement, 2026-12-28 UTC]**: configures `main` (`verify-opt-trial-guard`
  by exact name) and `opt/**` (non-force-push + restrict branch deletions)
  GitHub Branch Rulesets, adds `tools/check_rulesets.py`, and verifies Linux
  cgroups v2 `MemoryMax=10G` delegation ([ADR-0095](../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)).
- [DEV-REACH-R2-01 Cross-host physical device reachability preflight gate (`DEV-REACH-01`) across all `(executing_host -> target_device)` combinations](tasks/DEV-REACH-R2-01-cross-host-device-reachability-preflight.md)
  **[user requirement, 2026-12-28 UTC]**: verifies Mac-vs-Linux
  `execution_host` match and physical device availability (local or via
  SSH/Rex bridge, e.g., `iPad Air M3` from `floor-mac`) across every
  host/device combination before dispatching any device-requiring ticket
  ([ADR-0095](../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)).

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

### DEAD. Dead code verification skill (start of R2)

**[user requirement, 2026-12-24 UTC]** At the start of R2, each code
repository (`unpolar`, `unpolar-inference`, `unpolar-sites`, `unpolar-post-training`)
gets a `verify-dead-code` skill (fast scanners in `pre-push`, whole-repo
`Periphery` in PR Stage `B` and Nightly `N`), and its first run removes the
dead code R1 left before `ENG-02` and `ENG-05` (`ENG-01` does not wait on it).

- [DEAD-R2-01 Find and remove dead code with a `verify-dead-code` skill](tasks/DEAD-R2-01-dead-code-verification-skill.md)

### ARCH-SYNC. Engine architecture sync verification skill (start of R2)

**[user requirement, 2026-12-24 UTC]** At the start of R2, `unpolar-inference`
(source of truth for the engine architecture and diagrams) gets a pre-push
`verify-engine-arch-sync` skill synchronizing `src/silnik-r2.html` in
`unpolar-performance` (gate `ARCH-SYNC-01`, [ADR-0084](../adr/0084-r2-engine-first-type-design-and-hardening.md)).

- [ARCH-SYNC-R2-01 Add `verify-engine-arch-sync` skill synchronizing engine architecture to `unpolar-performance`](tasks/ARCH-SYNC-R2-01-engine-architecture-sync-skill.md)

### BMB. Bombadil Safari check and test plan (start of R2 and of R5)

**[user requirement, 2026-12-22 UTC; moved recheck to R5 2026-12-24 UTC]** At the start of R2, check whether
[Bombadil](https://github.com/antithesishq/bombadil), a property-based
testing tool for web UIs, drives Safari, and if it does, plan its tests where
they find bugs the existing tests miss. Repeat the check at the start of R5
when imported site documents (`080`–`082a`) begin.
On 2026-12-22 Bombadil `v0.9.0` drives Chromium and, experimentally, Firefox
and Ladybird
([WebDriver BiDi page](https://antithesishq.github.io/bombadil/browser/4.4-running-with-webdriver-bidi.html)),
and its full manual has no match for `Safari`, `WebKit` or `safaridriver`
([plain-text export](https://antithesishq.github.io/bombadil/browser/bombadil-manual.txt)) **[verified]**.

- [BMB-R2-01 Check Bombadil's Safari support and plan its tests where they fit](tasks/BMB-R2-01-bombadil-safari-check-and-test-plan.md)
- [BMB-R5-01 Check Bombadil's Safari support again and plan its R5 tests](tasks/BMB-R5-01-bombadil-safari-recheck-and-test-plan.md) (R5)

### ENG. Modular Rust core, pluggable backend adapters, single-ownership tokenizer and build configurator (R2 Free; CUDA in R6)

**[user requirement, 2026-12-18 UTC]** Evolves `github.com/bajor/unpolar-inference`
in R2 into a shared Rust core with compile-time-selectable pluggable backend
adapters (existing kernels only, none of the project's own), an independent selectable tokenizer
enforcing Single Vocab Ownership and 3-tier deterministic verification
(`TOK-02`), and a declarative build configurator (`BUILD-01`), gated by a
physical `floor-ipad` Safari handler memory spike
([ADR-0074](../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md),
[research 2026-12-18](../research/2026-12-18-r2-modular-rust-engine-and-configurator.md)).
**[user requirement, 2026-12-18 UTC]** The core is the project's own engine
on existing kernels and the focus of the evaluation: it links ggml's backends, not
llama.cpp's model layer, the project writes no kernel, and ENG-05 removes
llama.cpp and `BasalRuntime` in R2, before the mid-2027 milestone
([ADR-0075](../adr/0075-r2-rust-engine.md)).

- [ENG-01 Physical iOS Safari Extension memory spike for Rust `staticlib` and Single Vocab Ownership](tasks/ENG-01-ios-rust-staticlib-and-tokenizer-memory-spike.md) **(owner gate)**
- [ENG-02 Shared Rust core workspace, declarative build configurator and `BUILD-01` checks](tasks/ENG-02-rust-core-and-declarative-build-configurator.md)
- [ENG-02a Pragmatic Rust type-level design and typestates in `unpolar-core` and `unpolar-admission`](tasks/ENG-02a-rust-type-level-design-and-typestates.md)
- [ENG-03 Independent selectable Rust tokenizer (`tok-bpe-bytelevel` in R2), Single Vocab Ownership and 3-tier deterministic checks (`TOK-02`)](tasks/ENG-03-independent-tokenizer-and-deterministic-checks.md)
- [ENG-04 GGUF v3 `mmap` loader, `unpolar-ggml-runtime`, Apple backend adapters, threadpool/QoS, and Linux portability check](tasks/ENG-04-pluggable-backend-adapters-apple-and-cuda.md)
- [ENG-04b Qwen3.5 hybrid forward graph, 2-slot GDN+KV state layout, sliced `lm_head`, `GraphProvider`, `DebugTap`, `TelemetrySink`, and raw-logit parity](tasks/ENG-04b-qwen35-hybrid-graph-and-sliced-lm-head.md)
- [ENG-04c Layer-by-layer `DebugTap` tensor parity verification before R2 engine switchover](tasks/ENG-04c-debug-tap-layer-by-layer-parity-verification.md)
- [ENG-CLI-01 Dev CLI (`unpolar-dev`): toolchain `doctor`, synthetic `gen-fixture`, zero-weight `inspect-gguf`, and Static Arena `plan-arena`](tasks/ENG-CLI-01-dev-cli-doctor-fixtures-gguf-and-arena-planner.md)
- [ENG-CLI-02 Dev CLI (`unpolar-dev`): `.uvocab` v1 inspector, interactive tokenizer tracer / HF-diff, and EN+PL `prompt-fit` debugger](tasks/ENG-CLI-02-dev-cli-uvocab-tokenizer-tracer-and-prompt-fit.md)
- [ENG-CLI-03 Dev CLI (`unpolar-dev`): `ggml` graph & placement inspector (`inspect-graph`), pure-Rust `eval`, 7-phase `profile`, and standalone `debug-tap-diff`](tasks/ENG-CLI-03-dev-cli-graph-inspector-eval-profiler-and-debug-tap-diff.md)
- [ENG-05 Replace llama.cpp with the project's own Rust engine on existing kernels](tasks/ENG-05-replace-llama-cpp-with-the-rust-engine.md) **(owner gate)**
- [ENG-05b Product cutover in `unpolar`: MAJOR `DecisionKit` bump, `BasalRuntime` removal, macOS XPC & `.uvocab` v1 provisioning](tasks/ENG-05b-unpolar-rust-engine-cutover-and-uvocab.md) **(owner gate)**
- [ENG-06 An R2 release cannot hold llama.cpp (REL-01 fixture)](tasks/ENG-06-r2-release-holds-no-llama-cpp.md)
- [ENG-R6-01 Full `windows-cuda` and `linux-cuda` engine builds and CI CUDA runners (R6)](tasks/ENG-R6-01-windows-and-linux-cuda-full-builds.md) (R6)

### FV. Static Arena, calibrated TCB accounting (`TCB-01`), and pragmatic formal verification (`FORM-01`, `FORM-02`; R2 engine, R5 product)

**[user requirement, 2026-12-21 UTC]** Adds deterministic Static Arena
execution (`verify_plan`, `BoundedArenaBackend`, stable TLS `TrackingSystemAlloc`
`0 B` Rust heap alloc during `eval_item`, plus backend-aware `libmalloc` guard),
calibrated TCB residual validation (`formal/hardware-tcb.yaml`, blocking gate
`TCB-01`), `Kani` + `Miri` + split `ASan`/`UBSan`/`TSan` + `cargo-fuzz` safety
verification (`FORM-02`), 3-model TLA+ state-machine checking via `/statechart`
(`FORM-01`), and anti-drift verification skills
([ADR-0080](../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md),
[ADR-0085](../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)).

- [FV-01 Pin formal verification skills, `formal/hardware-tcb.yaml` schema, and `FORM-02` CI wiring](tasks/FV-01-formal-verification-adr-tcb-schema-and-skills.md) (R2)
- [FV-02 Static Arena `verify_plan`, `unpolar-arena`, `TrackingSystemAlloc` (`0 B` hot path), and `FORM-02` Kani/Miri for FFI and Arena](tasks/FV-02-static-arena-verify-plan-zero-alloc-and-ffi-kani.md) (R2)
- [FV-03 `.uvocab` v1 `Kani`/`Miri`/`cargo-fuzz`, `EngineSessionIsolation.tla`, blocking `TCB-01`, and `verify-engine-formal` skill](tasks/FV-03-uvocab-kani-fuzz-dti-tla-tcb01-and-engine-skill.md) (R2)
- [CLASS-R2-01 Formal same-model engine classification parity gate (`CLASS-01`) and `verify-engine-classification` skill for R2 and R3](tasks/CLASS-R2-01-formal-engine-classification-parity-skill-and-gate.md) (R2)
- [FV-04 Product TLA+ state machines (`ByomJetsamProbe`, `ModelActivationRollback`) and `verify-product-formal` skill](tasks/FV-04-product-tla-jetsam-probe-activation-sync-and-skill.md) (R5)

### OPT-R2. Post-cutover R2 optimization and final R2 run (R2 Free)

Post-cutover optimization and final R2 evidence cards tracked in
[docs/optimization-delivery/README.md](../optimization-delivery/README.md) and
scheduled into the R2 delivery sequence (`next_ticket.py --release R2` and
`linear_plan.py`):

- [O12a ARM ISA (`O06`), `ggml-blas` `25.6 MiB` scratch elimination (`O07`), and conditional `n_ubatch` reinvestment (`O10`) on the Rust engine](../optimization-delivery/tasks/O12a-arm-isa-and-blas-scratch-elimination.md) (`depends_on: [ENG-05, OPT-GUARD-R2-01]`)
- [O12b Data-driven `BucketedGraphCacheProvider` on `ENG-04b`'s `GraphProvider` seam](../optimization-delivery/tasks/O12b-bucketed-graph-cache-provider.md) (`depends_on: [ENG-05, OPT-GUARD-R2-01]`)
- [O12c 37-token static system prefix reuse (`SystemPrefix3Slot`) on `macos-decision` only](../optimization-delivery/tasks/O12c-macos-system-prefix-3slot.md) (`depends_on: [ENG-05, OPT-GUARD-R2-01]`)
- [O12d Rust cold-start warmup and bounded prefetch (`unpolar_engine_warmup` / `madvise`, `O13` carryover)](../optimization-delivery/tasks/O12d-rust-cold-start-warmup-and-prefetch.md) (`depends_on: [ENG-05, OPT-GUARD-R2-01]`)
- [O12 Post-cutover R2 optimization integration and `DecisionKit` handoff above `ENG-04`/`ENG-04b`](../optimization-delivery/tasks/O12-branch-work.md) (`depends_on: [ENG-05, OPT-GUARD-R2-01, O12a, O12b, O12c, O12d]`, `O09`..`O11`/`O13` optional)
- [O14 User view: arrival rate, latency budget, energy, and the Mac](../optimization-delivery/tasks/O14-user-view.md) (`depends_on: [078c, ENG-05b, O12]`)
- [O15 Final R2 `PERF-13` run against `B0-R1-065a` and benchmark evidence](../optimization-delivery/tasks/O15-final-run.md) (`depends_on: [O14]`)

### REL-R2. R2 release sign-off and closure (R2 Free)

Formal exit gate closing R2 (`ENG-05b` + `O15`) before the mid-2027 milestone,
confirming the distribution channel (TestFlight beta vs App Store per
[ADR-0069](../adr/0069-r1-testflight-beta-and-website-invitations.md)), green
exit gates (including `MOD-01`), frozen R2 device baseline, and unlocking R3.

- [REL-R2-01 R2 release sign-off, distribution channel and cutover closure](tasks/REL-R2-01-r2-release-signoff-and-cutover-closure.md) **(owner gate)**

### R3. Apple-first systematic engine optimization from `open-source-inference-engines` (R3 Free — Catalog gate first)

**[user requirement, 2026-12-27 UTC; swapped to R3 Apple-first by [ADR-0095](../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md); [ADR-0091](../adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md), [ADR-0094](../adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md), [section 38](../38-r4-engine-optimization.md)]**
Dedicates Release **R3** exclusively to systematic, measurement-driven
optimization of `github.com/bajor/unpolar-inference` based on the techniques
curated in `github.com/bajor/open-source-inference-engines` (`analyses/unpolar.toml`,
gates `OPT-01`, `OPT-GUARD-01`, `DEV-REACH-01`): developed and screened in
parallel on `linux-opt-host` (`execution_host: linux-opt-host`) and
authoritatively verified and shipped **only on Apple Mac (`floor-mac`) and iPad
(`floor-mobile` `iPad Air M3`)** (`execution_host: floor-mac`; zero Windows or
Android variants tested in R3 while preserving `MOD-01` and
`x86_64-unknown-linux-gnu` hygiene; producing measured Apple optimization
evidence for the performance report). 100% Free & Open Source (Apache-2.0); zero R4
multi-platform Chrome/Firefox/Android packaging, zero BYOM, Core ML ANE,
imported sites, training, collection, or paid features.

- [R3-00a Linux multi-track optimization supervisor (`next-ticket-r3`) and host provisioning on Ryzen 5 2600X / RTX 2060 server](tasks/R3-00a-r3-linux-multitrack-supervisor-and-host-provisioning.md) (`linux-opt-host`)
- [R3-00b Pre-triage and parallel completion of all relevant remaining `open-source-inference-engines` analyses (`N = 4` tracks on Linux)](tasks/R3-00b-r3-osie-pre-triage-and-parallel-analysis-completion.md) (`linux-opt-host`)
- [R3-01 R3 Apple-first engine optimization catalog freeze, post-R2 profiling, future cross-platform compatibility rules, and `OPT-01` prioritization gate](tasks/R3-01-r3-engine-optimization-catalog-and-profiling-gate.md) **(HARD R3 BLOCKER, owner gate, `floor-mac`)**
- [R3-02 CPU quantized GEMM, panel dequantization, runtime ISA dispatch, and packed weight cache studies (Linux screening -> Apple Mac/iPad promotion)](tasks/R3-02-r3-cpu-quantized-gemm-panel-dequant-and-isa-dispatch.md) (`linux-opt-host`)
- [R3-03 18-layer Gated DeltaNet CPU prefill, streaming `conv1d`, operator fusions, and tiled CPU FlashAttention (Linux screening -> Apple Mac/iPad promotion)](tasks/R3-03-r3-gated-deltanet-prefill-and-cpu-operator-fusions.md) (`linux-opt-host`)
- [R3-04 Memory footprint, zero-init elimination, tight logit bounds, and drift-bounded KV/GDN state compression (iOS `078p` primary + portable `Page16K`/`Page4K` arena)](tasks/R3-04-r3-memory-footprint-zero-init-kv-and-state-compression.md) (`linux-opt-host`)
- [R3-05 P-core threadpool scheduling, 37-token system prefix reuse, and cold-start prefetch/warmup (Apple primary + portable OS hooks)](tasks/R3-05-r3-threadpool-pcore-prefix-reuse-and-cold-start-prefetch.md) (`linux-opt-host`)
- [R3-06 macOS Apple Metal backend optimizations: GDN fusions, command-buffer pipelining, and startup shader cache](tasks/R3-06-r3-macos-metal-gdn-fusions-and-command-pipelining.md) (`floor-mac`)
- [R3-07b Authoritative Apple (`Mac` + `iPad`) physical `PERF-13` promotion (`opt/linux-frontier -> main`), bisect guard, and 3-repo documentation closure](tasks/R3-07b-r3-apple-perf13-frontier-promotion-and-three-repo-docs.md) **(owner gate, `floor-mac` + `floor-mobile`)**
- [R3-08 R3 Apple-first engine optimization release sign-off (`Mac` + `iPad`), `unpolar-performance` publication (performance report), and R4 unlock](tasks/R3-08-r3-engine-optimization-release-signoff-and-r4-unlock.md) **(owner gate, `floor-mac` + `floor-mobile`)**

### R4. Chrome & Firefox (desktop + Android) cross-platform limits, native builds, and Vulkan/Android optimization (R4 Free — Limits gate first)

**[user requirement, 2026-12-26 UTC; amended 2026-12-27 UTC by [ADR-0093](../adr/0093-r3-add-firefox-desktop-and-android-companion.md) and swapped to R4 by [ADR-0095](../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md); [ADR-0089](../adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md), [section 37](../37-cross-platform-and-browser-limits.md)]**
Inherits R3's optimized Rust engine to measure limits, build native versions
for desktop Google Chrome (`Windows 11 x64`, `macOS Apple Silicon`, `Linux
x86_64` `.deb`/`.rpm` only) and Firefox across every platform where Firefox
supports extensions (`Windows 11 x64`, `macOS Apple Silicon`, `Linux x86_64`
with `R4-01`-measured Snap/Flatpak portal support, and `Android arm64`
companion app + authenticated `127.0.0.1` loopback), alongside R1–R3
`iOS/iPadOS × Safari` and `macOS × Safari` (`Android × Chrome`, `iOS/iPadOS ×
Firefox`, `Edge`, `Windows 10`, and Flatpak/Snap Linux Chrome excluded), and
executes the Windows/Linux Vulkan (`coopmat`) + Android `arm64` CPU
optimization pass (`R4-05`), closing in `R4-08` (unlocking R5). An owner
deferral of Android in `R4-01` removes `"R4-06"` from `R4-05`'s `depends_on`
and `"R4-07"` from `R4-08`'s `depends_on` and keeps `R4-06`/`R4-07` `Deferred`
outside R4 closure (never falsely marked `Done`), so it never blocks desktop
shipping or R5 unlock. 100% Free & Open Source (Apache-2.0); zero BYOM,
imported sites, training, collection, or paid features.

- [R4-01 Desktop Chrome & Firefox (`Windows`, `Linux`, `macOS`) and Firefox for Android (`arm64`) limits study, hardware floors, and R4 build matrix gate](tasks/R4-01-r4-cross-platform-browser-limits-and-hardware-floor-study.md) **(HARD R4 BLOCKER, owner gate)**
- [R4-02 Native Rust engine builds, backend adapters, and `PERF-13` baselines for Windows 11 and Linux (inheriting R3 optimized engine)](tasks/R4-02-r4-windows-linux-native-engine-builds.md)
- [R4-03 Desktop Chrome and Firefox MV3 WebExtensions, Rust Native Messaging host (`unpolar-host`), and `PLAT-01` gate](tasks/R4-03-r4-chrome-mv3-extension-and-native-messaging-host.md)
- [R4-04 Windows 11, Linux, and macOS Chrome & Firefox desktop builds, installers, and E2E qualification](tasks/R4-04-r4-windows-linux-macos-desktop-builds-and-e2e.md)
- [R4-06 Android `arm64` Rust engine profile (`android-decision`), 16 KiB page alignment, and `floor-android` `PERF-13` baseline](tasks/R4-06-r4-android-arm64-engine-profile.md)
- [R4-05 Windows 11 & Linux Vulkan backend optimizations (`coopmat`, pipeline cache) and Android `arm64` CPU optimization pass](tasks/R4-05-r4-windows-linux-vulkan-and-android-arm64-optimizations.md)
- [R4-07 Android companion app, authenticated `127.0.0.1` loopback transport, Firefox for Android MV3 extension, and `floor-android` E2E](tasks/R4-07-r4-android-companion-app-and-firefox-extension.md)
- [R4-08 R4 Chrome & Firefox release sign-off, store & app distribution (CWS, AMO, desktop, Android), limits publication, and R5 unlock](tasks/R4-08-r4-release-signoff-multi-platform-closure-and-r5-unlock.md) **(owner gate)**

### BYOM. Custom non-basal model verification and import (R5 Free — Blocker first)

**[user requirement, 2026-12-11 UTC; scoped to R5 by ADR-0084]** Turns `unpolar` into a tool where any
user can plug in any custom model (not only `basal`) on iOS/iPadOS and macOS,
strictly provided it passes the device, memory, file-size, context, latency,
safety and decision-contract criteria of
[section 36](../36-custom-model-verification-and-import.md)
([ADR-0071](../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).
`BYOM-01` is a **hard pre-implementation blocker for R5** (R2 engine-first
work does not wait for `BYOM-01`).

- [BYOM-01 Complete and approve the custom-model verification and import architecture](tasks/BYOM-01-custom-model-verification-architecture.md) **(HARD R5 BLOCKER)**
- [BYOM-02 Generalized non-basal decision contract, static validator and `decisions qualify` CLI](tasks/BYOM-02-generalized-decision-contract-and-cli.md)
- [BYOM-03 Isolated crash-safe on-device qualification probe](tasks/BYOM-03-on-device-qualification-probe.md)
- [BYOM-04 Custom model import UX, provenance disclosure, filter fit check and atomic rollback](tasks/BYOM-04-custom-model-import-ui-and-rollback.md) (builds on [077](../r1-delivery/tasks/077-model-import-and-rollback.md))
- [BYOM-05 Floor-device qualification of reference non-basal custom models and negative suites](tasks/BYOM-05-qualify-reference-non-basal-models.md)
- [BYOM-06 Dense-only admission: refuse mixture-of-experts (MoE) models](tasks/BYOM-06-dense-only-admission.md)
- [BYOM-07 Models UI: "Copy AI instructions to create your own model" button and URL freshness check (`URL-01`)](tasks/BYOM-07-models-ui-copy-ai-instructions-and-url-check.md)

### DTI. Deterministic free inference

**Withdrawn, 2026-12-24 ([ADR-0083](../adr/0083-withdraw-deterministic-inference.md)).**
Cards `DTI-01`..`DTI-03` are withdrawn; this heading stays only so historical
anchors resolve.

### ANE. Core ML / ANE (`MLState`) fallback backend (R5 Free)

**[design choice, Deferred to R5 ([ADR-0084](../adr/0084-r2-engine-first-type-design-and-hardening.md))]** Pluggable Core ML / ANE
(`MLState`) fallback engine behind `DecisionEngine` / `InferencePort`
([ADR-0072](../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)).
Adds no R1 or R2 gate and keeps `InferencePort` unchanged.

- [ANE-01 Core ML / ANE (`MLState`) fallback backend behind `DecisionEngine`](tasks/ANE-01-coreml-ane-mlstate-backend.md)

### Withdrawn tracks

Track COL (`COL-01`..`COL-03`) and card `P2-01` are withdrawn ([ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)), track DTI (`DTI-01`..`DTI-03`) is withdrawn ([ADR-0083](../adr/0083-withdraw-deterministic-inference.md)), and `SITE-R5-01` is withdrawn (folded into R1 card [081](../r1-delivery/tasks/081-site-import-and-list.md) by [ADR-0098](../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)); their files keep the earlier design as a record.

### L0. One run, end to end (R6)

- [L0-01 Name RunPod and Hugging Face in the corpus processing record](tasks/L0-01-corpus-processing-record.md)
- [L0-02 Scrub the Civil Comments corpus on the Mac](tasks/L0-02-scrub-civil-comments.md)
- [L0-03 Study items from the scrubbed corpus](tasks/L0-03-study-pairs.md)
- [L0-04 Run the framework on a RunPod pod](tasks/L0-04-runpod-runner.md)
- [L0-05 Train, export and calibrate the Mac model](tasks/L0-05-train-command.md)
- [L0-06 Qualify training on a pod against the Mac](tasks/L0-06-cuda-qualification.md)
- [L0-07 Answers and point statistics](tasks/L0-07-answers-and-point-statistics.md)
- [L0-08 Run ledger and run publication](tasks/L0-08-ledger-and-run-publication.md)
- [L0-09 Run the first loop end to end](tasks/L0-09-first-loop.md)

### L1. Many runs, compared (R6)

- [L1-01 Sweep many runs within one budget](tasks/L1-01-sweeps-within-a-budget.md)
- [L1-02 The full measurement function](tasks/L1-02-full-measurement-function.md)
- [L1-03 Compare runs with each other](tasks/L1-03-compare-runs.md)
- [L1-04 Run the constants study](tasks/L1-04-constants-study.md)
- [L1-05 Choose on a selection split, confirm on the test pool once](tasks/L1-05-selection-split.md)

### D. Public models on Hugging Face (R6)

- [D-01 Publish every bundled model on Hugging Face](tasks/D-01-publish-bundled-models.md)
- [D-02 Link the public models from the release and the website](tasks/D-02-link-public-models.md)
- [D-03 Models UI (R6): extend AI instructions prompt with open model training framework URLs (`URL-01`)](tasks/D-03-models-ui-r6-training-ai-instructions.md)

### R7. Opt-in local pair collection, AI attribution and generalization guard (R7 Free)

**[user requirement, 2026-12-26 UTC; [ADR-0087](../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)]**
Opens Release **R7** strictly after R6 (100% free, Apache-2.0, zero paid
features, zero developer collection, zero iCloud sync, zero in-app training
`REL-01`), gated by owner design card `R7-01`:

- [R7-01 R7 design gate: local pair schema, cap `N`, readiness threshold `M_min`, attribution and generalization contract](tasks/R7-01-r7-local-collection-attribution-and-generalization-design.md) **(HARD R7 BLOCKER, owner gate)**
- [R7-02 R7 opt-in toggle, subtle post-marking icon, random previous OK-post pairing, and active filter snapshot](tasks/R7-02-r7-opt-in-dislike-icon-random-pair-and-filter-snapshot.md)
- [R7-03 R7 bounded local pair store (`N` pairs), Data Collection UI, progress counter, and fine-tuning readiness indicator](tasks/R7-03-r7-local-pair-store-data-ui-counter-and-readiness-indicator.md)
- [R7-04 R7 Data Collection UI: user-only local self-export and "Copy AI instructions" button (`URL-01`)](tasks/R7-04-r7-user-self-export-and-data-ui-copy-ai-instructions.md)
- [R7-05 R7 strictly local (off-app) AI pair-to-question labeling pipeline (`ATTR-01`)](tasks/R7-05-r7-ai-pair-to-question-attribution-pipeline.md)
- [R7-06 R7 fine-tuning generalization and anti-forgetting guard (`MEAS-04`)](tasks/R7-06-r7-fine-tuning-generalization-and-anti-forgetting-guard.md)
- [R7-07 R7 end-to-end strictly local (off-app) personal fine-tuning workflow, qualification, and offline import guide](tasks/R7-07-r7-end-to-end-user-finetuning-workflow-and-qualification.md)

### R8. Security-first optional one-time paid automated personalized training (R8 — sketch)

**[user requirement, 2026-12-26 UTC; security analysis track added 2026-12-31 UTC; Sketch / Deferred to R8; [ADR-0088](../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)]**
Opens sketch Release **R8** strictly after R7, amending `ADR-0081`'s blanket
paid-feature ban exclusively to offer an optional **one-time pay-per-run**
(never a subscription) convenience automation of the exact same public R7
export + personalized fine-tuning workflow (`PAID-01`, `EPH-01`). Because R8 is
the sole optional release where sensitive GDPR Art. 9 user data is transmitted
to developer-operated servers (R1–R7 keep zero developer collection, zero
automatic upload, and zero external developer/cloud pipeline processing of app
user data or personal exports), its security track (`R8-SEC-01`..`R8-SEC-07`)
is the crux of R8:
five open-ended security analyses (`R8-SEC-01`..`R8-SEC-05`) author concrete
follow-up implementation tickets (`R8-SEC-IMPL-*`), materialized and wired into
the R8 DAG by owner gate `R8-SEC-06` before `R8-01` locks pricing/schemas/DPIA,
and verified adversarially in `R8-SEC-07` before `R8-05` ships (all core and
R1–R7 DIY capabilities remain permanently free and open source):

- [R8-SEC-01 Security analysis: end-to-end threat model, trust boundaries, payment-to-data unlinkability, and scrub placement (`EPH-01`)](tasks/R8-SEC-01-r8-security-threat-model-and-payment-data-unlinkability.md) *(spawns `R8-SEC-IMPL-*` drafts)*
- [R8-SEC-02 Security analysis: end-to-end cryptographic ingress, attestation-bound encryption, and encrypted personalized-model delivery (`EPH-01`)](tasks/R8-SEC-02-r8-security-e2e-cryptographic-ingress-and-model-delivery.md) *(spawns `R8-SEC-IMPL-*` drafts)*
- [R8-SEC-03 Security analysis: confidential compute, single-tenant worker isolation, reproducible builds, and operator exclusion (`EPH-01`)](tasks/R8-SEC-03-r8-security-confidential-compute-isolation-and-operator-exclusion.md) *(spawns `R8-SEC-IMPL-*` drafts)*
- [R8-SEC-04 Security analysis: zero-retention lifecycle, cryptographic erasure, volatile execution, and forensic non-recoverability (`EPH-01`)](tasks/R8-SEC-04-r8-security-zero-retention-cryptographic-erasure-and-forensics.md) *(spawns `R8-SEC-IMPL-*` drafts)*
- [R8-SEC-05 Security analysis: adversarial ML, malicious-input hardening, supply-chain integrity, and payment/compute abuse defense (`EPH-01`, `PAID-01`)](tasks/R8-SEC-05-r8-security-adversarial-ml-input-hardening-and-abuse-defense.md) *(spawns `R8-SEC-IMPL-*` drafts)*
- [R8-SEC-06 Security synthesis, owner architecture lock, and follow-up implementation backlog expansion (`EPH-01`)](tasks/R8-SEC-06-r8-security-synthesis-and-implementation-backlog-expansion.md) **(HARD R8 SECURITY GATE, owner gate — materializes `R8-SEC-IMPL-*` cards)**
- [R8-01 R8 design gate: one-time pricing, payment rail, ephemeral service architecture, and legal/privacy clearance](tasks/R8-01-r8-design-gate-payment-rail-privacy-and-ephemeral-service.md) **(HARD R8 BLOCKER, owner gate)**
- [R8-02 R8 reproducible headless container & parity contract for the public R7 fine-tuning pipeline (`PAID-01`)](tasks/R8-02-r8-headless-containerized-r7-pipeline-parity.md)
- [R8-03 R8 ephemeral managed training automation service, one-time payment verification, and zero-retention purge (`PAID-01`, `EPH-01`)](tasks/R8-03-r8-ephemeral-managed-training-orchestrator-and-purge.md)
- [R8-04 R8 in-app one-time checkout, per-run consented upload, job status, and local model import (`PAID-01`, `EPH-01`, `FREE-01`)](tasks/R8-04-r8-app-one-time-checkout-consented-upload-and-delivery.md)
- *(Open slot — populated by `R8-SEC-06`)* Concrete `R8-SEC-IMPL-*` security implementation & verification cards derived from `R8-SEC-01`..`R8-SEC-05`
- [R8-SEC-07 Security implementation closure, adversarial red-team, attestation, and forensic zero-retention audit (`EPH-01`, `SEC-01`)](tasks/R8-SEC-07-r8-security-implementation-verification-red-team-and-purge-audit.md) **(HARD R8 PRE-RELEASE SECURITY GATE, owner gate)**
- [R8-05 R8 end-to-end parity, zero-retention purge audit, legal sign-off, and release qualification (`PAID-01`, `EPH-01`, `LEGAL-01`, `APP-01`)](tasks/R8-05-r8-end-to-end-parity-privacy-and-release-qualification.md) **(owner gate)**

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
- **L5.** Runs started by a new starting-model / toolchain-lock revision or a
  changed constant ([ADR-0090](../adr/0090-decouple-from-basal-from-r2-onward.md)),
  the model-artifact pipeline started by a project release, and budget alerts
  read from the ledger.

<a id="r2-r3-and-r4-completion"></a>

## R2, R3, R4, R5, R6, R7 and R8 completion

Use the authoritative [R2–R8 scope](../25-roadmap.md#254-releases-after-bootstrap)
and its [applicable gates](../20-enforcement.md#203-gate-catalog), not a
second definition here. A closed loop is not a released R3–R8 build. Missing
hardware, an unapproved budget, an open owner decision or an unavailable
mandatory check leaves the affected card blocked.
