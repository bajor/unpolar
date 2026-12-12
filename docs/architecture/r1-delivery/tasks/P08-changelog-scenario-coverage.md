---
id: "P08"
trail: P
repository: github.com/bajor/unpolar
depends_on: ["P07"]
status: Done
completed_at: 2026-12-11
completed_commit: "591be47351683e6cf57a3783a8114b744018ec88"
completed_ref: "https://entire.com/gh/bajor/-/trails/43/changes/unpolar/8"
---
# P08. Link each changelog entry to passing native behavioral tests

**[user requirement, 2026-11-18; amended 2026-12-09 by ADR-0064]** Each new
changelog entry links to passing behavioral acceptance tests written in native
**Swift Testing (`@Test`), Vitest, pytest or XCUITest** (no external Gherkin
`.feature` runner in R1). The link is explicit and machine-checkable.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Map sources](../../23-feature-maps-and-formal-verification.md#231-map-sources)
- [TRACE-01 and TEST-01](../../20-enforcement.md#203-gate-catalog)

## Dependencies

- P07: changelog entry IDs and `check-changelog`.

## Deliver

1. Define the native behavioral-test tagging convention for Python (`pytest`
   markers), Swift (Swift Testing `@Test` traits/names and XCUITest names) and
   TypeScript (`vitest` `describe`/`it` tags) — no third-party Gherkin runner
   is added in R1 ([ADR-0064](../../adr/0064-architecture-review-hardening.md)).
2. Link: a behavioral test carries the changelog entry ID and `@task-<ID>`
   tag (plus active `REQ-*` tags where applicable). An entry may link several
   tests; each new entry needs at least one. Document the rule next to the
   changelog format.
3. Extend `make check` with `tools/repo check-behavioral-coverage`. For each
   changelog entry new against the merge base, verify its linked native tests
   exist and ran cleanly on the exact commit, failing on: no linked test, a
   failed or skipped test, a tag naming an unknown entry, or results from
   another commit.
4. Add the root skill `.agents/skills/scenario-coverage/SKILL.md`. It checks
   that linked native behavioral tests and `@task-` tests drive public
   interfaces or external boundaries rather than internal collaborators or
   mocks. Add its path to `verification_skills` (SKL-02, task P03a).
5. Make the same command enforce BDD-01: every non-device/non-release
   behavioral test tagged `@task-<ID>` runs in `make check`, and a `@task-`
   tag naming no active card fails. Once the product pins `unpolar-inference`,
   also read its `@task-` tags at the pinned revision.
6. Verify the BDD-01 row in synced `docs/architecture/20-enforcement.md` matches
   this command (updating `unpolar-architecture` and `architecture.lock.json`
   first if it differs; never edit `docs/architecture/` directly).

## Verification and evidence

Use fixtures: a changelog entry with no linked native test; a malformed/unknown
test tag; a failing native behavioral test (`@Test`/Vitest/`pytest`); a passing
native behavioral test; results copied from the parent commit; a failing
`@task-` test whose entry is not new; a `@task-` tag that names no card; a
`@device`, an `@agent` and a `@release` test in the affected closure; a
fixture pin of another repository whose `@task-` tag names no card. Seed a
linked test and a `@task-` test that each assert on a mock of an internal
collaborator; the skill reports both.

## Stop conditions

Do not add native tests that only mention an ID, and do not mark assertions
skipped to pass. A behavior that has no public observation point is reported,
not faked.

## Acceptance

- Each fixture case except the passing one and the `@device`, `@agent` and
  `@release` tests fails, naming the entry ID, the tag or the file, and
  the reason.
- The passing native test passes only with results for the exact commit.
- The failing `@task-` test fails the check although its entry is not new,
  and the `@task-` tag that names no card fails with the tag named.
- The check skips only the `@device`, `@agent` and `@release` tests during
  ordinary host runs.
- The skill rejects both mock-only tests and accepts one that drives the
  public interface.
