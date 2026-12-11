---
id: "P07"
trail: P
repository: github.com/bajor/unpolar
depends_on: ["P03a"]
status: Done
completed_at: 2026-12-11
completed_commit: "94f98009172f7e43fbb6e79747ae97d9766d9175"
completed_ref: "https://entire.com/gh/bajor/-/trails/34/changes/unpolar/7"
---
# P07. Give each R1 component a changelog and require entries before a trail

**[user requirement, 2026-11-18; amended 2026-12-06 by ADR-0055]** The iOS app,
the macOS app and every other active R1 component have their own changelog. A
root skill requires each new capability to have an entry in every component
whose behavior it changes before a trail is created. (The training pipeline
adds its changelog when R2 standalone / R3+ Premium training starts, `ADR-0071`.)

## Read first

- [Agent protocol](../agent-protocol.md)
- [Module registry](../../05-monorepo.md#54-module-registry)
- [Versions](../../11-versioning-architecture.md)
- [Gate catalog](../../20-enforcement.md#203-gate-catalog)

## Dependencies

- P02: the component list and OWN-01's file-to-module mapping.
- P03a: `verification_skills` registration (`SKL-02`). (Pre-push skills `P03d` and `P03e` run in parallel after `P03a` and join at `P14`, `007`, and `008`.)

## Deliver

1. Add `CHANGELOG.md` to every module folder in `modules.yaml` except `docs`.
   Use the format defined in `github.com/bajor/unpolar-architecture`'s
   [Versions](../../11-versioning-architecture.md) (synced read-only under
   `docs/architecture/11-versioning-architecture.md` via `architecture.lock.json`):
   an `Unreleased` section; entries under Added, Changed, Fixed or Removed; each
   entry with a unique entry ID and the capability ID it belongs to. A capability
   that changes several components has one entry in each. If the format needs
   clarification, update `unpolar-architecture` first and refresh via
   `tools/repo sync-architecture` (never edit `docs/architecture/` directly).
2. Add `tools/repo check-changelog` to `make check`. Against the merge base it
   requires a new entry for every module whose owned files changed, or a
   no-behavior-change declaration naming the module and a reason in one
   location the check reads. It rejects malformed entries, duplicate IDs and
   edits to released sections. A module's own Markdown, changelog and skills,
   and every file of a `docs` module, including the performance evidence module
   of task P09, need no entry; that exemption list is tested.
3. Add the root skill `.agents/skills/changelog-entry/SKILL.md`. Before a
   trail, it names the capability, finds every component whose behavior
   changes (owned changed files, plus dependents whose behavior changes, from
   `make impact` once task 009 provides it), writes the entries, runs the check
   and reports. Add its path to `verification_skills` (SKL-02, task P03a).
4. Add to the root `AGENTS.md`: a new component lands with its changelog. Verify
   the rule's gate row in synced `docs/architecture/20-enforcement.md`
   (updating `unpolar-architecture` and `architecture.lock.json` first if it
   differs).

## Verification and evidence

Use small fixture repositories: one capability changing two modules with an
entry in only one; with entries in both; with a declaration for one; a change
to a module's `AGENTS.md` only. Qualify the skill in a fresh session that is
asked to publish a two-component change.

## Stop conditions

Do not record internal refactors as user capabilities to satisfy the check; use
the declaration. Do not let a root-set change skip the check for the modules
whose owned files it also changes.

## Acceptance

- Every module folder except `docs` has a `CHANGELOG.md` in the documented
  format, including `platform/apple/ios/` and `platform/apple/macos/`.
- `check-changelog` fails on a missing entry (naming the module), a duplicate
  ID and a malformed entry; it passes with entries or a declaration, and the
  declaration appears in its output.
- The fresh session writes entries in both components before it would create
  a trail, and a seeded omission fails the check.
