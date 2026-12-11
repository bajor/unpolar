---
id: "009-bdd"
trail: B
repository: github.com/bajor/unpolar
depends_on: []
verifies: "009"
status: Merged
merged_into: "009"
---
# 009-bdd. Behavioral spec for 009: Affected-change selection

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `009` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `009`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
merged task [009](009-affected-change-selection.md) selects the same
explained check closure locally and in CI, and never turns a selection error
into no work, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 009](009-affected-change-selection.md) and the sources its Read
  first lists

## Behavior checks

Every behavioral check carries `@task-009` and runs `make impact` on a small fixture
registry and diff.

- **B1.** Given module B that depends on module A, when a file of A changes,
  then A and B are selected, and B's reason names its dependency path.
- **B2.** Given a change to a `shared/contracts` file, when the selection
  runs, then every module that depends on the contracts is selected with its
  reason.
- **B3.** Given a change to a `root` set file such as the `Makefile`, when
  the selection runs, then every module is selected and each reason names the
  root set.
- **B4.** Given a docs-only change, when the selection runs, then it selects
  what [section 5.5](../../05-monorepo.md#55-affected-closure) specifies for
  it, with a reason for each selection.
- **B5.** Given a rename, a deletion and a filename with spaces and non-ASCII
  characters, staged and unstaged, when the selection runs, then each file is
  attributed to its owner.
- **B6.** Given an unowned file, an unresolved dependency and a missing merge
  base, when the selection runs, then each fails with a named reason, and
  none is reported as no work.

## Architecture checks

- **A1.** Given the same fixture diff, when the selection runs through
  `make impact` and through the structured selection CI consumes, then both
  name the same modules and reasons.
- **A2.** Given the pipeline, when its steps are read, then no step holds a
  module path list of its own, and module selection comes only from the
  structured selection.

## Seeded deviations

On disposable branches:

- Drop the reverse-dependency closure: B1 fails.
- Return an empty selection when the merge base is missing: B6 fails.
- Add a handwritten path list to a pipeline step: A2 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1, A2 and the deviations above.
