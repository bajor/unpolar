---
id: "066e"
trail: I
repository: github.com/bajor/unpolar-training
depends_on: ["066b-bdd", "BYOM-01"]
status: Deferred
tier: Free
release: R2
---
# 066e. Architecture-diagram verification skill for the training repository

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[user requirement, 2026-11-27 UTC]** Right after the repository is created,
generate its architecture-diagram verification skill with the vendored
`create-verification-skill`, so every later push keeps the committed SVG
equal to what the repository builds (DIAG-01). Only its follow-up card waits
for this one.

## Read first

- [Agent protocol](../agent-protocol.md)
- [DIAG-01](../../20-enforcement.md#203-gate-catalog) and
  [the training repository](../../20-enforcement.md#207-the-training-repository)
- [Skill rules](../../21-skills.md#211-rules)

## Dependencies

- 066b: the repository, the `local-training` package skeleton, `Makefile`,
  hooks and pinned generic skills, including `create-verification-skill`
  (catalog origin [`backnotprop/pstack`](https://github.com/backnotprop/pstack)).

## Deliver

1. Add this repository's own deterministic generator: render the
   `local-training` package's modules and their import edges, separating the
   pure core (deduplication, clustering decisions, lineage) from the
   adapters and the `derive`, `check` and `package` commands, read from the
   package manifest and the import graph, into
   `docs/diagrams/architecture.svg` with stable ordering and no timestamps.
2. Follow `create-verification-skill` once to write
   `.agents/skills/architecture-diagram/SKILL.md`. The surface is the
   repository, not a running app. The skill instructs: regenerate, compare,
   and commit a differing diagram in the same change before pushing; never
   hand-edit the SVG.
3. Run DIAG-01 in this repository's `make check-fast`, hooks and build, under
   the stage-T rules of section 20.7.

## Verification and evidence

Seed a new module and a new import edge without regenerating; each fails the
gate with the file named, and regenerating makes the same change pass. Two
renders of one tree are byte-identical.

## Stop conditions

Do not hand-edit the SVG or the vendored generator. The diagram shows R1's
commands only; do not draw the R2 commands (`scrub`, `cluster`, `train`,
`measure`) before they exist.

## Acceptance

The committed `docs/diagrams/architecture.svg` matches a fresh render, the
seeded module and edge each fail DIAG-01 until the diagram is regenerated,
and a fresh session in this repository discovers the skill.
