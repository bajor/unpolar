---
id: "P00-bdd"
trail: P
repository: github.com/bajor/skills
depends_on: []
verifies: "P00"
status: Merged
merged_into: "P00"
---
# P00-bdd. Behavioral spec for P00: Simplicity and reuse verification skill

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `P00` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16) and updated for repository `github.com/bajor/skills` + concise readability criteria per [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md). Implement `B*`/`A*` directly inside card `P00` (and vendor-lock / integration assertions in `P01`, `P03`, `P03a`).

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that
[P00](P00-simplicity-and-reuse-verification.md) delivers a generic
`simplicity-and-reuse` verification skill (covering duplication, needless
layers, and concise function/nesting readability) without forcing speculative
abstractions, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task P00](P00-simplicity-and-reuse-verification.md) and the sources its
  Read first lists

## Execution order

Runs directly with `P00` in `github.com/bajor/skills` (`P03` vendors and locks
the skill in `github.com/bajor/unpolar`).

## Behavior specs

Every behavioral check carries `@task-P00`.

- **B1.** Given a disposable change that copies a validator a repository
  already has, when a fresh session runs `simplicity-and-reuse` on it, then the
  report names the copy with file, line and evidence, and points to the
  existing validator (`@agent`).
- **B2.** Given a disposable change that adds a helper duplicating a
  standard/platform API, and one that adds a strategy layer for one fixed
  behavior, when the skill reviews each, then each report holds a finding with
  a concrete simpler alternative (`@agent`).
- **B3.** Given a change that joins a second implementation to the first
  instead of reusing it, when the skill reviews it, then the report names
  the parallel implementation and the one to reuse (`@agent`).
- **B4.** Given a clean reuse change and a justified new helper for distinct
  behavior, when the skill reviews each, then it reports no finding, or only
  findings with a recorded reason, and asks for no shared abstraction
  (`@agent`).
- **B5.** Given any of these reviews, when its report is read, then it names
  the base and source commits, the reviewed files and the places it searched
  for reusable code (`@agent`).
- **B6.** Given a hand-written file exceeding line/nesting/abstraction clarity
  bounds (concise readability criteria folded into `P00`), when
  `simplicity-and-reuse` reviews it, then it reports the concrete extraction
  or flattening improvement (`@agent`).

## Architecture specs

- **A1.** Given `skills/simplicity-and-reuse/` in `github.com/bajor/skills`,
  when its files are checked against the repository's skill conventions and
  manifest, then they follow standard layout without product-specific paths
  or secrets (`@task-P00`). (Product-side lock verification `SKL-01` lives in
  `P03-bdd`, `SKL-02` `POL-01` pattern checks live in `P03a-bdd`, and root
  `AGENTS.md` placement lives in `P01-bdd`.)

## Seeded deviations

On disposable branches in `github.com/bajor/skills`:

- Skip searching existing repository validators in `simplicity-and-reuse`:
  B1 fails.
- Skip readability checks for deeply nested monolithic functions: B6 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1 and the deviations above.
