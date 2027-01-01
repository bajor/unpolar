---
type: Architecture View
status: Proposed
---
# 21. Skills: shared source, local copies

**[design choice]** Generic skills have one source of truth,
[`github.com/bajor/skills`](https://github.com/bajor/skills). The product
monorepo holds pinned copies of the few it uses. Application-specific skills
exist only in the monorepo. GitHub Actions follows the same split
([section 24](24-github-actions-automation.md)).

## 21.1 Rules

1. A generic skill is edited only in `bajor/skills`. The monorepo copy is never
   edited by hand; SKL-01 fails on any byte difference from the lock.
2. An application-specific skill (anything naming unpolar modules, devices,
   sites or budgets) lives only in `unpolar/.agents/skills/` (or a component's
   own `.agents/skills/`, such as `platform/apple/{ios,macos}/.agents/skills/`
   for `ios-app-*` and `macos-app-*` in tasks `P10`/`P12`). It never moves to
   `bajor/skills`.
3. Keep the vendored set small. Every loaded skill costs agent context. Add a
   skill only when a concrete recurring task needs it.

## 21.2 Distribution

```text
Legend: --> copies or reads; [ ] repository or file.

[bajor/skills @ commit] --> make skills-sync --> [unpolar/.agents/skills/<name>]
                                     |
                                     v
                             [skills.lock.json]
                                     |
                       SKL-01 recomputes and compares
```

- `skills.lock.json` records the source repository, the full commit SHA and a
  SHA-256 tree hash per copied skill. Example:
  [skills.lock.example.json](specs/skills.lock.example.json).
- `make skills-sync REF=<commit>` copies the listed skills from that commit and
  rewrites the lock. The lock is a protected path, so an update needs a human
  maintainer approval via GitHub Environment `protected-paths`.
- `tools/repo check-skills` (SKL-01) recomputes every tree hash in pre-commit
  and CI. Drift fails with the skill name and the differing file.
- Copies instead of a submodule or install-time fetch: files are present
  offline, updates are reviewable diffs, and agents read them as normal files.
- The training repository vendors the generic skills it uses the same way, with
  its own `skills.lock.json` and the same SKL-01 check
  ([section 20.7](20-enforcement.md#207-the-training-repository)).
- `bajor/skills/catalog.json` keeps upstream provenance and licenses; copies
  keep the upstream license files unchanged ([section 14](14-licensing-strategy.md)).

## 21.3 Harness discovery

`.agents/skills/` is the canonical directory. Generated links expose it to
harnesses that look elsewhere; GEN-01 checks the links are current.

| Harness | Discovery path | Status |
|---|---|---|
| Claude Code | `.claude/skills` link to `.agents/skills` | **[design choice]**; **[verified, 2026-12-01]** Claude Code 2.1.333 listed a probe skill through that link and did not list it from `.agents/skills` alone |
| Codex | `.agents/skills` itself | **[verified, 2026-12-01]** Codex 0.167.0 listed a probe skill from there in `codex debug prompt-input` |
| Pi | `.agents/skills` itself | **[verified, 2026-12-01]** Pi 1.5.0's installed `docs/skills.md` names project `.agents/skills/` |
| Gemini CLI | `.agents/skills` itself, an alias of `.gemini/skills` | **[verified, 2026-12-01]** [Gemini CLI skills page](https://geminicli.com/docs/cli/skills/), last updated 2026-04-30; not installed here, so not run |
| OpenCode | `.agents/skills` or `.claude/skills` | **[assumption]** OpenCode 2.2.0's binary names `.claude` and `.agents` as skill roots; not run |
| Antigravity CLI | `.agents/skills` itself | **[verified, 2026-12-10]** Built-in `agy-customizations` guide confirms workspace discovery of `.agents/skills/*/SKILL.md` walking up from CWD to the repo root; `.agents/skills/implement-next-r1-ticket/` lives here directly |

Task `P03` re-checks these rows for the versions it pins. **[verified,
2026-12-01]** The architecture repository already uses this layout for its
own skills: its `.claude/skills` is a link to `../.agents/skills`.

## 21.4 Selected generic skills

From the current `bajor/skills` catalog. Each is copied as-is.
**[verified, 2026-11-27 UTC]** The catalog records
`create-verification-skill`'s origin as
[`backnotprop/pstack`](https://github.com/backnotprop/pstack)
(`skills/create-verification-skill`), with the exact pinned revision.

| Skill | Use in unpolar |
|---|---|
| `blast-radius` | Find what a change can break beyond the diff; complements `make impact` |
| `correct` | Turn a repeated agent mistake into a check, type or lint |
| `test-unit-review` | Audit new tests for redundancy and wrong scope |
| `simplicity-and-reuse` | Audit new/changed code for over-engineering, duplication, readability, and long/nested functions (task P00; absorbed P06) |
| `typescript-best-practices` | TypeScript in site plugins and the web extension |
| `statechart` | TLA+ checking and plain-language counterexample charts for the 3 production state machines (`FORM-01`, [ADR-0080](adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md)) |
| `create-formal-verification-skill` | Generate repo-local formal verification skills (`verify-engine-formal` in `unpolar-inference`, `verify-product-formal` in `unpolar`) with coverage maps, rebase-invariant `covered_tree_sha256` tracking, and seeded-break proof (`FV-01`, `FV-03`, `FV-04`, [ADR-0080](adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md)) |
| `maintain-formal-verification-skill` | Anti-drift upkeep loop auditing diffs past `covered_tree_sha256` to keep `FORM-01` TLA+ models and `FORM-02` Kani/Miri harnesses synchronized with changed code (`FV-01`, `FV-03`, `FV-04`, [ADR-0080](adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md)) |
| `create-verification-skill` | Generate local verification skills once their real access paths exist: `verify-unpolar` and the R1 `perf-check` qualification in task P09; the per-repository `architecture-diagram` skills (tasks P03b, 066d and 036b in R1; 066e deferred to R6) and the `metrics-history` skills (task 069a in R1; 066f deferred to R6) |
| `maintain-verification-skill` | Manual periodic refresh of `verify-unpolar`; not a CI bot |
| `tdd` | Regression tests for bug fixes |

To add to `bajor/skills` first (generic Apple workflows, currently drafts in
`bajor/tools-configs` PRs #86, #91 and #92): `apple-build-verify`,
`apple-debug`, `apple-smoke-test`, `apple-performance`. They use official Apple
tooling only ([section 22](22-apple-verification.md)).

Not adopted: the `principle-*` set (about 30 skills that overlap AGENTS.md and
would crowd agent context), personal and unrelated skills, and
`reproduce-and-fix-issues` (bound to another project's automation).

## 21.5 Application-specific skills (monorepo only)

| Skill | Purpose |
|---|---|
| `verify-unpolar` | How to build, run and verify each module: simulators, enabling the Safari extension, journeys, expected results (task `022`) |
| `changelog-entry` | Check affected modules and write component `CHANGELOG.md` entries before opening a trail (task `P07`) |
| `scenario-coverage` | Verify behavioral tests (`@Test`, Vitest, `pytest`, XCUITest) drive public interfaces and match `BDD-01` (task `P08`) |
| `ios-app-ux` / `macos-app-ux` | Platform UX review checklists under `platform/apple/{ios,macos}/.agents/skills/` (task `P10`) |
| `ios-app-visual` / `macos-app-visual` | Platform visual & Dynamic Type / text-scaling review checklists under `platform/apple/{ios,macos}/.agents/skills/` (task `P12`) |
| [`perf-check`](../agents/unpolar/.agents/skills/perf-check/SKILL.md) (full-V1 draft) | Task P09 creates/qualifies the R1 version in `unpolar/.agents/skills/perf-check/SKILL.md`: run host gates locally and PERF-09 on the two required floor devices (`floor-mobile` + `floor-mac`, [ADR-0065](adr/0065-single-mobile-floor-device.md)) on `main`, nightly, release and `perf/*` branches under [section 29.8.1](29-device-performance.md#2981-r1-pre-publication-regression-check) (excluding `docs-only` changes, [ADR-0064](adr/0064-architecture-review-hardening.md)); later releases add their applicable model cases |
| [`device-perf`](../agents/unpolar/.agents/skills/device-perf/SKILL.md) (draft) | Run PERF-01, PERF-02, MODEL-05 on device and the sustained run on the floor devices under the section 29.8 protocol: fresh process, kernel peak, 3 completions, kernel termination records |
| `architecture-diagram` | Advisory/nightly ([ADR-0064](adr/0064-architecture-review-hardening.md)): regenerate `docs/diagrams/architecture.svg` from the build manifests (DIAG-01); task P03b creates it with `create-verification-skill` |
| `perf-report` | Advisory/weekly ([ADR-0064](adr/0064-architecture-review-hardening.md)): report performance changes in `github.com/bajor/unpolar-performance` under `reports/unpolar/`, listed at <https://bajor.github.io/unpolar-performance/raporty.html>, with commit deltas and explanations (PERF-12). Task P03c writes it after task P01a |
| `verify-performance-sync` | Pre-push check against `github.com/bajor/unpolar-performance`: fails before push if any performance-related file changed without syncing `unpolar-performance` (`refresh-limits` / `perf-report`). Installed in `unpolar-architecture` now, `unpolar` (task P03d), `unpolar-inference` (task 066i), `unpolar-sites` (task 036d), and deferred R6 `unpolar-post-training` (task 066j) |
| `verify-r1-boundaries` | Pre-push anti-drift guard in `github.com/bajor/unpolar` (task `P03e`, updated in `082a` per [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)): fails before push on R2+ scope leaks (`MetricKit` in `.appex`, `StoreKit` / billing / `paid-training` which stay banned across R1–R7 per [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)), on manifest host-permission drift (enforcing exact `"optional_host_permissions": ["https://*/*"]` and zero `<all_urls>` in required permissions per `SITE-01`/`SITE-02`), and on app code no release may hold (`CloudKit`, `NLTagger`, [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)), local `features/content-filtering/sites/` plugin code, non-HTTPS `@unpolar/sites` pins, direct edits inside read-only `docs/architecture/` (`architecture.lock.json` mismatch), `FILTER-01`, `DEV-01`, or `LINT-01` violations |
| `verify-product-formal` *(R5)* | Local formal verification skill in `github.com/bajor/unpolar` generated via `create-formal-verification-skill` (card `FV-04`, [ADR-0080](adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md), [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)): runs the 2 product TLA+ models (`ByomJetsamProbe`, `ModelActivationRollback`) via `/statechart` (`FORM-01`), tracks rebase-invariant `covered_tree_sha256`, and enforces seeded-break verification |
| `add-feature-module` *(optional draft / R2+)* | Ordered steps: registry entry, SwiftPM and pnpm targets, REQ-tagged tests, `make impact` check |
| `add-site-plugin` *(optional draft / R2+)* | Author a bundled site plugin in `github.com/bajor/unpolar-sites`, release to `github.com/bajor/unpolar-sites`, and bump the pinned `@unpolar/sites` package + `modules.yaml` `sites` entry in `github.com/bajor/unpolar` ([ADR-0038](adr/0038-site-plugins-repository.md), [ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md)) |
| [`model-artifact-check`](../agents/unpolar/.agents/skills/model-artifact-check/SKILL.md) *(optional draft / R2+)* | Validate a release candidate through `decisions check`: MODEL-01, MODEL-04, DEC-01, DEC-02, MODEL-05, LIC-01, and load increment |
| [`handler-limit-probe`](../agents/unpolar/.agents/skills/handler-limit-probe/SKILL.md) *(optional draft)* | Re-measure the handler limit and memory charging after a major OS upgrade or on a new device class |
| `safari-extension-debug` *(optional draft)* | Attach to the extension process, read logs, reproduce message-path failures |

The inference and sites repositories (and, once created in R6, the training
repository) keep their own local skills under their own `.agents/skills/`, by
these same rules, and vendor generic skills with their own locks
(`036a` + `036f` in `unpolar-sites`).
`github.com/bajor/unpolar-architecture` stays permanently alive as the project
orchestrator ([ADR-0067](adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md))
and holds its own local skills (`implement-next-r1-ticket`,
`verify-unpolar-architecture`, and `verify-performance-sync`). Each code
repository also holds its own pre-push `verify-performance-sync` skill against
`github.com/bajor/unpolar-performance` (task `P03d` in `unpolar`, `066i` in
`unpolar-inference`, `036d` in `unpolar-sites`, deferred `066j` in R6), plus
its pre-push anti-drift guards (`verify-r1-boundaries` via `P03e` in `unpolar`;
`verify-inference-contract` via `066k` in `unpolar-inference`;
`verify-sites-contract` via `036e` in `unpolar-sites`), and the public
website `github.com/bajor/unpolar-website` adds root `AGENTS.md` + `verify-website-sync`
in task `061c`. From the start of R2, `unpolar`, `unpolar-inference` and
`unpolar-sites` each hold a pre-push `verify-dead-code` skill that scans the
whole repository for unreached code and unused dependencies (gate `DEAD-01`,
card
[DEAD-R2-01](r2-delivery/tasks/DEAD-R2-01-dead-code-verification-skill.md)),
and `unpolar-inference` extends its existing `verify-performance-sync` pre-push
script with `verify-engine-arch-sync` keeping
`unpolar-performance/src/silnik-r2.html` synchronized with `unpolar-inference`
as the authoritative source of truth for engine architecture and diagrams (gate
`ARCH-SYNC-01`, card
[ARCH-SYNC-R2-01](r2-delivery/tasks/ARCH-SYNC-R2-01-engine-architecture-sync-skill.md),
[ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md); draft at
[`agents/unpolar-inference/.agents/skills/verify-engine-arch-sync/`](../agents/unpolar-inference/.agents/skills/verify-engine-arch-sync/SKILL.md)).
Each code repository also holds its own advisory
`architecture-diagram` skill over its own manifests and `docs/diagrams/`
(tasks `P03b`, `066d`, and `036b` in R1; `066e` deferred to R6), and the inference repository
(plus training in R6) holds a `metrics-history` skill recording metrics with
the UTC time and measured commit on `main`, nightly, release and `perf/*`
builds (HIST-01, task 069a in R1; 066f deferred to R6;
[ADR-0064](adr/0064-architecture-review-hardening.md)), and an advisory/weekly
`perf-report` skill reporting that history's values and commits in
`unpolar-performance` (PERF-12, task 066g in R1; 066h deferred to R6), from R2
a `verify-engine-dev` skill generated via `create-verification-skill` (card
[ENG-CLI-01](r2-delivery/tasks/ENG-CLI-01-dev-cli-doctor-fixtures-gguf-and-arena-planner.md))
and kept current via `maintain-verification-skill` (cards
[ENG-CLI-02](r2-delivery/tasks/ENG-CLI-02-dev-cli-uvocab-tokenizer-tracer-and-prompt-fit.md)
and
[ENG-CLI-03](r2-delivery/tasks/ENG-CLI-03-dev-cli-graph-inspector-eval-profiler-and-debug-tap-diff.md))
driving the strictly dev-only `unpolar-dev` CLI (`doctor`, `gen-fixture`,
`inspect-gguf`, `plan-arena`, `inspect-uvocab`, `tokenize`, `prompt-fit`,
`inspect-graph`, `eval`, `profile`, `debug-tap-diff`) for fast inner-loop
substantive agent verification on `linux-opt-host` and `floor-mac` before
running the formal verification skills generated via
`create-formal-verification-skill` (`verify-engine-formal`,
`verify-engine-classification`; draft at
[`agents/unpolar-inference/.agents/skills/verify-engine-dev/`](../agents/unpolar-inference/.agents/skills/verify-engine-dev/SKILL.md)),
an `engine-perf-matrix` skill that measures every engine
configuration of the device pool against its own baseline before an engine
change is pushed (PERF-13, `TCB-01`, card
[PERF-R2-02](r2-delivery/tasks/PERF-R2-02-engine-configuration-performance-matrix.md);
draft at
[`agents/unpolar-inference/.agents/skills/engine-perf-matrix/`](../agents/unpolar-inference/.agents/skills/engine-perf-matrix/SKILL.md)),
an `opt-hillclimb` skill enforcing worktree-isolated autonomous performance
hill-climbing with anti-tamper guards, pre-run predictions, serialized
`bench-lock`, Pareto non-degradation, and mandatory 3-repo documentation on
merge (`OPT-GUARD-01`, card
[OPT-GUARD-R2-01](r2-delivery/tasks/OPT-GUARD-R2-01-autonomous-perf-hillclimbing-guardrails.md),
[ADR-0094](adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md);
draft at
[`agents/unpolar-inference/.agents/skills/opt-hillclimb/`](../agents/unpolar-inference/.agents/skills/opt-hillclimb/SKILL.md)),
and a `verify-engine-formal` skill that runs `FORM-02` (`Kani` + `Miri` +
split `ASan`+`UBSan` and `TSan` over the `ggml`/FFI/Swift boundary +
`cargo-fuzz` / BPE differential corpus), `FORM-01`
(`EngineSessionIsolation.tla`), rebase-invariant `covered_tree_sha256` drift
checks, and `TCB-01` parity (including backend-aware `libmalloc`
`malloc_statistics_t.size_in_use` and `ledger_phys_footprint` bounded-delta
`delta(10->200) <= max_jitter_kib && delta(100->200) <= max_jitter_kib` guard); `FORM-02` runs in PR Stage `B`
and via manual `verify-engine-formal` skill invocation whenever covered files
change (never as a heavy local `pre-push` hook, card
[FV-03](r2-delivery/tasks/FV-03-uvocab-kani-fuzz-dti-tla-tcb01-and-engine-skill.md),
[ADR-0080](adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md),
[ADR-0085](adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md);
draft at
[`agents/unpolar-inference/.agents/skills/verify-engine-formal/`](../agents/unpolar-inference/.agents/skills/verify-engine-formal/SKILL.md)),
and a `verify-engine-classification` skill that runs blocking gate `CLASS-01`
(`cargo xtask verify-classification`) immediately after writing the R2 Rust
engine (`CLASS-R2-01`, gating `ENG-05` and `OPT-GUARD-R2-01`) and across every
R3 optimization (`R3-02`..`R3-08`), verifying end-to-end functional sanity,
exact post-NFC `.uvocab` v1 tokenization, non-chaining per-model and
per-language (`en`/`pl`) classification parity & quality non-inferiority
(`Flip Rate`: `0` outside the `0.01` threshold band, `<= 0.5%` raw same-device;
`Delta Accuracy >= -0.01`, `Delta F1 >= -0.01`, `0` additional outside-band
ground-truth errors, `Delta Brier <= +0.005`, `Delta ECE <= 0.005`, centered
option-logit `<= 1e-2`), 1/3/9-question `seq_copy` and sequential
order-invariance (zero cross-post bleed) on the exact same R1 bundled models
(`basal-omni-pico` and `pico-t`) against frozen `llama.cpp b12110` references
(`floor-mac`, `floor-mobile`, `linux-x86_64`), archiving `code_tree_hash`-bound
append-only reports under `docs/measurements/classification-parity/` (never
mutating `SKILL.md` on `opt/*`), plus 7 seeded negative proofs and automatic
`DebugTap` fault localization on frozen probes & `DEC-01` prompts on failure (card
[CLASS-R2-01](r2-delivery/tasks/CLASS-R2-01-formal-engine-classification-parity-skill-and-gate.md),
[ADR-0096](adr/0096-r2-r3-formal-engine-classification-parity-verification.md);
draft at
[`agents/unpolar-inference/.agents/skills/verify-engine-classification/`](../agents/unpolar-inference/.agents/skills/verify-engine-classification/SKILL.md)); the
sites repository has no `metrics-history` or `perf-report` (`P01a`), because it
has no performance source and plugins are measured inside `unpolar`. No local skill
is shared between repositories: each is application-specific to the repository
that holds it
([ADR-0036](adr/0036-separate-training-repository.md),
[ADR-0037](adr/0037-inference-repository.md)). The inference repository's
harness procedure for engine measurements belongs to it, not to this
repository's `device-perf` skill, which measures the product's handler.

The four performance skills are drafts stored at their target path under
[`agents/unpolar/.agents/skills/`](../agents/unpolar/.agents/skills/):
`P09` creates/qualifies `perf-check`, `026a` copies and adapts `device-perf`
(extended for `PERF-01`/`PERF-02` in `079`), `P03c` owns `perf-report`, and
`P03d` owns `verify-performance-sync` (while `handler-limit-probe` and
`model-artifact-check` remain optional/R2+ drafts until scoped).
Do not copy the full-V1 `perf-check` unchanged into R1: task P09 adapts it to
R1's two floor devices and `main`/nightly/release/`perf/*` device-lab cadence
(ADR-0064, ADR-0065).

**Acceptance:** editing a vendored skill fails SKL-01; `make skills-sync` with
a new commit produces a lock diff that blocks on POL-01 until approved; Claude
Code lists the vendored and local skills in a fresh session.
