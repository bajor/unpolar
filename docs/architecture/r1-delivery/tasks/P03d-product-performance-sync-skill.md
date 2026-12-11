---
id: "P03d"
trail: P
repository: github.com/bajor/unpolar
depends_on: ["P03a", "P01a"]
status: Done
completed_at: 2026-12-11
completed_commit: "8f97cc9664c9884f81f852c793df38d0a5f8ec0b"
completed_ref: "https://entire.com/gh/bajor/-/trails/28/changes/unpolar/5"
---
# P03d. Pre-push performance-sync verification skill (`verify-performance-sync`) for the product repository

**[user requirement, 2026-12-10 UTC]** Every repository in the project besides
`unpolar-architecture` (already configured) and `unpolar-performance` itself
carries its own local `verify-performance-sync` verification skill and mandates
running it before every push in its root `AGENTS.md`: whenever a commit or
working-tree change touches performance-related files, the agent must verify
that `github.com/bajor/unpolar-performance` is in sync and update it before
pushing.

**[design choice]** Runs in `github.com/bajor/unpolar` right after `P03a` (skill immutability
and `verification_skills` registration under `POL-01`) and Day-1 `P01a` (so
`unpolar-performance/data/meta.json` `source_commits` schema exists before
`008`/`018` touch performance paths), wired into hooks by `P14` and gating `007`/`008` downstream product code (`HANDOFF.md` anti-drift priority).

## Read first

- [Agent protocol](../agent-protocol.md)
- [Inline test protocol](../bdd-follow-ups.md)
- [Task P01a](P01a-performance-reports-for-every-repository.md) and
  [Task P03a](P03a-verification-skill-immutability.md)
- [Application-specific skills](../../21-skills.md#215-application-specific-skills-monorepo-only)
- Orchestrator reference implementation:
  `unpolar-architecture/.agents/skills/verify-performance-sync/`

## Deliver

1. Create `.agents/skills/verify-performance-sync/` inside `github.com/bajor/unpolar`
   (following `create-verification-skill` with `SKILL.md` sections `Launch`,
   `Doctor`, `Drive`, `Evidence`, `Cleanup`, `Helpers`; 4-H2 `features/*.md`;
   and `scripts/verify_performance_sync.py`):
   - **Watched performance paths (`PERF_WATCHED_PATHS`):** `perf/budgets.yaml`,
     `perf/memory-ledger.yaml`, `perf/bundled-models.lock.json`,
     `performance/measurements/`, `docs/architecture/29-*`,
     `docs/architecture/30-*`, `docs/architecture/33-*`,
     `docs/architecture/34-*`, `Package.resolved` (when the `DecisionKit` pin
     moves), `pnpm-lock.yaml` (when `@unpolar/sites` pin moves affect
     `PERF-04`), and performance-sensitive Swift/TypeScript hot paths mapped by
     `modules.yaml`.
   - **Checks (`doctor`, `detect`, `links`, `parity`, `site`, `all`):**
     verifies the sibling `unpolar-performance` checkout (`../unpolar-performance`
     or `UNPOLAR_PERFORMANCE_REPO`), detects any uncommitted or un-synced change
     in watched performance files (handling pre-`018`/`P09` missing files
     gracefully as `not-yet-initialized` with exit `0` when none exist yet)
     relative to `unpolar-performance`'s `data/meta.json` `source_commits.unpolar`
     (falling back to budget/limit value parity without deadlocking on an
     unreachable `origin/main..HEAD` diff when `source_commits.unpolar` is not
     yet seeded on a freshly merged `main`, never
     attempting `git diff` against `unpolar-architecture`'s `source_commit`),
     checks budget and limit citation parity when `perf/budgets.yaml` exists,
     runs `make check` in `unpolar-performance`. On feature branches (`HEAD != main`),
     `pre-push` passes `--branch-safe`: `doctor` validates tools/checkout/`meta.json`,
     `site` runs `make check` and warns on a dirty sibling `unpolar-performance` tree /
     logs `INFO` on unpushed perf commits (failing strictly on `main`), `detect`
     validates `source_commits.unpolar` ancestry and defers watched-path sync, and
     `links`/`parity` defer on feature branches (preventing parallel-session deadlocks and
     never writing unmerged branch SHAs into `unpolar-performance`), while strict `detect`/
     `links`/`parity`/`site` and `refresh-limits` sync run immediately after merge to `main`
     (never pushing
     `main` if `unpolar-performance` limits/budgets/pages are out of sync). Per
     `ADR-0064` decision 16, `P03c`, and `P01a`, `perf-report`
     (`PERF-12` / `reports/metrics/unpolar.csv`) remains advisory/post-push and
     never blocks pre-push.
2. Register `.agents/skills/verify-performance-sync/SKILL.md` in the protected
   `verification_skills` registry (`SKL-02`, protected by `POL-01` from `P03a`)
   and in `local_skills` inside `skills.lock.json`.
3. Update root `AGENTS.md` in `github.com/bajor/unpolar` (`## Before you say you are
   done`) to require running `.agents/skills/verify-performance-sync/SKILL.md`
   (`--branch-safe` on feature branches, strict `all` after merge to `main`)
   before pushing, syncing `github.com/bajor/unpolar-performance` post-merge when out of sync.

## Inline behavioral checks (`@task-P03d`)

Implement directly inside `P03d`'s PR using native tests (`pytest` / shell
fixtures, no external Gherkin runner):

- **B1.** Clean synced state with zero watched performance diffs (or
  `not-yet-initialized` before `018`/`P09` create `perf/budgets.yaml` and
  `performance/measurements/`) returns exit `0` and `Overall: PASS
  (total_errors=0)`.
- **B2.** Seeded negative proof on disposable fixture copies: an uncommitted or
  unpushed edit to a synthetic `perf/budgets.yaml` fixture (or stale
  `unpolar-performance`) makes `verify_performance_sync.py all` exit non-zero
  (`FAIL`) naming the unsynced file and required `refresh-limits` action.
- **A1.** `.agents/skills/verify-performance-sync/SKILL.md` is registered in
  `verification_skills` (`SKL-02` / `POL-01`).

## Seeded deviations

On disposable branches:

- Remove `perf/budgets.yaml` from `PERF_WATCHED_PATHS`: B2 fails.
- Leave `.agents/skills/verify-performance-sync/SKILL.md` out of
  `verification_skills`: A1 fails.

## Stop conditions

Do not embed a copy of `unpolar-performance`'s report helpers in `github.com/bajor/unpolar`
and never overwrite `unpolar-architecture`'s own skill definition. Never use
`--no-verify` or ignore a `verify-performance-sync` failure when watched paths
changed.

## Acceptance

- A fresh session in `github.com/bajor/unpolar` discovers `verify-performance-sync`
  and sees the mandatory pre-push rule in root `AGENTS.md`.
- Positive run (`PASS`) and disposable negative proof (`FAIL` on seeded
  `perf/budgets.yaml` drift) pass before merge.
