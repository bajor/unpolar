---
type: Specification
status: Proposed
---
# Executable R1 delivery contract

**[design choice]** This document and its machine-readable companion
[r1-delivery-contract.yaml](../specs/r1-delivery-contract.yaml) settle what an
agent must prove to deliver R1, without changing product intent or redefining
any requirement ID. Every requirement ID is defined once in
[section 2](../02-product-business-architecture.md#stable-requirement-references),
ordered across releases in
[section 25.4](../25-roadmap.md#254-releases-after-bootstrap), and enforced by
gates defined in [section 20.3](../20-enforcement.md#203-gate-catalog).

`github.com/bajor/unpolar-architecture` stays permanently live as the project-wide
orchestrator ([ADR-0067](../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)).
Task `008` pins this repository in `github.com/bajor/unpolar`'s `architecture.lock.json`
and syncs the read-only snapshot under `docs/architecture/` via
`tools/repo sync-architecture`. Task `P01` owns the first connected,
policy-gated foundation merge in `github.com/bajor/unpolar`.

## Scope and boundaries

**[user requirement]** Until the mid-2027 milestone, R1 is free, local, on-device inference only
([ADR-0055](../adr/0055-inference-only.md)), concluding with an
owner-authorized Apple TestFlight external beta release and static website
testing invitations ([ADR-0069](../adr/0069-r1-testflight-beta-and-website-invitations.md)).

- **R1 bundled & imported sites:** bundled defaults `x` and `instagram` plus
  the declarative `format: 1` site-document contract (`080`) and
  `site-document-engine` (`082`), authored in `github.com/bajor/unpolar-sites`
  and pinned as immutable HTTPS release tarballs from
  `github.com/bajor/unpolar-sites`
  ([ADR-0062](../adr/0062-r1-bundles-x-and-instagram.md),
  [ADR-0068](../adr/0068-sites-repository-in-r1-and-github-releases.md),
  [ADR-0098](../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)).
  No local `features/content-filtering/sites/` directory enters R1; R1's Safari
  Web Extension manifest declares exact `"optional_host_permissions":
  ["https://*/*"]` (zero `<all_urls>` in required permissions).
- **R1 inference and shipped model assets (Group I):** listed apart from the
  R2–R8 obligations in
  [r1-delivery-contract.yaml](../specs/r1-delivery-contract.yaml) under
  `r1_group_i_obligations`. R1 ships strictly the two scheduled prebuilt
  defaults: `pico-t` (`ios-decision`, derived once from `basal-omni-pico` in
  `github.com/bajor/unpolar-inference`, <= 600 MB) and `basal-omni-pico-Q8_0`
  (`macos-decision`, stock upstream GGUF, <= 900 MB)
  ([ADR-0034](../adr/0034-inference-ships-in-r1.md),
  [ADR-0037](../adr/0037-inference-repository.md)).
- **R1 state window:** model-independent `storage_char_limit: 1200` Unicode
  scalar characters and `item_text_byte_cap: 2400` UTF-8 bytes, paired with
  `PromptFitPort` `min_post_token_allowance: 600` at filter save
  ([ADR-0064](../adr/0064-architecture-review-hardening.md),
  [ADR-0067](../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md),
  confirmed in task [026c](tasks/026c-collection-decisions.md)).
- **Scope that no release has:** Premium, data collection (collection
  choice, minus/undo, OK samples, capture storage, on-device redaction,
  retention), iCloud sync, export and personal training
  ([ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)). R1 stays as scoped
  ([ADR-0055](../adr/0055-inference-only.md)); `REL-01`,
  `CFG-01` and `FREE-01` keep these out of every later release closure too.
- **Excluded R6 scope:** the project's open model tuning
  (`REQ-OPEN-TRAINING`, `OPEN-01`), its training, measurement and
  publication gates, and the import of its releases map to zero R1 tasks
  and zero R1 gate cases ([ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
- **Excluded R2 free additions:** imported
  site documents (`SITE-02`, `080`–`082a`), and free model import/rollback
  (`MODEL-06`, `MODEL-07`, `MODEL-09`, `077`) map to zero R1 tasks and zero R1
  gate cases.

## Requirement obligation map

**[design choice]** The single authoritative machine-readable mapping lives in
[r1-delivery-contract.yaml](../specs/r1-delivery-contract.yaml), partitioned
into three disjoint sections so Group I inference never mixes with later
model import, imported sites or training:

| Section in `r1-delivery-contract.yaml` | Count | Scope | Model assets / Target track |
|---|---:|---|---|
| `r1_core_obligations` | 10 | Core R1 product, sites, floor, privacy, consent, free/OSS, licensing, and no-sync portions from section 25.4 | Bundled `x` and `instagram`; zero CloudKit/iCloud |
| `r1_group_i_obligations` | 9 | R1 Group I inference, reveal precedence, EN/PL filters, prepared defaults, basal format-2, runtime prompts, and efficiency portions | Strictly `pico-t` and `basal-omni-pico-Q8_0` |
| `excluded_r2_and_premium_obligations` (historical key name; no Premium exists) | 14 | Every R2 addition (`imported_sites`, `model_import`), the R6 open model tuning (`training`, including the corpus scrub), and the R2+ no-export and no-sync checks (`export`, `sync`) | `r1_tasks: []`, `r1_gates: []`; no-sync -> `CFG-01` on every later closure; R6 -> `OPEN-01` |

Every R1 obligation names one owning module from
[section 5.4](../05-monorepo.md#54-module-registry), one observable acceptance
case, one or more catalog gates from
[section 20.3](../20-enforcement.md#203-gate-catalog), and one or more active
R1 task cards under [docs/r1-delivery/tasks/](tasks/).

## Bootstrap gate introduction

**[design choice]** Every gate is introduced before any feature card consumes
it, verified across transitive `depends_on` edges in
`bootstrap_gate_introduction` of
[r1-delivery-contract.yaml](../specs/r1-delivery-contract.yaml). Gates fall
into three prerequisite tiers:

1. **Host-only checks (`prerequisites.kind: host_only`,
   `needs_real_target: false`, `needs_physical_canary: false`):** run from the earliest foundation cards
   (`P01`–`016`) on Python tooling, lock files, and repository metadata:
   `OWN-01`, `POL-01`, `PKG-01`, `SKL-01`, `SKL-02`, `CHG-01`, `BDD-01`,
   `DOCS-01`, `REL-01`, `OSS-01`, `FMT-01`, `LINT-01`, `SIZE-01`, `DEP-01`, `PURE-01`,
   `PERF-05`, `HYG-01`, `LIC-01`, `GEN-01`, `TRACE-01`, `TINV-01`, and nightly
   `FORM-01`.
2. **Real-target checks (`prerequisites.kind: real_target`,
   `needs_real_target: true`, `needs_physical_canary: false`):** activate only when real compiled targets,
   packages, or fixtures exist (`017`–`078c`, `036a`–`045`, `066`–`078a`):
   `DEV-01`, `TYPE-01`, `TEST-01`, `PROP-01`, `PERF-04`, `CON-01`, `APL-01`,
   `SMK-01`, `SMK-02` (local `pre-push` only, [ADR-0079](../adr/0079-local-pre-push-app-e2e-tests-with-npx-e2e.md)), `PRIV-03`, `LEGAL-01`, `SITE-01`, `REL-02` (`unpolar-sites`),
   `PERF-06`, `BUDGET-04`, `FREE-01`, `MODEL-01`, `MODEL-02`, `MODEL-03`,
   `MODEL-04`, `MODEL-08`, `BUDGET-03`, `PERF-03`, `TOK-01`, `DEC-02`,
   `HIST-02`, `FILTER-01`, `FILTER-02`, `SEC-01`, `WEB-01`, `APP-01`, `PIN-01`,
   and nightly/advisory `STYLE-01`, `MUT-01`, `DIAG-01`.
3. **Physical-canary checks (`prerequisites.kind: physical_canary`,
   `needs_real_target: true`, `needs_physical_canary: true`):** require verified physical floor hardware
   (`floor-mobile` = iPad Air M3 and `floor-mac` = MacBook Air M4,
   [ADR-0065](../adr/0065-single-mobile-floor-device.md), unlocked by
   [017a](tasks/017a-device-lab-readiness.md) and
   [017b](tasks/017b-github-actions-device-lab-runners.md)):
   `PERF-09` (`P09`), `PERF-08` (`069` after `069p` Metal probe), `DEC-01`
   (`067` + `floor-mac` `basal-selfcheck`), `MODEL-05` (`071` + bare-metal
   parity), `PERF-01` (`078`), `HIST-01` (`069a`), `PERF-11` (`078a`), `REL-02`
   (`078b` DecisionKit release), `PERF-10` (`073a` validator + `079` physical
   enforcement), and `PERF-02` (`079`).

Superseded gate `CMT-01` (replaced by `LINT-01` per ADR-0064), deferred nightly
retired gate `PERF-07` (superseded in R2 by `PERF-13` + blocking `PERF-09`), and manual/weekly advisory reporting
check `PERF-12` (stage `—` in section 20.3, delivered by `P01a`/`P03c`/`066g`)
are outside the blocking R1 gate set.

## Selection policy walkthrough

**[design choice]** Local and CI selection distinguish a foundation build from
an R1 release build so bootstrap ordering never weakens release enforcement:

```text
Legend: --> next validation step; [FAIL] blocks merge or release.

Early skeleton build (P01 / 008 / 012)
  modules.yaml (subset of R1 modules, target_release: R1, target_tier: Free)
    --> host gates (OWN-01, REL-01, GEN-01, POL-01, PKG-01)
    --> selected target tests (empty selector --> [FAIL])
    --> verdict: foundation valid ONLY; never claims full R1 readiness

Final R1 release build (063 / release.yml)
  sealed payload + full R1 module checklist + required sites + model assets
    --> REL-01 checks complete R1 module set (omitted module --> [FAIL])
    --> SITE-01/REL-01 require BOTH x and instagram (missing site --> [FAIL])
    --> MODEL-02 requires single platform default (pico-t or pico Q8_0)
    --> PERF-01/02/09/10 require floor-mobile + floor-mac evidence
    --> verdict: R1 TestFlight beta candidate valid ONLY when all pass
```

### Walkthrough 1: Early skeleton build (`P01` -> `008` -> `012`)

1. **Inputs:** `modules.yaml` holds `target_release: R1`, `target_tier: Free`,
   `root_set`, and only the modules whose directories actually exist (for
   example `docs` and `tools/repo` in `P01`/`008`). No Swift or TypeScript
   feature targets exist yet.
2. **Selection:** `tools/repo gen-steps` emits all active host-only Stage-`B`
   gates (`OWN-01`, `REL-01`, `OSS-01`, `POL-01`, `PKG-01`, `GEN-01`, `HYG-01`,
   `LIC-01`, `CHG-01`, `BDD-01`) and omits real-target/physical-canary steps
   whose targets are not yet registered.
3. **Why an empty suite cannot pass:** every emitted test step asserts
   `executed_tests > 0`. An applicable module whose filter selects zero tests,
   an unsupported source form, or a stub command exits non-zero.
4. **Why it cannot claim R1 readiness:** `release_selection_policy` labels this
   build `foundation_bootstrap` (`claims_r1_readiness: false`). Passing `012`
   cannot invoke `063` or authorize TestFlight publication.

### Walkthrough 2: Final R1 release build (`063` / `.github/workflows/release.yml`)

1. **Inputs:** one sealed iOS/iPadOS or macOS archive payload built by `P17`,
   `modules.yaml`, `perf/bundled-models.lock.json`, `licenses.yaml`, and
   physical device-lab results bound to the exact payload digest.
2. **Why a missing R1 capability cannot pass:** `063`'s `REL-01` release check
   compares the sealed payload and `modules.yaml` against the complete
   `requires_complete_r1_modules`, `requires_bundled_sites` (`x` and
   `instagram`), `requires_platform_model_assets` (`pico-t` on iOS/iPadOS;
   `basal-omni-pico-Q8_0` on macOS), and `requires_physical_devices`
   (`floor-mobile` and `floor-mac`) lists in
   [r1-delivery-contract.yaml](../specs/r1-delivery-contract.yaml). Removing a
   module (such as `model-management` or `instagram`) from `modules.yaml` to
   skip its PR tests still fails `063` immediately.
3. **Why later-release or forbidden scope cannot pass:** `REL-01`,
   `FREE-01`, `OSS-01`, `SITE-01`, and `SEC-01` fail on any
   `feedback-collection`, `device-sync`, `training-export`, `CloudKit`, iCloud
   entitlement or `StoreKit` (forbidden in every release, ADR-0081), on an
   invalid `optional_host_permissions` entry (R1 requires exact
   `["https://*/*"]` per [ADR-0098](../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)),
   and on any local `features/content-filtering/sites/`
   path, `unpolar-training`, or `R6` label in the R1 closure.
4. **No override escape:** environment variables such as `UNPOLAR_RELEASE`
   cannot lower protected `target_release` or `target_tier`; any change to the
   protected policy requires `POL-01` maintainer unblock.

## R1-only UI states, defaults, performance cases, and legal wording

**[design choice]** Full-V1 and R2–R8 architecture examples (such as
[modules.example.yaml](../specs/modules.example.yaml) for R2 or the model
flows in section 2) must never pull import or training into R1; no release
has collection, redaction of stored content, sync or export.

- **UI states and defaults (authoritative for card [038](tasks/038-preference-revisions-and-status.md) and UI cards `039`–`041a`, `074`–`076`):**
  - Fresh install starts with `AgreementState = missing`, global filtering on,
    every bundled site (`x`, `instagram`) on by default (`ADR-0041`), and zero
    saved filters (`REQ-AGENCY`). Starter library items appear only as editable
    templates and never auto-activate.
  - Typed `SiteStatus` precedence in R1 is strictly:
    `Unsupported(format)` -> `Paused(locked)` -> `Paused(storageError)` ->
    `Paused(agreementMissing)` -> `Paused(filteringOff)` ->
    `Paused(settingsPending)` -> `Paused(needsPreparation)` ->
    `Paused(warmingUp)` -> `Off` ->
    `ModelUnavailable(ModelUnavailableReason)` -> `NeedsSafariAccess` ->
    `Degraded(DegradedReason)` -> `On`. `Off` precedes `ModelUnavailable` so a
    user-disabled site stays `Off` during memory/thermal pauses.
    `Superseded(SiteId)` is retired across all releases (`ADR-0098`).
  - Filter limits and `DecisionSettings` defaults follow
    `r1_ui_states_and_defaults` in
    [r1-delivery-contract.yaml](../specs/r1-delivery-contract.yaml): EN/PL only
    (`ADR-0053`), 1 filter per registrable domain (`ADR-0045`), up to 3
    questions on iOS/iPadOS and 9 on macOS (`ADR-0066`), 2–5 answers per
    question, valid proper hiding subset, threshold 0.05–0.95 step 0.05
    (`ADR-0060`), `timeout_ms: 5000`, `load_warmup_timeout_ms: 15000`,
    `late_decision_action: keep_visible_cache_only`, `window_items: 10`,
    `lookahead_items: 3`, `max_visible_items: 16`,
    `classification_cap_per_minute: 60`, `cache_entries: 2000` under Settings →
    **Advanced** with confirmation-gated **Reset to defaults** and local
    `Sensitive/` **Tuning Stats** (`ADR-0057`, `ADR-0064`, `ADR-0097`).
  - Excluded from R1 UI: custom model import/rollback UI (R5). No release has
    minus/undo controls, a collection choice prompt, a collected-data screen,
    sync controls or a training launcher (ADR-0081; R7 adds opt-in local pair
    collection per ADR-0087). Imported site paste UI, removable defaults with
    **Restore defaults**, and the `(i)` AI authoring sheet are active in R1
    (`081`, [ADR-0098](../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)).
- **R1-only performance cases:**
  - Active R1 gates: `PERF-01`..`PERF-06`, `PERF-08`..`PERF-11`, `BUDGET-03`,
    `BUDGET-04`, `HIST-01`, `HIST-02` on `floor-mobile` (`iPad Air M3`) and
    `floor-mac` (`MacBook Air M4`), exercising `x`, `instagram`, and the
    `site-document-engine` (`PERF-04`, `PERF-06`, `082`/`082a`) against the
    `5,000 ms` p95 target, `124 MiB` iOS / `730 MiB` macOS handler caps, and
    `572 MiB` iOS / `858 MiB` macOS model caps.
  - Retired / excluded from R1: `PERF-07` (retired in R2, superseded by `PERF-13` + blocking `PERF-09`).
- **R1-only legal and beta wording:**
  - The mandatory R1 agreement (`LEGAL-01`) and project website (`WEB-01`)
    describe local on-device inference with bundled defaults and user-pasted
    declarative site documents (unreviewed by unpolar, never fetched or
    auto-updated, [ADR-0098](../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)),
    note that user filters can reveal political views, state every active
    supported site is on until turned off, and contain **zero** mention of
    collection, minus/undo, OK samples, iCloud sync, custom model import,
    export, or Premium, none of which R1 has.
  - R1 release compliance (`APP-01`, `LEGAL-01`) covers Apple TestFlight
    External Beta review, `r1-release-assessment.yaml` (§31.9), and static
    `https://testflight.apple.com/join/...` website links; EU DSA public
    storefront trader declaration and public App Store publication wait for
    post-R1 ([ADR-0069](../adr/0069-r1-testflight-beta-and-website-invitations.md)).

## Unresolved decisions and measurement gates

**[assumption]** No document edit closes a required owner approval or physical
measurement. The nine open decisions and gates tracked in
`open_decisions_and_gates` of
[r1-delivery-contract.yaml](../specs/r1-delivery-contract.yaml) (`OD-005`,
`OD-026c`, `OD-017a`, `OD-023`, `OD-069p`, `OD-071`, `OD-078`, `OD-079`,
`OD-062-065`) remain open until their owning cards merge with recorded
evidence. In particular, every `null` budget or profile field stays `null`
until its qualifying physical run (`078`/`079`) populates it with a measurement
citation (`BUDGET-03`).

## Mechanical verification and non-observable aspects

**[verified]** Native behavioral tests in
`.agents/skills/verify-unpolar-architecture/tests/test_r1_delivery_contract.py`
(`@task-001`, scenarios `B1`–`B6`, `A1`, `A2`) verify
[r1-delivery-contract.yaml](../specs/r1-delivery-contract.yaml) directly
against [docs/02](../02-product-business-architecture.md),
[docs/25](../25-roadmap.md), [docs/20](../20-enforcement.md), and
[docs/r1-delivery/tasks/](tasks/). Parts of this contract that have no
mechanical observation point — specifically the product owner's editorial
judgment behind a decision, legal sufficiency of human-drafted notices, and
whether an unbuilt future feature satisfies UX clarity — are verified through
human review (`005`, `062`, `064`, `065`) rather than automated assertions.
