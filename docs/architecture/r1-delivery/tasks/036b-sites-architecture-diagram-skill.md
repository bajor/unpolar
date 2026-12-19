---
id: "036b"
trail: E
repository: github.com/bajor/unpolar-sites
depends_on: ["036a"]
status: Done
completed_at: 2026-12-19
completed_commit: "930b6d78cd4aa76e529d9accf4e04aaa50a96204"
completed_ref: "https://entire.com/gh/bajor/-/trails/123/changes/unpolar-sites/6"
---
# 036b. Architecture-diagram verification skill for the sites repository

**[user requirement, 2026-11-27 UTC; amended 2026-12-09–10 by ADR-0064 and ADR-0068]**
Right after `github.com/bajor/unpolar-sites` is initialized, generate its
architecture-diagram verification skill with the vendored
`create-verification-skill`, providing an advisory/nightly
`make check-arch-diagram` check (`DIAG-01`) so the committed SVG stays equal to
what the workspace manifests build without blocking `pre-commit` or ordinary
PR `make check-fast`. Only its follow-up spec and card `064` depend on this
leaf.

## Read first

- [Agent protocol](../agent-protocol.md)
- [DIAG-01](../../20-enforcement.md#203-gate-catalog) and
  [the sites repository](../../20-enforcement.md#209-the-sites-repository)
- [Skill rules](../../21-skills.md#211-rules)
- [ADR-0064](../../adr/0064-architecture-review-hardening.md) and
  [ADR-0068](../../adr/0068-sites-repository-in-r1-and-github-releases.md)

## Dependencies

- `036a`: `github.com/bajor/unpolar-sites`, its TypeScript workspace, `Makefile`,
  hooks and locked generic skills, including `create-verification-skill`
  (catalog origin [`backnotprop/pstack`](https://github.com/backnotprop/pstack)).

## Deliver

1. Add this repository's own deterministic generator: render the R1 workspace
   packages (`packages/contract` and any bundled plugins present under `plugins/`,
   which R2+ extends automatically when `documents/` and the site-document
   engine are added) and their declared dependency edges, read from the
   workspace manifests (`package.json` / `pnpm-workspace.yaml`), into
   `docs/diagrams/architecture.svg` with stable ordering and no timestamps.
2. Follow `create-verification-skill` once to write
   `.agents/skills/architecture-diagram/SKILL.md`. The surface is the
   repository, not a running app. The skill instructs: regenerate, compare,
   and commit a differing diagram when running `make check-arch-diagram`; never
   hand-edit the SVG.
3. Wire `DIAG-01` under advisory/nightly `make check-arch-diagram` (and GitHub Actions
   advisory `arch-diagram` step with `continue-on-error: true`), NOT blocking
   `make check-fast` or local `pre-commit` per `ADR-0064`.

## Verification and evidence

Seed a new workspace package without regenerating; `make check-arch-diagram`
fails with the file named (while `make check-fast` stays unblocked), and
regenerating makes the same change pass. Two renders of one tree are
byte-identical.

## Stop conditions

Do not hand-edit the SVG or the vendored generator, do not block local
`pre-commit` / `make check-fast`, and do not add a product, training or
inference dependency to draw the picture: the repository depends on no other
unpolar repository.

## Acceptance

The committed `docs/diagrams/architecture.svg` matches a fresh render, the
seeded package fails advisory `make check-arch-diagram` until the diagram is
regenerated, and a fresh session in `github.com/bajor/unpolar-sites` discovers the
`architecture-diagram` skill.
