---
type: Architecture View
status: Proposed
---
# 1. Executive summary

**[design choice]** unpolar is a reversible, user-controlled filter for
polarizing, radicalizing, propagandistic and manipulative content in Safari on
iPhone, iPad and Mac. The user defines what to reduce; the authors impose no
universal censor. Inference runs on the device. R1 is inference only
([ADR-0055](adr/0055-inference-only.md)); R2 ships the
project's own modular Rust engine before the mid-2027 milestone
([ADR-0075](adr/0075-r2-rust-engine.md),
[ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)); R3
dedicates an entire Apple-first release to catalog-driven engine optimization
from `github.com/bajor/open-source-inference-engines` (developed/screened on
Linux, verified and shipped on Apple Mac + iPad only, zero Windows/Android
variants in R3, giving measured optimization material for the performance report, gated by
`R3-01`, [ADR-0091](adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md),
[ADR-0094](adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md),
[ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md),
[section 38](38-r4-engine-optimization.md)); R4 inherits that optimized engine
to research limits, build native versions for desktop Google Chrome (`Windows
11 x64`, `macOS Apple Silicon`, `Linux x86_64`) and Firefox across every
platform where Firefox supports extensions (`Windows 11 x64`, `macOS Apple
Silicon`, `Linux x86_64`, and `Android arm64` companion app; alongside R1–R3
`iOS/iPadOS × Safari` and `macOS × Safari`; `Android × Chrome`, `iOS/iPadOS ×
Firefox`, `Edge`, `Windows 10`, and Flatpak/Snap Linux Chrome are excluded,
gated by `R4-01` with non-blocking Android deferral,
[ADR-0089](adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md),
[ADR-0093](adr/0093-r3-add-firefox-desktop-and-android-companion.md),
[section 37](37-cross-platform-and-browser-limits.md)), and run the Windows/
Linux Vulkan + Android `arm64` CPU optimization pass (`R4-05`); R5 adds
custom dense non-basal/basal model import gated by hard design blocker
`BYOM-01` and Core ML ANE (imported site documents shipped in R1 per
[ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)); R6 adds full CUDA engine
builds and the project's open tuning of models on public datasets in
`github.com/bajor/unpolar-post-training`; R7 adds opt-in (`OFF` by default)
local-only user pair collection, user self-export, strictly local off-app AI
pair-to-question labeling (`ATTR-01`), and local personal fine-tuning guarded
by a local multi-domain generalization & teacher verification check (`MEAS-04`,
zero external LLM APIs and zero pipeline uploads)
([ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md));
and R8 sketches an optional **one-time paid** (never subscription) automation
of the exact same R7 personalized training pipeline
([ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)).
The core app and all R1–R7 capabilities remain permanently free and open
source (Apache-2.0), and no release has subscriptions, background developer
data collection/telemetry, iCloud sync, or in-app training
([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
[ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)).

**[user requirement, 2026-12-17]** R1 ships first. R2 delivers the project's own engine, understood and optimized under the device
limits and steered by measurement
([ADR-0075](adr/0075-r2-rust-engine.md)).
**[user requirement, 2026-12-06; amended 2026-12-21, 2026-12-24 and 2026-12-26]** R1 is
inference only ([ADR-0055](adr/0055-inference-only.md)); R2
ships the project's own Rust engine after R1 and before the mid-2027 milestone
([ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md));
Apple-first catalog-driven engine optimization (developed/screened on Linux,
verified on Mac + iPad only, gated by `R3-01`, [ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md))
ships in R3; desktop Chrome and Firefox (desktop & Android) cross-platform
limits research, native builds (`Windows 11 x64`, `macOS Apple Silicon`, `Linux
x86_64` × Chrome/Firefox, plus `Android arm64 × Firefox` companion app;
excluding `Android × Chrome`, `iOS/iPadOS × Firefox`, `Edge`, `Windows 10`, and
Flatpak/Snap Linux Chrome, gated by `R4-01`), and Windows/Linux Vulkan +
Android `arm64` CPU optimization (`R4-05`) ship in R4
([ADR-0089](adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md),
[ADR-0093](adr/0093-r3-add-firefox-desktop-and-android-companion.md),
[ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md));
Core ML ANE and custom dense model import (gated by `BYOM-01`)
wait for R5; full CUDA builds and open model tuning in
`github.com/bajor/unpolar-post-training` wait for R6
([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
[ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)); opt-in
local-only user pair collection, self-export, strictly local off-app AI
pair-to-question labeling, and local personal fine-tuning with local-model
evaluation & generalization guard (zero external APIs and zero pipeline uploads) wait for R7
([ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md));
optional one-time paid automation of that same R7 personalized training
workflow is sketched for R8
([ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md));
and the [optimization program](34-inference-optimization.md) follows R1.

All production code will be written by coding agents. Humans approve
requirements and decisions and review evidence. The architecture therefore puts
correctness in mechanisms that fail on their own: compilers in strict modes,
linters, tests, a module registry, and CI gates that the agent cannot weaken
without a human unblocking the build.

## Core principles

1. **The user writes the filters.** Each filter is a question for the model,
   the answers that hide an item and a threshold; content stays revealable
   ([section 2.0](02-product-business-architecture.md#20-product-intent-and-user-control)).
2. **Local and private.** No background browsing data leaves the device in any
   release; in R1–R6 the app stores none beyond the decision cache, in R7 only
   explicit user opt-in stores local pairs visible/exportable solely by the
   user, and in R8 only an explicit user-purchased, per-run-consented run
   transmits an R7 export bundle for ephemeral zero-retention training
   ([section 31](31-privacy-consent-and-legal-notices.md)).
3. **Performance is correctness.** Hard memory and size caps per platform,
   checked from pre-commit to the device lab and enforced again at runtime
   ([section 29](29-device-performance.md)).
4. **Mechanical enforcement.** Every rule has a gate that agents cannot weaken
   without a human unblock ([section 20](20-enforcement.md)).
5. **Few features, rock solid.** A release adds capability only after the
   previous one passes its gates.

## Decisions

| Decision | Result | Where |
|---|---|---|
| Repository structure | One product monorepo `github.com/bajor/unpolar`; the live architecture orchestrator `github.com/bajor/unpolar-architecture` (pinned by `architecture.lock.json`, [ADR-0067](adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)); the decision engine and the model import contract in `github.com/bajor/unpolar-inference` (pinned by tag with public HTTPS assets in `github.com/bajor/unpolar-inference`); the bundled R1 site plugins (`x` and `instagram`) plus the R1 `format: 1` site-document contract, `documents/`, and `site-document-engine` ([ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md); YouTube remains unscheduled) in `github.com/bajor/unpolar-sites` (published via `github.com/bajor/unpolar-sites` and pinned in `pnpm-lock.yaml`, [ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md)); the post-training and training repository `github.com/bajor/unpolar-post-training` (weight-preserving BF16 vocab trim + Q4 quantization in late R1 per [ADR-0077](adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md); open model tuning in R6); generic skills and CI checks pinned from two shared GitHub repositories, and an open page of the limits and the performance reports at `github.com/bajor/unpolar-performance` (PERF-12) | [5](05-monorepo.md), [ADR-0019](adr/0019-product-monorepo.md), [ADR-0036](adr/0036-separate-training-repository.md), [ADR-0037](adr/0037-inference-repository.md), [ADR-0038](adr/0038-site-plugins-repository.md), [ADR-0064](adr/0064-architecture-review-hardening.md), [ADR-0067](adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md), [ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md), [ADR-0077](adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md) |
| Impact analysis | The `modules.yaml` registry drives `make impact`, git hooks and the GitHub Actions `plan` job | [5.5](05-monorepo.md#55-affected-closure), [24](24-github-actions-automation.md) |
| Threat model | Agents are careless, not malicious: standard gates plus protected paths that a human unblocks | [20](20-enforcement.md), [ADR-0020](adr/0020-careless-agent-threat-model.md) |
| Local and CI parity | The same `make` targets run in harness hooks, pre-commit, pre-push and GitHub Actions | [20.2](20-enforcement.md#202-layers) |
| Code style | Feature colocation; pure immutable domain in Swift; thin TypeScript adapters; no inline lint/type suppressions (`LINT-01`, [ADR-0064](adr/0064-architecture-review-hardening.md)) | [4](04-component-architecture.md), [27](27-functional-core-verification.md) |
| Performance | Hard caps, a memory ledger, deterministic work counts, host and device benchmarks, a runtime governor | [29](29-device-performance.md), [ADR-0024](adr/0024-performance-as-correctness.md) |
| Devices | Restricted only by Apple distribution settings (TestFlight in R1, App Store post-R1; [ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md)), to Apple silicon Macs and gaming-tier iPhones and iPads; no in-app device check. Required physical floor devices ([ADR-0065](adr/0065-single-mobile-floor-device.md)): one mobile floor (`floor-mobile`, defaulting to `iPad Air M3`, or `iPhone Air`) plus `floor-mac` (`MacBook Air M4`) | [29.5](29-device-performance.md#295-device-coverage), [ADR-0026](adr/0026-app-store-device-restriction.md), [ADR-0065](adr/0065-single-mobile-floor-device.md), [ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md) |
| Models and engine | R1 runs only basal models (`basal-omni-pico` on macOS, `pico-t` on iOS/iPadOS, chosen again by the owner on 2026-11-26) using basal's prompt-format-2 contract in a Swift runtime over `llama.cpp` (`DecisionKit` in `github.com/bajor/unpolar-inference`, behind `DecisionEngine`). R2 replaces `llama.cpp` with the project's own modular Rust/`ggml` engine (Static Arena, `.uvocab` v1 tokenizer, pluggable Apple CPU/Metal backends; [ADR-0074](adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md), [ADR-0075](adr/0075-r2-rust-engine.md), [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md), [ADR-0085](adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)). R5 extends the engine with custom dense non-basal/basal BYOM (gated by `BYOM-01`, [section 36](36-custom-model-verification-and-import.md)) and optional Core ML / ANE (`ANE-01`) | [30](30-inference-placement.md), [36](36-custom-model-verification-and-import.md), [research 2026-11-20](research/2026-11-20-basal-on-apple-devices.md), [ADR-0032](adr/0032-basal-runtime-prompts.md), [ADR-0037](adr/0037-inference-repository.md), [ADR-0074](adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md), [ADR-0075](adr/0075-r2-rust-engine.md), [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md) |
| Inference profiles | Weights mapped read-only on llama.cpp with Accelerate: on iPhone and iPad, CPU-only inside `SafariWebExtensionHandler` (`pico-t`, `124 MiB` cap, `< 115 MiB` real-load gate); on macOS, Metal inside a persistent XPC service (`app.unpolar.macos.inference-xpc`, stock `basal-omni-pico`, `730 MiB` cap) behind unchanged `InferencePort` / `DecisionEngine` ([ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)). Core ML / ANE (`MLState`) fallback backend stays in R5 ([ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)) | [30](30-inference-placement.md), caps in [29.3](29-device-performance.md#293-budgets-and-hard-caps), [ADR-0022](adr/0022-inference-placement.md), [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md) |
| Filters and prompts | The user writes at most one filter for each registrable domain (`www.example.com` and `example.com` share one), and a new one replaces it; each domain's filter holds up to **three** questions on iPhone and iPad and up to **nine** on the Mac ([ADR-0066](adr/0066-three-ios-nine-macos-questions.md)), each with 2 to 5 answers they edit, one or several of which hide an item; each item is asked those questions in order at run time in basal's format (stopping early on first cover), and each device keeps its own filters, never synced. No prompt is baked into a model and nothing is shortened for speed | [30.5](30-inference-placement.md#305-filters-at-inference), [ADR-0033](adr/0033-user-filters-with-gates.md), [ADR-0042](adr/0042-site-filters-with-answer-choices.md), [ADR-0045](adr/0045-one-filter-per-domain.md), [ADR-0056](adr/0056-filters-stay-on-their-device.md), [ADR-0066](adr/0066-three-ios-nine-macos-questions.md) |
| Dim threshold in the editor | Keep the summed dim-answer probabilities, not the highest-answer rule; the user sets each question's threshold beside accessible help, and every question must have a dim and a non-dim answer | [ADR-0060](adr/0060-summed-dim-probability-and-threshold-help.md), [card 074](r1-delivery/tasks/074-filter-editor-and-try-it.md) |
| Training | **Deferred to R6 ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md), [ADR-0089](adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md), [ADR-0091](adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md)); R1, R2, R3, R4 and R5 train nothing (late R1 creates `github.com/bajor/unpolar-post-training` solely for weight-preserving BF16 vocab trim + Q4 quantization per [ADR-0077](adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md)).** In R6 the project tunes any `LIC-01`-approved dense starting model on openly licensed public datasets with the public `github.com/bajor/unpolar-post-training`; only the Mac model is trained, using a pinned open-source (`LIC-01`-approved permissive OSI) LoRA/GGUF/calibration toolchain and `unpolar-inference`'s `decisions` CLI (zero mandatory `basal` CLI dependency per [ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)), keeping the question in the prompt; the iPhone and iPad model is derived from it with the same architecture, never trained on labels. The project runs its own training on rented RunPod GPUs, tests every model it releases on the required floor devices (`floor-mobile` + `floor-mac`, [ADR-0065](adr/0065-single-mobile-floor-device.md)) and publishes each release with what is needed to repeat it (REQ-OPEN-TRAINING) | [8.8](08-ml-architecture.md#88-open-model-tuning-on-public-datasets), [8.10](08-ml-architecture.md#810-one-training-derived-ios-model), [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), [ADR-0025](adr/0025-one-training-derived-ios-model.md), [ADR-0050](adr/0050-runpod-training-and-device-tests.md), [ADR-0065](adr/0065-single-mobile-floor-device.md), [ADR-0077](adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md), [ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md) |
| Model quality | **Deferred with training ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)); R1 measures device cost and numerical drift, not answer quality.** Nobody labels anything. From R6 the pipeline measures every model it trains against the original it was trained from, on held-out items of the public datasets and a public test suite, and releases only a model it can show to be no worse. On the same test items it reports whether the new model is better, worse or not distinguishable from the project's previous release and from the one that measured best, which decides nothing. Every model passes the same device checks, and the user can reveal, roll back or remove it | [8.9](08-ml-architecture.md#89-measurement-against-the-original), [ADR-0047](adr/0047-measured-training-and-premium-model-history.md), [ADR-0048](adr/0048-compare-with-earlier-releases.md) |
| Price and openness | The core app and every R1–R7 capability are permanently free and open source (Apache-2.0) with zero subscriptions, accounts, or private build dependencies: local filtering and primitive imported sites (R1), own Rust engine (R2), Apple-first catalog-driven engine optimization (R3), Chrome & Firefox (desktop + Android) cross-platform limits, native builds, and Vulkan/Android optimization (R4), custom dense model import (R5), project openly tuned models (R6), and opt-in local pair collection, self-export, and strictly local off-app personal fine-tuning (R7). R8 sketches an optional one-time paid (never subscription) automation of the exact same R7 personalized training pipeline | [2.1](02-product-business-architecture.md#21-one-free-product), [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md), [ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md), [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md), [ADR-0089](adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md), [ADR-0091](adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md), [ADR-0093](adr/0093-r3-add-firefox-desktop-and-android-companion.md), [ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md) |
| Privacy and consent | Zero background developer collection, telemetry, or iCloud sync in any release; in R1–R7 the developer receives zero user data (`Data Not Collected`); one mandatory agreement before first use, plus an explicit per-run GDPR Art. 9 transfer consent in R8 strictly when a user purchases an ephemeral one-time automated training run | [31](31-privacy-consent-and-legal-notices.md), [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), [ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md), [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md) |
| Sites | Uniform removable site adapters from R1 ([ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)): bundled X and Instagram defaults ([ADR-0062](adr/0062-r1-bundles-x-and-instagram.md)) plus the `format: 1` site-document contract, `documents/`, and `site-document-engine`, authored in `github.com/bajor/unpolar-sites` and pinned in `pnpm-lock.yaml` ([ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md)). Users can remove any site (including bundled defaults), paste a declarative JSON site document for any domain (at most one active adapter per `RegistrableDomain`, with `(i)` AI authoring instructions under `URL-01`), or click **Restore defaults**; the app downloads and executes nothing. Every active site is on by default, app updates refresh active bundled defaults without touching removed defaults or imported documents, removing a site preserves domain filter questions, and Safari's per-site access still gates each host | [6](06-plugin-architecture.md), [ADR-0028](adr/0028-site-plugins-and-site-choice.md), [ADR-0035](adr/0035-imported-site-plugins.md), [ADR-0038](adr/0038-site-plugins-repository.md), [ADR-0041](adr/0041-sites-on-by-default.md), [ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md), [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md) |
| Licensing | Only inputs usable commercially without anybody's approval | [14](14-licensing-strategy.md#commercial-use-register) |

## Releases

| Release | Scope |
|---|---|
| R1 | Apps and local filtering plus primitive imported sites ([ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)): the agreement, uniform removable X and Instagram defaults with **Restore defaults** ([ADR-0062](adr/0062-r1-bundles-x-and-instagram.md)), user-pasted declarative site documents with `(i)` AI authoring instructions (`080`–`082a`, `SITE-02`, `URL-01`), local inference, user filters with their filter gates and "Try it" on typed text, dim/reveal and compatible prebuilt bundled defaults ([ADR-0034](adr/0034-inference-ships-in-r1.md), [ADR-0055](adr/0055-inference-only.md)), concluding with an authorized **TestFlight external beta** release and static testing invitations on the project website (`https://unpolar.app/`, [ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md)) rather than App Store publication; then the [optimization program](34-inference-optimization.md) until the mid-2027 milestone |
| R2 | **Own Rust Engine (Engine-first, immediately after R1 and before the mid-2027 milestone, unblocked from `BYOM-01`, [ADR-0075](adr/0075-r2-rust-engine.md), [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)):** the project's modular Rust core on existing `ggml` kernels (`ENG-01`..`ENG-06`, `ENG-02a` type-level design, `tok-bpe-bytelevel`, Static Arena + `TCB-01` + correctness-first `FORM-01`/`FORM-02` in `FV-01`..`FV-03`, `PERF-13`, removing `llama.cpp` in `ENG-05`; deterministic inference is withdrawn by [ADR-0083](adr/0083-withdraw-deterministic-inference.md)) |
| R3 | **Apple-First Systematic Engine Optimization from `open-source-inference-engines` (gated by `R3-01`, after `REL-R2-01`; performance report, [ADR-0091](adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md), [ADR-0094](adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md), [ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md), [section 38](38-r4-engine-optimization.md)):** entire release dedicated to measurement-driven optimization of `unpolar-inference` based on techniques cataloged in `github.com/bajor/open-source-inference-engines` — developed and screened in parallel on `linux-opt-host` (`R3-00a`, `R3-00b`, `R3-02`..`R3-05`), and authoritatively verified and shipped **only on Apple Mac (`floor-mac`) and iPad (`floor-mobile` `iPad Air M3`)** (`R3-01`, `R3-06`, `R3-07b`, `R3-08`; zero Windows/Android variants in R3; `OPT-01`, `OPT-GUARD-01`, `DEV-REACH-01`, `PERF-13`). Zero R4 browser/Android packaging, BYOM, Core ML ANE, training, collection, or paid code |
| R4 | **Chrome & Firefox (Desktop + Android) Cross-Platform Limits, Native Builds, and Vulkan/Android Optimization (gated by `R4-01`, after `R3-08`, [ADR-0089](adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md), [ADR-0093](adr/0093-r3-add-firefox-desktop-and-android-companion.md), [ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md), [section 37](37-cross-platform-and-browser-limits.md)):** inherits R3's optimized Rust engine and R1's imported site documents (`ADR-0098`) for empirical study of desktop & Android OS, Chrome/Firefox MV3, Native Messaging / authenticated `127.0.0.1` loopback IPC, AMO `data_collection_permissions`, and hardware limits (`R4-01`, non-blocking Android deferral allowed), native builds (`R4-02`..`R4-04`, `R4-06`, `R4-07`, `PLAT-01`) for desktop Chrome (`Windows 11 x64`, `macOS Apple Silicon`, `Linux x86_64`) and Firefox (`Windows 11 x64`, `macOS Apple Silicon`, `Linux x86_64`, and `Android arm64` companion app; alongside R1–R3 `iOS/iPadOS × Safari` and `macOS × Safari`; `Android × Chrome`, `iOS/iPadOS × Firefox`, `Edge`, `Windows 10`, and Flatpak/Snap Linux Chrome excluded), and the Windows/Linux Vulkan (`coopmat`) + Android `arm64` CPU optimization pass (`R4-05`), closing in `R4-08` (unlocking R5). Zero BYOM, training, collection, or paid code |
| R5 | **BYOM and Core ML ANE (gated by `BYOM-01` and `R4-08`, [section 36](36-custom-model-verification-and-import.md), [ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md), [ADR-0082](adr/0082-dense-models-only-no-moe.md), [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md), [ADR-0089](adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md), [ADR-0091](adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md), [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)):** custom dense non-basal and basal model verification/import/choice/rollback (`BYOM-01`..`BYOM-07`, `077`, `FV-04`) and optional Core ML / ANE (`MLState`) backend (`ANE-01`) (imported site documents shipped in R1) |
| R6 | **Full CUDA builds & open model tuning ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)):** full `windows-cuda`/`linux-cuda` engine builds (`ENG-R6-01`) and basal models tuned on openly licensed public datasets with the public `github.com/bajor/unpolar-post-training`, measured against their originals and published with their recipe, dataset digests, run report, measurement record, datasheet and model card (REQ-OPEN-TRAINING); the user imports a release file and chooses the model on each device |
| R7 | **Opt-in local pair collection, local AI labeling & generalization guard ([ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)):** explicit opt-in (`OFF` by default) local-only user pair capture (`(disliked_post, random_previous_ok_post, active_filters_snapshot)` up to cap `N`), user-only Data Collection UI with readiness indicator (`>= M_min`), local self-export + "Copy AI instructions" (`URL-01`), strictly local off-app AI pair-to-question labeling (`ATTR-01`), and local personal fine-tuning with multi-domain generalization & local teacher verification guard (`MEAS-04`, zero external LLM APIs and zero pipeline uploads) in `github.com/bajor/unpolar-post-training`; 100% free with zero developer data collection |
| R8 | **Optional one-time paid automated personalized training — sketch ([ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md), gated by `R8-01`):** optional pay-per-run (never subscription) convenience automation of the exact same public R7 export + personalized fine-tuning pipeline (`PAID-01`) with explicit per-run GDPR Art. 9 transfer consent, encrypted transit, isolated ephemeral execution, and automatic zero-retention purge (`EPH-01`). All core and R1–R7 DIY capabilities remain permanently free. The authoritative allocation is in section 25.4 |

The releases order delivery so that each can be solid before the next starts;
every requirement in [section 2](02-product-business-architecture.md) is kept.
Modules and requirements per release:
[section 25.4](25-roadmap.md#254-releases-after-bootstrap).

## Top risks

Compatible prebuilt defaults are an unresolved R1 prerequisite, not a reason to
move training into R1 ([release boundary](25-roadmap.md#254-releases-after-bootstrap)).

1. Device evidence is partial: every floor device has app-process rows
   ([M-2026-11-27](measurements/2026-11-27-floor-iphone/index.md)), Mac Metal
   measured `337.1 ms` / `224.9 MiB` for 3 filters, and **experiment `33.4` inside
   the real `SafariWebExtensionHandler` passed on the required mobile floor**
   (`iPad Air M3`: `107.89 MiB` peak vs `124 MiB` product cap
   [`cap_headroom_mib = 16.11 MiB`] and `180.00 MiB` Jetsam limit
   [`jetsam_headroom_mib = 72.11 MiB`],
   [M-2026-12-09](measurements/2026-12-09-review-measurements/index.md),
   [ADR-0065](adr/0065-single-mobile-floor-device.md),
   [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)).
   Still open: the `pico-t` quantization/vocab benchmark (`071b`), production
   Swift `BasalRuntime` qualification on `floor-mobile` + macOS XPC service
   (`078`/`072m`), admitted >= 8 GB mobile floor real-load Jetsam/`mmap` thrashing gate (ADR-0085)
   (`078p`), energy, and scroll arrival rate
   ([section 30.10](30-inference-placement.md#3010-the-decision-runtime-spike)).
2. Each item costs its state prefill once plus each asked question of its
   domain's filter (up to **3** on iOS/iPadOS and up to **9** on macOS,
   [ADR-0066](adr/0066-three-ios-nine-macos-questions.md)): `~192.5 ms`/question
   on the floor iPad Safari handler (`~1,545 ms` for 3 questions) and
   `~47 ms`/marginal question on floor Mac Metal (`~620–720 ms` for 9 questions) **[measured,
   [M-2026-12-09](measurements/2026-12-09-review-measurements/index.md)]**,
   against the owner's 5 s target with a 5 s timeout
   ([ADR-0057](adr/0057-five-seconds-per-post.md)); how many posts scroll past
   undecided at ordinary feed speeds depends on the arrival rate 33.6
   measures (30.5, [ADR-0045](adr/0045-one-filter-per-domain.md)).
3. macOS reports a handler memory limit that it did not enforce in the test;
   the Mac cap assumes it can be enforced.
4. The stock models' answer quality is not measured. From R6 a trained
   model is measured against its original, but the margins
   that define "worse" and the minimum number of test items are not set
   ([8.9](08-ml-architecture.md#89-measurement-against-the-original)).
5. Store and TestFlight settings also admit Apple silicon devices weaker than the tested
   ones. They are unmeasured and rely on the caps, the governor and fail-open
   behavior ([section 29.5](29-device-performance.md#295-device-coverage)).

Full register: [section 18](18-risks-and-unknowns.md).

**Status:** active R1 delivery in progress (`63 Done / 67 Planned` R1 cards in
[r1-delivery/README.md](r1-delivery/README.md));
`github.com/bajor/unpolar-architecture` stays permanently live as the
project-wide orchestrator per
[ADR-0067](adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md).
