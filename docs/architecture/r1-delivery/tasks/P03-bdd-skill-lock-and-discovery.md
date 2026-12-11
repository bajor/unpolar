---
id: "P03-bdd"
trail: P
repository: github.com/bajor/unpolar
depends_on: []
verifies: "P03"
status: Merged
merged_into: "P03"
---
# P03-bdd. Behavioral spec for P03: Locked generic skills and discovery

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `P03` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `P03`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that
[P03](P03-skill-lock-and-discovery.md) vendors generic skills (including
`simplicity-and-reuse` from `P00` and Apple skills from `P00a`) only as
locked copies, which every installed harness discovers through generated links,
under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task P03](P03-skill-lock-and-discovery.md) and the sources its Read
  first lists

## Execution order

Runs directly with `P03` in `github.com/bajor/unpolar` ([order](../bdd-follow-ups.md#order-and-execution)).

## Behavior checks

Every behavioral check carries `@task-P03`.

- **B1.** Given a one-byte edit to any vendored skill file (including
  `simplicity-and-reuse`), when `make check-fast` runs, then SKL-01 fails
  naming the skill and the file (`ADR-0067`).
- **B2.** Given a fixture diff that changes `skills.lock.json`, when the
  protected-path policy check runs on it, then it reports the lock as
  protected, so the build waits for a maintainer.
- **B3.** Given a removed discovery link at the root, and one in a component
  folder, when `make check-fast` runs, then GEN-01 fails naming each link.
- **B4.** Given a fresh Claude Code session at the root and one in a
  component folder that holds a fixture skill, when each lists its skills,
  then the root session lists the vendored skills, and the component
  session also lists the fixture skill (`@agent`).
- **B5.** Given each other installed harness whose discovery path task P03
  recorded as working, when a fresh session starts at the root, then it
  lists the vendored skills (`@agent`).

## Architecture checks

- **A1.** Given an unchanged tree, when the discovery links are regenerated,
  then nothing changes, because the links are generated from one source and
  never kept by hand (GEN-01).
- **A2.** Given `.claude/skills` and each harness's discovery path, when
  they are resolved, then each points to the copy under `.agents/skills/`,
  and no second copy of a skill exists.
- **A3.** Given section 21 of the imported architecture, when it is read,
  then it states that an application-specific skill may live in a component
  folder's `.agents/skills/`, scoped to that component.

## Seeded deviations

On disposable branches:

- Leave the file that B1 edits out of the tree hash: B1 fails.
- Hand-edit the target of one discovery link: A1 fails.
- Remove `skills.lock.json` from the protected patterns: B2 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above.
