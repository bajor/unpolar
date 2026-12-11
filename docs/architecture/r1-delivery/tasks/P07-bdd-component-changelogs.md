---
id: "P07-bdd"
trail: P
repository: github.com/bajor/unpolar
depends_on: []
verifies: "P07"
status: Merged
merged_into: "P07"
---
# P07-bdd. Behavioral spec for P07: Component changelogs

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `P07` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `P07`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that
[P07](P07-component-changelogs.md) requires a changelog entry or a declared
reason in every component whose owned files change, and that each component
keeps its own changelog in one documented format, under the
[inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task P07](P07-component-changelogs.md) and the sources its Read first
  lists

## Execution order

Runs directly with `P07` after `P02` ([order](../bdd-follow-ups.md#order-and-execution)).

## Behavior checks

Every behavioral check carries `@task-P07`.

- **B1.** Given a fixture capability that changes two modules with an entry
  in only one, when `tools/repo check-changelog` runs, then it fails naming
  the module without an entry.
- **B2.** Given entries in both modules, and separately an entry in one and
  a no-behavior-change declaration for the other, when the check runs, then
  it passes, and the declaration appears in its output with its module and
  reason.
- **B3.** Given a duplicate entry ID, a malformed entry and an edit to a
  released section, when the check runs, then each fails naming the file
  and the reason.
- **B4.** Given a change to a module's `AGENTS.md`, changelog or skills
  only, and a change to any file of a `docs` module, when the check runs,
  then it requires no entry.
- **B5.** Given a fresh session asked to publish a change that alters two
  components, when it follows `changelog-entry`, then it writes an entry in
  each before it would create a trail, and the check passes (`@agent`).

## Architecture checks

- **A1.** Given `modules.yaml`, when each module folder except `docs` is
  listed, then it holds a `CHANGELOG.md` in the documented format, including
  `platform/apple/ios/` and `platform/apple/macos/`.
- **A2.** Given the imported architecture, when it is searched for the
  changelog format, then the format is stated once, in section 11, and the
  root `AGENTS.md` holds the rule that a new component lands with its
  changelog.
- **A3.** Given a change that edits `.agents/skills/changelog-entry/`
  together with a product file, when GitHub Actions `policy-gate` (`POL-01` /
  `SKL-02`) runs on it, then the build blocks for maintainer approval naming
  the skill (without breaking local `pre-commit`).

## Seeded deviations

On disposable branches:

- Let a module whose owned files changed pass with no entry and no
  declaration: B1 fails.
- Require an entry for a file of a `docs` module: B4 fails.
- Delete the macOS app's `CHANGELOG.md`: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above.
