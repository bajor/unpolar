---
id: "P01-bdd"
trail: P
repository: github.com/bajor/unpolar
depends_on: []
verifies: "P01"
status: Merged
merged_into: "P01"
---
# P01-bdd. Behavioral spec for P01: Monorepo, architecture sync and protected first merge

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `P01` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16) and updated for live `unpolar-architecture` sync via `architecture.lock.json` ([ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)). Implement the `B*`/`A*` behavioral tests directly inside card `P01`'s PR rather than as a separate blocking `-bdd` PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that
[P01](P01-monorepo-and-architecture-import.md) creates the product
repository with `architecture.lock.json` sync (`tools/repo sync-architecture`),
documentation checks, hooks and protected-path block active at its first merge,
under the [inline test protocol](../bdd-follow-ups.md). This card also covers
redirect card 006, the repository skeleton that P01 absorbed.

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task P01](P01-monorepo-and-architecture-import.md) and the sources its
  Read first lists

## Execution order

Runs directly with `P01` inside `github.com/bajor/unpolar` ([order](../bdd-follow-ups.md#order-and-execution)).

## Behavior checks

Every behavioral check carries `@task-P01`; B5 also carries `@REQ-OPEN-SOURCE`.

- **B1.** Given `architecture.lock.json` and synced architecture files
  (`docs/architecture/02-product-business-architecture.md` and
  `docs/architecture/r1-delivery/README.md`), when
  checked via `tools/repo sync-architecture --check` (`GEN-01`), then they
  match one pinned `github.com/bajor/unpolar-architecture` commit SHA cleanly and the
  backlog sits under `docs/architecture/r1-delivery/`.
- **B2.** Given a staged broken relative link, a staged broken anchor and a
  staged undefined REQ ID, when the pre-commit hook runs on each, then it
  refuses the commit naming the file and the rule, and `make check-fast`
  fails the same way on the same tree.
- **B3.** Given a JSON or YAML file under `docs/architecture/specs/` that
  does not parse, when `make check-fast` runs, then it fails naming the
  file.
- **B4.** Given a fixture diff that changes a lock file, and one that
  changes a path under `.github/workflows/`, when the protected-path policy check
  runs on each, then it reports the path as protected, so the build waits
  for a maintainer (POL-01, PKG-01).
- **B5.** Given a clean public clone with no credentials, when
  `make bootstrap` and `make check` run, then both succeed without a private
  dependency.

## Architecture checks

- **A1.** Given the repository root, when its files are listed, then it
  holds an Apache-2.0 `LICENSE`, `AGENTS.md`, a `CLAUDE.md` that imports
  `AGENTS.md`, and a `Makefile` with `bootstrap`, `check-fast` and `check`.
- **A2.** Given the tooling lock, when its YAML parsers are listed, then
  there is exactly one, the maintained parser of section 5.3.
- **A3.** Given the hook, pipeline and `tools/repo` files, when they are
  searched for the protected-path patterns, then
  `tools/repo/protected-paths.yaml` is the only one that lists them
  (section 20.4), including `architecture.lock.json`.
- **A4.** Given the root `AGENTS.md`, when its pre-trail instructions are
  read, then they name `simplicity-and-reuse` as a required run before a trail.

## Seeded deviations

On disposable branches:

- Skip anchors in the link check: B2 fails.
- Remove the lock files from the protected patterns: B4 fails.
- Copy the protected patterns into the pipeline file: A3 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A4 and the deviations above.
