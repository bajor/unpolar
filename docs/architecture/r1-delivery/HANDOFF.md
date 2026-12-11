# R1 Session Handoff

<!-- handoff-state
state: idle
updated_at_utc: 2026-12-11
active_task: null
active_repo: null
active_branch: null
last_completed: "P03e"
-->

## Current Status

- **State:** `idle` — `P03e` (*Pre-push R1 boundary and anti-drift verification skill (`verify-r1-boundaries`) for the product repository*, [P03e](tasks/P03e-product-r1-boundary-verification-skill.md)) is complete, independently verified, and merged on `github.com/bajor/unpolar` `main` (`f47fa3003b76b11ebe54839669c6957af0f56732`). The independent fresh-session review policy in [agent-protocol.md](agent-protocol.md#verification-and-publication) and [implement-next-r1-ticket](../../.agents/skills/implement-next-r1-ticket/SKILL.md) has also been updated to use Antigravity's built-in models (default `claude-opus-5-5-medium`, never external `claude -p` or `codex`).
- **Completed R1 implementation cards:** `19` `Done` (`M01`, `M02`, `M03`, `M04`, `M05`, `M06`, `P00`, `P00a`, `P00b` [historical, superseded by `M02`], `P01a`, `P01`, `P02`, `P03`, `P03a`, `P03d`, `P03e`, `001`, `003`, `017a`), `97` `Planned`, `94` `Merged` (90 inline `-bdd` specs + 4 merged redirects `006`/`014`/`024`/`026b`), `61` `Deferred` for R2+, `16` `Withdrawn`.
- **Immediate priority:** Execute `P07` (*Give each R1 component a changelog and require entries before a trail*, `github.com/bajor/unpolar`, longest critical path and first ready in README order) or `066c` (*Create the inference repository and its pipeline*, `github.com/bajor/unpolar-inference`, `owner_gate: false`).

## Last Completed Ticket

- **Ticket:** `P03e` — *Pre-push R1 boundary and anti-drift verification skill (`verify-r1-boundaries`) for the product repository* ([P03e](tasks/P03e-product-r1-boundary-verification-skill.md))
- **Repository:** `github.com/bajor/unpolar`
- **Completed at:** `2026-12-11`
- **Merged `main` commit (`github.com/bajor/unpolar`):** `f47fa3003b76b11ebe54839669c6957af0f56732`
- **Trail / Change:** Trail `#30` (<https://entire.com/gh/bajor/-/trails/30>), change <https://entire.com/gh/bajor/-/trails/30/changes/unpolar/6> (PR <https://github.com/bajor/unpolar/pull/6>)
- **Verification summary:**
  - Created `.agents/skills/verify-r1-boundaries/` (`SKILL.md` with `Launch`/`Doctor`/`Drive`/`Evidence`/`Cleanup`/`Helpers`, 4-H2 `features/{README,r1-scope-guard,architecture-lock,core-invariants}.md`, executable stdlib-only `scripts/verify_r1_boundaries.py` supporting `doctor`, `r1-scope`, `arch-lock`, `guards`, and `all`).
  - Enforces R1 scope bans (`CloudKit`, `CKContainer`, `StoreKit`, `NLTagger`, `optional_host_permissions`, `<all_urls>`, `App-Prefs:`, `SQLITE_OPEN_WAL`, `.appex` / `project.yml` `app-extension` `MetricKit` with order- and indentation-independent parsing, `./` normalization, fail-closed unparsed target reporting, and `type: application` authority, forbidden local `features/content-filtering/sites/` files and symlinks, forbidden `entire://` pins, `modules.yaml` R1 scope), read-only `docs/architecture/` parity via `tools/repo sync-architecture --check`, and `FILTER-01` (ignoring `->`, `=>`, and generic angle-bracket type syntax) / `DEV-01` / `LINT-01` core invariants.
  - Registered `.agents/skills/verify-r1-boundaries/**` in `tools/repo/protected-paths.yaml` (`verification_skills`, `SKL-02` / `POL-01`) and `.agents/skills/verify-r1-boundaries` in `skills.lock.json` (`local_skills`, `SKL-01`), and moved `verify-r1-boundaries` to active mandatory pre-push checks in root `AGENTS.md`.
  - Verified locally on final pushed commit `f31a600de6a1c196343eafbd491923ad8bf8c722` (rebase-merged as `f47fa3003b76b11ebe54839669c6957af0f56732`): `make check` (`GEN-01`, `OWN-01`, `SKL-01`, `DOCS`, `OSS-01`, `95/95` tests including `30` single-aspect `@task-P03e` tests, `HYG-01: no leaks`, `YAML OK`), `ruff check --ignore-noqa` on touched files (0 issues), `pyright` (0 errors, 0 warnings), `simplicity-and-reuse` (0 hand-written readability signals), `test-unit-review`, seeded deviations (`exit 1` on disposable copies), and strict post-merge `verify_r1_boundaries.py all` + `verify_performance_sync.py all` on `main` (`Overall: PASS (total_errors=0)`).
  - Verified exact-HEAD GitHub Actions CI run <https://github.com/bajor/unpolar/actions/runs/48859700648> (`success`, all 7 jobs including `policy gate`, `maintainer approval for protected paths`, `actionlint`, and `ci-gate`), `entire trail merge unpolar/6 --dry-run --json` (`mergeable: true`), and independent fresh-session reviews across all 4 iterations (`Open: 0`, `Resolved: 7`, final Antigravity `claude-opus-5-5-medium` verdict: `APPROVE`).

## Unfinished Work

- None.
- **Note for `066c` (next `unpolar-inference` card):** On `M05` push-to-`main` run `48792934635`, `tag-contract-version` (which has `needs: [ci-gate]` and `if: github.event_name == 'push' && github.ref == 'refs/heads/main'`) was skipped because GitHub Actions' implicit `success()` propagates transitive skips from `policy-approval` even across `ci-gate`'s `if: always()`. In `066c` (before `066d` introduces `contract/VERSION`), update `tag-contract-version`'s `if:` in `github.com/bajor/unpolar-inference/.github/workflows/ci.yml` to `if: ${{ always() && needs.ci-gate.result == 'success' && github.event_name == 'push' && github.ref == 'refs/heads/main' }}` so `tag-contract-version` executes on every green `main` push.
- **Note for future `bajor/github-workflows` update (non-blocking):** `checks/secrets.sh` in `v1.0.0` runs `gitleaks git .` without `--log-opts=HEAD` when `--base` is omitted, which scans unpushed local `refs/entire/checkpoints/*` refs on repos with local checkpoints. `unpolar`'s `tools/repo/governance.py` works around this cleanly by passing the empty root commit (`--base e87e4d7...`, verified with `git diff-tree --root`) when local `refs/entire/` exist.

## Blockers

- None.

## Owner External Prerequisites

| Prerequisite | Needed by | Current verified state / action needed |
|---|---|---|
| `github.com/bajor/unpolar-architecture` | `M01`, `M06`, `005`, `017a` | **Done (`M01`, 2026-12-11):** public GitHub repo (`rebase`-only, `delete_branch_on_merge: true`), Ruleset `#29269934` requiring `ci-gate`, Entire GitHub App enabled on **All repositories**, Trails + Merge Gates (`checks`, `findings`, `up_to_date`) active; remains permanently live and unarchived (`ADR-0067`) |
| `github.com/bajor/github-workflows` | `M02`, `M05`, `P01`, `011`, `036a` | **Done (`M02`, 2026-12-11):** public GitHub repo (`rebase`-only, `delete_branch_on_merge: true`), Ruleset `#29274493` requiring `ci-gate`, Entire mirror + Trails + Merge Gates active, annotated tag `v1.0.0` (`c8900ca9b264b6e2b0e16f14fa84e06e940b85b1`) published on green `main` |
| `github.com/bajor/unpolar-website` & `github.com/bajor/unpolar` | `M03`, `P01`, `P02`+, `061b`–`061d`, `062`, `065` | **Done (`M03` + `P01`, 2026-12-11):** website at `github.com/bajor/unpolar-website` (`60bfde14...`, live HTTP 200 at <https://bajor.github.io/unpolar-website/>, Entire mirror + Trails + Merge Gates active); product monorepo `github.com/bajor/unpolar` populated on `main` (`f47fa300...`, `rebase`-only, `delete_branch_on_merge: true`, Environment `protected-paths` present with `protection_rules: []` per owner instruction on 2026-12-11 so `policy-gate`/`policy-approval` run without manual pause during R1 delivery, Branch Ruleset `#29292824` requiring `ci-gate` + linear history, Entire mirror `aws-eu-central-1.entire.io` + Trails + Merge Gates active, local capture enabled with `checkpoint_push_disabled: true`) |
| `github.com/bajor/unpolar-performance` | `M04`, `P03c`, `P03d`, `036d`, `066g`, `066i` | **Done (`M04`, 2026-12-11):** public GitHub repo (`rebase`-only, `delete_branch_on_merge: true`, live HTTP 200 at <https://bajor.github.io/unpolar-performance/>, Entire mirror + Trails + Merge Gates active, `source_commit: dcb3032`, GitHub-only links enforced by `check_site.py` and `verify_performance_sync.py`) |
| `github.com/bajor/unpolar-inference` | `M05`, `066c`–`078b`, `071a`, `072a`, `078c` | **Done (`M05`, 2026-12-11):** public GitHub repo (`rebase`-only, `delete_branch_on_merge: true`, Environment `protected-paths`, Branch Ruleset `#29281093` requiring `ci-gate`, Entire mirror + Trails + Merge Gates active, green `main` CI run `48792934635` on `3a80316425869d0ae7a5dde884deed35fb3600c6`, zero-auth SwiftPM & native `gh release` qualified) |
| Retire Buildkite, `et/unpolar/*`, and `*-releases` mirrors | `M06` | **Done (`M06`, 2026-12-11):** deleted `bajor/unpolar-inference-releases`, `bajor/unpolar-site-releases`, Buildkite pipelines (`bajor/unpolar`, `bajor/unpolar-inference`), `/et/unpolar/*` Entire repos (`unpolar-architecture`, `unpolar`, `unpolar-inference`), and obsolete local clones (`../unpolar-app`, `../unpolar-inference-releases`, `../buildkite-pipelines`) |
| `github.com/bajor/unpolar-sites` | `036a`–`036g`, `045`, `037`, `045a` | **Create in `036a` (`owner_gate: true`):** create public repo (`rebase`-only + `protected-paths` environment + `.github/workflows/ci.yml` publishing native GitHub Releases via `GITHUB_TOKEN`) |
| `github.com/bajor/skills` (`bajor/agents`) | `P00`, `P00a`, `P03`, `036f`, `066l` | **Done for `P00`/`P00a`:** `simplicity-and-reuse` (`f5e4018a...`, PR #11) and generic Apple skills (`5dfc34ff...`, PR #13) merged on `main` |
| Self-hosted GitHub Actions runners (`device-lab`, `release-signing`) | `017b`, `017c`, `P17`, `063`, `078a`, `079` | Provision self-hosted `device-lab` (`floor-mobile`, `floor-mac`) runners in `017b` and isolated `release-signing` Mac (Environment `release-signing`, `main`/tags only) in `017c` |
| Apple Developer Portal & App Store Connect | `017a`, `069p`, `018`, `020a`, `031`, `017c`, `P17`, `062`, `062a`, `065` | `Apple Development` cert + configured `<TeamID>` + paired `iPad Air M3` (USB or LAN) ready; register `app.unpolar.*` App IDs, App Groups, `Apple Distribution` cert, App Store Connect records, and TestFlight External Beta group/invitation link (`065`, [ADR-0069](../adr/0069-r1-testflight-beta-and-website-invitations.md)) before `018`/`P17`/`062`/`065` |
| Owner legal identity & §31.9 signoff | `041`, `062`, `065` | Supply owner legal identity & contact details before `041` and complete signoff on `r1-free-release-assessment.yaml` (§31.9, `LEGAL-01`) before `062` |
| Local `xcodebuild` / toolchain & external volume | `017a`, `066c`, `010`, `017`, `018` | **Ready (`017a`, 2026-12-11):** `apple-dev check` passes on external APFS volume, `Xcode 26.6 (17F113)` with `macosx26.5` + `iOS 26.5 (23F77)` installed (minimal macOS and `generic/platform=iOS` builds exit `0`), `Swift 6.3.3`, `xcrun swift-format 6.3.0`, `swiftlint 0.65.1`, `ruff 0.17.6`, `ninja 1.13.2`, `xcodegen`, `cmake`, `node v25.8.2`, `pnpm 11.9.0`, `uv 0.11.7`, `pyright 1.1.414`, narrow `NOPASSWD` `sudoers` for `/usr/bin/log collect --device-udid *`, and verified wireless `devicectl --domain-type systemCrashLogs` + `appDataContainer` export |

## Next Recommended Ticket(s)

Run `python3 .agents/skills/implement-next-r1-ticket/scripts/next_ticket.py --critical-path --json` for live DAG state.

**Unlocked R1 Backlog (`M01`–`M06`, `017a`, `P01`, `P02`, `P03`, `P03a`, `P03d`, and `P03e` complete):**

1. **`P07`** *(first ready in README order and longest critical path, `owner_gate: false`)* — *Give each R1 component a changelog and require entries before a trail* (`github.com/bajor/unpolar`, card [P07](tasks/P07-component-changelogs.md)).
2. **`005`** *(`owner_gate: true`)* — *Inference contract and architecture approval* (`github.com/bajor/unpolar-architecture`, card [005](tasks/005-capture-contract-approval.md)).
3. **`066c`** *(`owner_gate: false`)* — *Create the inference repository and its pipeline* (`github.com/bajor/unpolar-inference`, card [066c](tasks/066c-inference-repository.md)).
4. **`036a`** *(`owner_gate: true`)* — *Create the sites repository, SitePlugin contract, plugin.json schema, and GitHub Actions CI* (`github.com/bajor/unpolar-sites`, card [036a](tasks/036a-sites-repository.md)).

## Repository & Hardware Notes for Next Session

- **Independent code review policy (updated 2026-12-11):** Never invoke external `claude` (`claude -p`) or `codex` CLIs (the owner no longer holds external Claude Code or Codex subscriptions). Run fresh-session independent reviews using Antigravity's built-in models (default `claude-opus-5-5-medium`, falling back to `claude-sonnet-5-5-medium` or another model from `agy models`) via local `ConversationService/CreateConversation` inside Antigravity or `agy --model claude-opus-5-5-medium -p "..."` outside the Antigravity language server.
- **Shared `HYG-01` pin (`M02`):** `github.com/bajor/github-workflows` annotated tag `v1.0.0` resolves to commit `c8900ca9b264b6e2b0e16f14fa84e06e940b85b1` (with `.github/workflows/hygiene.yml` pinning composite actions to `8e98362d5f7ec2ea68831bc3101bb4aba6088f0c`). Downstream workflows in `P01`, `011`, and `036a` pin `bajor/github-workflows/.github/workflows/hygiene.yml@c8900ca9b264b6e2b0e16f14fa84e06e940b85b1 # v1.0.0`. Always execute `checks/repo-hygiene.sh` and `checks/secrets.sh` via `bash` (never `sh` — Ubuntu `/bin/sh` is `dash`).
- **Entire GitHub onboarding checklist (learned in `M01`–`M05`, `P01`):** The Entire GitHub App on `bajor` already has **All repositories** access. For any newly created `github.com/bajor/*` repo (`036a` `unpolar-sites`), the owner still needs to: (1) onboard the mirror (`entire repo mirror add /gh/bajor/<repo> --cluster aws-eu-central-1.entire.io`), and (2) in the Entire web UI for `gh/bajor/<repo>`, enable **Trails** and **Merge Gates** (`checks`, `findings`, `up_to_date`; leave `approvals` off for single-owner merges) so `entire trail merge --dry-run --json` enforces CI checks and findings.
- **GitHub Actions pins:** `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1`, `astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2` (`version: "0.11.7"`, `python-version: "3.12"`), and `env -u GH_TOKEN gh ...` when ambient `GH_TOKEN` lacks `repo`/`workflow` write scopes.
- **GitHub Actions `macos-26` SwiftPM & env-scrub lessons (learned in `M05`):**
  - Never pass `BASE_SHA` via step `env:` when `Makefile` uses `BASE_SHA ?=` (use `PLAN_BASE_SHA` + explicit `BASE_SHA=` on full runs), and scrub `BASE_SHA`, `MAKEFLAGS`, `MFLAGS`, `MAKELEVEL`, `STAGED`, `GITHUB_EVENT_NAME`, `GITHUB_REF`, `GITHUB_STEP_SUMMARY`, and `GITHUB_OUTPUT` in disposable test fixtures.
  - Nested `swift package dump-package` calls inside `swift test` must pass an isolated temporary `--scratch-path` to avoid deadlocking on `.build/.lock` on `macos-26`.
  - Any post-`ci-gate` job (`tag-contract-version`, `release-publish`) whose upstream `ci-gate` aggregates conditionally skipped jobs (`policy-approval`) must guard with `if: ${{ always() && needs.ci-gate.result == 'success' && ... }}` so GitHub Actions does not propagate transitive skips.
- **Live orchestrator policy (`ADR-0067`, `ADR-0070`):** Never archive `unpolar-architecture`. Group M, Group A (`001`–`005`, `026c`), ADRs, `HANDOFF.md`, and cross-repo orchestration stay here permanently; `github.com/bajor/unpolar` pins commits in `architecture.lock.json` via `tools/repo sync-architecture`.
- **Relative repository discovery:** Always match target repositories by `git remote -v`, not directory name. Active sibling checkouts after `M06`: `../unpolar-architecture`, `../unpolar`, `../unpolar-website`, `../unpolar-inference`, `../unpolar-performance`, `../github-workflows`, and `../skills` (all pointing exclusively to `github.com/bajor/*`).
- **Physical mobile test device policy (`ADR-0065`):** Use **only iPad Air M3 (`iPad15,3`)**, connected **either via USB cable or over the local network** (`devicectl` / Xcode wireless debugging — never require USB-only cabling, except unplugged local-network runs for battery/Power Profiler), for physical iOS/iPadOS verification. Do not run tests on an iPhone.
