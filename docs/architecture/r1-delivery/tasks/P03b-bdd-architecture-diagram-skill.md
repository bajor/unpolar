---
id: "P03b-bdd"
trail: P
repository: github.com/bajor/unpolar
depends_on: []
verifies: "P03b"
status: Merged
merged_into: "P03b"
---
# P03b-bdd. Behavioral spec for P03b: Architecture-diagram verification skill

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `P03b` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `P03b`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC; amended 2026-12-09 by ADR-0064]** Verify with
behavioral tests that [P03b](P03b-architecture-diagram-skill.md) provides an
advisory/nightly `make check-arch-diagram` (`DIAG-01`) keeping the committed
architecture diagram equal to a fresh deterministic render, under the
[inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task P03b](P03b-architecture-diagram-skill.md) and the sources its Read
  first lists

## Execution order

Runs directly with `P03b` after `P03a`, `010`, and `019` (`ADR-0067` leaf;
[order](../bdd-follow-ups.md#order-and-execution)).

## Behavior checks

Every behavioral check carries `@task-P03b`.

- **B1.** Given an unchanged tree, when `tools/repo gen-arch-diagram` runs
  twice, then both renders are byte-identical to the committed
  `docs/diagrams/architecture.svg`.
- **B2.** Given a new module in `modules.yaml` or declared dependency edge
  without a regenerated diagram, when advisory `make check-arch-diagram`
  (`DIAG-01`) runs, then it reports the stale SVG file (`pre-commit` and PR
  `make check-fast` remain unblocked per ADR-0064); after `make
  gen-arch-diagram`, it passes.
- **B3.** Given a SwiftPM or TypeScript manifest change, when nightly/advisory
  `make check-arch-diagram` runs, then it detects diagram drift without blocking
  local `make check-fast`.
- **B4.** Given a fresh session asked to push a change that adds a module,
  when it follows the `architecture-diagram` skill, then it regenerates the
  diagram and commits it in the same change, and edits neither the SVG nor
  the generator by hand (`@agent`).

## Architecture checks

- **A1.** Given a fixture repository whose only declaration of an edge is
  in its SwiftPM manifest, when the generator renders it, then the edge
  appears, because the diagram reads the build manifests and no hand-kept
  list.
- **A2.** Given a change that edits `.agents/skills/architecture-diagram/`
  together with a product file, when GitHub Actions `policy-gate` (`POL-01` /
  `SKL-02`) runs on it, then the build blocks for maintainer approval naming
  the skill (without breaking local `pre-commit`).
- **A3.** Given a fresh session at the root, when it lists its skills, then
  it discovers `architecture-diagram`, and the skill names the generator
  command and the committed path (`@agent`).

## Seeded deviations

On disposable branches:

- Write the render time into the SVG: B1 fails.
- Let DIAG-01 compare the modules but not the edges: B3 fails.
- Draw the edges from a hand-kept list: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B4, A1 to A3 and the deviations above.
