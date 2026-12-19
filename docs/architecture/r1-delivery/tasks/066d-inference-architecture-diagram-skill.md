---
id: "066d"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["066c"]
status: Done
completed_at: 2026-12-18
completed_commit: "8f6eb4be8c21c7116a63992bb8e0aab297516f8e"
completed_ref: "https://entire.com/gh/bajor/-/trails/86/changes/unpolar-inference/10"
---
# 066d. Architecture-diagram verification skill for the inference repository

**[user requirement, 2026-11-27 UTC]** Right after the repository is created,
generate its architecture-diagram verification skill with the vendored
`create-verification-skill`, so every later push keeps the committed SVG
equal to what the repository builds (DIAG-01). Its inline behavioral scenarios
(`066d-bdd`) run directly inside this card's PR.

## Read first

- [Agent protocol](../agent-protocol.md)
- [DIAG-01](../../20-enforcement.md#203-gate-catalog) and
  [the inference repository](../../20-enforcement.md#208-the-inference-repository)
- [Skill rules](../../21-skills.md#211-rules)

## Dependencies

- 066c: the repository, `Package.swift` with the `DecisionKit` targets, the
  `decisions` executable, `Makefile`, hooks and locked generic skills,
  including `create-verification-skill` (catalog origin
  [`backnotprop/pstack`](https://github.com/backnotprop/pstack)).

## Deliver

1. Add this repository's own deterministic generator: render the SwiftPM
   targets (`DecisionContract`, `ModelAdmission`, `BasalRuntime`,
   `ModelPreparation`, the `decisions` executable, and `066c`'s `bench/`
   target skeleton) and their declared target dependencies, read from
   `Package.swift`, into `docs/diagrams/architecture.svg` with stable ordering
   and no timestamps. Mark the pure targets of PURE-01 as a distinct group.
2. Follow `create-verification-skill` once to write
   `.agents/skills/architecture-diagram/SKILL.md`. The surface is the
   repository, not a running app. The skill instructs: regenerate, compare,
   and commit a differing diagram in the same change before pushing; never
   hand-edit the SVG.
3. Add `make check-arch-diagram` as an advisory/nightly target (`DIAG-01` per
   [ADR-0064](../../adr/0064-architecture-review-hardening.md) decision 16; not
   blocking `pre-commit` or `make check-fast`).

## Verification and evidence

Seed a new SwiftPM target and a new target dependency without regenerating;
each fails the gate with the file named, and regenerating makes the same
change pass. Two renders of one tree are byte-identical.

## Stop conditions

Do not hand-edit the SVG or the vendored generator, and do not add a product
or training dependency to draw the picture: the repository depends on
neither.

## Acceptance

The committed `docs/diagrams/architecture.svg` matches a fresh render, the
seeded target and edge each fail DIAG-01 until the diagram is regenerated,
and a fresh session in this repository discovers the skill.
