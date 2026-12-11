---
id: "P14-bdd"
trail: P
repository: github.com/bajor/unpolar
depends_on: []
verifies: "P14"
status: Merged
merged_into: "P14"
---
# P14-bdd. Behavioral spec for P14: Shared checks and hooks

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `P14` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `P14`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC; amended 2026-12-09 by ADR-0064]** Verify with
behavioral tests that [P14](P14-shared-checks-and-hooks.md) runs every check through
one `make` target from the hooks and from GitHub Actions (leaving physical device runs
`PERF-09` and advisory `STYLE-01` / `PERF-12` out of ordinary local `pre-commit`
/ `pre-push` blocks), blocks commits and pushes that fail `make check-fast` /
`make check`, and lists every `AGENTS.md` rule with one classification, under the
[inline test protocol](../bdd-follow-ups.md). This spec also covers redirect
card 014, the local validation hooks that P14 absorbed.

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task P14](P14-shared-checks-and-hooks.md) and the sources its Read first
  lists

## Behavior checks

Every behavioral check carries `@task-P14`.

- **B1.** Given a fixture repository with a staged `make check-fast` violation
  (e.g., an inline lint suppression or broken relative link), when a commit is
  attempted, then the `pre-commit` hook refuses it (while advisory
  `visual-check` / `STYLE-01` does not block ordinary commits per ADR-0064).
- **B2.** Given a fixture repository with a failing `make check` unit/contract
  assertion, when a push is attempted, then the `pre-push` hook refuses it,
  while ordinary pushes and docs-only changes are never blocked by physical
  device benchmarks (`PERF-09`) or weekly `PERF-12` reports (`ADR-0064`).
- **B3.** Given a Mermaid block and a text diagram line of 81 columns, when
  `make check-fast` runs, then each fails naming the file and the rule.
- **B4.** Given `make bootstrap` run twice, when a commit is made, then each
  hook runs once, Entire's capture hook still runs, and no global Git
  setting or checkpoint-upload setting changed.

## Architecture checks

- **A1.** Given the hook files and the pipeline files, when the commands
  they run are listed, then each is a `make` target, a shared-check plugin
  step at the pinned tag whose local equivalent the documentation names, or
  the `policy-gate` step that uploads the protected-path block
  ([section 24.4](../../24-github-actions-automation.md#244-protected-path-gate)),
  and none holds check logic of its own.
- **A2.** Given every rule in the root and nested `AGENTS.md` files, when
  the catalog list is read, then each rule appears once with one
  classification: automated with gate, command and stage; automated by a
  named later task; or judgment with the skill that covers it.
- **A3.** Given a failing check, when it runs from the pre-commit hook and
  through its `make` target, then both report the same failure.

## Seeded deviations

On disposable branches:

- Move the Mermaid check from its `make` target into the hook file:
  A1 fails.
- Remove one `AGENTS.md` rule from the catalog list: A2 fails.
- Let a second bootstrap install the hooks again: B4 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B4, A1 to A3 and the deviations above.
