# AGENTS.md: unpolar

unpolar is a privacy-preserving Safari extension and Apple app that lets each
user filter content they find polarizing. Requirements: `docs/architecture/02-product-business-architecture.md`.
The user writes the filters (a question, the answers that hide an item and a
threshold); only basal decision models run, on the device, asked at run time;
filtered content is always revealable.
Release scope is `docs/architecture/25-roadmap.md` section 25.4. R1 is
inference only: it filters with local inference, prebuilt removable defaults
(`x` and `instagram` with **Restore defaults**), and user-pasted declarative
`format: 1` site documents with in-app `(i)` AI authoring instructions
(ADR-0034, ADR-0055, ADR-0098). Keep collection, model import, export
and training out of R1. Never run a `Deferred` or `Withdrawn` card.
R1 has no iCloud sync, and no setting syncs in any release. Respect
protected `modules.yaml` `target_release` and
REL-01; never import later-release modules to implement an earlier milestone.

## Hard R1 Guardrails (NEVER IN R1)

- **Zero collection/training:** never add minus/undo UI, OK-sample pool, redaction/`NLTagger`, `feedback-collection`, `training-export`, or StoreKit/Premium imports (`ADR-0055`, `ADR-0058`).
- **Zero iCloud/sync:** never add CloudKit imports, iCloud containers/entitlements, or setting sync (`ADR-0063`).
- **Zero broad host access or pasted code:** keep `optional_host_permissions` locked strictly to `["https://*/*"]` (requested per imported document pattern only via popup user gesture) and never add `<all_urls>`, pasted JS/TS execution, or `scripting.executeScript` (`ADR-0064`, `ADR-0098`, `SITE-02`).
- **No handler footguns:** never use SQLite WAL, asynchronous `MetricKit` on hot paths, `Data(contentsOf:)` on model weights, or private `App-Prefs:` URLs inside `.appex`.
- **No direct architecture edits:** `docs/architecture/` is synced read-only from `unpolar-architecture` via `architecture.lock.json`; update `unpolar-architecture` first (`ADR-0067`).
- **No Hugging Face writes in R1:** release downloads read GitHub Releases (`github.com/bajor/unpolar-inference` and `github.com/bajor/unpolar-sites`) and read-only HF sources (`ADR-0067`, `ADR-0068`).
- **Never put site plugin code in `unpolar`:** zero `features/content-filtering/sites/` directory; bundled `x` and `instagram` plugins live exclusively in `github.com/bajor/unpolar-sites` and arrive via immutable HTTPS tarball pins from `github.com/bajor/unpolar-sites` in `package.json` and `pnpm-lock.yaml` (`ADR-0068`).
- **Zero suppressions or fake checks:** never add `swiftlint:disable`, `eslint-disable`, `# noqa`, `# type: ignore`, stubbed tests, or `--no-verify`.

## Before you change anything

1. Run `make impact`. It lists the modules your change affects, why each was selected, and the checks that will run.
2. Read the nested `AGENTS.md` of every directory you will edit (keep nested component `AGENTS.md` files concise: target 10–15 lines, max ~25 lines covering local ownership, allowed dependencies/layers, and local red lines — never duplicating root `AGENTS.md`).
3. Find the owning module in `modules.yaml`. New code goes inside that module's
   path. If no module fits, stop and ask; do not create shared folders.

## While you work

- Domain and Application targets are pure: immutable values in, new values and
  effect descriptions out. No clocks, randomness, IO, singletons or platform
  frameworks there. Effects run only in Adapters.
- Only basal models run (REQ-BASAL-MODELS): stock pico on Mac and its derived
  model on iPhone and iPad. Never add a non-basal model, a category head or a
  question baked into weights; every question comes from the user's filters at
  run time through the pinned DecisionKit engine (REQ-RUNTIME-PROMPTS, DEC-02).
- Only the Mac model is trained, and not before R2 (in `github.com/bajor/unpolar-training`,
  never in this repository, ADR-0036). In R1, the one-time stock iOS vocabulary
  trim (`pico-t`) is produced by `github.com/bajor/unpolar-inference` (ADR-0055);
  from R2, `local-training derive` derives iOS models from trained Mac primaries.
  Never add a separate iOS training path.
- A release may carry a measurement record for a model the training pipeline
  trained (architecture section 8.9, ADR-0047). Show it, and show a model
  without one as not measured. A record may hold a comparison with earlier
  releases (ADR-0048): show its labels and its previous and best marks as
  the record states them, and keep model lists ordered by date. Never
  accept, refuse, activate, preselect, hide or remove a model because of a
  record's values, a label, a mark or a record's absence (MEAS-02,
  REQ-USER-MODELS, REQ-MODEL-COMPARISON).
- The decision engine and the model import contract come from
  `github.com/bajor/unpolar-inference`, pinned by tag in `Package.resolved`
  (ADR-0037). Never add llama.cpp, a format-2 rule or a copy of the contract
  here. The pin moves only in its own reviewed change (manual or weekly
  `unpolar-pin-bump`, validated by PIN-01, ADR-0052, ADR-0064). Never move it
  in a feature change or weaken a gate so that a bump passes. Each move
  reruns the pinned `decisions check` on the bundled defaults (MODEL-08).
- Filters belong to the user (REQ-USER-FILTERS). Never preset, enable or edit a
  filter for the user, and compare a probability with a threshold only in
  `FilterGate.covers` (FILTER-01).
- Never send user data to the developer (REQ-NO-COLLECTION), and never add a
  field, log line or diagnostic that carries raw page text or filter text.
- Treat filters and model choices as political-opinion data (section 31.1):
  atomic revision files in the App Group container (no SQLite WAL in the R1
  extension handler, ADR-0064), protection `complete`, excluded from backups
  and no printable description (PRIV-03). Collection, redaction, retention
  and capture sync live exclusively in the closed Premium repository from R2+
  (ADR-0058).
- A change to what unpolar reads or stores updates the Privacy Policy, the
  privacy label answers and, if needed, the consent screens in the same
  change (section 31.6, LEGAL-01). Keep R1/Free notices strictly scoped to
  local inference (no mention of collection, sync or Premium, ADR-0064).
- Local filtering stays free (FREE-01). All collection and fine-tuning product
  features belong to Premium in R2 or later (REQ-PREMIUM-DATA-TRAINING,
  ADR-0058): no collection prompt, minus/undo, OK-sample pool, capture store,
  export or training workflow in the free host. The closed package owns them
  via a two-language (Swift + TypeScript) composition seam; never make the
  public repository depend on it (OSS-01, ADR-0064). Users' own basal-derived
  models that meet the decision contract must keep importing and running from
  R2 (REQ-USER-MODELS).
- Domain decisions are written once, in Swift. TypeScript extracts page text,
  applies presentation commands and relays messages. It does not decide.
- Bundled site plugins (`x` and `instagram`, `ADR-0062`) live in
  `github.com/bajor/unpolar-sites` (`ADR-0038`, `ADR-0068`) and arrive as an immutable
  HTTPS release tarball from `github.com/bajor/unpolar-sites` pinned in
  `package.json` and `pnpm-lock.yaml` (`PIN-01`, `OSS-01`, never `entire://` and
  never locally under `features/content-filtering/sites/`). Register bundled
  plugins through `sites` in `modules.yaml`; `tools/repo gen-sites` generates
  `shared/contracts/sites/catalog.json` and manifest entries from the installed
  package's `plugin.json` (`GEN-01`). Pin bumps remain protected and blocked for
  a maintainer (`POL-01`, `PKG-01`, `ADR-0052`). The host keeps every plugin
  inert until the background says its site is on, and turning a site off reveals
  what it dimmed (`SITE-01`). Never add `<all_urls>`, any `optional_host_permissions`
  value other than exact `["https://*/*"]` (ADR-0098), a host outside the site
  catalog in `host_permissions`, or a second list of sites.
- Use domain types and enums so invalid states cannot be constructed.
- Never write lint or type suppressions (`swiftlint:disable`, `eslint-disable`,
  `noqa`, `type: ignore`; enforced by LINT-01, ADR-0064). Keep comments brief
  and limited to non-obvious invariants, FFI safety notes or `ponytail`
  markers.
- Tag every test that covers a requirement with its REQ ID.
- Do not add dependencies, change lock files, lint or compiler settings,
  `.github/workflows/`, `.githooks/`, `tools/repo/`, `perf/budgets.yaml` or any
  AGENTS.md unless the task asks for it. These are protected; CI blocks until a
  maintainer approves.
- Never delete or weaken a test, property, budget or check to make a build pass.
  Fix the code, or stop and report the conflict.
- Every new non-docs component lands with its own `CHANGELOG.md` in the format
  of `docs/architecture/11-versioning-architecture.md` (`CHG-01`, task `P07`).
- Mac-free Rust, Rex Linux auto-offload, and Mac disk preflight (`ADR-0100`):
  Never install or run local Rust tools (`rustc`, `cargo`, `rustup`,
  `rust-analyzer`, `rust-analyzer-mcp`) on `floor-mac`; Linux-testable checks
  (`make check-ts`, `make check-all-portable`, `make offload-*`,
  `tools/rex-offload`) auto-offload to `linux-opt-host` over Rex when
  `UNPOLAR_LINUX_HOST` is set, while Apple-native Xcode/Swift/Safari/physical-device
  checks stay on `floor-mac` and run `tools/rex-offload --mac-preflight` first
  (enforcing zero local Rust and auto-pruning `> 12h` stale caches/artifacts
  when free disk space is `< 15 GiB`, failing closed `< 5 GiB`).
- Generic skills in `.agents/skills/` are pinned copies. Do not edit them; change
  them in `github.com/bajor/skills` and run `make skills-sync`.
- `github.com/bajor/unpolar-architecture` stays permanently alive as the project
  orchestrator (ADR-0067). `architecture.lock.json` pins its exact commit SHA,
  and `tools/repo sync-architecture` refreshes `docs/architecture/` read-only
  for `TRACE-01` and `WEB-01`; never edit `docs/architecture/` directly here.

## Performance is correctness

- Every byte charged to the Safari extension handler counts against a hard
  cap: iOS 130 MB and macOS 730 MB peak handler footprint
  (`perf/budgets.yaml`), with the engine's share and the model artifact caps
  (iOS 600 MB, macOS 900 MB) taken from the pinned contract. Add a
  `perf/memory-ledger.yaml` entry for every new allocation outside the engine;
  caches use the shared bounded flat value-type cache (ADR-0064).
- Model weights are only mapped read-only directly from the signed bundle in
  R1 (never copied into App Group or read into memory in app code; PERF-05,
  ADR-0064). The engine's settings come only from the pinned contract's
  envelope and are enforced in the inference repository (PERF-08); never pass
  the engine a setting from anywhere else.
- Never shorten the item text below the storage window, skip a filter or
  shorten a question to save time (REQ-RUNTIME-PROMPTS); speed comes from
  visible-first scheduling, the probability cache, reading the state once and
  covering an item as soon as one filter hides it (DEC-02, PERF-06). Never write a
  budget number without a measurement record (BUDGET-03).
- Send page items to native code only through the batching module (piggybacking
  the `Window` snapshot and relative `remainingMs`), ordered visually by
  `boundingClientRect.top`, visible items first, and only from the active tab
  under its activation token (section 29.9.1, 30.2, ADR-0064). Never one native
  message per visible item, never `scroll` listeners.
- Run physical benchmarks (`PERF-09`: required `floor-mobile` — single device: `iPhone Air` / `iPhone18,4` first, falling back to `iPad Air M3` / `iPad15,3` per ADR-0099, with
  `floor-mac` optional in R1 per ADR-0073) on `main`, `nightly`, `release`, `perf/*`, and `bump/*`
  branches (never on `docs-only` changes or local pre-push; ADR-0064). R1 slowdown deltas past
  `max_regression_pct` are informational (record `cause`, never block merge; blocking enforcement
  moves to R2 `PERF-R2-01`). A cap or budget that blocks you is a finding to report, not a number
  to change.

## Before you say you are done

1. `make check` passes (R1-Essential PR gates; simulator, device, nightly
   mutation/formal steps run in CI).
2. Before any push or trail, run every applicable verification skill:
   - `.agents/skills/verify-performance-sync/SKILL.md` (**active, mandatory
     before every push**): run
     `python3 .agents/skills/verify-performance-sync/scripts/verify_performance_sync.py all --branch-safe`
     on feature branches (`HEAD != main`) and strict
     `python3 .agents/skills/verify-performance-sync/scripts/verify_performance_sync.py all`
     immediately after merging to `main` (before pushing `main`). Covers
     `perf/budgets.yaml`, `perf/memory-ledger.yaml`,
     `perf/bundled-models.lock.json`, `performance/measurements/`,
     `docs/architecture/29-*`/`30-*`/`33-*`/`34-*`, the `DecisionKit` pin in
     `Package.resolved`, the `@unpolar/sites` pin in `pnpm-lock.yaml`, and
     `device_perf: true` Swift/TypeScript hot paths mapped by `modules.yaml`.
     Never pin unmerged feature-branch SHAs into
     `github.com/bajor/unpolar-performance` — sync `unpolar-performance` via
     its `refresh-limits` skill post-merge when out of sync (`perf-report` /
     `PERF-12` remains advisory/post-push and never blocks pre-push).
   - `.agents/skills/verify-r1-boundaries/SKILL.md` (**active, mandatory before
     every push**, task `P03e`): run
     `python3 .agents/skills/verify-r1-boundaries/scripts/verify_r1_boundaries.py all`
     — verifies R1 scope boundaries (zero R2/Premium APIs or `.appex` footguns,
     zero local `features/content-filtering/sites/` plugins, HTTPS-only
     `github.com/bajor/unpolar-sites` pin), read-only `docs/architecture/`
     parity against `architecture.lock.json`, `FILTER-01`, `DEV-01`, and
     `LINT-01`.
   - `.agents/skills/changelog-entry/SKILL.md` (**active, mandatory before
     every trail**, task `P07`): names the capability, finds every changed
     component (and any behavior-affected dependent via `make impact`), writes
     `CHANGELOG.md` entries (or records a
     `No-Behavior-Change: <module>: <reason>` commit trailer for pure internal
     refactors), runs `tools/repo check-changelog` (`CHG-01`), and reports the
     entry IDs or declarations.
   - `.agents/skills/scenario-coverage/SKILL.md` (**active, mandatory before
     every trail**, task `P08`): runs `tools/repo check-behavioral-coverage`
     (`BDD-01`) and audits every linked changelog-entry test and `@task-<ID>`
     test to confirm assertions drive public interfaces or external boundaries
     rather than mocks of internal collaborators.
   - `.agents/skills/device-perf/SKILL.md` (**active, mandatory for physical
     device qualification**, task `026a`, `ADR-0092`): runs locked local
     physical benchmarks under `tools/device-lock` for delivered workloads
     (`launch_idle`, `inert_extension_bridge`) and repeated lifecycle
     transition exploration on `floor-mobile` (`iPhone Air` first, `iPad Air M3` fallback, mandatory in R1 per ADR-0099)
     and `floor-mac` (`Mac16,12`, optional in R1 / mandatory in R2
     `PERF-R2-01`), rejecting simulator rows and recording blocked runs without
     zero-cost placeholders.
   - `.agents/skills/perf-check/SKILL.md` (**active, mandatory before
     perf-gated runs**, task `P09`, ADR-0073): runs physical benchmarks on
     `floor-mobile` (`iPhone Air` first, `iPad Air M3` fallback per ADR-0099; `floor-mac` optional in R1), writes
     append-only records under `performance/measurements/`, compares against
     matching device baselines, reports R1 slowdown deltas informationally
     without blocking merge (blocking moves to R2 `PERF-R2-01`), investigates
     past-threshold deltas (`cause` + sanitized call-path profiles under
     `performance/profiles/`), runs bounded indirect-risk exploration, and
     fails closed when `floor-mobile` is unavailable.
   - `.agents/skills/perf-report/SKILL.md` (**active, advisory/post-push**,
     task `P03c`, `PERF-12`): records advisory/weekly performance reports in
     `github.com/bajor/unpolar-performance` via its shared helpers
     (`--repo unpolar`), validated by `make check-perf-reports` (never blocking
     local `pre-push` or GitHub Actions PR builds).
   - `simplicity-and-reuse` (tasks `P00`/`P03`): run before opening a trail.
   - `test-unit-review` (task `P03`): run whenever adding or editing tests.
   - `platform/apple/ios/.agents/skills/ios-app-ux/SKILL.md` (**active**,
     task `P10`): run whenever touching `platform/apple/ios`,
     `platform/apple/shared/UI`, or iOS Safari extension UI to verify
     native-first controls against `platform/apple/ios/UX-DECISIONS.md`, focus
     preservation, discoverability, shared app/extension interaction parity,
     and R1 screen presence (`not_present` for unbuilt screens).
   - `platform/apple/macos/.agents/skills/macos-app-ux/SKILL.md` (**active**,
     task `P10`): run whenever touching `platform/apple/macos`,
     `platform/apple/shared/UI`, or macOS Safari extension UI to verify
     native-first controls against `platform/apple/macos/UX-DECISIONS.md`,
     focus preservation, discoverability, shared app/extension interaction
     parity, and R1 screen presence (`not_present` for unbuilt screens).
   - `platform/apple/ios/.agents/skills/ios-app-visual/SKILL.md` (**active**,
     task `P12`): run whenever touching `platform/apple/ios`,
     `platform/apple/shared/UI`, or iOS Safari extension UI; runs
     `make visual-check` first and reviews iPhone, iPad, and popup screenshots
     (light/dark, default and AccessibilityXXXL) plus blurred squint copies
     against the six P12 visual criteria.
   - `platform/apple/macos/.agents/skills/macos-app-visual/SKILL.md`
     (**active**, task `P12`): run whenever touching `platform/apple/macos`,
     `platform/apple/shared/UI`, or macOS Safari extension UI; runs
     `make visual-check` first and reviews macOS shell and popup screenshots
     (light/dark, native `Font.TextStyle` per P11 Deliver item 1, and popup
     16px/32px) plus blurred squint copies against the six P12 visual criteria.
   - `.agents/skills/architecture-diagram/SKILL.md` (**active, advisory/nightly**,
     task `P03b`, `DIAG-01`): regenerates `docs/diagrams/architecture.svg` from
     `modules.yaml`, `Package.swift`, TypeScript workspace manifests, and Python
     import manifests (`make gen-arch-diagram`, `make check-arch-diagram`); never
     hand-edit the SVG and never block `make check-fast` or `pre-commit`.
   - `.agents/skills/verify-unpolar/SKILL.md` (**active**, task `022`): run
     whenever touching UI, Safari, or model changes to exercise explicit-destination
     Apple builds (`make apple-test`) and observable smoke journeys (`make apple-smoke`)
     and confirm `.xcresult` evidence matches the exact commit.
3. You ran the behavior you changed using native Swift Testing (`@Test`),
   Vitest, or XCUITest acceptance tests (never skipping `@task-*`/`REQ-*` tags).
4. Obtain an independent code review against `<ID>-bdd` scenarios and stop
   conditions before merging, and report what you did not verify. Never use
   `--no-verify`.

## Commands

| Command | Use |
|---|---|
| `make bootstrap` | Install toolchains and git hooks |
| `make impact` | Show affected modules and tasks for your diff |
| `make check-fast` | Pre-commit checks (seconds; never runs full Xcode/Simulator builds) |
| `make check` | Pre-push checks for the affected closure (Apple/Swift/model checks run only when affected) |
| `make check-pre-push-apple` | Change-scoped macOS pre-push dispatcher (Swift, Apple, and model checks only when affected) |
| `make check-e2e` | Change-scoped local `pre-push` `npx e2e` suite (`SMK-02`, Stage `P` only; runs only when app/E2E files change) |
| `make check-e2e-ios` | Local iOS `npx e2e` behavioral suite against `UnpolarIOS` (`SMK-02`) |
| `make check-e2e-macos` | Local macOS `npx e2e` behavioral suite against `UnpolarMacOS` (`SMK-02`) |
| `make apple-test` | Explicit-destination iOS Simulator (`floor-mobile`) and macOS Apple build/test suites (`APL-01`) |
| `make apple-smoke` | Observable Apple smoke journey: inert launch, absent consent, typed `CON-01` bridge (`SMK-01`) |
| `make check-r1-performance` | PERF-09 physical comparisons and scoped exploration before R1 publication |
| `make check-perf-reports` | Advisory/weekly PERF-12 check verifying `unpolar-performance` reports cover `HEAD` |
| `make gen-arch-diagram` | Regenerate deterministic `docs/diagrams/architecture.svg` from build manifests (`DIAG-01`) |
| `make check-arch-diagram` | Advisory/nightly `DIAG-01` byte-equality check for `docs/diagrams/architecture.svg` |
| `make check-all` | Everything, as on `main`; on Linux the Apple-only tasks are listed as left out and run on macOS |
| `make check-all-portable` | Tasks that need no Apple framework (Linux nightly) |
| `make offload-fast-portable` | Offload `make check-fast-portable` from macOS to `linux-opt-host` over Rex (`$UNPOLAR_LINUX_HOST`, `ADR-0100`) |
| `make offload-ts` | Offload `make check-ts` from macOS to `linux-opt-host` over Rex (`$UNPOLAR_LINUX_HOST`, `ADR-0100`) |
| `make offload-all-portable` | Offload `make check-all-portable` from macOS to `linux-opt-host` over Rex (`$UNPOLAR_LINUX_HOST`, `ADR-0100`) |
| `make offload-cmd CMD='...'` | Offload an arbitrary Linux-testable command to `linux-opt-host` over Rex (`ADR-0100`) |
| `make skills-sync REF=<commit>` | Update vendored generic skills |

<!-- entire-agent:begin -->
Read .entire/agent-guide.md for this repository's workflow, source inspection, and verification guidance.
@.entire/agent-guide.md
<!-- entire-agent:end -->
