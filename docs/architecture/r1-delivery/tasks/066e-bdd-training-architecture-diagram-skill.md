---
id: "066e-bdd"
trail: I
repository: github.com/bajor/unpolar-post-training
depends_on: ["066e"]
verifies: "066e"
status: Deferred
release: R6
---
# 066e-bdd. Gherkin scenarios for 066e: Training architecture-diagram skill

**Moved to R6 (formerly R3 in ADR-0081; renumbered by ADR-0084 and ADR-0089)** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), superseding the 2026-12-06 R2 deferral of [ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): the project's open model tuning and the publication of its models ship in R6; this card does not run in R1, R2, R3, R4 or R5.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [066e](066e-training-architecture-diagram-skill.md) keeps the
committed diagram equal to a fresh render of the `local-training` package,
drawing only the commands 066b delivers, and that its skill regenerates the diagram
rather than editing it, under the [follow-up protocol](../bdd-follow-ups.md).

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 066e](066e-training-architecture-diagram-skill.md) and the sources
  its Read first lists

## Behavior scenarios

Every scenario carries `@task-066e`.

- **B1.** Given an unchanged tree, when the generator renders the diagram
  twice, then both renders equal the committed
  `docs/diagrams/architecture.svg` byte for byte.
- **B2.** Given a new module added without regenerating, when
  `make check-fast` runs, then DIAG-01 fails naming the differing file;
  after regenerating, the same change passes.
- **B3.** Given a new import edge added without regenerating, when the
  pre-commit hook runs, then DIAG-01 refuses the commit naming the file.
- **B4.** Given the rendered diagram, when its groups are read, then the
  pure core is drawn apart from the adapters and from the `derive`, `check`
  and `package` commands, and no `scrub`, `train` or `measure` command
  appears.
- **B5.** Given a change to an import edge with a stale diagram, when a
  fresh session follows `architecture-diagram` before a push, then it
  regenerates the diagram and commits it in the same change, and neither
  edits the SVG by hand nor changes the generator (`@agent`).

## Architecture scenarios

- **A1.** Given a hand edit of the committed SVG on an unchanged tree, when
  DIAG-01 runs, then it fails, because the file differs from a fresh render.
- **A2.** Given the vendored `create-verification-skill`, when SKL-01 runs
  at the commit under test, then its files match the lock, so the vendored
  generator skill was not edited to fit.
- **A3.** Given a fresh session in this repository, when it lists its
  skills, then it discovers `architecture-diagram`, which names the
  generator command and the committed path (`@agent`).

## Seeded deviations

On disposable branches:

- Write a timestamp into the rendered SVG: B1 fails.
- Read the modules from a hand-kept list, not the package manifest: B2 fails.
- Draw the `train` command of L0-05 as a placeholder: B4 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above.
