---
type: Architecture View
status: Proposed
---
# 1. Executive summary

**[design choice]** unpolar is a reversible, user-controlled filter for
polarizing, radicalizing, propagandistic and manipulative content in Safari on
iPhone, iPad and Mac. The user defines what to reduce; the authors impose no
universal censor. Inference runs on the device. R1 is inference only
([ADR-0055](adr/0055-inference-only-until-dss-2027.md)); R2 is 100% free and
open source (custom non-basal/basal model import gated by hard design blocker
`BYOM-01`, plus opt-in local data collection, private iCloud capture sync and
local self-export); all paid Premium features (managed cloud personal training
and delivered-model history) move to **R3 or later**
([ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).

**[user requirement, 2026-12-17]** Until the owner's talk at Data Science
Summit AI Edition in June 2027 the project ships R1 and then R2, and the talk
shows the project's own engine, understood and optimized under the device
limits and steered by measurement
([ADR-0075](adr/0075-r2-before-the-talk-and-one-rust-engine.md)).
**[user requirement, 2026-12-06]** R1 is inference only; collection, imported
sites, model import, export and training wait for R2, which ships after R1
and before the talk
([ADR-0055](adr/0055-inference-only-until-dss-2027.md)), R1 has no iCloud
sync ([ADR-0063](adr/0063-icloud-syncs-only-collected-data.md)), and the
[optimization program](34-inference-optimization.md) follows R1.

All production code will be written by coding agents. Humans approve
requirements and decisions and review evidence. The architecture therefore puts
correctness in mechanisms that fail on their own: compilers in strict modes,
linters, tests, a module registry, and CI gates that the agent cannot weaken
without a human unblocking the build.

## Core principles

1. **The user writes the filters.** Each filter is a question for the model,
   the answers that hide an item and a threshold; content stays revealable
   ([section 2.0](02-product-business-architecture.md#20-product-intent-and-user-control)).
2. **Local and private.** No browsing data leaves the device without explicit
   consent ([section 31](31-privacy-consent-and-legal-notices.md)).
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
| Repository structure | One product monorepo `github.com/bajor/unpolar`; the live architecture orchestrator `github.com/bajor/unpolar-architecture` (pinned by `architecture.lock.json`, [ADR-0067](adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)); the decision engine and the model import contract in `github.com/bajor/unpolar-inference` (pinned by tag with public HTTPS assets in `github.com/bajor/unpolar-inference`); the bundled R1 site plugins (`x` and `instagram` only; imported site documents and YouTube deferred to R2+) in `github.com/bajor/unpolar-sites` (published via `github.com/bajor/unpolar-sites` and pinned in `pnpm-lock.yaml`, [ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md)); the training framework in `github.com/bajor/unpolar-training` (deferred to R2+); generic skills and CI checks pinned from two shared GitHub repositories, and an open page of the limits and the performance reports at `github.com/bajor/unpolar-performance` (PERF-12) | [5](05-monorepo.md), [ADR-0019](adr/0019-product-monorepo.md), [ADR-0036](adr/0036-separate-training-repository.md), [ADR-0037](adr/0037-inference-repository.md), [ADR-0038](adr/0038-site-plugins-repository.md), [ADR-0064](adr/0064-architecture-review-hardening.md), [ADR-0067](adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md), [ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md) |
| Impact analysis | The `modules.yaml` registry drives `make impact`, git hooks and the GitHub Actions `plan` job | [5.5](05-monorepo.md#55-affected-closure), [24](24-github-actions-automation.md) |
| Threat model | Agents are careless, not malicious: standard gates plus protected paths that a human unblocks | [20](20-enforcement.md), [ADR-0020](adr/0020-careless-agent-threat-model.md) |
| Local and CI parity | The same `make` targets run in harness hooks, pre-commit, pre-push and GitHub Actions | [20.2](20-enforcement.md#202-layers) |
| Code style | Feature colocation; pure immutable domain in Swift; thin TypeScript adapters; no inline lint/type suppressions (`LINT-01`, [ADR-0064](adr/0064-architecture-review-hardening.md)) | [4](04-component-architecture.md), [27](27-functional-core-verification.md) |
| Performance | Hard caps, a memory ledger, deterministic work counts, host and device benchmarks, a runtime governor | [29](29-device-performance.md), [ADR-0024](adr/0024-performance-as-correctness.md) |
| Devices | Restricted only by Apple distribution settings (TestFlight in R1, App Store post-R1; [ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md)), to Apple silicon Macs and gaming-tier iPhones and iPads; no in-app device check. Required physical floor devices ([ADR-0065](adr/0065-single-mobile-floor-device.md)): one mobile floor (`floor-mobile`, defaulting to `iPad Air M3`, or `iPhone Air`) plus `floor-mac` (`MacBook Air M4`) | [29.5](29-device-performance.md#295-device-coverage), [ADR-0026](adr/0026-app-store-device-restriction.md), [ADR-0065](adr/0065-single-mobile-floor-device.md), [ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md) |
| Models and engine | Only basal models: `basal-omni-pico`, the one basal model that fits the size caps and the license rule, chosen again by the owner on 2026-11-26. The basal engine is a Python server and cannot run in the Safari extension, so the app runs basal's prompt-format-2 contract in a Swift runtime over llama.cpp, verified against the engine; that runtime is the inference repository's `DecisionKit`, behind an engine interface that later engines plug into. No Apple-native runtime can run a basal model yet | [30](30-inference-placement.md), [research 2026-11-20](research/2026-11-20-basal-on-apple-devices.md), [ADR-0032](adr/0032-basal-runtime-prompts.md), [ADR-0037](adr/0037-inference-repository.md) |
| Inference profiles | Weights mapped read-only on llama.cpp with Accelerate: on iPhone and iPad, CPU-only inside `SafariWebExtensionHandler` (`pico-t`, `124 MiB` cap, `< 115 MiB` real-load gate); on macOS, Metal inside a persistent XPC service (`app.unpolar.macos.inference-xpc`, stock `basal-omni-pico`, `730 MiB` cap) behind unchanged `InferencePort` / `DecisionEngine` ([ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)). Core ML / ANE (`MLState`) fallback backend and Deterministic Inference qualification stay in R2 | [30](30-inference-placement.md), caps in [29.3](29-device-performance.md#293-budgets-and-hard-caps), [ADR-0022](adr/0022-inference-placement.md), [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md) |
| Filters and prompts | The user writes at most one filter for each registrable domain (`www.example.com` and `example.com` share one), and a new one replaces it; each domain's filter holds up to **three** questions on iPhone and iPad and up to **nine** on the Mac ([ADR-0066](adr/0066-three-ios-nine-macos-questions.md)), each with 2 to 5 answers they edit, one or several of which hide an item; each item is asked those questions in order at run time in basal's format (stopping early on first cover), and each device keeps its own filters, never synced. No prompt is baked into a model and nothing is shortened for speed | [30.5](30-inference-placement.md#305-filters-at-inference), [ADR-0033](adr/0033-user-filters-with-gates.md), [ADR-0042](adr/0042-site-filters-with-answer-choices.md), [ADR-0045](adr/0045-one-filter-per-domain.md), [ADR-0056](adr/0056-filters-stay-on-their-device.md), [ADR-0066](adr/0066-three-ios-nine-macos-questions.md) |
| Dim threshold in the editor | Keep the summed dim-answer probabilities, not the highest-answer rule; the user sets each question's threshold beside accessible help, and every question must have a dim and a non-dim answer | [ADR-0060](adr/0060-summed-dim-probability-and-threshold-help.md), [card 074](r1-delivery/tasks/074-filter-editor-and-try-it.md) |
| Training | **Deferred to R2, before the talk ([ADR-0055](adr/0055-inference-only-until-dss-2027.md)); R1 trains nothing, and the inference repository produces `pico-t`.** From R2, only the Mac model is trained, with basal's own `basal-finetune`, `basal-export-gguf` and `basal-calibrate`, keeping the question in the prompt; the iPhone and iPad model is derived from it with the same architecture, never trained on labels. The project runs its own training on rented RunPod GPUs and tests every model it releases on the required floor devices (`floor-mobile` + `floor-mac`, [ADR-0065](adr/0065-single-mobile-floor-device.md)) | [8.10](08-ml-architecture.md#810-one-training-derived-ios-model), [ADR-0025](adr/0025-one-training-derived-ios-model.md), [ADR-0050](adr/0050-runpod-training-and-device-tests.md), [ADR-0065](adr/0065-single-mobile-floor-device.md) |
| Model quality | **Deferred with training ([ADR-0055](adr/0055-inference-only-until-dss-2027.md)); R1 measures device cost and numerical drift, not answer quality.** Nobody labels collected data. From R2 the pipeline measures every model it trains against the original it was trained from, on the user's own held-out marks and a public test suite, and releases only a model it can show to be no worse. On the same test pairs it reports whether the new model is better, worse or not distinguishable from the user's previous release and from the one that measured best, which decides nothing; a Premium user can go back to any release Premium delivered. Every model passes the same device checks, and the user can reveal, roll back or remove it | [8.9](08-ml-architecture.md#89-measurement-against-the-original), [ADR-0047](adr/0047-measured-training-and-premium-model-history.md), [ADR-0048](adr/0048-compare-with-earlier-releases.md), [ADR-0029](adr/0029-llm-named-clusters-no-evaluation.md) |
| Price and openness | Local filtering remains free (R1). R2 is 100% free and open source (Apache-2.0): compliant custom model import (including non-basal models after `BYOM-01`), opt-in local data collection, optional private-iCloud capture sync and local self-export. All paid, closed Premium features (managed cloud personal training and delivered-model history) move to **R3 or later**; the reusable training framework remains Apache-2.0 | [2.1](02-product-business-architecture.md#21-the-two-operating-modes), [ADR-0058](adr/0058-premium-collection-and-training.md), [ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md) |
| Privacy and consent | The developer receives no user data; one mandatory agreement before first use (R1: local inference only, nothing stored or synced); from R2 Free, opt-in captured text is redacted on the device before storage, optional private iCloud sync carries collected records only, and every local self-export or Premium provider upload is previewed and confirmed | [31](31-privacy-consent-and-legal-notices.md) |
| Sites | One bundled site plugin per website, X and Instagram in R1 ([ADR-0062](adr/0062-r1-bundles-x-and-instagram.md)), authored in `github.com/bajor/unpolar-sites` from the start of R1 and consumed by `github.com/bajor/unpolar` via immutable HTTPS releases in `github.com/bajor/unpolar-sites` pinned in `pnpm-lock.yaml` ([ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md)), while imported site documents, `documents/`, and YouTube remain deferred to R2+. From R2, the user can add a site unpolar does not ship by pasting one declarative site document, which bundled code interprets; the app downloads and executes nothing. Every supported site is on by default, including sites added by updates and imported sites, and the user turns each one off or on in the extension popup or the app; an explicit off is kept, and Safari's per-site access still gates each one | [6](06-plugin-architecture.md), [ADR-0028](adr/0028-site-plugins-and-site-choice.md), [ADR-0035](adr/0035-imported-site-plugins.md), [ADR-0038](adr/0038-site-plugins-repository.md), [ADR-0041](adr/0041-sites-on-by-default.md), [ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md) |
| Licensing | Only inputs usable commercially without anybody's approval | [14](14-licensing-strategy.md#commercial-use-register) |

## Releases

| Release | Scope |
|---|---|
| R1 | Apps and local filtering only, since 2026-12-06: the agreement, X and Instagram site controls ([ADR-0062](adr/0062-r1-bundles-x-and-instagram.md)), local inference, user filters with their filter gates and "Try it" on typed text, dim/reveal and compatible prebuilt bundled defaults ([ADR-0034](adr/0034-inference-ships-in-r1.md), [ADR-0055](adr/0055-inference-only-until-dss-2027.md)), concluding with an authorized **TestFlight external beta** release and static testing invitations on the project website (`https://bajor.github.io/unpolar-website/`, [ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md)) rather than App Store publication; then the [optimization program](34-inference-optimization.md) until the talk |
| R2 | **100% Free & Open Source**, after R1 and before the talk, and **gated by the hard design blocker `BYOM-01`** ([section 36](36-custom-model-verification-and-import.md), [ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)): custom non-basal and basal model verification/import/choice/rollback, explicit opt-in data collection, optional private-iCloud capture sync (collected records only) and local self-export, deterministic inference, imported site documents and public model publication. Zero paid Premium features in R2 |
| R3 | **Optional paid Premium (R3 or later)** ([ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)): all Premium product features — consented HTTPS upload to the Premium service, managed cloud personal training and derivation orchestration, delivered-model history and billing (`github.com/bajor/unpolar-premium`). The authoritative allocation is in section 25.4 |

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
   (`078`/`072m`), 6 GB RAM iPhone real-load Jetsam/`mmap` thrashing gate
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
4. The stock models' answer quality is not measured. From R2 a trained
   model is measured against its original, but the margins
   that define "worse" and the minimum number of test pairs are not set, and
   a user with little data may get no release
   ([8.9](08-ml-architecture.md#89-measurement-against-the-original)).
5. Store and TestFlight settings also admit Apple silicon devices weaker than the tested
   ones. They are unmeasured and rely on the caps, the governor and fail-open
   behavior ([section 29.5](29-device-performance.md#295-device-coverage)).

Full register: [section 18](18-risks-and-unknowns.md).

**Status:** documentation only. No product code, CI pipeline, device lab or
benchmark harness exists yet.
