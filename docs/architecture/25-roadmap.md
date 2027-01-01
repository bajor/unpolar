---
type: Plan
status: Proposed
---
# 25. Bootstrap roadmap

**[design choice]** Build the gates needed for each release before its features.
Each PR below is one Entire trail change in `github.com/bajor/unpolar`, readable in
under 15 minutes, numbered by merge order. R1 implementation is actively in
progress (`63 Done / 67 Planned` R1 cards in
[r1-delivery/README.md](r1-delivery/README.md)); R2, R3, R4, R5, R6, R7, and R8
remain planned behind the R1 release (`065`) and frozen baseline (`065a`).

**[user requirement, 2026-12-06; amended 2026-12-11 by ADR-0071, 2026-12-21
by ADR-0081, 2026-12-24 by ADR-0084, 2026-12-26 by ADR-0087, ADR-0088,
and ADR-0089, 2026-12-27 by ADR-0091, ADR-0093, and ADR-0094, and 2026-12-28 by ADR-0095]**
R1 is inference only and the [optimization program](34-inference-optimization.md)
follows it; R2 ships the project's own Rust engine before the mid-2027 milestone;
R3 dedicates an entire Apple-first release exclusively to systematic,
measurement-driven optimization of the Rust inference engine
(`unpolar-inference`) using techniques cataloged in
`github.com/bajor/open-source-inference-engines` — developed and screened on
`linux-opt-host` and authoritatively verified and shipped **only on Apple Mac
+ iPad** (zero Windows/Android variants in R3, producing benchmark evidence;
gated by `R3-01`,
[ADR-0091](adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md),
[ADR-0094](adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md),
[ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md),
[section 38](38-r4-engine-optimization.md), `OPT-01`, `OPT-GUARD-01`,
`DEV-REACH-01`);
R4 inherits R3's optimized engine to research limits, build native versions for
desktop Google Chrome (`Windows 11 x64`, `macOS Apple Silicon`, `Linux
x86_64`) and Firefox on every platform where Firefox supports extensions
(`Windows 11 x64`, `macOS Apple Silicon`, `Linux x86_64`, and `Android arm64`
companion app; alongside R1–R3 `iOS/iPadOS × Safari` and `macOS × Safari`;
`Android × Chrome`, `iOS/iPadOS × Firefox`, `Edge`, `Windows 10`, and
Flatpak/Snap Linux Chrome excluded, gated by `R4-01` with non-blocking Android
deferral), and execute the Windows/Linux Vulkan (`coopmat`) + Android `arm64`
CPU optimization pass (`R4-05`,
[ADR-0089](adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md),
[ADR-0093](adr/0093-r3-add-firefox-desktop-and-android-companion.md),
[ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md),
[section 37](37-cross-platform-and-browser-limits.md));
Core ML ANE and custom model import (BYOM) wait for R5 (imported site documents
and in-app Sites AI authoring instructions ship from R1 per
[ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)); the
project's open model tuning and full CUDA builds wait for R6; opt-in
local-only user pair collection, user self-export, strictly local off-app AI
pair-to-question labeling (`ATTR-01`), and strictly local off-app personal
fine-tuning guarded by local generalization & teacher verification (`MEAS-04`,
zero external LLM APIs and zero pipeline uploads) wait for R7; and
R8 sketches an optional **one-time paid** (never subscription) automation of
that exact same R7 personalized training workflow
([ADR-0055](adr/0055-inference-only.md),
[ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
[ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md),
[ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md),
[ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md),
[ADR-0089](adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md)).
**[user requirement, 2026-12-17 and 2026-12-18]** R2 follows R1 and delivers the project's own Rust engine on existing kernels, which replaces
llama.cpp in R2 ([ADR-0075](adr/0075-r2-rust-engine.md)).
All core and R1–R7 capabilities stay permanently free and open source; no
release has subscriptions, background developer data collection/telemetry,
iCloud sync, or in-app training
([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
[ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md),
[ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)).
**Hard R5 pre-implementation blocker:** finishing and approving the generalized
custom-model (non-basal) verification and import architecture
([section 36](36-custom-model-verification-and-import.md),
[BYOM-01](r2-delivery/tasks/BYOM-01-custom-model-verification-architecture.md))
blocks all R5 implementation (R2 engine-first cards are unblocked from
`BYOM-01`, [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)).
Since ADR-0081 no bootstrap row serves collection: the collection parts of
[2/8] and [4/8] are withdrawn with their backlog cards.

## 25.1 Order

```text
Legend: --> must merge before.

[1/8 skeleton] --> [2/8 static gates + GHA] --> [3/8 Apple skeleton]
                                                           |
                                                           v
[5/8 web extension + contracts] --> [6/8 skills] --> [7/8 harness hooks]
                                                           |
                                                           v
                                            [8/8 traceability + nightly]
                                                           |
                                                           v
           R1 inference --> optimization program (34) --> engine evaluation
            |                                               ^
            v                                               |
           R2: own Rust engine (unblocked from BYOM-01) ----+
            |
            v
           R3: Apple-first engine opt (OSIE catalog; Linux screen, Mac/iPad)
            |
            v
           R4: Chrome & Firefox (Win/Mac/Linux + Android) + Vulkan/Android opt
            |
            v
           R5: BYOM custom dense models and Core ML ANE
            |
            v
           R6: open model tuning on public datasets, full CUDA builds
            |
            v
           R7: opt-in local pair collection, AI attribution & gen guard
            |
            v
           R8 (sketch): optional one-time paid auto personalized training
```

## 25.2 PRs

The [R1 agent backlog](r1-delivery/README.md) proposes review-sized tasks within
these bootstrap areas and through the R1 release. It is a delivery plan, not
evidence that a prerequisite is resolved. Its first group sets up the monorepo,
the verification workflow and the delivery pipelines; the R1 contract gaps are
reconciled next, before feature implementation, with the executable mapping and
bootstrap gate introduction sequence locked in
[r1-delivery-contract.md](r1-delivery/r1-delivery-contract.md) and
[r1-delivery-contract.yaml](specs/r1-delivery-contract.yaml) (task `001`).
Host-only checks (`[1/8]`/`[2/8]`/`[6/8]`/`[7/8]`/`[8/8]` repo gates) start
from `P01`–`016`; target-bound checks (`[3/8]`, `[5/8]`, `DEV-01`, `TYPE-01`,
`TEST-01`, `CON-01`, `APL-01`, `SMK-01`, `SITE-01`, `MODEL-01/02/03/04/08`)
wait for real compiled targets; and physical-canary checks (`[4/8]`, `PERF-01`,
`PERF-02`, `PERF-08`, `PERF-09`, `PERF-10`, `PERF-11`, `DEC-01` Metal,
`MODEL-05` on-device) wait for verified `floor-mobile` (`iPad Air M3`) and
`floor-mac` hardware (`017a`/`017b`). Passing a foundation bootstrap build never
claims complete R1 release readiness (`063`). Its suffixed prerequisite cards
include isolated Safari fixture access and R1 pre-publication performance
comparison. The
performance rule is owned by [section 29.8.1](29-device-performance.md#2981-r1-pre-publication-regression-check).
The backlog's cards are the authoritative decomposition of this work: where a
row below disagrees with a card, the card governs, and a PR label below names
a bootstrap area, not a separate unit of work.

The [post-R1 agent backlog](r2-delivery/README.md) splits delivery across R2,
R5, and R6 per [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md):
**R2** is engine-first (modular Rust core, Static Arena, `FORM-01`/`FORM-02`,
`TCB-01`, `PERF-13`, replacing `llama.cpp`), **R5** adds BYOM and Core ML ANE
after `BYOM-01`, and **R6** owns the training framework
loops (`L0`, `L1`, `L2`, `L5`, whose first loops publish runs rather than
releases because `measure` waits for the constants study in 8.9) plus full
CUDA builds (`ENG-R6-01`).

| PR | Scope | Acceptance (each needs a seeded failure that the new gate catches) |
|---|---|---|
| [1/8] Skeleton | Create `github.com/bajor/unpolar`; pin `github.com/bajor/unpolar-architecture` via protected `architecture.lock.json` and sync read-only `docs/architecture/` offline reference (`ADR-0067`; `unpolar-architecture` stays permanently alive as orchestrator and is never archived); root `AGENTS.md`, `CLAUDE.md`; `Makefile`; empty `modules.yaml`; `tools/repo` with `affected`, `impact`, `changed-files`, `sync-architecture`, ownership check and tests; `.githooks` installed by `make bootstrap` | An unowned file fails `make check-fast`; `make impact` explains a selection; `unpolar-architecture` remains live as the project orchestrator |
| [2/8] Static gates and GitHub Actions | LINT-01 (including suppression bans, replacing CMT-01, ADR-0064), SIZE-01, DEP-01, GEN-01, HYG-01 via shared `github-workflows` tag; inference PERF-03, PERF-04, PERF-05 and BUDGET-04; `gen-steps`, generated `.github/workflows/ci.yml`, protected release scope and `policy-gate` + `policy-approval`; GitHub Branch Ruleset requiring `ci-gate` | An inline lint suppression, a 1,001-line file and stale workflow fail; no release can select collection, sync or export dependencies, and R1, R2, R3, R4 or R5 no training dependency; a `.github/workflows/` change holds `policy-approval` in `waiting` on Environment `protected-paths` |
| [3/8] Apple skeleton | `Package.swift`; Xcode project with iOS, iPadOS and macOS app plus Safari Web Extension; Swift 6 strict settings, warnings as errors, SwiftLint; one empty `Domain` target with native Swift Testing behavioral/property tests (section 27) | A warning fails the build; a `Date()` call in `Domain` fails PURE-01; simulator test runs on GitHub-hosted `macos-26` |
| [4/8] Performance harness | Device-lab agent, Safari scroll and battery harness; R1 nightly and release inference checks (no collection redaction or storage benchmarks, ADR-0081) | Measure inference memory, latency, responsiveness and energy on the floor devices in group I of the [R1 backlog](r1-delivery/README.md) |
| [5/8] Web extension and contracts | pnpm workspace; strict `tsconfig`; ESLint config; vitest and fast-check; `shared/contracts` golden fixtures with Swift and TypeScript round-trip tests; `tools/repo gen-sites` reading the pinned `@unpolar/sites` release (`github.com/bajor/unpolar-sites`) for the site catalog and manifest entries; a recorded simulator and device check of the R1 Safari assumptions in section 6 (popup on iOS, `permissions.contains`, `visibilitychange`/focus/tab-activation return to Safari, plus `optional_host_permissions: ["https://*/*"]` and `scripting.registerContentScripts` persistence for R1 imported site documents in `082a`, [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)), owned by backlog cards 020a, 023, and 082a | A fixture field rename fails CON-01 on both sides; an inline `eslint-disable` fails; `<all_urls>` in required permissions or an `optional_host_permissions` entry other than `https://*/*` fails SITE-01 |
| [6/8] Skills | `skills.lock.json`; `make skills-sync`; SKL-01; harness links; local `verify-unpolar` skeleton (`add-feature-module` remains an optional R2+ draft per [section 21](21-skills.md)); R1 `perf-check` adapted and qualified in task P09, which absorbed task 026b, not copied unchanged from the full-V1 draft | Editing a vendored skill fails; a fresh session discovers the skills; R1 performance qualification rejects missing/degraded physical evidence |
| [7/8] Harness hooks | Claude Code `PreToolUse` deny list and `Stop` hook; Codex, OpenCode and Antigravity CLI equivalents where supported | `git commit --no-verify` is denied; the agent cannot stop with a failing check |
| [8/8] Traceability and nightly mutation | TRACE-01 over the REQ table; TINV-01; Stryker incremental and mutmut on changed files in nightly (`MUT-01` nightly/R2 per [ADR-0064](adr/0064-architecture-review-hardening.md)); muter qualification for Swift | An untested REQ ID fails; a removed test blocks; nightly mutation detects surviving mutants in domain files |

## 25.3 Phase 0: feasibility measurement

**[design choice]** R1 measures and verifies its state window, lifecycle and
store eligibility before it ships, including the floor-iPad TestFlight install
in section 29.5; no release has a collection path or on-device redaction
({L}). Since
[ADR-0034](adr/0034-inference-ships-in-r1.md) the inference work below blocks
R1 as well, because inference ships in it. The inference questions are owned by
[section 30.9](30-inference-placement.md#309-measurements-and-decisions-still-needed).
**Status 2026-11-11:** [M-2026-11-11](measurements/2026-11-11-extension-model-load/index.md)
measured the real limit, mapped against copied weights, Core ML compute units
and pico in the handler on the three floor devices, and set the caps and the
runtime envelope (sections 29.3 and 30.2). **Status 2026-11-20:** the owner
chose basal models only, asked at run time
([ADR-0032](adr/0032-basal-runtime-prompts.md)); pico as published does not fit
iOS, and its iOS model is not measured. **Status 2026-11-24:** the feasibility
tier of the spike ran on the floor Mac and the floor iPad
([M-2026-11-24](measurements/2026-11-24-decision-runtime-spike/index.md)):
`pico-t` exists and fits the iOS cap, and that answer is why inference moved
into R1 (ADR-0034). **Status 2026-12-10:** `33.4` inside the real `SafariWebExtensionHandler`
passed on the required mobile floor (`iPad Air M3`,
[ADR-0065](adr/0065-single-mobile-floor-device.md)) at `107.89 MiB` peak vs
`124 MiB` cap (`cap_headroom_mib = 16.11 MiB`) and `180.00 MiB` Jetsam limit
(`jetsam_headroom_mib = 72.11 MiB`), and Mac Metal (`n_gpu_layers = -1`)
measured `337.1 ms` / `224.9 MiB` for 3 filters ([M-2026-12-09](measurements/2026-12-09-review-measurements/index.md),
[ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)).
Still open: `pico-t` quantization/vocab benchmark (`071b`), production Swift
`BasalRuntime` qualifying tier (`078`), mandatory admitted >= 8 GB mobile floor real-load
Jetsam/`mmap` gate (`078p`), persistent macOS XPC service (`072m`), energy
(`079`) and scroll arrival rate (`33.6`). No quality measurement is added here:
the stock models R1 ships are not measured, and the pipeline measures the models
it trains from R6 (8.9, [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)). Before R1 ships inference, add the inference harness,
model-artifact pipeline and its skills:

1. Energy and thermal cost of a scroll session with the questions a page
   asks, up to three on iPhone and iPad and up to nine on the Mac
   ([ADR-0045](adr/0045-one-filter-per-domain.md),
   [ADR-0066](adr/0066-three-ios-nine-macos-questions.md)),
   A/B (section 29.7).
2. The vocabulary trim that produces `pico-t`, the iOS default (8.10), and
   the app bundle size with it. **[measured 2026-11-24]** The trim is done and
   the artifact is 575,619,136 bytes; the bundle size with it is unmeasured.
3. **The decision-runtime spike**
   ([section 30.10](30-inference-placement.md#3010-the-decision-runtime-spike)):
   conformance with the basal engine, `pico-t` memory and latency on the floor
   devices, state reuse on pico, per-item latency with 1 and 3 questions on
   `floor-mobile` and 1, 3 and 9 on `floor-mac` ([ADR-0066](adr/0066-three-ios-nine-macos-questions.md)),
   and qualification of `n_ctx`, `n_ubatch` and the 5,000 ms latency target
   ([ADR-0057](adr/0057-five-seconds-per-post.md)).
   It is a release blocker for both profiles.

The experiments to run first, and what each failure changes in R1, are in
[section 33](33-r1-experiments.md).

Output: `perf/budgets.yaml` and `perf/memory-ledger.yaml` here, and the
inference contract's `profiles.yaml` (caps, envelope, engine ledger), from
measurements under the section 29.8 protocol,
the confirmed profile models and runtimes (ADR-0022), and caps confirmed or
lowered (ADR-0023).

## 25.4 Releases after bootstrap

**[user requirement, 2026-11-17; amended 2026-12-11 by ADR-0071, 2026-12-21
by ADR-0081, 2026-12-24 by ADR-0083 and ADR-0084, 2026-12-26 by ADR-0087,
ADR-0088, ADR-0089, 2026-12-27 by ADR-0091/ADR-0093/ADR-0094, and 2026-12-28 by ADR-0095]**
This is the authoritative delivery order. All core and R1–R7 releases are
100% free and open source. R1 is inference only; R2 ships the project's own
Rust engine before the mid-2027 milestone (unblocked from `BYOM-01`, `R3-01`, and
`R4-01`);
R3 dedicates an entire Apple-first release strictly to optimizing the project's
Rust inference engine using techniques cataloged in
`github.com/bajor/open-source-inference-engines` (developed/screened on
`linux-opt-host`, authoritatively verified and shipped **only on Apple Mac +
iPad**, zero Windows/Android variants in R3, `R3-00a`..`R3-08`, `OPT-01`,
`OPT-GUARD-01`, `DEV-REACH-01`,
[ADR-0091](adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md),
[ADR-0094](adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md),
[ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md),
[section 38](38-r4-engine-optimization.md));
R4 inherits R3's optimized engine to research limits, build native versions for
desktop Google Chrome (`Windows 11 x64`, `macOS Apple Silicon`, `Linux
x86_64`) and Firefox on every platform where Firefox supports extensions
(`Windows 11 x64`, `macOS Apple Silicon`, `Linux x86_64`, and `Android arm64`
companion app; alongside R1–R3 Apple+Safari; `Android × Chrome`, `iOS/iPadOS ×
Firefox`, `Edge`, `Windows 10`, and Flatpak/Snap Linux Chrome excluded), and
execute the Windows/Linux Vulkan (`coopmat`) + Android `arm64` CPU optimization
pass (`R4-05`), closing in `R4-08`
([ADR-0089](adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md),
[ADR-0093](adr/0093-r3-add-firefox-desktop-and-android-companion.md),
[ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md));
R5 adds BYOM after `BYOM-01` and `R4-08` and Core ML ANE
(imported site documents shipped in R1 per [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md))
(deterministic inference is withdrawn by [ADR-0083](adr/0083-withdraw-deterministic-inference.md));
R6 is full CUDA engine builds and the project's open model tuning and publication of
its models; R7 adds explicit opt-in local-only user pair collection, user
self-export, strictly local off-app AI pair-to-question labeling (`ATTR-01`),
and strictly local off-app personal fine-tuning guarded by local generalization
& teacher verification (`MEAS-04`, zero external LLM APIs and zero pipeline uploads); and
R8 sketches an optional
**one-time paid** (never subscription) automation of the exact same R7
personalized training pipeline. No release has subscriptions, background
developer data collection/telemetry, iCloud sync, or in-app training
([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
[ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md),
[ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)).

| Release | Scope | Requirement coverage added |
|---|---|---|
| R1 | **Inference only + primitive imported sites [user requirement, 2026-12-06; amended 2026-12-30 by [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)] ([ADR-0055](adr/0055-inference-only.md)):** Apple apps and Safari extension; `consent` for the mandatory agreement; `filter-settings` and `content-filtering` for extraction and uniform removable site controls (bundled `x` and `instagram` defaults with **Restore defaults** plus user-pasted declarative JSON site documents `080`–`082a`, one adapter per registrable domain, in-app `(i)` AI authoring sheet with `URL-01`, authored in `github.com/bajor/unpolar-sites` and pinned over HTTPS, [ADR-0062](adr/0062-r1-bundles-x-and-instagram.md), [ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md), [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)); `content-filtering` inference and dim/reveal ([ADR-0034](adr/0034-inference-ships-in-r1.md)); `filter-settings` user filters with the editor, "Try it" on text the user types or pastes, and the starter library; `model-management` with the decision engine pinned from `github.com/bajor/unpolar-inference` ([ADR-0037](adr/0037-inference-repository.md)), bundled prebuilt platform defaults (`basal-omni-pico-Q8_0` on macOS and `pico-t` on iOS/iPadOS, which the inference repository produces), provenance and the atomic activation of a prepared default. **Executable delivery contract:** [r1-delivery-contract.md](r1-delivery/r1-delivery-contract.md) and [r1-delivery-contract.yaml](specs/r1-delivery-contract.yaml) map every R1 portion below to its owner, acceptance case, gate, and task card. **Website [user requirement, 2026-12-01; amended 2026-12-10]:** a static project website, built from the release's own files, that says plainly where the code is, how unpolar works, which licenses apply, how it uses data through the Privacy Policy as shipped, and publishes form-free testing invitations (static Apple TestFlight links in `065`, [ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md)). **Release channel [user requirement, 2026-12-10]:** R1 concludes with an owner-authorized **Apple TestFlight external beta** release rather than public App Store submission ([ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md)); public App Store publication moves after R1 | REQ-AGENCY (filters and site controls), REQ-SITE-CHOICE (bundled defaults and imported documents), REQ-IMPORTED-SITES, REQ-EFFICIENCY, REQ-DEVICE-FLOOR, REQ-NO-COLLECTION, REQ-SENSITIVE-BY-DEFAULT (filters and imported sites), REQ-INFORMED-CONSENT, REQ-FREE and REQ-OPEN-SOURCE for shipped functionality, REQ-LOCAL-INFERENCE, REQ-REVEAL-PRECEDENCE, REQ-USER-FILTERS, REQ-MODEL-ATOMIC (prepared defaults), REQ-MODEL-CHOICE (stock defaults), REQ-ONE-TRAINING (derived iOS default), REQ-BASAL-MODELS, REQ-RUNTIME-PROMPTS (state window and inference), REQ-COMMERCIAL-USE (bundled assets), REQ-CONFIG-SYNC (nothing syncs) |
| R2 | **Own Rust Engine (Engine-first, immediately after R1 `065` and `065a` and before the mid-2027 milestone, unblocked from `BYOM-01`)** ([ADR-0074](adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md), [ADR-0075](adr/0075-r2-rust-engine.md), [ADR-0076](adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md), [ADR-0080](adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md), [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md), [ADR-0085](adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md), [ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)): **100% Free & Open Source (Apache-2.0)** — modular Rust inference core (`ENG-01`..`ENG-06`, `ENG-02a`, `ENG-04b`, `ENG-05b`, `FV-01`..`FV-03`, `CLASS-R2-01`, `PERF-R2-01/02`, `POL-R2-01`, `CI-R2-01`, `DEAD-R2-01`, `ARCH-SYNC-R2-01`, `OPT-GUARD-R2-01`, `RULESET-R2-01`, `DEV-REACH-R2-01`, `REL-R2-01`, optional `BMB-R2-01`) with pragmatic Rust type-level design (`ENG-02a`), pluggable compile-time-selectable backend adapters (Apple CPU/Accelerate, macOS Metal, Linux `cargo check` portability; existing kernels only with `POL-01`-protected `ggml.patches[]`; `ENG-05`/`ENG-05b` remove llama.cpp; full `windows-cuda`/`linux-cuda` builds move to R6 `ENG-R6-01`), independent `tok-bpe-bytelevel` tokenizer enforcing Single Vocab Ownership and 3-tier deterministic compatibility checks (`TOK-02`; `tok-unigram-spm`/`tok-wordpiece` defer to R5/R6), declarative build configurator (`BUILD-01`), dual-threshold Static Arena `verify_plan` (`124`/`115 MiB`) + `TrackingSystemAlloc` + C/C++ `libmalloc` guard + blocking `TCB-01`, correctness-first parametric `Kani`/`Miri`/`cargo-fuzz` + split `ASan`+`UBSan` and `TSan` (`FORM-02`) and `EngineSessionIsolation.tla` (`FORM-01`), formal same-model EN+PL classification parity (`CLASS-01`, `verify-engine-classification`, [ADR-0096](adr/0096-r2-r3-formal-engine-classification-parity-verification.md)), dual-baseline 7-phase `PhaseTimingsUs` `PERF-13`, autonomous performance hill-climbing guardrails (`OPT-GUARD-01`, `OPT-GUARD-R2-01`, `RULESET-R2-01`, [ADR-0094](adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md)), cross-host physical device reachability & Mac-vs-Linux `execution_host` preflight (`DEV-REACH-01`, `DEV-REACH-R2-01`), and engine optimization cards (`O12`, `O14`, `O15`). Zero training code, paid feature, BYOM, or data collection in R2; deterministic inference (`REQ-DETERMINISTIC-INFERENCE`, `DEC-03`) is withdrawn ([ADR-0083](adr/0083-withdraw-deterministic-inference.md)) | REQ-EFFICIENCY (own Rust engine, Static Arena, `TCB-01`, `CLASS-01`, `PERF-13`, `OPT-GUARD-01`, `DEV-REACH-01`), REQ-LOCAL-INFERENCE (llama.cpp removed), REQ-FREE, REQ-OPEN-SOURCE |
| R3 | **Apple-First Systematic Engine Optimization from `open-source-inference-engines` (gated by `R3-01`, after `REL-R2-01`; performance report)** ([ADR-0091](adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md), [ADR-0094](adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md), [ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md), [section 38](38-r4-engine-optimization.md)): **100% Free & Open Source (Apache-2.0)** — dedicates an entire Apple-first release exclusively to optimizing `github.com/bajor/unpolar-inference` based on the techniques cataloged in `github.com/bajor/open-source-inference-engines` (`analyses/unpolar.toml`, `8f4d729` and newer): Linux multi-track supervisor `next-ticket-r3` & Ryzen 5 2600X / RTX 2060 host provisioning (`R3-00a`, `linux-opt-host`), pre-triage & `N = 4` parallel OSIE analysis completion (`R3-00b`, `linux-opt-host`), catalog freeze, `unpolar`-chance filtering & post-R2 Apple profiling gate (`R3-01`, `floor-mac`), `N = 3` parallel Linux screening worktree trials onto `opt/linux-frontier` across CPU quantized GEMM / panel dequantization / runtime ISA dispatch (`R3-02`), 18-layer Gated DeltaNet CPU prefill & operator fusions (`R3-03`), memory footprint / zero-init elimination / drift-bounded KV & GDN compression (`R3-04`), P-core threadpool / 37-token prefix reuse / cold-start prefetch (`R3-05`), macOS Metal backend optimizations (`R3-06`, `floor-mac`), authoritative **Apple Mac + iPad ONLY** physical `PERF-13` + `TCB-01` + `078p` frontier promotion (`promote/r3-* -> main`) + bisect guard & 3-repo documentation closure (`R3-07b`, `floor-mac` + `floor-mobile`; zero Windows/Android variants tested in R3 while preserving `MOD-01` and `x86_64-unknown-linux-gnu` hygiene), and R3 Apple release sign-off (`R3-08`). Zero R4 multi-platform browser/Android packaging, BYOM, Core ML ANE, training, collection, or paid features in R3 | REQ-ENGINE-OPT-CATALOG, REQ-EFFICIENCY (catalog-driven Apple M1/M2/M5 improvements under `OPT-01`, `OPT-GUARD-01`, `DEV-REACH-01`, `CLASS-01`, and `PERF-13`), REQ-LOCAL-INFERENCE, REQ-FREE, REQ-OPEN-SOURCE |
| R4 | **Chrome & Firefox (Desktop + Android) Cross-Platform Limits, Native Builds, and Vulkan/Android Optimization (gated by `R4-01`, after `R3-08`)** ([ADR-0089](adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md), [ADR-0093](adr/0093-r3-add-firefox-desktop-and-android-companion.md), [ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md), [section 37](37-cross-platform-and-browser-limits.md)): **100% Free & Open Source (Apache-2.0)** — inherits R3's already-optimized Rust engine for **(1) empirical limits research (`R4-01`)** across desktop Google Chrome (`Windows 11 x64`, `macOS Apple Silicon`, `Linux x86_64` native `.deb`/`.rpm` only) and Firefox across every platform supporting extensions (`Windows 11 x64`, `macOS Apple Silicon`, `Linux x86_64` including empirical Snap/Flatpak portal measurement, and `Android arm64` companion app; `Android × Chrome`, `iOS/iPadOS × Firefox`, `Edge`, `Windows 10`, and Flatpak/Snap Linux Chrome excluded) — measuring worst-case **no-dGPU floor laptops** (`ggml-cpu` vs `ggml-vulkan`), owner-owned **`floor-android`** (`arm64` CPU, `16 KiB` pages, authenticated `127.0.0.1` loopback `fetch` on release Firefox, `docs/32` model delivery), AMO `data_collection_permissions`, and MV3 extension + IPC overhead — **(2) native engine and browser builds (`R4-02`..`R4-04`, `R4-06`, `R4-07`, `PLAT-01`)**, and **(3) Windows/Linux Vulkan (`coopmat`, pipeline cache) & Android `arm64` CPU optimization pass (`R4-05`, `OPT-01`, `OPT-GUARD-01`)**, closing in `R4-08` (unlocking R5). An owner deferral of Android in `R4-01` removes `"R4-06"` from `R4-05`'s `depends_on` and `"R4-07"` from `R4-08`'s `depends_on` and keeps `R4-06`/`R4-07` `Deferred` outside R4 closure (never falsely marked `Done`) without blocking desktop shipping or R5 unlock. Zero BYOM, training, collection, or paid features in R4 (inheriting R1's imported site documents and `optional_host_permissions` per [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)) | REQ-CROSS-PLATFORM-LIMITS, REQ-PLATFORM-FLOOR, REQ-MULTI-BROWSER-EXTENSION, REQ-EFFICIENCY (5 s p95 measured/optimized on R4 no-dGPU floor laptops & `floor-android` + Vulkan/Android opt pass), REQ-LOCAL-INFERENCE, REQ-REVEAL-PRECEDENCE, REQ-SITE-CHOICE (bundled defaults and imported documents on Chrome & Firefox), REQ-NO-COLLECTION, REQ-CONFIG-SYNC, REQ-FREE, REQ-OPEN-SOURCE |
| R5 | **BYOM and Core ML ANE (gated by `BYOM-01` and `R4-08`, after R4)** ([ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md), [ADR-0082](adr/0082-dense-models-only-no-moe.md), [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md), [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)): **100% Free & Open Source (Apache-2.0)** — **Bring Your Own Model (`BYOM-01`..`BYOM-07`, `077`, `FV-04`)** plugging any compliant dense model into iOS/iPadOS and macOS over the R2 Rust engine (dense-only admission refusing MoE, optional `tok-unigram-spm`/`tok-wordpiece` if needed by a BYOM model, plus local "Copy AI instructions to create your own model" prompt in the Models UI extending R1 `081`'s `urls.json` under `URL-01`), **Core ML / ANE (`MLState`) fallback backend** ([ANE-01](r2-delivery/tasks/ANE-01-coreml-ane-mlstate-backend.md)), and Bombadil Safari recheck (`BMB-R5-01`). Imported site documents (`080`–`082a`) and Sites UI AI instructions already shipped in R1 (`ADR-0098`). Zero training code, paid feature, or data collection in R5 | REQ-USER-MODELS (any compliant dense model), REQ-MODEL-CHOICE (imported models), REQ-FREE |
| R6 | **The project's open model tuning & full CUDA engine builds [user requirement, 2026-12-21; amended 2026-12-24] ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)):** full `windows-cuda` and `linux-cuda` engine builds and CI runners (`ENG-R6-01`), plus the Apache-2.0 training framework `github.com/bajor/unpolar-post-training` (`066b`/`066e`/`066f`/`066h`/`066j`/`078d`) and its loops L0, L1, L2 and L5 fine-tuning basal starting models on openly licensed public datasets, training the Mac model once and deriving the iPhone and iPad model, measuring every trained model against its original and against the project's earlier releases, and publishing each release with its framework tag, recipe and constants, dataset revisions and digests, run report, measurement record, datasheet and model card on public Hugging Face, linked from the website (track D, `D-01`, `D-02`, and `D-03` extending the Models UI AI instructions with `unpolar-post-training` training URLs under `URL-01`). The user downloads a release file, imports it and chooses it in the app on each device; the app downloads no model | REQ-OPEN-TRAINING, REQ-ONE-TRAINING, REQ-BASAL-MODELS (project training), REQ-COMMERCIAL-USE (training inputs), REQ-PII-REDACTION (project corpora), REQ-MODEL-CHOICE (project releases), REQ-MEASURED-RELEASE, REQ-MODEL-COMPARISON |
| R7 | **Opt-in local pair collection, user self-export, local AI pair-to-question labeling & generalization guard [user requirement, 2026-12-26] ([ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)):** **100% Free & Open Source (Apache-2.0)** — gated by owner design card `R7-01`, adds an explicit per-device opt-in (`OFF` by default, `R7-02`) enabling a subtle dislike icon (with undo) on posts that saves `(disliked_post, random_previous_ok_post, active_filters_snapshot)` up to cap `N` in App Group `Sensitive/`, a user-only **Data Collection** UI (`R7-03`) with collected count (`count / M_min`), lit readiness indicator at `>= M_min`, pair inspector and deletion, user-only local self-export + local "Copy AI instructions" button (`R7-04`, `URL-01`), strictly local off-app AI pair-to-question labeling on pinned local `labeling_teacher` (`R7-05`, `ATTR-01`), and strictly local off-app personal fine-tuning with multi-domain unseen-question generalization & local `verification_teacher` verification (`R7-06`, `R7-07`, `MEAS-04`, zero external LLM APIs and zero pipeline uploads) in `github.com/bajor/unpolar-post-training`. Zero paid code, zero developer collection, zero iCloud sync, and zero in-app training code (`REL-01`) | REQ-LOCAL-PAIR-COLLECTION, REQ-AI-PAIR-ATTRIBUTION, REQ-GENERALIZATION-GUARD, REQ-SENSITIVE-BY-DEFAULT (opted-in local pairs), REQ-NO-COLLECTION (zero developer collection), REQ-FREE |
| R8 | **Optional one-time paid automated personalized training — sketch [user requirement, 2026-12-26] ([ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)):** gated by hard owner design card `R8-01`, adds an optional **one-time pay-per-run** paid service (never a subscription, zero paywalling of core or R1–R7 DIY capabilities) automating the exact same public R7 export + personalized fine-tuning pipeline using strictly **local self-hosted open-weights teacher models** for data labeling (`ATTR-01`) and fine-tuned model verification (`MEAS-04`) inside an egress-restricted (default-deny outbound) ephemeral worker (zero third-party LLM API calls; `R8-02` pinned headless runner in `unpolar-post-training`, `R8-03` ephemeral managed orchestrator & zero-retention purge in `unpolar-premium`, `R8-04` isolated `paid-training` checkout/preview/per-run GDPR Art. 9 consent/upload/delivery client in `unpolar` handing models into `ModelArtifactSource`, and `R8-05` E2E parity, purge audit & legal sign-off). Zero subscriptions, zero background developer egress, zero CloudKit sync, and zero in-app training runtime (`REL-01`) | REQ-PAID-AUTO-TRAINING, REQ-PAID-PARITY-OPEN-PIPELINE, REQ-EPHEMERAL-TRAINING-TRANSFER, REQ-FREE (zero subscriptions & free R1–R7 DIY parity), REQ-INFORMED-CONSENT (per-run transfer consent) |

**Release names [user requirement, 2026-12-01; amended 2026-12-06, 2026-12-11 by ADR-0071, 2026-12-18 by ADR-0075, 2026-12-21 by ADR-0081, 2026-12-24 by ADR-0084, 2026-12-26 by ADR-0087, ADR-0088, and ADR-0089, and 2026-12-27 by ADR-0091].**
The release identifiers are **R1**, **R2**, **R3**, **R4**, **R5**, **R6**, **R7** and **R8**:
- **R1** (before the mid-2027 milestone): free inference only plus primitive
  removable site defaults and user-pasted imported site documents with `(i)`
  AI authoring instructions (`ADR-0055`, `ADR-0098`).
- **R2** (immediately after R1, before the mid-2027 milestone, unblocked from
  `BYOM-01`, `R3-01`, and `R4-01`, `ADR-0075`, `ADR-0084`): the project's own Rust
  engine, replacing llama.cpp, with Static Arena, pragmatic type-level design,
  correctness-first formal verification, and `PERF-13`.
- **R3** (after `REL-R2-01`, gated by `R3-01`, `ADR-0091`, `ADR-0094`,
  `ADR-0095`, [section 38](38-r4-engine-optimization.md)):
  Apple-first systematic, measurement-driven optimization of the project's Rust
  engine (`unpolar-inference`) based on techniques cataloged in
  `github.com/bajor/open-source-inference-engines` — developed and screened on
  `linux-opt-host` (`R3-00a`, `R3-00b`, `R3-02`..`R3-05`), and authoritatively
  verified and shipped **only on Apple Mac + iPad** (`R3-01`, `R3-06`,
  `R3-07b`, `R3-08`, zero Windows/Android variants in R3, producing benchmark evidence; `OPT-01`, `OPT-GUARD-01`, `DEV-REACH-01`).
- **R4** (after `R3-08`, gated by `R4-01`, `ADR-0089`, `ADR-0093`, `ADR-0095`,
  [section 37](37-cross-platform-and-browser-limits.md)):
  desktop Chrome (`Windows 11 x64`, `macOS Apple Silicon`, `Linux x86_64`) and
  Firefox (`Windows 11 x64`, `macOS Apple Silicon`, `Linux x86_64`, and
  `Android arm64` companion app) cross-platform limits research, native builds
  inheriting R3's optimized engine (alongside R1–R3 Apple+Safari; `Android ×
  Chrome`, `iOS/iPadOS × Firefox`, `Edge`, `Windows 10`, and Flatpak/Snap Linux
  Chrome excluded; non-blocking Android deferral allowed in `R4-01`), and the
  Windows/Linux Vulkan (`coopmat`) + Android `arm64` CPU optimization pass
  (`R4-05`), closing in `R4-08` (`PLAT-01`, `OPT-01`, `DEV-REACH-01`).
- **R5** (after `BYOM-01` and `R4-08`, `ADR-0071`, `ADR-0083`, `ADR-0084`,
  `ADR-0086`, `ADR-0089`, `ADR-0091`, `ADR-0098`): custom dense model import
  (BYOM), Core ML ANE, and Models UI "Copy AI instructions" (`BYOM-07`,
  extending R1 `081`'s `URL-01` manifest).
- **R6**: full `windows-cuda`/`linux-cuda` engine builds (`ENG-R6-01`), the
  project's open model tuning on public datasets, and the publication of its
  models (`ADR-0081`, `ADR-0084`, `ADR-0089`, `ADR-0091`, amending
  [ADR-0049](adr/0049-training-ships-in-r2.md)).
- **R7** (after R6, gated by `R7-01`, `ADR-0087`, `ADR-0089`, `ADR-0091`): explicit opt-in local-only
  user pair collection (`(disliked_post, random_previous_ok_post,
  active_filters_snapshot)` up to cap `N`), user-only Data Collection UI with
  readiness indicator (`>= M_min`), self-export + "Copy AI instructions",
  strictly local off-app AI pair-to-question labeling (`ATTR-01`), and strictly
  local off-app personal fine-tuning with local generalization & teacher
  verification guard (`MEAS-04`, zero external LLM APIs and zero pipeline uploads).
- **R8 (sketch)** (after R7, gated by `R8-SEC-06` and `R8-01`, `ADR-0088`, `ADR-0089`, `ADR-0091`): security-first
  optional one-time paid (never subscription) convenience automation of the
  exact same public R7 export + personalized fine-tuning pipeline (`PAID-01`),
  anchored by five foundational security analyses (`R8-SEC-01`..`R8-SEC-05`)
  that spawn concrete follow-up implementation tickets (`R8-SEC-IMPL-*`,
  materialized in `R8-SEC-06` and adversarially verified in `R8-SEC-07`), using
  strictly local self-hosted open-weights teacher models for data labeling and
  fine-tuned model verification (zero third-party LLM API calls), with explicit
  per-run GDPR Art. 9 transfer consent, encrypted transit, default-deny
  egress-restricted ephemeral execution, and immediate zero-retention purge
  (`EPH-01`).
**[design choice]** In ADR-0001 to ADR-0048, apart from amendment notes
dated 2026-12-01 or later, and in a document or trail dated before
2026-12-01, "R2" means scope now listed under R1, and "R3" meant the earlier
export/training scope. In ADR-0049 to ADR-0083 (before ADR-0084's 4-release
split), "R2" combined what is now R2 (engine) + R5 (BYOM/ANE/imported sites),
and "R3" meant what is now R6 (open model tuning). In ADR-0084 to ADR-0088
(before ADR-0089 inserted cross-platform R3), "R3" meant BYOM/ANE/imported
sites (now R5), "R4" meant open model tuning & CUDA (now R6), "R5" meant
opt-in local pair collection & local fine-tuning (now R7), and "R6" meant
sketch one-time paid automation (now R8). In ADR-0089 and ADR-0090 (before
ADR-0091 inserted catalog-driven engine optimization R4), "R4" meant
BYOM/ANE/imported sites (now R5), "R5" meant open model tuning & CUDA (now
R6), "R6" meant opt-in local pair collection & local fine-tuning (now R7), and
"R7" meant sketch one-time paid automation (now R8). ADR-0081 removed
subscription Premium and background collection; ADR-0087 restored opt-in
local-only pair collection and strictly local off-app DIY fine-tuning (now R7);
ADR-0088 sketched optional one-time paid automation of that same workflow (now
R8); ADR-0089 opened cross-platform limits/builds as R3 (expanded by ADR-0093
to add desktop Firefox and Firefox for Android companion app alongside desktop
Chrome); ADR-0091 opened catalog-driven engine optimization as R4 (expanded
by ADR-0093 to include Android `arm64` CPU); and **ADR-0095 swapped R3 and R4**
so Apple-first OSIE engine optimization runs in **R3** (`R3-00a`..`R3-08`,
Mac + iPad only with Linux screening) while multi-platform Chrome & Firefox +
Vulkan/Android optimization runs in **R4** (`R4-01`..`R4-08`, still unlocking
R5). These historical records keep their text; this paragraph is how to read them.

**[design choice]** Each release retains earlier protections. Partial coverage
above is not a claim that the complete requirement ships early. R1 has no
training, distillation or dataset-tuning code. Runtime preparation of a prebuilt artifact is not training,
and neither is the project's weight-preserving vocabulary trim and quantization
of pico that produces the iOS default, which runs outside the app and outside
the product repository: early R1 (`071`) produces the Q8_0 trim in
`unpolar-inference`, and late R1 (`071c`–`071f`,
[ADR-0077](adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md))
creates `github.com/bajor/unpolar-post-training` solely for deterministic
weight-preserving BF16 vocab trim + single-step Q4 quantization (while full
open model tuning waits for R6); cards 071a and 072a fetch and validate it
inline in `unpolar` and `unpolar-release` (`MODEL-02`, `decisions check`;
`.github/workflows/model-artifact.yml` activates in R5+), and it is referenced
by digest, never committed (HYG-01).

**[assumption / R1 blocker]** Compatible prebuilt defaults exist for both profiles.
The Mac default is stock pico. The iOS default `pico-t` is trimmed, and its
artifact and footprint are measured
([M-2026-11-24](measurements/2026-11-24-decision-runtime-spike/index.md)), but it
must still pass the device checks and the qualifying tier of the spike before R1
ships inference. If it fails, the iOS default is
a distilled student: that is an early training step, which needs a product-owner
decision before it is built; do not build it silently or relax the import
contract to make the milestone pass, and until an iOS default qualifies, R1 TestFlight external beta
ships **macOS only** (never submit a non-functional iOS/iPadOS binary without
filtering, which violates Apple Beta App Review / App Review Guidelines 2.1 and 4.2;
[ADR-0064](adr/0064-architecture-review-hardening.md), [ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md)). The R6 pipeline may later
produce defaults.
R1 validation owns its checks; R6 training tools reuse them, not the reverse.
Release boundaries are enforced by REL-01 in [section 20](20-enforcement.md).

**[user requirement, 2026-12-08 UTC]** R1 bundles `x` and `instagram`, with
independent per-site switches and Safari access; YouTube is not planned for R1
([ADR-0062](adr/0062-r1-bundles-x-and-instagram.md)).
**[recommendation]** Later releases add bundled sites one at a time, each with
its own fixtures and journeys ([section 6](06-plugin-architecture.md#site-plugins)).
The switches ship with the R1 plugins, so adding a site never changes the
settings model. Imported sites come after the `x` plugin, because the
site-document engine implements the contract that plugin establishes.
Every requirement in section 2 is kept; this table only orders delivery.

## 25.5 Existing shared-infrastructure drafts

The 2026-11-10 drafts in `bajor/tools-configs` (PRs #85, #86, #88 to #92) target
the old skills home. Recommendation: move the four generic Apple skills to
`bajor/skills` as new PRs, then close the `tools-configs` drafts. The
`bajor/github-workflows` draft PR #15 (request-and-wait verification adapter)
belongs to the replaced trusted-collector design; close it unless a second use
appears.
