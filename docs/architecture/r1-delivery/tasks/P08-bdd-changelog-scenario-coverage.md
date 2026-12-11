---
id: "P08-bdd"
trail: P
repository: github.com/bajor/unpolar
depends_on: []
verifies: "P08"
status: Merged
merged_into: "P08"
---
# P08-bdd. Behavioral spec for P08: Changelog-to-behavioral-test coverage

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `P08` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `P08`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC; amended 2026-12-09 by ADR-0064]** Verify with
behavioral tests that [P08](P08-changelog-scenario-coverage.md) runs linked
native behavioral tests (`@Test`, Vitest, `pytest`, XCUITest) on the exact
commit and fails every incomplete or foreign result, under the
[inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task P08](P08-changelog-scenario-coverage.md) and the sources its Read
  first lists

## Behavior checks

Every behavioral check carries `@task-P08` and runs `tools/repo check-behavioral-coverage`
(`make check`) in a small fixture repository.

- **B1.** Given a new changelog entry with no linked native behavioral test, when
  the check runs, then it fails naming the entry and the reason.
- **B2.** Given a linked test with a malformed/unknown tag, and in separate
  fixtures a failing or skipped native test (`@Test`/Vitest/`pytest`), when
  the check runs, then each fails naming the entry, the test and the state.
- **B3.** Given a passing linked native test, when the check runs on its commit,
  then it passes and writes results naming that commit; given the same
  results copied from a parent commit, then the check fails.
- **B4.** Given a native behavioral test tagged with an entry ID that no
  changelog holds, when the check runs, then it fails naming the tag.
- **B5.** Given a `@task-` native test whose entry is not new and whose
  assertion now fails, when the check runs for a change in its affected closure,
  then it fails; given a `@task-` tag that names no active card, then it fails
  naming the tag (BDD-01).
- **B6.** Given a linked native test and a `@task-` test that each assert on
  a mock of an internal collaborator, and one that drives the public
  interface, when a fresh session runs `scenario-coverage`, then it reports
  the first two with their entry or task, test and reason, and accepts the
  third (`@agent`).
- **B7.** Given a `@device`, an `@agent` and a `@release` test in the
  affected closure beside a plain `@task-` test, when host `make check` runs,
  then it executes only the plain test and skips none of the plain suite.
- **B8.** Given a fixture pin of another repository whose `@task-` tag names
  no active card, when the check runs, then it fails naming the tag and the
  pinned repository.

## Architecture checks

- **A1.** Given a fixture diff that adds an unqualified test runner entry in a
  lock file, when the protected-path policy check runs on it, then it reports
  the lock as protected, so the build waits for a maintainer (PKG-01).
- **A2.** Given a change that edits `.agents/skills/scenario-coverage/`
  together with a product file, when GitHub Actions `policy-gate` runs (`POL-01`),
  then it blocks for maintainer approval (`verification_skills`).
- **A3.** Given the commit under test, when the documentation checks run,
  then the native tag rule is stated once next to the changelog format in
  section 11, and the catalog's BDD-01 row names `make check` (`@Test`,
  Vitest, XCUITest, `pytest`) without any external BDD runner.

## Seeded deviations

On disposable branches:

- Let a skipped native test pass: B2 fails.
- Accept results copied from the parent commit: B3 fails.
- Select only tests of new changelog entries: B5 fails.
- Execute `@device` tests inside host PR `make check` without hardware: B7 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B8, A1 to A3 and the deviations above.
