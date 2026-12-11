---
id: "M01"
trail: M
repository: github.com/bajor/unpolar-architecture
depends_on: []
owner_gate: true
status: Done
completed_at: 2026-12-11
completed_commit: "9c08016010848c7e1cd352ad5ac0f2f1d14fe5ae"
completed_ref: "https://entire.com/gh/bajor/-/trails/3/changes/unpolar-architecture/1"
---
# M01. Migrate `unpolar-architecture` to GitHub with GitHub Actions CI and `gh/bajor` Entire Trails

**[user requirement, 2026-12-11 UTC, [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)]**
Move the permanently live architecture orchestrator from
`et/unpolar/unpolar-architecture` to canonical GitHub hosting at
`github.com/bajor/unpolar-architecture` before migrating or creating any other
R1 repository, keeping daily development on GitHub-backed Entire Trails under
`--project gh/bajor`.

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md) and [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)
- [Repository set](../../05-monorepo.md#51-repository-set)
- [GitHub Rulesets and Entire integration](../../24-github-actions-automation.md#247-github-rulesets-and-entire-integration-ghbajor)
- `entire agent-help trail` and `entire agent-help trail merge`

## Deliver

1. Create public repository `github.com/bajor/unpolar-architecture` (`owner_gate: true`)
   with `allow_rebase_merge: true`, `allow_merge_commit: false`,
   `allow_squash_merge: false`, and `delete_branch_on_merge: true`.
2. Push the complete git history of `main` from local `unpolar-architecture` to
   `github.com/bajor/unpolar-architecture` and switch local `origin` to
   `https://github.com/bajor/unpolar-architecture.git` (preserving all commits
   and local Entire checkpoints; never archive `unpolar-architecture`).
3. Verify `entire status --json` and GitHub-backed trail connectivity on
   `--project gh/bajor`.
4. Add `.github/workflows/ci.yml` running on `pull_request` and `push` to
   `main` (`ubuntu-latest`, SHA-pinned external actions, minimal `contents: read`
   permissions, branch `concurrency` canceling superseded branch runs),
   structured **fail-fast and change-scoped on PRs**:
   - a fast `plan` job computes changed paths (`run_links`, `run_specs`,
     `run_dag`, `run_r1_walls`, `run_actionlint`; all `true` on `main`,
     `workflow_dispatch`, or `.agents/**` edits)
   - Stage 1 (`doctor` + fastest affected checks) runs first and aborts
     immediately on first failure; `actionlint` runs only when
     `.github/workflows/**` or `docs/specs/*.yml` changed (or on `main`);
     `specs` / `dag` / `r1-walls` run only when their watched inputs changed
     (or on `main`)
   - unconditional required aggregate job `ci-gate` verifies all selected jobs
     succeeded.
5. Configure the GitHub Branch Ruleset on `main` requiring linear history and
   the observed `ci-gate` status check.
6. Qualify the complete GitHub-backed Entire Trail flow on `gh/bajor`:
   `entire trail create` -> green GitHub Actions `ci-gate` -> fresh-session
   independent review via `entire trail finding` -> `entire trail merge --dry-run --json` ->
   `entire trail merge --json` (omitting `--delete-branch` on GitHub-backed
   trails).

## Inline behavioral tests (`@task-M01`, `@REQ-OPEN-SOURCE`)

- **B1 (Broken link fails CI):** Given a PR branch with a seeded broken relative
  Markdown link, when `.github/workflows/ci.yml` runs, then `ci-gate` fails
  naming the broken link and `entire trail merge --dry-run --json` refuses merge.
- **B2 (DAG inversion fails CI):** Given a PR branch with a seeded topological
  inversion in `docs/r1-delivery/README.md`, when `.github/workflows/ci.yml`
  runs, then `next_ticket.py --check` and `ci-gate` fail.
- **B3 (Green GitHub-backed trail merge):** Given a clean branch passing
  `ci-gate` and zero open findings, `entire trail merge --dry-run --json`
  reports mergeable and `entire trail merge --json` merges linearly onto `main`.
- **A1 (Workflow lint and change scoping):** `actionlint` passes with zero
  errors on `.github/workflows/ci.yml`, and a PR touching only a standalone
  non-spec doc skips `actionlint` while still passing `ci-gate`.

## Seeded deviations

- Omit `next_ticket.py --check` from `ci.yml`: **B2** fails.
- Leave `ci-gate` unrequired in the GitHub Branch Ruleset: **B1** fails dry-run
  protection.

## Stop conditions

Do not lose git history, alter Entire capture/checkpoint-push settings, or
force-merge past a failing check. Missing owner authorization to create the
GitHub repository blocks execution.

## Acceptance

`github.com/bajor/unpolar-architecture` holds the full commit history on `main`,
`.github/workflows/ci.yml` (`ci-gate`) is required by the `main` Branch Ruleset,
and the first GitHub-backed Entire Trail merges cleanly under `--project gh/bajor`.
