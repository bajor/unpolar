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

**[user requirement]** Until the owner's talk at Data Science Summit AI Edition
in June 2027, R1 is free, local, on-device inference only
([ADR-0055](../adr/0055-inference-only-until-dss-2027.md)), concluding with an
owner-authorized Apple TestFlight external beta release and static website
testing invitations ([ADR-0069](../adr/0069-r1-testflight-beta-and-website-invitations.md)).

- **R1 bundled sites:** `x` and `instagram` only, authored in
  `github.com/bajor/unpolar-sites` and pinned as immutable HTTPS release tarballs from
  `github.com/bajor/unpolar-sites`
  ([ADR-0062](../adr/0062-r1-bundles-x-and-instagram.md),
  [ADR-0068](../adr/0068-sites-repository-in-r1-and-github-releases.md)). No
  local `features/content-filtering/sites/` directory and no
  `optional_host_permissions` enter R1.
- **R1 inference and shipped model assets (Group I):** listed apart from R2
  collection obligations in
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
- **Excluded R2 Free and R3+ Premium deferred scope:** collection choice,
  minus/undo, OK samples, PII redaction, capture storage/retention, optional
  private iCloud capture sync (`REQ-CONFIG-SYNC` collection records -> R2 Free
  `CFG-01`, [ADR-0059](../adr/0059-r2-capture-sync-and-free-model-import.md),
  [ADR-0063](../adr/0063-icloud-syncs-only-collected-data.md)), local
  self-export, and compliant custom model import (`BYOM`) are **R2 Free**
  ([ADR-0071](../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)),
  while managed cloud personal training, consented provider upload, and billing
  are **R3+ Premium** ([ADR-0058](../adr/0058-premium-collection-and-training.md),
  amended by `ADR-0071`). All of them stay strictly excluded from R1
  ([ADR-0055](../adr/0055-inference-only-until-dss-2027.md)). No kept R1 card
  builds their public product implementation;
  [COL-01](../r2-delivery/tasks/COL-01-reconcile-free-collection-and-export-boundary.md)
  reconciles the deferred Free R2 collection/sync/self-export cards and
  [P2-01](../r2-delivery/tasks/P2-01-premium-collection-boundary.md) owns the
  deferred R3+ Premium repository and dependency boundary.
- **Excluded R2 free additions:** deterministic inference (`DEC-03`), imported
  site documents (`SITE-02`, `080`–`082a`), and free model import/rollback
  (`MODEL-06`, `MODEL-07`, `MODEL-09`, `077`) map to zero R1 tasks and zero R1
  gate cases.

## Requirement obligation map

**[design choice]** The single authoritative machine-readable mapping lives in
[r1-delivery-contract.yaml](../specs/r1-delivery-contract.yaml), partitioned
into three disjoint sections so Group I inference never mixes with R2
collection, export, training, or sync:

| Section in `r1-delivery-contract.yaml` | Count | Scope | Model assets / Target track |
|---|---:|---|---|
| `r1_core_obligations` | 10 | Core R1 product, sites, floor, privacy, consent, free/OSS, licensing, and no-sync portions from section 25.4 | Bundled `x` and `instagram`; zero CloudKit/iCloud |
| `r1_group_i_obligations` | 9 | R1 Group I inference, reveal precedence, EN/PL filters, prepared defaults, basal format-2, runtime prompts, and efficiency portions | Strictly `pico-t` and `basal-omni-pico-Q8_0` |
| `excluded_r2_and_premium_obligations` | 24 | Every R2 Free addition (`determinism`, `imported_sites`, `model_import`, `collection`, `redaction`, `sync`, local `export`) and R3+ Premium portion (managed cloud `training`, provider upload, billing) | `r1_tasks: []`, `r1_gates: []`; sync -> Free R2 `CFG-01` (`COL-02`); Premium -> R3+ (`P2-01`) |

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
   `SMK-01`, `PRIV-03`, `LEGAL-01`, `SITE-01`, `REL-02` (`unpolar-sites`),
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
gate `PERF-07` (R2 Free opt-in redaction, `ADR-0071`), and manual/weekly advisory reporting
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
3. **Why R2/Premium leakage cannot pass:** `REL-01`, `FREE-01`, `OSS-01`,
   `SITE-01`, and `SEC-01` fail on any `feedback-collection`, `device-sync`,
   `training-export`, `CloudKit`, iCloud entitlement, `StoreKit`,
   `optional_host_permissions`, local `features/content-filtering/sites/` path,
   `unpolar-training`, or `R3` label in the R1 closure.
4. **No override escape:** environment variables such as `UNPOLAR_RELEASE`
   cannot lower protected `target_release` or `target_tier`; any change to the
   protected policy requires `POL-01` maintainer unblock.

## R1-only UI states, defaults, performance cases, and legal wording

**[design choice]** Full-V1, R2 Free, and R3+ Premium architecture examples
(such as [modules.example.yaml](../specs/modules.example.yaml) for Free R2 or
collection/export/training flows in section 2) must never pull collection,
redaction, import, sync, or training into R1.

- **UI states and defaults (authoritative for card [038](tasks/038-preference-revisions-and-status.md) and UI cards `039`–`041a`, `074`–`076`):**
  - Fresh install starts with `AgreementState = missing`, global filtering on,
    every bundled site (`x`, `instagram`) on by default (`ADR-0041`), and zero
    saved filters (`REQ-AGENCY`). Starter library items appear only as editable
    templates and never auto-activate.
  - Typed `SiteStatus` precedence in R1 is strictly:
    `Paused(locked)` -> `Paused(storageError)` -> `Paused(agreementMissing)` ->
    `Paused(filteringOff)` -> `Paused(settingsPending)` ->
    `Paused(needsPreparation)` -> `Paused(warmingUp)` -> `Off` ->
    `ModelUnavailable(ModelUnavailableReason)` -> `NeedsSafariAccess` ->
    `Degraded(DegradedReason)` -> `On`. `Off` precedes `ModelUnavailable` so a
    user-disabled site stays `Off` during memory/thermal pauses.
    `Superseded(SiteId)` and `Unsupported(format)` never occur in R1 because
    imported sites are deferred to R2.
  - Filter limits and `DecisionSettings` defaults follow
    `r1_ui_states_and_defaults` in
    [r1-delivery-contract.yaml](../specs/r1-delivery-contract.yaml): EN/PL only
    (`ADR-0053`), 1 filter per registrable domain (`ADR-0045`), up to 3
    questions on iOS/iPadOS and 9 on macOS (`ADR-0066`), 2–5 answers per
    question, valid proper hiding subset, threshold 0.05–0.95 step 0.05
    (`ADR-0060`), `timeout_ms: 5000`, `load_warmup_timeout_ms: 15000`,
    `window_items: 10`, `lookahead_items: 3`, `cache_entries: 2000`
    (`ADR-0057`, `ADR-0064`).
  - Excluded from R1 UI: minus/undo controls, collection choice prompt,
    Collected data screen, capture sync controls/status, imported site paste
    UI, model import/rollback UI, and training guide/launcher.
- **R1-only performance cases:**
  - Active R1 gates: `PERF-01`..`PERF-06`, `PERF-08`..`PERF-11`, `BUDGET-03`,
    `BUDGET-04`, `HIST-01`, `HIST-02` on `floor-mobile` (`iPad Air M3`) and
    `floor-mac` (`MacBook Air M4`), exercising `x` and `instagram` separately
    against the `5,000 ms` p95 target, `130 MB` iOS / `730 MB` macOS handler
    caps, and `600 MB` iOS / `900 MB` macOS model caps.
  - Excluded until R2/Premium: `PERF-07` (redaction host benchmark), `DEC-03`
    (deterministic repeatability matrix), capture storage/redaction latency,
    and imported-site document engine benchmarks.
- **R1-only legal and beta wording:**
  - The mandatory R1 agreement (`LEGAL-01`) and project website (`WEB-01`)
    describe local on-device inference with bundled defaults, note that user
    filters can reveal political views, state every supported site is on until
    turned off, and contain **zero** mention of collection, minus/undo, OK
    samples, iCloud sync, imported sites, model import, export, or Premium.
  - R1 release compliance (`APP-01`, `LEGAL-01`) covers Apple TestFlight
    External Beta review, `r1-free-release-assessment.yaml` (§31.9), and static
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
