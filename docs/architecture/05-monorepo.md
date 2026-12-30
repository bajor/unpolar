---
type: Architecture View
status: Proposed
---
# 5. Repositories and the product monorepo

**[design choice, amended by [ADR-0070](adr/0070-github-hosting-and-github-actions-cicd.md)]**
All product code lives in one monorepo, `github.com/bajor/unpolar`,
except the parts that change for their own reasons and plug in through a
published, pinned contract: the decision engine and the model import contract
in `github.com/bajor/unpolar-inference`
([ADR-0037](adr/0037-inference-repository.md)), the standalone
site plugins repository `github.com/bajor/unpolar-sites`
([ADR-0038](adr/0038-site-plugins-repository.md), restored from the start of R1
strictly for `x`, `instagram`, the `format: 1` site-document contract,
`documents/`, and the `site-document-engine` with native GitHub Releases under
[ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md),
[ADR-0070](adr/0070-github-hosting-and-github-actions-cicd.md), and
[ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md);
YouTube remains unscheduled),
and the training framework,
which pins the import contract
([ADR-0036](adr/0036-separate-training-repository.md)). One module registry
describes every module of the monorepo and its dependencies. Git hooks,
GitHub Actions and agents all read that registry, so "what does this change
break?" has one answer everywhere. Decision record: [ADR-0019](adr/0019-product-monorepo.md).

## 5.1 Repository set

| Repository | Host | Purpose | Agent instructions |
|---|---|---|---|
| `unpolar` | GitHub, `github.com/bajor/unpolar`, public (Entire Trails on `gh/bajor`) | Product: Apple app, Safari extension, shared `content-filtering` host, contracts, perf harness, repo tooling, app-specific skills and GitHub Actions workflows. Pins `unpolar-inference` by tag in `Package.resolved` directly over public HTTPS (`https://github.com/bajor/unpolar-inference.git`, [ADR-0070](adr/0070-github-hosting-and-github-actions-cicd.md)), pins `@unpolar/sites` by immutable HTTPS GitHub Release tarball in `package.json` / `pnpm-lock.yaml` from `github.com/bajor/unpolar-sites` ([ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md)), and pins `unpolar-architecture` by SHA in `architecture.lock.json` (`docs/architecture/` synced read-only). No decision runtime, no model import contract, no site plugin source and no training code | [root template](../agents/unpolar/AGENTS.md) plus nested templates |
| `unpolar-sites` | GitHub, `github.com/bajor/unpolar-sites`, public (Entire Trails on `gh/bajor`; [ADR-0038](adr/0038-site-plugins-repository.md), [ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md), [ADR-0070](adr/0070-github-hosting-and-github-actions-cicd.md)) | The `SitePlugin` contract (`packages/contract`, versioned `VERSION`) and bundled R1 site plugins (`plugins/x` with `twitter.com` -> `x.com` canonical alias and `mobile.x.com`/`www.x.com`; `plugins/instagram` Home/permalink scope and `EmptyText` vs `Degraded`, [ADR-0062](adr/0062-r1-bundles-x-and-instagram.md), [ADR-0064](adr/0064-architecture-review-hardening.md)) with synthetic DOM fixtures; publishes immutable `vMAJOR.MINOR.0` native GitHub Releases (`unpolar-sites-vMAJOR.MINOR.0.tgz`, `SHA256SUMS`, `release.json` with `req_tags` for offline `TRACE-01`) on every green `main` directly via `GITHUB_TOKEN` (`REL-02`). Imported site-document schema/validator/engine, `documents/`, and `plugins/youtube` stay deferred to R5+ (`ADR-0055`, `ADR-0084`) | [template](../agents/unpolar-sites/AGENTS.md) |
| `unpolar-inference` | GitHub, `github.com/bajor/unpolar-inference`, public (Entire Trails on `gh/bajor`) | The decision engine for iOS and macOS as the Swift package `DecisionKit` (`DecisionContract`, `ModelAdmission`, `BasalRuntime` over the pinned llama.cpp source, `ModelPreparation`), the versioned model import contract in `contract/` with the profile caps, envelopes and engine ledger, the `decisions` command for macOS, and the device harness `bench/` with the engine's measurement records. Publishes native GitHub Releases (`llamacpp-*` zipped XCFrameworks, derived R1 `pico-t` bundle, qualified manifests, and `vMAJOR.MINOR.0` DecisionKit releases on every green `main`, a contract raise as a MAJOR, `MODEL-08`, `REL-02`) directly via `GITHUB_TOKEN` ([ADR-0037](adr/0037-inference-repository.md), [ADR-0052](adr/0052-engine-releases-flow-into-the-app.md), [ADR-0070](adr/0070-github-hosting-and-github-actions-cicd.md)) | [template](../agents/unpolar-inference/AGENTS.md) |
| `unpolar-post-training` (historically `unpolar-training`) | GitHub, `github.com/bajor/unpolar-post-training`, public (Entire Trails on `gh/bajor`; [ADR-0077](adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md)) | Post-training and training repository, Apache-2.0. **Late R1 (`071c`, `071d`, `071f`, weight-preserving only):** deterministic BPE EN+PL 40k vocabulary trimming and single-step BF16 -> `Q4_K_M`/`Q5_K_M`/`Q8_0` quantization via `ops/runpod/` on `runpod.com` ([ADR-0050](adr/0050-runpod-training-and-device-tests.md)), canonical Apache-2.0 PL+EN golden benchmark corpus, and Mac-only public Hugging Face publication (`ops/publish-hf`) of qualified R1 `pico-t` artifacts. **R6 (`ADR-0036`, [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)):** the project's open model tuning with the full `local-training` framework (`scrub`, `train`, `derive`, `measure`, `check`, `package`) on openly licensed public datasets, pinning `unpolar-inference` in `model-import.lock.json` (`MODEL-08`, `TOOL-01`, `OPEN-01`) | [template](../agents/unpolar-post-training/AGENTS.md) ([R6 notes](../agents/unpolar-training/AGENTS.md)) |
| `unpolar-architecture` | GitHub, `github.com/bajor/unpolar-architecture`, public (Entire Trails on `gh/bajor`) | Live project-wide architecture orchestrator ([ADR-0067](adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md), [ADR-0070](adr/0070-github-hosting-and-github-actions-cicd.md)): holds architecture docs (`docs/`), ADRs, `REQ-*` table (`docs/02`), specs, agent templates, cross-repo backlogs (`r1-delivery`, `r2-delivery`, `optimization-delivery`), `HANDOFF.md`, and orchestration/verification skills. Never archived; `unpolar` syncs read-only reference files via `architecture.lock.json` | [AGENTS.md](../AGENTS.md) |
| `skills` | GitHub, `github.com/bajor/skills` (`bajor/agents`), public | Source of truth for generic skills. Copied into product repos with a lock file | Its own repository policy |
| `github-workflows` | GitHub, `github.com/bajor/github-workflows`, public | Generic CI checks (`HYG-01`: portable `checks/secrets.sh` and `checks/repo-hygiene.sh` with `--staged` and cached `gitleaks`, plus GitHub composite actions and reusable workflow `.github/workflows/hygiene.yml`). Pinned by release tag and full commit SHA ([ADR-0070](adr/0070-github-hosting-and-github-actions-cicd.md)) | Its own repository policy |
| `unpolar-website` | GitHub, `github.com/bajor/unpolar-website`, public (Entire Trails on `gh/bajor`) | The project website, served by GitHub Pages at <https://unpolar.app/> (renamed from `github.com/bajor/unpolar` by [ADR-0070](adr/0070-github-hosting-and-github-actions-cicd.md)): plain HTML and CSS, its house style in its `STYLE.md`, checked by its own `make check`, pre-commit hook and GitHub Actions CI. No app code. A hand-written page until [task 061a](r1-delivery/tasks/061a-project-website.md) publishes its build there; [task 061b](r1-delivery/tasks/061b-shared-house-style.md) gives it the extension's tokens | Its own AGENTS.md, README and `STYLE.md` |
| `unpolar-performance` | GitHub, `github.com/bajor/unpolar-performance`, public (Entire Trails on `gh/bajor`) | The owner's explanation of the R1 limits, served by GitHub Pages at <https://bajor.github.io/unpolar-performance/>: where each memory, file, context and latency limit sits, what causes it, the measurements and experiments behind it, and the optimizations adopted, rejected or open, with charts; the performance reports of the product and inference repositories (and of the training repository once it exists) (`P03c`, `066g`), while `unpolar-sites` (`036d`) runs `verify-performance-sync` only and writes no `PERF-12` chain because plugin size and runtime impact are measured in `unpolar` (`P01a`); and since 2026-12-06 the owner's weekly plan to the mid-2027 milestone and the measured trajectory of the [optimization program](34-inference-optimization.md). Plain HTML and CSS. Its own `refresh-limits` skill updates the explanation, and each R1 repository's `perf-report` skill adds its reports. It restates numbers of this architecture with links to their sections and records, and where they differ the architecture wins. No product code | Its own AGENTS.md |

All repositories live canonically on GitHub (`github.com/bajor/*`) per
[ADR-0070](adr/0070-github-hosting-and-github-actions-cicd.md): GitHub Pages
serves `unpolar-website` and `unpolar-performance` without login; GitHub Actions
runs every CI/CD workflow with zero third-party checkout providers; and public
`unpolar-inference` and `unpolar-sites` publish native GitHub Releases directly
via `GITHUB_TOKEN` (eliminating earlier separate `*-releases` mirror
repositories and `buildkite-pipelines`). Daily development continues through
Entire (`entire enable` + GitHub-backed Trails under `--project gh/bajor`). The
skills distribution rules are in [section 21](21-skills.md).

Why the architecture stays in `unpolar-architecture` and syncs read-only into `unpolar`:
`github.com/bajor/unpolar-architecture` stays permanently alive as the high-level
orchestrator across repositories ([ADR-0067](adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)),
while requirement IDs in [section 2](02-product-business-architecture.md) and
website/legal files must be readable offline by `TRACE-01` and `WEB-01` inside
`github.com/bajor/unpolar`. `github.com/bajor/unpolar` pins
`github.com/bajor/unpolar-architecture`
by commit SHA in protected `architecture.lock.json` and syncs the read-only
reference copy under `docs/architecture/` via `tools/repo sync-architecture`
(verified by `GEN-01`), never editing architecture source inside `unpolar`.
For repositories outside the monorepo, `TRACE-01` reads the REQ tags of
`unpolar-inference` at the revision `Package.resolved` pins and of
`unpolar-sites` from the pinned `release.json` `req_tags` manifest published on
`github.com/bajor/unpolar-sites` GitHub Releases (the revision `pnpm-lock.yaml` pins)
and checks them against its own REQ table, so neither needs a product pin
([ADR-0037](adr/0037-inference-repository.md),
[ADR-0038](adr/0038-site-plugins-repository.md),
[ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md),
[ADR-0070](adr/0070-github-hosting-and-github-actions-cicd.md)). `unpolar-post-training`, which this
repository never pins, names the product commit whose REQ table it was checked
against in its protected `product.lock.json`, and its MODEL-08 and TRACE-01
checks fail a missing, stale or edited pin
([ADR-0036](adr/0036-separate-training-repository.md)).

## 5.2 Why one repository

| Concern | Multi-repository | Monorepo (selected) |
|---|---|---|
| Contract change touching Swift and TypeScript | Two PRs, non-atomic, mixed-version window | One PR, both sides tested together |
| "What does this break?" | Needs a cross-repository graph and pins | One registry, one command |
| Agent context | Agent must know which repository owns what | One root AGENTS.md, nested rules by path |
| CI cost | Each repository runs only its own checks | Must select affected modules (section 5.5) |

The monorepo cost is CI selection. Sections 5.5 and [24](24-github-actions-automation.md)
solve it with the registry and the GitHub Actions `plan` job (`tools/repo affected`).

The training framework sits outside this table, row by row. **Contract change:**
none of its own crosses Swift and TypeScript, and no module of either
repository imports the other at run time. **"What does this break?":** it
crosses the pins, because `check` builds `decisions` from the inference tag
its `model-import.lock.json` pins, so a change in the inference repository
is answered on the training repository's next build (MODEL-08), not by a
registry query; `scrub` applies the training repository's own redaction
configuration (PRIV-01).
**Agent context:** it gets its own root instructions,
[agents/unpolar-post-training/AGENTS.md](../agents/unpolar-post-training/AGENTS.md),
instead of a nested template, which is why the path-scoped rules no longer have
to cover Python training inside the app's tree. **CI cost:** its build is its
own and selects nothing here
([section 20.7](20-enforcement.md#207-the-training-repository), ADR-0036).

The inference repository answers the same four rows. **Contract change:** its
boundary with the product is the Swift API of `DecisionKit`, so no contract of
its own crosses Swift and TypeScript. **"What does this break?":** it crosses
the pin. A change there selects nothing here until it is released and the
`unpolar-pin-bump` pipeline moves the tag in `Package.resolved`
([ADR-0052](adr/0052-engine-releases-flow-into-the-app.md)). That file is in
the root set, so the move selects every module
(5.4), and the moved pin reruns the pinned `decisions check` on the bundled
defaults. **Agent context:** its own root instructions,
[agents/unpolar-inference/AGENTS.md](../agents/unpolar-inference/AGENTS.md).
**CI cost:** its build is its own; its device harness shares the device lab's
per-device locks with this repository
([section 20.8](20-enforcement.md#208-the-inference-repository),
[ADR-0037](adr/0037-inference-repository.md)).

The sites repository (`github.com/bajor/unpolar-sites`, active from R1 start per
[ADR-0038](adr/0038-site-plugins-repository.md),
[ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md), and
[ADR-0070](adr/0070-github-hosting-and-github-actions-cicd.md)) is the one
place a contract crosses the pin in TypeScript, and it does so on one side
only. **Contract change:** the `SitePlugin` contract is page-side TypeScript
between a plugin and the host; every message from the host to the background and
the native extension stays in `shared/contracts` here, so the Swift and
TypeScript pair that ADR-0019 protects never splits. **"What does this
break?":** a change in `unpolar-sites` selects nothing here until it is released
on `github.com/bajor/unpolar-sites` GitHub Releases and a maintainer-approved change
moves the pin in `package.json` and `pnpm-lock.yaml`; `pnpm-lock.yaml` is in
the root set, so the moved pin selects every module, regenerates the site
catalog and the manifest from the pinned `plugin.json` files (GEN-01) and
reruns the Safari journeys. **Agent context:** its own root instructions,
[agents/unpolar-sites/AGENTS.md](../agents/unpolar-sites/AGENTS.md). **CI cost:**
its build runs plugin fixture tests without a browser; the Safari journeys stay
here ([section 20.9](20-enforcement.md#209-the-sites-repository),
[ADR-0038](adr/0038-site-plugins-repository.md)).

## 5.3 Layout

```text
Legend: / is a directory; text after a name is its purpose.

unpolar/
  AGENTS.md  CLAUDE.md           agent entry (CLAUDE.md imports AGENTS.md)
  Makefile                       the only supported entry points
  modules.yaml                   module registry (section 5.4)
  Package.swift                  SwiftPM targets for every Swift module
  package.json  pnpm-workspace.yaml   TypeScript workspace
  pyproject.toml  uv.lock        Python workspace (tooling deps only)
  skills.lock.json               pinned copies of generic skills
  architecture.lock.json         pinned SHA of unpolar-architecture (ADR-0067)
  docs/architecture/             read-only synced copy of unpolar-architecture
  features/<id>/
    swift/{Domain,Application,Adapters,UI,Composition,Tests}
    ts/{src,test}                only when the feature has browser code;
                                 content-filtering's holds the plugin host
    fixtures/
  platform/apple/shared/         shared Apple platform files (disjoint root),
                                 including shared/legal/ and shared/store/
  platform/apple/ios/            iOS/iPadOS app and Safari extension
  platform/apple/macos/          macOS app and Safari extension
  platform/web-extension/        manifest, background, content and popup entries
  shared/contracts/              message schemas, golden fixtures, the site
                                 catalog generated from the pinned plugins
  shared/tokens/                 shared typography and colour tokens (task P11)
  perf/                          device benchmarks, fixture pages, budgets
  performance/                   device measurements and profiles (P09)
  website/                       the project website's own pages (task 061a)
  tools/repo/                    Python CLI; YAML boundary exception below
  .agents/skills/                vendored generic skills and local skills
  .github/workflows/             ci.yml (generated), nightly.yml, release*.yml
  .github/CODEOWNERS             static protected-path owners (POL-01)
  .githooks/                     pre-commit, pre-push
```

**[design choice]** Repository tooling uses the Python standard library except
for one approved, pinned maintained YAML parser at the configuration boundary.
Task P01 selects and qualifies the pinned YAML parser and foundation runtime
pins before its first policy-gated merge (superseding earlier task 006). Do not
write a partial YAML parser. Task 007 extends the same bootstrap to Apple and
browser tools, not a second parser.

SwiftPM requires target sources inside the package root, so `Package.swift` sits
at the repository root and points each target at its feature directory.
`platform/*` contain composition only: they wire each feature's `Composition`
entry point to the others and hold no decisions. Domain decisions are written once, in
Swift. TypeScript is a thin adapter for DOM extraction, presentation and
messaging (section 5.6).

## 5.4 Module registry

`modules.yaml` is the single source for ownership and dependencies. Example:
[modules.example.yaml](specs/modules.example.yaml).

**[design choice, amended by [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), [ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md) and [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)]**
The example is the free R2/R5 target, not the R1 bootstrap input.
Root `target_tier` is protected independently of `target_release` and stays
`Free` across R1–R7 (zero paid features, zero billing/StoreKit code in R1–R7)
and `FreePlusPaidAutomation` in R8 (enabling only the optional one-time
pay-per-run `paid-training` client module, with zero subscriptions and zero
paywalling of any R1–R7 capability, gated by `R8-01`). R1 is strictly inference-only
(`ADR-0055`, plus R1 primitive imported sites per `ADR-0098`), R2 ships the project's own Rust engine (`ADR-0075`, `ADR-0084`),
R5 adds BYOM custom model import and Core ML ANE (`ADR-0071`,
`ADR-0084`), R6 is the project's open model tuning and full CUDA builds, R7
adds opt-in local-only pair collection (`local-collection`) and strictly local
off-app personal fine-tuning (`ADR-0087`), and R8 sketches optional one-time
paid automation
(`paid-training`, `ADR-0088`).
Root `target_release` is the protected current milestone (`R1`, `R2`, `R5`, `R6`, `R7`, or `R8`).
The live registry lists only implemented requirement portions and real
imports: no release has a legacy `feedback-collection`, `device-sync` or
`training-export` module, a CloudKit dependency, subscription billing, or an
in-app training module
([ADR-0036](adr/0036-separate-training-repository.md),
[ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
[ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md),
[ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)),
`local-collection` is admitted strictly in R7+, `paid-training` is admitted
strictly in R8, and its `model-management` edge appears
only when inference ships ([ADR-0034](adr/0034-inference-ships-in-r1.md)); add
those edges only
when their capability ships. `release` means the module's first functionality,
not completion of every capability. REL-01 and TRACE-01 enforce this staging.

| Field | Meaning | Rule |
|---|---|---|
| `id` | Stable module name | Lowercase kebab case; never reused |
| `path` | Owned directory | Exactly one module owns each tracked file |
| `kind` | `feature`, `platform`, `shared`, `perf`, `tool`, `docs` | Kind decides allowed edges (section 5.6) |
| `languages` | Subset of `swift`, `typescript`, `python` | Decides which tasks run. Modules cannot pick their own gates |
| `depends_on` | Module IDs this module imports | Must equal real imports (DEP-01) |
| `extra_inputs` | Additional repo-relative glob paths read by this module (`docs` or generator modules such as `website`) | Triggers `tools/repo affected` selection for this module when matched, without changing `OWN-01` ownership of those paths |
| `requirements` | REQ IDs this module implements | Each needs at least one tagged test (TRACE-01) |
| `release` | `R1`, `R2`, `R5`, `R6`, `R7`, or `R8` | Unreleased modules may exist only as empty skeletons; `R1` is inference-only plus primitive imported sites (`ADR-0055`, `ADR-0098`), `R2` ships the own Rust engine (`ADR-0075`, `ADR-0084`), `R5` adds BYOM and Core ML ANE (`ADR-0071`, `ADR-0084`), `R6` adds full CUDA builds and import of the project's openly tuned releases (`ADR-0081`, `ADR-0084`), `R7` adds opt-in local-only pair collection and local self-export (`ADR-0087`), and `R8` sketches optional one-time paid automation of the R7 personalized training pipeline (`ADR-0088`); R1–R7 are 100% free and R8 has zero subscriptions |
| `device_perf` | `true` when changes can affect on-device cost | Adds device benchmark steps (section 29) |
| `sites` | Bundled site plugins, only on `content-filtering`: for R1, the `id` (`x`, `instagram`, [ADR-0062](adr/0062-r1-bundles-x-and-instagram.md)) and `release` of each bundled plugin pinned from `@unpolar/sites` (`github.com/bajor/unpolar-sites` GitHub Releases in `package.json` / `pnpm-lock.yaml`, [ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md), [ADR-0070](adr/0070-github-hosting-and-github-actions-cicd.md)). Name, patterns, canonical domain aliases and reads come from that pinned package's protected `plugin.json`; imported sites are not registry entries ([ADR-0035](adr/0035-imported-site-plugins.md)) | Generates the site catalog and the manifest's content-script entries from the pinned package's `plugin.json` (GEN-01); protected (section 20.4); no `<all_urls>` in required permissions and exact `"optional_host_permissions": ["https://*/*"]` in R1 (SITE-01, [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)); [section 6](06-plugin-architecture.md#site-plugins) |

Files outside every module path belong to the `root` set: `Makefile`,
`modules.yaml`, lock files, lint and compiler configuration, `project.yml`,
`*.xcodeproj/**`, `.agents/**`, `.claude/**`, `tools/repo/**`, `.github/workflows/**`, `.github/CODEOWNERS`,
`.githooks/**`. Files inside module trees that are shared across
modules also belong to `root_set` (`perf/budgets.yaml`, `perf/memory-ledger.yaml`,
`perf/bundled-models.lock.json`, and `docs/architecture/32-secure-training-model-delivery.md`);
`root_set` matching takes precedence over longest-prefix module ownership in
`tools/repo affected`, so a change to any `root_set` path selects every module.

## 5.5 Affected closure

`tools/repo affected` computes what a change can break. Steps:

1. Changed files: `git diff --name-only --merge-base origin/main` plus staged
   and unstaged files for local runs. CI runs `tools/repo affected --format github-outputs`
   in the `plan` job (section 24).
2. Map each file to its owning module by longest path prefix. A file owned by no
   module and not in the `root` set fails OWN-01.
3. If any file is in the `root` set, select all modules and stop.
4. Add every module that depends on a selected module, transitively.
5. Emit the tasks for the selected modules' languages plus the always-run
   repository checks.

Example, using the [example registry](specs/modules.example.yaml): a change to
`features/filter-settings/` selects `filter-settings`, then `content-filtering`
(it depends on `filter-settings`), then `platform-apple`, `platform-apple-ios`,
`platform-apple-macos`, `platform-web-extension` and `perf` (they depend on
`content-filtering` or `platform-apple`). A change to
`features/consent/` selects `consent`, then `filter-settings` and everything
above it. A change in `unpolar-inference` selects nothing here and nothing in
the training repository: each repository sees it only when it moves its own
in the product (`Package.resolved` and `pnpm-lock.yaml`, each a root-set file so
every module, [ADR-0052](adr/0052-engine-releases-flow-into-the-app.md),
[ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md)), and the
training repository through `model-import.lock.json`, where MODEL-08 fails a pin
that no longer matches (section 5.2).

Agent commands, all defined in the `Makefile`:

| Command | Purpose |
|---|---|
| `make impact` | Print affected modules, the dependency path that selected each one, and the tasks that will run |
| `make check` | Run the pre-push task set for the affected closure: `make check-repo` (TRACE-01, TINV-01) and `make module-check` for each affected module and language (TYPE-01, TEST-01, PROP-01, CON-01 and the module's gate tests). GitHub Actions runs the same targets as separate jobs, plus simulator, device, mutation and formal-model jobs |
| `make check-fast` | Run the pre-commit set (seconds): ownership, graph, format, lint (including suppression bans, ADR-0064) |
| `make check-all` | Run every module's tasks, as on `main`. On a Mac this includes the Apple-only tasks; on Linux it runs the portable set and prints the tasks it left out |
| `make check-all-portable` | Run only the tasks that need no Apple framework: the Linux nightly run |

## 5.6 Allowed dependencies

Each feature has five layers: `Domain`, `Application`, `Adapters`, `UI` and
`Composition`. In Swift each layer is its own SwiftPM target, so the compiler
rejects a wrong import. TypeScript and Python use directories of the same names
under `src`, and DEP-01 checks them.

```text
Legend: --> allowed import; anything not drawn is forbidden.
        "dep Domain" is the Domain of a feature named in `depends_on`.

[platform/apple/*] [platform/web-extension] [perf]
        |                  |                   |
        +------------------+-------------------+
                           v
        [features/<id> Composition]   (only entry point from outside)
                           |
                           v
 [Adapters, UI] --> [Application] --> [Domain] --> [shared/contracts]
        |                 |              |
        +-----------------+--------------+--> [dep Domain]
```

| Importer | May import |
|---|---|
| `Domain` | `shared/*` and dep Domain |
| `Application` | Its own `Domain`, dep Domain and `shared/*` |
| `Adapters`, `UI` | `Application`, `Domain`, dep Domain, `shared/*`, platform frameworks |
| `Composition` | Its own feature's layers only |
| `platform/*`, `perf` | Each feature's `Composition` and `shared/*` (`platform-apple` owns all feature `Composition` imports and exposes assembled coordinators/factories to `platform-apple-ios` and `platform-apple-macos`, which depend solely on `platform-apple` under `DEP-01`) |
| `kind: docs` (`docs`, `website`, `performance`) | No code imports; `website` may depend on `tokens` CSS outputs only |
| Anything | Never `perf`; never `platform/*` except `platform-apple-ios`/`macos` -> `platform-apple` |

- A feature never imports another feature's `Application`, `Adapters`, `UI`
  or `Composition`. It imports another feature's `Domain` only when
  `depends_on` names it, and only types and pure functions, so PURE-01 still
  holds.
- A feature defines the ports it needs using DTOs in its own `Domain` or
  `shared/contracts`. The provider that satisfies a port from another feature
  is wired in `platform/*` through closure/factory signatures exposed by the
  providing feature's `Composition` (so `platform/*` wires concrete adapters
  without importing another feature's `Domain`).
- No training code or training dependency exists in this repository
  ([ADR-0036](adr/0036-separate-training-repository.md)). DEP-01 and the
  package step still fail any training dependency reaching a signed app.
- No decision runtime exists in this repository: no llama.cpp, no format-2
  rule and no copy of the model import contract
  ([ADR-0037](adr/0037-inference-repository.md)). `DecisionKit` is an external
  package that only `model-management` imports: its `Domain` may import the
  pure products `DecisionContract` and `ModelAdmission`, which the inference
  repository keeps pure under its own PURE-01, and only its `Adapters` and
  `Composition` import `BasalRuntime` and `ModelPreparation`. DEP-01 fails any
  other importer.
- `Domain` and `Application` have no platform frameworks, IO, clocks or
  randomness (PURE-01). The feature graph is acyclic.

DEP-01 compares declared edges with real imports: SwiftPM target dependencies
from `swift package describe --type json`, TypeScript imports resolved by the
compiler, Python imports resolved from the AST. An import the tool cannot
resolve fails the gate. It is not treated as "no edge".

**Acceptance:** `make impact` on a contract-only change lists both language
consumers; an undeclared cross-feature import, an unowned file and a dependency
cycle each fail `make check-fast` and the GitHub Actions `repo-checks-portable` job.
