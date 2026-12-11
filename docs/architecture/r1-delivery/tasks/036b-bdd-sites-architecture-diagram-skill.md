---
id: "036b-bdd"
trail: E
repository: github.com/bajor/unpolar-sites
depends_on: []
verifies: "036b"
status: Merged
merged_into: "036b"
---
# 036b-bdd. Behavioral spec for 036b: Sites architecture-diagram skill

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `036b` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16) and [ADR-0068](../../adr/0068-sites-repository-in-r1-and-github-releases.md). Implement the `B*`/`A*` behavioral tests directly inside card `036b`'s PR using Vitest (`@task-036b`) rather than a separate blocking PR.

**[user requirement, 2026-11-29 UTC; amended 2026-12-09–10 by ADR-0064 and ADR-0068]**
Verify with native Vitest tests that [036b](036b-sites-architecture-diagram-skill.md)
provides an advisory/nightly `make check-arch-diagram` (`DIAG-01`) keeping the
committed diagram equal to a fresh, deterministic render of the workspace
manifests without blocking `pre-commit` or ordinary PR `make check-fast`, under
the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 036b](036b-sites-architecture-diagram-skill.md) and the sources its
  Read first lists
- [The sites repository](../../20-enforcement.md#209-the-sites-repository)

## Behavior checks

Every behavioral check carries `@task-036b`.

- **B1.** Given an unchanged tree, when the generator renders it twice, then
  both outputs equal the committed `docs/diagrams/architecture.svg` byte for
  byte.
- **B2.** Given a new workspace package added without regenerating, when
  advisory `make check-arch-diagram` (`DIAG-01`) runs, then it fails naming the
  diagram file (while `make check-fast` and `pre-commit` remain unblocked per
  `ADR-0064`); after regenerating, `make check-arch-diagram` passes.
- **B3.** Given a new declared dependency edge between workspace packages,
  when `make check-arch-diagram` runs, then it fails until the diagram is
  regenerated.
- **B4.** Given a fresh session in this repository, when it lists its
  skills, then it discovers `architecture-diagram`, which names the generator
  command (`make check-arch-diagram`) and committed path (`@agent`).

## Architecture checks

- **A1.** Given the generator's dependencies, when they are listed, then
  none is a package of the product, training or inference repository.
- **A2.** Given a hand edit of the committed SVG, when `make check-arch-diagram`
  runs, then it fails, so the diagram changes only by regenerating from the
  workspace manifests.
- **A3.** Given a seeded difference, when `make check-arch-diagram` runs in CI
  (`arch-diagram`), then it detects the drift under stage-`S` advisory rules of
  section 20.9 without blocking feature PR merges (`continue-on-error: true`).

## Seeded deviations

On disposable branches:

- Write a timestamp into the rendered SVG: B1 fails.
- Read packages from a hand-kept list instead of the manifests: B2 fails.
- Make `DIAG-01` block `make check-fast`: violates ADR-0064 advisory rule.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B4, A1 to A3 and the deviations above.
