# Product performance change detection

## Sub-features

- **Per-repo `source_commits.unpolar` ancestry check:** reads `data/meta.json`
  in `unpolar-performance` and, when `source_commits.unpolar` is seeded,
  verifies that it resolves as a commit and is an ancestor of current `HEAD` in
  `github.com/bajor/unpolar`. Never attempts `git diff` against
  `unpolar-architecture`'s `source_commit`.
- **Pre-`018`/`P09` and unseeded fallback:** when `source_commits.unpolar` is
  not yet seeded, inspects uncommitted working-tree changes (`git status`) and
  optional unpushed commits (`origin/main..HEAD` only when `origin/main` is a
  valid ancestor of `HEAD`). Reports `not-yet-initialized` with exit `0` when
  no watched diffs exist and `perf/budgets.yaml` / `performance/measurements/`
  do not exist yet; falls back to budget/limit value parity without deadlocking
  on a freshly merged `main`.
- **Watched-path and hot-path scan:** matches changed paths against
  `PERF_WATCHED_PATHS` (`perf/budgets.yaml`, `perf/memory-ledger.yaml`,
  `perf/bundled-models.lock.json`, `performance/measurements/`,
  `docs/architecture/29-*`, `docs/architecture/30-*`,
  `docs/architecture/33-*`, `docs/architecture/34-*`, `Package.resolved` when
  the `DecisionKit` pin moves, `pnpm-lock.yaml` when the `@unpolar/sites` pin
  moves) and Swift/TypeScript hot paths under `device_perf: true` modules in
  `modules.yaml`.

## How to get to it (user POV)

Before pushing a branch or merged `main` in `github.com/bajor/unpolar`, an
agent or maintainer runs `verify_performance_sync.py detect` to learn whether
any product performance budget, ledger, measurement, pin, or hot path changed
without syncing `github.com/bajor/unpolar-performance`.

## Driving it with `verify_performance_sync.py`

```sh
python3 .agents/skills/verify-performance-sync/scripts/verify_performance_sync.py detect
```

Optional flags: `--repo-root <path>`, `--perf-root <path>`, `--branch-safe`.

- On feature branches (`HEAD != main`), `--branch-safe` still validates
  `source_commits.unpolar` ancestry when seeded and defers watched-path sync
  until post-merge on `main` so unmerged SHAs never enter `unpolar-performance`.
- On `main` (or whenever `--branch-safe` is omitted), `detect` exits non-zero
  naming every unsynced watched path and the required `refresh-limits` action.

## Gotchas

- **Do not diff against `source_commit`:** `data/meta.json`'s top-level
  `source_commit` belongs to `unpolar-architecture` and does not exist in
  `github.com/bajor/unpolar`'s object database; always use
  `source_commits.unpolar`.
- **Unrelated lockfile edits:** `Package.resolved` triggers only when the
  `DecisionKit` (`unpolar-inference`) pin changes, and `pnpm-lock.yaml`
  triggers only when the `@unpolar/sites` (`unpolar-sites`) pin changes.
- **Test files under `device_perf: true` modules:** test directories and
  `*Tests.swift` / `*.test.ts` / `*.spec.ts` files are excluded from hot-path
  matching so unit-test-only edits do not trigger false sync failures.
