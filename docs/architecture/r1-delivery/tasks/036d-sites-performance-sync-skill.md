---
id: "036d"
trail: E
repository: github.com/bajor/unpolar-sites
depends_on: ["036a", "P01a"]
status: Done
completed_at: 2026-12-18
completed_commit: "5a2f4c20463c27f3b52903a091742aaa124bed60"
completed_ref: "https://entire.com/gh/bajor/-/trails/100/changes/unpolar-sites/3"
---
# 036d. Pre-push performance-sync verification skill (`verify-performance-sync`) for the sites repository

**[user requirement, 2026-12-10 UTC; [ADR-0068](../../adr/0068-sites-repository-in-r1-and-github-releases.md)]**
Every code repository besides `unpolar-architecture` (already configured) and
`unpolar-performance` itself installs its own local `verify-performance-sync`
verification skill and mandates running it before every push in root `AGENTS.md`:
whenever a commit or local diff touches script bundle size limits (`PERF-04`),
extraction bounds (`1200`-char / `2400`-byte `BUDGET-04`), or performance-related
manifests, `github.com/bajor/unpolar-performance` must be checked and updated
post-merge via `refresh-limits` before pushing `main`.

**[design choice]** Runs in `github.com/bajor/unpolar-sites` right after `036a` and
Day-1 `P01a` (so `unpolar-performance/data/meta.json` `source_commits` schema
exists), gating `036g` and `045`.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Inline test protocol](../bdd-follow-ups.md)
- [Task 036a](036a-sites-repository.md) and
  [Task P01a](P01a-performance-reports-for-every-repository.md)
- [Application-specific skills](../../21-skills.md#215-application-specific-skills-monorepo-only)
- Orchestrator reference implementation:
  `unpolar-architecture/.agents/skills/verify-performance-sync/`

## Deliver

1. Create `.agents/skills/verify-performance-sync/` inside
   `github.com/bajor/unpolar-sites` (following `create-verification-skill` with
   `SKILL.md` sections `Launch`, `Doctor`, `Drive`, `Evidence`, `Cleanup`,
   `Helpers`; 4-H2 `features/*.md`; and stdlib Python
   `scripts/verify_performance_sync.py`):
   - **Watched performance paths (`PERF_WATCHED_PATHS`):**
     `packages/contract/**`, `plugins/**/plugin.json`, extraction window
     constants (`1200` chars / `2400` bytes, `BUDGET-04`), and script size budget
     definitions (`PERF-04`).
   - **Checks (`doctor`, `detect`, `links`, `parity`, `site`, `all`, plus
     `--branch-safe`):** verifies the sibling `unpolar-performance` checkout
     (`../unpolar-performance` or `UNPOLAR_PERFORMANCE_REPO`), detects any
     committed or working-tree change in watched paths (gracefully returning
     `not-yet-initialized` with exit `0` when pre-`045` plugin paths do not
     exist yet) relative to `unpolar-performance`'s `data/meta.json`
     `source_commits["unpolar-sites"]` (falling back cleanly on a freshly seeded
     `main` without deadlocking on unreachable history), checks `PERF-04` /
     `BUDGET-04` parity against `unpolar-performance` `src/inne.html` section 7,
     and runs `make check` in `unpolar-performance`. On feature branches (`HEAD !=
     main`), `pre-push` passes `--branch-safe` (deferring `detect`/`links`/`parity`
     so unmerged feature SHAs are never pinned in `unpolar-performance`); strict
     `all` + `refresh-limits` sync runs immediately after merge to `main`.
     `github.com/bajor/unpolar-sites` writes no `PERF-12` report chain (`P01a`).
2. Verify `.agents/skills/verify-performance-sync/**` is protected by `SKL-02` /
   `POL-01` and root `AGENTS.md` in `github.com/bajor/unpolar-sites` mandates running
   `verify-performance-sync.py all --branch-safe` on feature branches and strict
   `all` on `main`.

## Inline behavioral checks (`@task-036d`)

Implement directly inside `036d`'s PR using native Vitest / Python unit tests
(no external Gherkin runner):

- **B1.** Clean synced state with zero watched diffs (or `not-yet-initialized`
  pre-`045` state) exits `0` (`Overall: PASS (total_errors=0)`).
- **B2.** Seeded negative proof on disposable fixture copies: an edit to a
  synthetic `packages/contract/` or extraction-bound fixture with
  `unpolar-performance` unsynced exits non-zero (`FAIL`) in strict mode naming
  the drift and required `refresh-limits` update steps.

## Architecture checks

- **A1.** A sibling `../unpolar-performance` fixture passing `make check` with a
  stale `data/meta.json` `source_commits["unpolar-sites"]` behind watched
  changes in `unpolar-sites` fails strict `verify_performance_sync.py all`
  until synced and committed, while `--branch-safe` on a feature branch passes.

## Seeded deviations

On disposable branches:

- Skip reading `packages/contract/` diffs in the watcher: B2 fails.
- Accept a stale `source_commits["unpolar-sites"]` in strict mode: A1 fails.

## Stop conditions

Never pin unmerged feature-branch SHAs into `unpolar-performance`, and never
create a `PERF-12` `reports/unpolar-sites/` directory (`P01a`).

## Acceptance

- A fresh session in `github.com/bajor/unpolar-sites` discovers
  `verify-performance-sync` and root `AGENTS.md` blocks unsynced performance
  pushes on `main` while supporting `--branch-safe` on feature branches.
- Positive run (`PASS`) and disposable negative proof (`FAIL` on seeded drift)
  pass before merge.
