---
type: Plan
status: Proposed
---
# 25. Bootstrap roadmap

**[design choice]** Build the gates needed for each release before its features.
Each PR below is one Entire trail change in `github.com/bajor/unpolar`, readable in
under 15 minutes, numbered by merge order. Nothing here is implemented yet.

**[user requirement, 2026-12-06; amended 2026-12-11 by ADR-0071]** R1 is
inference only and the
[optimization program](34-inference-optimization.md) follows it; collection,
imported sites, custom model import, export and training wait for R2
([ADR-0055](adr/0055-inference-only-until-dss-2027.md)).
**[user requirement, 2026-12-17 and 2026-12-18]** R2 ships after R1 and before
the owner's talk at Data Science Summit AI Edition in June 2027, and the talk
shows the project's own Rust engine on existing kernels, which replaces
llama.cpp in R2 ([ADR-0075](adr/0075-r2-before-the-talk-and-one-rust-engine.md)).
R1 has no iCloud sync, and from R2 optional private iCloud capture sync carries
only collected data ([ADR-0063](adr/0063-icloud-syncs-only-collected-data.md),
[ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).
**Hard R2 pre-implementation blocker:** finishing and approving the generalized
custom-model (non-basal) verification and import architecture
([section 36](36-custom-model-verification-and-import.md),
[BYOM-01](r2-delivery/tasks/BYOM-01-custom-model-verification-architecture.md))
blocks all R2 implementation.
The bootstrap rows below that serve only collection, in [2/8] and [4/8], are
deferred with their backlog cards.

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
           R2: own engine, imports, collection, sync, export, training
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
| [2/8] Static gates and GitHub Actions | LINT-01 (including suppression bans, replacing CMT-01, ADR-0064), SIZE-01, DEP-01, GEN-01, HYG-01 via shared `github-workflows` tag; inference PERF-03, PERF-04, PERF-05 and BUDGET-04; `gen-steps`, generated `.github/workflows/ci.yml`, protected release/tier scope and `policy-gate` + `policy-approval`; GitHub Branch Ruleset requiring `ci-gate` | An inline lint suppression, a 1,001-line file and stale workflow fail; R1 cannot select collection, sync, export or training dependencies; a `.github/workflows/` change holds `policy-approval` in `waiting` on Environment `protected-paths` |
| [3/8] Apple skeleton | `Package.swift`; Xcode project with iOS, iPadOS and macOS app plus Safari Web Extension; Swift 6 strict settings, warnings as errors, SwiftLint; one empty `Domain` target with native Swift Testing behavioral/property tests (section 27) | A warning fails the build; a `Date()` call in `Domain` fails PURE-01; simulator test runs on GitHub-hosted `macos-26` |
| [4/8] Performance harness (collection deferred) | Device-lab agent, Safari scroll and battery harness; R1 nightly and release inference checks (collection redaction/storage benchmarks are deferred to R2 Free, ADR-0055, ADR-0071) | Measure inference memory, latency, responsiveness and energy on the floor devices in group I of the [R1 backlog](r1-delivery/README.md) |
| [5/8] Web extension and contracts | pnpm workspace; strict `tsconfig`; ESLint config; vitest and fast-check; `shared/contracts` golden fixtures with Swift and TypeScript round-trip tests; `tools/repo gen-sites` reading the pinned `@unpolar/sites` release (`github.com/bajor/unpolar-sites`) for the site catalog and manifest entries; a recorded simulator and device check of the R1 Safari assumptions in section 6 (popup on iOS, `permissions.contains`, `visibilitychange`/focus/tab-activation return to Safari — `optional_host_permissions` is forbidden in R1 and waits for R2, [ADR-0064](adr/0064-architecture-review-hardening.md)), owned by backlog cards 020a and 023 | A fixture field rename fails CON-01 on both sides; an inline `eslint-disable` fails; `<all_urls>` or `optional_host_permissions` in the R1 manifest fails SITE-01 |
| [6/8] Skills | `skills.lock.json`; `make skills-sync`; SKL-01; harness links; local `verify-unpolar` skeleton (`add-feature-module` remains an optional R2+ draft per [section 21](21-skills.md)); R1 `perf-check` adapted and qualified in task P09, which absorbed task 026b, not copied unchanged from the full-V1 draft | Editing a vendored skill fails; a fresh session discovers the skills; R1 performance qualification rejects missing/degraded physical evidence |
| [7/8] Harness hooks | Claude Code `PreToolUse` deny list and `Stop` hook; Codex, OpenCode and Antigravity CLI equivalents where supported | `git commit --no-verify` is denied; the agent cannot stop with a failing check |
| [8/8] Traceability and nightly mutation | TRACE-01 over the REQ table; TINV-01; Stryker incremental and mutmut on changed files in nightly (`MUT-01` nightly/R2 per [ADR-0064](adr/0064-architecture-review-hardening.md)); muter qualification for Swift | An untested REQ ID fails; a removed test blocks; nightly mutation detects surviving mutants in domain files |

## 25.3 Phase 0: feasibility measurement

**[design choice]** R1 measures and verifies its state window, lifecycle and
store eligibility before it ships, including the floor-iPad TestFlight install
in section 29.5; the collection path and redaction wait with collection
([ADR-0055](adr/0055-inference-only-until-dss-2027.md)). Since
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
`BasalRuntime` qualifying tier (`078`), mandatory 6 GB RAM iPhone real-load
Jetsam/`mmap` gate (`078p`), persistent macOS XPC service (`072m`), energy
(`079`) and scroll arrival rate (`33.6`). No quality measurement is added here:
the stock models R1 ships are not measured, and the pipeline measures the models
it trains from R2 (8.9). Before R1 ships inference, add the inference harness,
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

**[user requirement, 2026-11-17; amended 2026-12-11 by ADR-0071]** This is the
authoritative delivery order. V1 denotes the free product. Under
[ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md),
R1 is free inference only, R2 is 100% free and open source (BYOM after `BYOM-01`,
opt-in collection/capture sync/local self-export, DTI, imported sites), and all
paid Premium features move to **R3 or later**.

| Release | Scope | Requirement coverage added |
|---|---|---|
| R1 | **Inference only [user requirement, 2026-12-06] ([ADR-0055](adr/0055-inference-only-until-dss-2027.md)):** Apple apps and Safari extension; `consent` for the mandatory agreement; `filter-settings` and `content-filtering` for extraction and site controls (`x` and `instagram` authored in `github.com/bajor/unpolar-sites` and pinned over HTTPS from `github.com/bajor/unpolar-sites`, [ADR-0062](adr/0062-r1-bundles-x-and-instagram.md), [ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md)); `content-filtering` inference and dim/reveal ([ADR-0034](adr/0034-inference-ships-in-r1.md)); `filter-settings` user filters with the editor, "Try it" on text the user types or pastes, and the starter library; `model-management` with the decision engine pinned from `github.com/bajor/unpolar-inference` ([ADR-0037](adr/0037-inference-repository.md)), bundled prebuilt platform defaults (`basal-omni-pico-Q8_0` on macOS and `pico-t` on iOS/iPadOS, which the inference repository produces), provenance and the atomic activation of a prepared default. **Executable delivery contract:** [r1-delivery-contract.md](r1-delivery/r1-delivery-contract.md) and [r1-delivery-contract.yaml](specs/r1-delivery-contract.yaml) map every R1 portion below to its owner, acceptance case, gate, and task card. **Website [user requirement, 2026-12-01; amended 2026-12-10]:** a static project website, built from the release's own files, that says plainly where the code is, how unpolar works, which licenses apply, how it uses data through the Privacy Policy as shipped, and publishes form-free testing invitations (static Apple TestFlight links in `065`, [ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md)). **Release channel [user requirement, 2026-12-10]:** R1 concludes with an owner-authorized **Apple TestFlight external beta** release rather than public App Store submission ([ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md)); public App Store publication moves after R1 | REQ-AGENCY (filters and site controls), REQ-SITE-CHOICE (bundled plugins), REQ-EFFICIENCY, REQ-DEVICE-FLOOR, REQ-NO-COLLECTION, REQ-SENSITIVE-BY-DEFAULT (filters), REQ-INFORMED-CONSENT, REQ-FREE and REQ-OPEN-SOURCE for shipped functionality, REQ-LOCAL-INFERENCE, REQ-REVEAL-PRECEDENCE, REQ-USER-FILTERS, REQ-MODEL-ATOMIC (prepared defaults), REQ-MODEL-CHOICE (stock defaults), REQ-ONE-TRAINING (derived iOS default), REQ-BASAL-MODELS, REQ-RUNTIME-PROMPTS (state window and inference), REQ-COMMERCIAL-USE (bundled assets), REQ-CONFIG-SYNC (no iCloud sync) |
| R2 (Free & Open Source) | After R1 and before the June 2027 talk ([ADR-0075](adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and **gated by the hard pre-implementation design blocker `BYOM-01`** ([section 36](36-custom-model-verification-and-import.md), [ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md), [ADR-0074](adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md)): **100% Free & Open Source (Apache-2.0)** — **Modular Rust Engine Core (track ENG, `ENG-01`..`ENG-06`)** with pluggable compile-time-selectable backend adapters (Apple CPU/Accelerate, macOS Metal, Windows/Linux CUDA, `ANE-01` Core ML slot; existing kernels only, none of the project's own; `ENG-05` removes llama.cpp, [ADR-0075](adr/0075-r2-before-the-talk-and-one-rust-engine.md)), independent selectable tokenizer enforcing Single Vocab Ownership and 3-tier deterministic compatibility checks (`TOK-02`), and declarative build configurator with post-build `forbidden_links` checks (`BUILD-01`), gated by physical `floor-ipad` spike `ENG-01`, modular so it can later be built natively for other platforms and device classes, with no regression in any engine configuration of the device pool (`PERF-13`, [ADR-0076](adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md)); **Bring Your Own Model (track BYOM)** plugging any custom model (not only `basal`) into iOS/iPadOS and macOS if it passes all device, memory (`<= 124 MiB` iOS / `<= 730 MiB` macOS), file-size (`<= 572 MiB` / `<= 858 MiB`), context, latency, safety and decision-contract checks, with independent platform choice and atomic rollback; **free explicit opt-in data collection, optional private-iCloud capture sync (collected records only, [ADR-0063](adr/0063-icloud-syncs-only-collected-data.md)) and previewed local self-export (track COL)** (`github.com/bajor/unpolar`, Apache-2.0); future `InferencePort` / `DecisionEngine` milestones: [deterministic inference qualification](35-deterministic-inference.md) (track DTI, `DEC-03`) and **Core ML / ANE (`MLState`) fallback backend** ([ANE-01](r2-delivery/tasks/ANE-01-coreml-ane-mlstate-backend.md), [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)); imported site documents (`080`–`082a`); Track D publishing exact bundled artifacts and linking them from the website; and standalone Apache-2.0 `github.com/bajor/unpolar-training`. Zero paid Premium features in R2 | REQ-USER-MODELS (any compliant model), REQ-COLLECTION-CHOICE, REQ-MINUS-UNDO, REQ-PII-REDACTION, REQ-DATA-VISIBILITY, REQ-CONFIG-SYNC (opt-in capture records), REQ-TRANSFER-CONSENT (local self-export), REQ-ENCRYPTED-TRANSIT (model delivery & local handoff disclosure), REQ-DETERMINISTIC-INFERENCE, REQ-IMPORTED-SITES, REQ-SITE-CHOICE (imported documents), REQ-FREE |
| R3 (or later, Premium only) | **All Premium features move to R3 or later** ([ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)): **managed cloud personal training** (`REQ-PREMIUM-DATA-TRAINING`) — consented HTTPS upload to the Premium service, managed clustering/fine-tuning/derivation/measurement orchestration (reusing Apache-2.0 `github.com/bajor/unpolar-training`), suggestions, retraining triggers, billing and delivered-model history (`REQ-PREMIUM-MODEL-HISTORY`). Closed product implementations live in `github.com/bajor/unpolar-premium`. Premium access and separate per-transfer consent are required before provider uploads or managed jobs; all R1 and R2 capabilities (local filtering, custom model import, opt-in collection, capture sync, local self-export and provider erasure) survive expiry | REQ-PREMIUM-DATA-TRAINING, REQ-TRANSFER-CONSENT (provider upload), REQ-ENCRYPTED-TRANSIT (provider HTTPS), REQ-PERSONAL-OPTIN, REQ-SYSTEM-LABELING, REQ-ONE-TRAINING, REQ-BASAL-MODELS (project/Premium training), REQ-COMMERCIAL-USE (training inputs), REQ-MODEL-CHOICE (dataset-tuned), REQ-MEASURED-RELEASE, REQ-MODEL-COMPARISON, REQ-PREMIUM-SAME-TOOLS, REQ-PREMIUM-MODEL-HISTORY |

**Release names [user requirement, 2026-12-01; amended 2026-12-06, 2026-12-11 by ADR-0071 and 2026-12-18 by ADR-0075].**
The release identifiers are **R1**, **R2** and **R3**:
- **R1** (before the June 2027 talk): free inference only (`ADR-0055`).
- **R2** (after R1 and `BYOM-01`, before the June 2027 talk; `ADR-0075`): 100%
  free and open source (the project's own Rust engine, which replaces
  llama.cpp; custom non-basal/basal model import, explicit opt-in collection, private
  iCloud capture sync, local self-export, deterministic inference and imported
  site documents; `ADR-0071`).
- **R3** (or later): all paid Premium features (managed cloud personal training,
  provider upload, billing and delivered-model history; amending
  [ADR-0049](adr/0049-training-ships-in-r2.md) and
  [ADR-0058](adr/0058-premium-collection-and-training.md)).
**[design choice]** In ADR-0001 to ADR-0048, apart from amendment notes
dated 2026-12-01 or later, and in a document or trail dated before
2026-12-01, "R2" means scope now listed under R1, and "R3" meant the earlier
export/training scope now split between R2 Free (collection/sync/self-export)
and R3 Premium (managed cloud training). These records keep their text; this
paragraph is how to read them.

When free R2 opt-in collection ships, its local removal includes
user-controlled [retention](09-data-architecture.md#retention-policy),
disabled by default. Both R2 free local self-export and R3+ Premium provider
upload use the [indexed batch export](32-secure-training-model-delivery.md#323-version-1-dataset-and-provider-protocol).

**[design choice]** Each release retains earlier protections. Partial coverage
above is not a claim that the complete requirement ships early. R1 has no
export, training, distillation or dataset-tuning code, and no clustering or
suggested filters. Runtime preparation of a prebuilt artifact is not training,
and neither is the project's one-time vocabulary trim of pico that produces the
iOS default, which runs outside the app and outside the product repository:
since [ADR-0055](adr/0055-inference-only-until-dss-2027.md) the inference
repository produces that artifact for R1 (card 071), because R1 creates no
training repository; cards 071a and 072a fetch and validate it inline in
`unpolar` and `unpolar-release` (`MODEL-02`, `decisions check`; `.github/workflows/model-artifact.yml` activates in R2+), and it is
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
[ADR-0064](adr/0064-architecture-review-hardening.md), [ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md)). The R2 pipeline may later
produce defaults.
R1 validation owns its checks; R2 training tools reuse them, not the reverse.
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
