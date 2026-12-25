---
type: Plan
status: Proposed
---
# 25. Bootstrap roadmap

**[design choice]** Build the gates needed for each release before its features.
Each PR below is one Entire trail change in `github.com/bajor/unpolar`, readable in
under 15 minutes, numbered by merge order. Nothing here is implemented yet.

**[user requirement, 2026-12-06; amended 2026-12-11 by ADR-0071, 2026-12-21
by ADR-0081, and 2026-12-24 by ADR-0084]** R1 is inference only and the
[optimization program](34-inference-optimization.md) follows it; R2 ships the
project's own Rust engine before the June 2027 talk; imported sites, Core ML
ANE, and custom model import (BYOM) wait for R3; and the project's open model
tuning and full CUDA builds wait for R4
([ADR-0055](adr/0055-inference-only-until-dss-2027.md),
[ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
[ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)).
**[user requirement, 2026-12-17 and 2026-12-18]** R2 ships after R1 and before
the owner's talk at Data Science Summit AI Edition in June 2027, and the talk
shows the project's own Rust engine on existing kernels, which replaces
llama.cpp in R2 ([ADR-0075](adr/0075-r2-before-the-talk-and-one-rust-engine.md)).
No release has iCloud sync, data collection or Premium ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
**Hard R3 pre-implementation blocker:** finishing and approving the generalized
custom-model (non-basal) verification and import architecture
([section 36](36-custom-model-verification-and-import.md),
[BYOM-01](r2-delivery/tasks/BYOM-01-custom-model-verification-architecture.md))
blocks all R3 implementation (R2 engine-first cards are unblocked from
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
           R1 inference --> optimization program (34) --> talk, June 2027
            |                                               ^
            v                                               |
           R2: own Rust engine (unblocked from BYOM-01) ----+
            |
            v
           R3: BYOM custom dense models, Core ML ANE, imported sites
            |
            v
           R4: open model tuning on public datasets, full CUDA builds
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

The [R2 agent backlog](r2-delivery/README.md) plans the training framework
as loops, from one run end to end to runs on a schedule. Its first loops
publish runs, not releases, because `measure` waits for the constants study
(8.9).

| PR | Scope | Acceptance (each needs a seeded failure that the new gate catches) |
|---|---|---|
| [1/8] Skeleton | Create `github.com/bajor/unpolar`; pin `github.com/bajor/unpolar-architecture` via protected `architecture.lock.json` and sync read-only `docs/architecture/` offline reference (`ADR-0067`; `unpolar-architecture` stays permanently alive as orchestrator and is never archived); root `AGENTS.md`, `CLAUDE.md`; `Makefile`; empty `modules.yaml`; `tools/repo` with `affected`, `impact`, `changed-files`, `sync-architecture`, ownership check and tests; `.githooks` installed by `make bootstrap` | An unowned file fails `make check-fast`; `make impact` explains a selection; `unpolar-architecture` remains live as the project orchestrator |
| [2/8] Static gates and GitHub Actions | LINT-01 (including suppression bans, replacing CMT-01, ADR-0064), SIZE-01, DEP-01, GEN-01, HYG-01 via shared `github-workflows` tag; inference PERF-03, PERF-04, PERF-05 and BUDGET-04; `gen-steps`, generated `.github/workflows/ci.yml`, protected release scope and `policy-gate` + `policy-approval`; GitHub Branch Ruleset requiring `ci-gate` | An inline lint suppression, a 1,001-line file and stale workflow fail; no release can select collection, sync or export dependencies, and R1, R2 or R3 no training dependency; a `.github/workflows/` change holds `policy-approval` in `waiting` on Environment `protected-paths` |
| [3/8] Apple skeleton | `Package.swift`; Xcode project with iOS, iPadOS and macOS app plus Safari Web Extension; Swift 6 strict settings, warnings as errors, SwiftLint; one empty `Domain` target with native Swift Testing behavioral/property tests (section 27) | A warning fails the build; a `Date()` call in `Domain` fails PURE-01; simulator test runs on GitHub-hosted `macos-26` |
| [4/8] Performance harness | Device-lab agent, Safari scroll and battery harness; R1 nightly and release inference checks (no collection redaction or storage benchmarks, ADR-0081) | Measure inference memory, latency, responsiveness and energy on the floor devices in group I of the [R1 backlog](r1-delivery/README.md) |
| [5/8] Web extension and contracts | pnpm workspace; strict `tsconfig`; ESLint config; vitest and fast-check; `shared/contracts` golden fixtures with Swift and TypeScript round-trip tests; `tools/repo gen-sites` reading the pinned `@unpolar/sites` release (`github.com/bajor/unpolar-sites`) for the site catalog and manifest entries; a recorded simulator and device check of the R1 Safari assumptions in section 6 (popup on iOS, `permissions.contains`, `visibilitychange`/focus/tab-activation return to Safari — `optional_host_permissions` is forbidden in R1/R2 and waits for R3, [ADR-0064](adr/0064-architecture-review-hardening.md), [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)), owned by backlog cards 020a and 023 | A fixture field rename fails CON-01 on both sides; an inline `eslint-disable` fails; `<all_urls>` or `optional_host_permissions` in the R1 manifest fails SITE-01 |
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
it trains from R4 (8.9, [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)). Before R1 ships inference, add the inference harness,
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
by ADR-0081 and 2026-12-24 by ADR-0083 and ADR-0084]** This is the authoritative
delivery order. Every release is free and open source. R1 is inference only; R2
ships the project's own Rust engine before the June 2027 talk (unblocked from
`BYOM-01`); R3 adds BYOM after `BYOM-01`, Core ML ANE, and imported sites
(deterministic inference is withdrawn by
[ADR-0083](adr/0083-withdraw-deterministic-inference.md)); R4 is full CUDA
engine builds and the project's open model tuning and publication of its models.
No release has Premium, data collection, export or iCloud sync
([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).

| Release | Scope | Requirement coverage added |
|---|---|---|
| R1 | **Inference only [user requirement, 2026-12-06] ([ADR-0055](adr/0055-inference-only-until-dss-2027.md)):** Apple apps and Safari extension; `consent` for the mandatory agreement; `filter-settings` and `content-filtering` for extraction and site controls (`x` and `instagram` authored in `github.com/bajor/unpolar-sites` and pinned over HTTPS from `github.com/bajor/unpolar-sites`, [ADR-0062](adr/0062-r1-bundles-x-and-instagram.md), [ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md)); `content-filtering` inference and dim/reveal ([ADR-0034](adr/0034-inference-ships-in-r1.md)); `filter-settings` user filters with the editor, "Try it" on text the user types or pastes, and the starter library; `model-management` with the decision engine pinned from `github.com/bajor/unpolar-inference` ([ADR-0037](adr/0037-inference-repository.md)), bundled prebuilt platform defaults (`basal-omni-pico-Q8_0` on macOS and `pico-t` on iOS/iPadOS, which the inference repository produces), provenance and the atomic activation of a prepared default. **Executable delivery contract:** [r1-delivery-contract.md](r1-delivery/r1-delivery-contract.md) and [r1-delivery-contract.yaml](specs/r1-delivery-contract.yaml) map every R1 portion below to its owner, acceptance case, gate, and task card. **Website [user requirement, 2026-12-01; amended 2026-12-10]:** a static project website, built from the release's own files, that says plainly where the code is, how unpolar works, which licenses apply, how it uses data through the Privacy Policy as shipped, and publishes form-free testing invitations (static Apple TestFlight links in `065`, [ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md)). **Release channel [user requirement, 2026-12-10]:** R1 concludes with an owner-authorized **Apple TestFlight external beta** release rather than public App Store submission ([ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md)); public App Store publication moves after R1 | REQ-AGENCY (filters and site controls), REQ-SITE-CHOICE (bundled plugins), REQ-EFFICIENCY, REQ-DEVICE-FLOOR, REQ-NO-COLLECTION, REQ-SENSITIVE-BY-DEFAULT (filters), REQ-INFORMED-CONSENT, REQ-FREE and REQ-OPEN-SOURCE for shipped functionality, REQ-LOCAL-INFERENCE, REQ-REVEAL-PRECEDENCE, REQ-USER-FILTERS, REQ-MODEL-ATOMIC (prepared defaults), REQ-MODEL-CHOICE (stock defaults), REQ-ONE-TRAINING (derived iOS default), REQ-BASAL-MODELS, REQ-RUNTIME-PROMPTS (state window and inference), REQ-COMMERCIAL-USE (bundled assets), REQ-CONFIG-SYNC (nothing syncs) |
| R2 | **Own Rust Engine (Engine-first, immediately after R1 `065-bdd` and before the June 2027 talk, unblocked from `BYOM-01`)** ([ADR-0074](adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md), [ADR-0075](adr/0075-r2-before-the-talk-and-one-rust-engine.md), [ADR-0076](adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md), [ADR-0080](adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md), [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)): **100% Free & Open Source (Apache-2.0)** — modular Rust inference core (`ENG-01`..`ENG-06`, `ENG-02a`, `FV-01`..`FV-03`, `PERF-R2-01/02`, `POL-R2-01`, `CI-R2-01`, `DEAD-R2-01`, `ARCH-SYNC-R2-01`, optional `BMB-R2-01`) with pragmatic Rust type-level design (`ENG-02a`), pluggable compile-time-selectable backend adapters (Apple CPU/Accelerate, macOS Metal, Linux `cargo check` portability; existing kernels only with `POL-01`-protected `ggml.patches[]`; `ENG-05` removes llama.cpp; full `windows-cuda`/`linux-cuda` builds move to R4 `ENG-R4-01`), independent `tok-bpe-bytelevel` tokenizer enforcing Single Vocab Ownership and 3-tier deterministic compatibility checks (`TOK-02`; `tok-unigram-spm`/`tok-wordpiece` defer to R3/R4), declarative build configurator (`BUILD-01`), dual-threshold Static Arena `verify_plan` (`124`/`115 MiB`) + `TrackingSystemAlloc` + C/C++ `libmalloc` guard + blocking `TCB-01`, correctness-first full `Kani`/`Miri`/`cargo-fuzz` (`FORM-02`) and `EngineSessionIsolation.tla` (`FORM-01`), dual-baseline 4-phase `PERF-13`, and engine optimization cards (`O12`, `O14`, `O15`). Zero training code, paid feature, BYOM, or data collection in R2; deterministic inference (`REQ-DETERMINISTIC-INFERENCE`, `DEC-03`) is withdrawn ([ADR-0083](adr/0083-withdraw-deterministic-inference.md)) | REQ-EFFICIENCY (own Rust engine, Static Arena, `TCB-01`, `PERF-13`), REQ-LOCAL-INFERENCE (llama.cpp removed), REQ-FREE, REQ-OPEN-SOURCE |
| R3 | **BYOM, Core ML ANE, and Imported Sites (gated by `BYOM-01`, scheduled after DSS 2027 or immediately if R2 finishes ahead of schedule)** ([ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md), [ADR-0082](adr/0082-dense-models-only-no-moe.md), [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)): **100% Free & Open Source (Apache-2.0)** — **Bring Your Own Model (`BYOM-01`..`BYOM-06`, `077`, `FV-04`)** plugging any compliant dense model into iOS/iPadOS and macOS over the R2 Rust engine (dense-only admission refusing MoE, optional `tok-unigram-spm`/`tok-wordpiece` if needed by a BYOM model), **Core ML / ANE (`MLState`) fallback backend** ([ANE-01](r2-delivery/tasks/ANE-01-coreml-ane-mlstate-backend.md)), imported site documents (`080`–`082a`), and Bombadil Safari recheck (`BMB-R3-01`). Zero training code, paid feature, or data collection in R3 | REQ-USER-MODELS (any compliant dense model), REQ-MODEL-CHOICE (imported models), REQ-IMPORTED-SITES, REQ-SITE-CHOICE (imported documents), REQ-FREE |
| R4 | **The project's open model tuning & full CUDA engine builds [user requirement, 2026-12-21; amended 2026-12-24] ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)):** full `windows-cuda` and `linux-cuda` engine builds and CI runners (`ENG-R4-01`), plus the Apache-2.0 training framework `github.com/bajor/unpolar-post-training` (`066b`/`066e`/`066f`/`066h`/`066j`/`078d`) and its loops L0, L1, L2 and L5 fine-tuning basal starting models on openly licensed public datasets, training the Mac model once and deriving the iPhone and iPad model, measuring every trained model against its original and against the project's earlier releases, and publishing each release with its framework tag, recipe and constants, dataset revisions and digests, run report, measurement record, datasheet and model card on public Hugging Face, linked from the website (track D, `D-01`, `D-02`). The user downloads a release file, imports it and chooses it in the app on each device; the app downloads no model | REQ-OPEN-TRAINING, REQ-ONE-TRAINING, REQ-BASAL-MODELS (project training), REQ-COMMERCIAL-USE (training inputs), REQ-PII-REDACTION (project corpora), REQ-MODEL-CHOICE (project releases), REQ-MEASURED-RELEASE, REQ-MODEL-COMPARISON |

**Release names [user requirement, 2026-12-01; amended 2026-12-06, 2026-12-11 by ADR-0071, 2026-12-18 by ADR-0075, 2026-12-21 by ADR-0081, and 2026-12-24 by ADR-0084].**
The release identifiers are **R1**, **R2**, **R3** and **R4**:
- **R1** (before the June 2027 talk): free inference only (`ADR-0055`).
- **R2** (immediately after R1, before the June 2027 talk, unblocked from
  `BYOM-01`, `ADR-0075`, `ADR-0084`): the project's own Rust engine, replacing
  llama.cpp, with Static Arena, pragmatic type-level design, correctness-first
  formal verification, and `PERF-13`.
- **R3** (after `BYOM-01` and `ENG-05`, after the talk or earlier if R2
  finishes ahead of schedule, `ADR-0071`, `ADR-0083`, `ADR-0084`): custom dense
  model import (BYOM), Core ML ANE, and imported site documents.
- **R4**: full `windows-cuda`/`linux-cuda` engine builds (`ENG-R4-01`), the
  project's open model tuning on public datasets, and the publication of its
  models (`ADR-0081`, `ADR-0084`, amending
  [ADR-0049](adr/0049-training-ships-in-r2.md)).
**[design choice]** In ADR-0001 to ADR-0048, apart from amendment notes
dated 2026-12-01 or later, and in a document or trail dated before
2026-12-01, "R2" means scope now listed under R1, and "R3" meant the earlier
export/training scope. In ADR-0049 to ADR-0083 (before ADR-0084's 4-release
split), "R2" combined what is now R2 (engine) + R3 (BYOM/ANE/imported sites),
and "R3" meant what is now R4 (open model tuning). Since ADR-0081 no release
collects data or has Premium. These historical records keep their text; this
paragraph is how to read them.

**[design choice]** Each release retains earlier protections. Partial coverage
above is not a claim that the complete requirement ships early. R1 has no
training, distillation or dataset-tuning code. Runtime preparation of a prebuilt artifact is not training,
and neither is the project's one-time vocabulary trim of pico that produces the
iOS default, which runs outside the app and outside the product repository:
since [ADR-0055](adr/0055-inference-only-until-dss-2027.md) the inference
repository produces that artifact for R1 (card 071), because R1 creates no
training repository; cards 071a and 072a fetch and validate it inline in
`unpolar` and `unpolar-release` (`MODEL-02`, `decisions check`; `.github/workflows/model-artifact.yml` activates in R3+), and it is
referenced by digest, never committed (HYG-01).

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
[ADR-0064](adr/0064-architecture-review-hardening.md), [ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md)). The R4 pipeline may later
produce defaults.
R1 validation owns its checks; R4 training tools reuse them, not the reverse.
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
