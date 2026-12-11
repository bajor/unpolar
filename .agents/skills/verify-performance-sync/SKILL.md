---
name: verify-performance-sync
description: Verify before pushing github.com/bajor/unpolar that github.com/bajor/unpolar-performance is synchronized with every performance-related product change (budgets, memory ledger, bundled models, measurements, synced performance architecture docs, DecisionKit/@unpolar/sites pin moves, and device_perf hot paths), and trigger refresh-limits when out of sync. Use before every push, PR, or Entire trail change in github.com/bajor/unpolar.
---

# Verify performance sync (`unpolar` -> `unpolar-performance`)

Mandatory pre-push verification skill for `github.com/bajor/unpolar` (`P03d`).
Ensures that whenever a commit or working-tree edit touches performance budgets,
memory ledger entries, bundled model locks, measurement records, synced
performance architecture docs, `DecisionKit` / `@unpolar/sites` pins, or
`modules.yaml` `device_perf: true` Swift/TypeScript hot paths, the sibling
repository `github.com/bajor/unpolar-performance` is kept in sync via its
[`refresh-limits`](https://github.com/bajor/unpolar-performance/blob/main/.agents/skills/refresh-limits/SKILL.md)
skill and passes `make check` before pushing `main`.

Per `ADR-0064` decision 16, `P03c`, and `P01a`, `perf-report`
(`PERF-12` / `reports/metrics/unpolar.csv`) remains advisory/post-push and
never blocks pre-push.

## Launch

Run from the root of `github.com/bajor/unpolar` (using sibling
`../unpolar-performance`, or override with `--perf-root <path>` /
`UNPOLAR_PERFORMANCE_REPO`):

- On feature branches (`HEAD != main`):
  ```sh
  python3 .agents/skills/verify-performance-sync/scripts/verify_performance_sync.py all \
    --branch-safe --evidence-dir /tmp/verify-performance-sync-proof
  ```
- On `main` (immediately after merge, before pushing `main`):
  ```sh
  python3 .agents/skills/verify-performance-sync/scripts/verify_performance_sync.py all \
    --evidence-dir /tmp/verify-performance-sync-proof
  ```

On non-`main` branches (`HEAD != main`), passing `--branch-safe` (runs strictly
on `main` without deferrals):
- `doctor` verifies required tools, sibling checkout presence, and valid
  `data/meta.json` (`as_of`, `source_commit`, and optional `source_commits`).
- `site` always runs `make check`; on `main` it fails strictly on a dirty
  working tree or unpushed `unpolar-performance` commits, while on feature
  branches it warns on a dirty sibling tree and logs `INFO` on unpushed perf
  commits (preventing parallel-session deadlocks).
- `detect` validates `source_commits.unpolar` ancestry when seeded and defers
  watched-path sync until post-merge on `main` (never writing unmerged
  feature-branch SHAs into `unpolar-performance`).
- `links` and `parity` defer on feature branches and run strictly on `main`.

If `github.com/bajor/unpolar` is checked out as a git worktree outside the
parent directory holding `unpolar-performance`, default discovery resolves via
`git rev-parse --git-common-dir` (or override with `--perf-root` /
`UNPOLAR_PERFORMANCE_REPO`).

Individual checks: `doctor`, `detect`, `links`, `parity`, or `site`.

## Doctor

Verify `python3`, YAML support (`PyYAML` or `ruby -ryaml`), `git`, `make`, the
sibling `unpolar-performance` checkout, and valid `data/meta.json`:

```sh
python3 .agents/skills/verify-performance-sync/scripts/verify_performance_sync.py doctor
```

Expected: `[doctor] OK (errors=0)`. If `../unpolar-performance` is missing,
clone `https://github.com/bajor/unpolar-performance` beside `unpolar` or pass
`--perf-root` / `UNPOLAR_PERFORMANCE_REPO` before claiming sync.

## Drive

Follow the feature map under [features/README.md](features/README.md):

1. **Detect watched product performance changes:**
   [features/change-detection.md](features/change-detection.md) ->
   `verify_performance_sync.py detect`
2. **Verify site links, synced architecture paths, and budget/citation parity:**
   [features/links-and-parity.md](features/links-and-parity.md) ->
   `verify_performance_sync.py links` and `verify_performance_sync.py parity`
3. **Verify `unpolar-performance` build, clean tree, and run `refresh-limits` when out of sync:**
   [features/site-and-refresh.md](features/site-and-refresh.md) ->
   `verify_performance_sync.py site`

**If `detect`, `links`, or `parity` fails on `main`:**

1. Open the sibling `unpolar-performance` checkout and run its
   `refresh-limits` skill against the merged `main` diff in `unpolar`.
2. Update `src/*.html`, `data/charts.json`, `data/plan.json` /
   `data/progress.json` (plus `make pdf` if `data/plan.json` changed), and
   `data/meta.json` (`as_of` and `source_commits.unpolar` with the merged
   `unpolar` `main` SHA — never an unmerged feature-branch SHA and never
   overwriting `unpolar-architecture`'s `source_commit`).
3. Run `make build && make check`, commit, and publish/merge to `main` in
   `github.com/bajor/unpolar-performance`.
4. Re-run strict `verify_performance_sync.py all --evidence-dir /tmp/verify-performance-sync-proof`
   in `github.com/bajor/unpolar` before pushing `main`.

Before `018`/`P09` create `perf/budgets.yaml` and `performance/measurements/`,
clean runs with zero watched performance diffs report `not-yet-initialized`
and exit `0`.

## Evidence

Pass `--evidence-dir /tmp/verify-performance-sync-proof` to `all` after your
final edit. Recorded output and `<dir>/report.json` must show:

- `[doctor] OK (errors=0)`
- `[detect] OK (errors=0)`
- `[links] OK (errors=0)`
- `[parity] OK (errors=0)`
- `[site] OK (errors=0)`
- `Overall: PASS (total_errors=0)`

Record this output (exact command, mode, checked commit SHA, and whether any
watched performance path changed) in the Entire trail body or PR description.

## Cleanup

This skill performs read-only checks inside `github.com/bajor/unpolar`. If you
ran disposable negative proof copies (for example under `/tmp/verify-perf-neg-*`),
remove only the temporary copies while preserving `/tmp/verify-performance-sync-proof`:

```sh
rm -rf /tmp/verify-perf-neg-unpolar /tmp/verify-perf-neg-perf
```

## Helpers

- [`scripts/verify_performance_sync.py`](scripts/verify_performance_sync.py):
  executable verifier supporting `doctor`, `detect`, `links`, `parity`, `site`,
  and `all`.
- [`features/README.md`](features/README.md): index of all verified
  cross-repository sync invariants.
