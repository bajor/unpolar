---
id: "P03b"
trail: P
repository: github.com/bajor/unpolar
depends_on: ["017", "019"]
status: Done
completed_at: 2026-12-21
completed_commit: "67fbd69faa062ed9c2ba655f289f72efbe79a6d9"
completed_ref: "https://entire.com/gh/bajor/-/trails/167/changes/unpolar/32"
---
# P03b. Architecture-diagram verification skill for the product repository

**[user requirement, 2026-11-27 UTC; amended 2026-12-09 by ADR-0064]** Every
created code repository gets an advisory `architecture-diagram` verification
skill, generated with `create-verification-skill`, that renders what the
repository currently builds as an SVG (`DIAG-01`). Cards `036b` and `066d`
do the same for `unpolar-sites` and `unpolar-inference` (`066e` is deferred to
R4 with the training repository, ADR-0081). This card is
an advisory leaf after `019` (once SwiftPM and TypeScript manifests exist).

## Read first

- [Agent protocol](../agent-protocol.md)
- [Skill rules](../../21-skills.md#211-rules) and
  [application-specific skills](../../21-skills.md#215-application-specific-skills-monorepo-only)
- [DIAG-01](../../20-enforcement.md#203-gate-catalog)
- [Allowed dependencies](../../05-monorepo.md#56-allowed-dependencies)

## Dependencies

- P01: the repository, `modules.yaml` and the `make` targets.
- P03: the vendored `create-verification-skill`. Its catalog origin is
  [`backnotprop/pstack`](https://github.com/backnotprop/pstack)
  `skills/create-verification-skill` **[verified, 2026-11-27 UTC]**.
- P03a: SKL-02. Add the new skill's path to `verification_skills`.
- 017 and 019: DEP-01 manifest extraction across SwiftPM (`017`/`018`) and
  TypeScript (`019`).

## Deliver

1. Add `tools/repo gen-arch-diagram`: render the modules and declared
   dependency edges that DEP-01 already reads (`modules.yaml`, SwiftPM
   targets, TypeScript and Python import manifests) into
   `docs/diagrams/architecture.svg` (outside read-only synced
   `docs/architecture/`), grouped by layer. The
   output is deterministic: stable ordering, no timestamps, no randomness,
   so a byte comparison is meaningful.
2. Follow `create-verification-skill` once to write
   `.agents/skills/architecture-diagram/SKILL.md`. The surface it drives is
   the repository, not a running app: the generator, the diff and the
   committed SVG. The skill says so, and instructs: regenerate, compare with
   the committed diagram, and when they differ commit the regenerated
   diagram in the same change before pushing. Never hand-edit the SVG and
   never change the generator to make a difference disappear.
3. Add `make gen-arch-diagram` and `make check-arch-diagram` (advisory/nightly
   DIAG-01 per [ADR-0064](../../adr/0064-architecture-review-hardening.md)
   decision 16; not a blocking `make check-fast` or pre-commit check) to
   regenerate and compare bytes on demand or in nightly builds.
4. Register the skill path in `verification_skills` (SKL-02). Annotate the
   pre-push skill line in root `AGENTS.md` to reference `architecture-diagram`
   from this task onward.

## Verification and evidence

On a disposable branch, add a module to `modules.yaml` and a declared
dependency edge without regenerating; `make check-arch-diagram` (or
`tools/repo gen-arch-diagram --check`) reports
the stale SVG. Regenerate, and the check passes. Rendering twice from one tree
gives identical bytes, on the agent host and on the GitHub Actions runner.

## Stop conditions

Do not edit the vendored generator (P03 rules) and do not draw the diagram by
hand: a hand-maintained diagram cannot fail mechanically. A layout engine
whose output is not reproducible across runs or machines is rejected here,
not worked around with a comparison tolerance.

## Acceptance

- `docs/diagrams/architecture.svg` is committed, regenerating it
  on an unchanged tree is a no-op, and the seeded module and edge each fail
  DIAG-01 until the diagram is regenerated.
- A fresh session discovers `architecture-diagram` at the root, and the skill
  names the generator command and the committed path.
