---
id: "066i"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["066c", "P01a"]
status: Done
completed_at: 2026-12-18
completed_commit: "ce8439949df6d45580dfc446bb7e967970254fd7"
completed_ref: "https://entire.com/gh/bajor/-/trails/76/changes/unpolar-inference/7"
---
# 066i. Pre-push performance-sync verification skill (`verify-performance-sync`) for the inference repository

**[user requirement, 2026-12-10 UTC]** Every repository in the project besides
`unpolar-architecture` (already configured) and `unpolar-performance` itself
installs its own local `verify-performance-sync` verification skill and mandates
running it before every push in root `AGENTS.md`: whenever a commit or local
diff touches performance-related files, `github.com/bajor/unpolar-performance`
must be checked and updated if out of sync before pushing.

**[design choice]** Runs in `github.com/bajor/unpolar-inference` right after `066c`
and Day-1 `P01a` (so `unpolar-performance/data/meta.json` `source_commits` schema
exists before `066a` creates `contract/profiles.yaml`),
gating `066` and engine development (`HANDOFF.md` anti-drift priority).

## Read first

- [Agent protocol](../agent-protocol.md)
- [Inline test protocol](../bdd-follow-ups.md)
- [Task 066c](066c-inference-repository.md) and
  [Task 066g](066g-inference-performance-report-skill.md)
- [Task P01a](P01a-performance-reports-for-every-repository.md)
- [Application-specific skills](../../21-skills.md#215-application-specific-skills-monorepo-only)
- Orchestrator reference implementation:
  `unpolar-architecture/.agents/skills/verify-performance-sync/`

## Deliver

1. Create `.agents/skills/verify-performance-sync/` inside
   `github.com/bajor/unpolar-inference` (following `create-verification-skill` with
   `SKILL.md` sections `Launch`, `Doctor`, `Drive`, `Evidence`, `Cleanup`,
   `Helpers`; 4-H2 `features/*.md`; and `scripts/verify_performance_sync.py`):
   - **Watched performance paths (`PERF_WATCHED_PATHS`):**
     `contract/profiles.yaml`, `contract/VERSION`, `bench/**`,
     `docs/measurements/**`, and llama.cpp pin / build flag definitions
     (excluding general `Sources/**` and `Package.swift` so routine code PRs are
     not blocked on public `unpolar-performance` updates).
   - **Checks (`doctor`, `detect`, `links`, `parity`, `site`, `all`, plus `--branch-safe`):**
     verifies the sibling `unpolar-performance` checkout (`../unpolar-performance`
     or `UNPOLAR_PERFORMANCE_REPO`), detects any committed or working-tree
     change in watched paths (handling pre-`066a`/`069a` missing files
     gracefully as `not-yet-initialized` with exit `0` when none exist yet)
     relative to `unpolar-performance`'s `data/meta.json`
     `source_commits["unpolar-inference"]` (falling back to
     `contract/profiles.yaml` / `data/progress.json` value parity without
     deadlocking on an unreachable `origin/main..HEAD` diff when
     `source_commits["unpolar-inference"]` is not yet seeded on a freshly
     merged `main`, never attempting `git diff` against `unpolar-architecture`'s
     `source_commit`), checks
     engine cap and optimization parity (`contract/profiles.yaml` bounds when
     present vs. `unpolar-performance` `src/` and `data/progress.json`), and runs
     `make check` in `unpolar-performance`. On feature branches (`HEAD != main`),
     `pre-push` passes `--branch-safe`: `doctor` validates tools/checkout/`meta.json`,
     `site` runs `make check` and warns on a dirty sibling `unpolar-performance` tree /
     logs `INFO` on unpushed perf commits (failing strictly on `main`), `detect` checks
     `source_commits["unpolar-inference"]` ancestry and defers watched-path sync, and
     `links`/`parity` defer on feature branches (preventing parallel-session deadlocks and
     never writing unmerged branch SHAs into `unpolar-performance`), while strict `detect`/
     `links`/`parity`/`site` + `refresh-limits` sync runs immediately after merge to `main`.
     Per `ADR-0064` decision 16 and `066g`, `perf-report` (`PERF-12` /
     `reports/metrics/unpolar-inference.csv`) remains advisory/post-push and
     never blocks pre-push.
2. Update root `AGENTS.md` in `github.com/bajor/unpolar-inference` to mandate running
   `.agents/skills/verify-performance-sync/SKILL.md` (`--branch-safe` on feature
   branches, strict `all` after merge to `main`) before pushing, syncing
   `github.com/bajor/unpolar-performance` post-merge when out of sync.

## Inline behavioral checks (`@task-066i`)

Implement directly inside `066i`'s PR using native tests (`pytest` / shell
fixtures, no external Gherkin runner):

- **B1.** Clean synced state with zero watched performance diffs (or
  `not-yet-initialized` before `066a`/`069a` create `contract/profiles.yaml`
  and `docs/measurements/`) exits `0` (`Overall: PASS (total_errors=0)`).
- **B2.** Seeded negative proof on disposable fixture copies: an edit to a
  synthetic `contract/profiles.yaml` or `docs/measurements/` fixture with
  `unpolar-performance` unsynced exits non-zero (`FAIL`) naming the drift and
  required `refresh-limits` / `data/progress.json` update steps.

## Architecture checks

- **A1.** A sibling `../unpolar-performance` fixture passing `make check` with a
  stale `data/meta.json` `source_commits["unpolar-inference"]` behind watched changes in
  `unpolar-inference` still fails strict `verify_performance_sync.py all` until
  re-synced and committed.

## Seeded deviations

On disposable branches:

- Skip reading `docs/measurements/` diffs in the watcher: B2 fails.
- Accept a stale `source_commits["unpolar-inference"]` in `data/meta.json` in strict mode: A1 fails.

## Stop conditions

Do not invent unmeasured numbers in `data/progress.json` or duplicate report
helpers from `unpolar-performance`.

## Acceptance

- A fresh session in `github.com/bajor/unpolar-inference` discovers
  `verify-performance-sync` and enforces the mandatory pre-push rule in root
  `AGENTS.md`.
- Positive run (`PASS`) and disposable negative proof (`FAIL` on seeded
  `contract/profiles.yaml` drift) pass before merge.
