---
name: scenario-coverage
description: Verify that changelog-linked native behavioral tests and @task- tests in github.com/bajor/unpolar drive public interfaces or external boundaries rather than internal collaborators or mocks, and pass tools/repo check-behavioral-coverage (BDD-01) before opening a trail or pull request.
---

# Behavioral Scenario Coverage (`unpolar`)

Mandatory pre-trail verification skill for `github.com/bajor/unpolar` (`P08`,
`BDD-01`). Ensures every new component changelog entry links to passing native
behavioral tests (`@Test`, Vitest, `pytest` / `unittest`, or XCUITest — no
third-party Gherkin `.feature` runner in R1) and audits every linked and
`@task-<ID>` test so assertions observe public interfaces or external
boundaries rather than mocks of internal collaborators.

Authoritative native tagging convention:
[docs/architecture/11-versioning-architecture.md](../../../docs/architecture/11-versioning-architecture.md#component-changelogs-and-versions).

## When to run

Run this skill from the root of `github.com/bajor/unpolar` **before** creating
or updating an Entire trail or pull request whenever code, tests, or component
`CHANGELOG.md` entries changed.

## Procedure

1. **Run the machine-checkable coverage gate (`BDD-01`):**
   ```sh
   make check-behavioral-coverage
   ```
   (or `.venv/bin/python tools/repo check-behavioral-coverage --base <base-ref>`).
   - Confirm exit code `0` and `BDD-01: OK (...)`.
   - Confirm every new `Unreleased` changelog entry has at least one linked
     passing native behavioral test, no `@task-` or `@entry-` tag is malformed
     or unknown, no plain test is failed or skipped, results match the exact
     head commit, `@device` / `@agent` / `@release` tests are excluded from
     host runs, and any pinned external repository passes `@task-` validation.

2. **Collect every behavioral test in scope:**
   - Identify every native behavioral test carrying `@entry-<entry-id>` (or
     `[<entry-id>]`) for new or touched changelog entries, AND every
     `@task-<ID>` test in the affected closure.
   - Read each test's full implementation and the public API / boundary it
     claims to verify.

3. **Audit each test against the public-interface and external-boundary rule:**
   - **Accept** a test only when it:
     - drives a real public interface (CLI command, public function/type,
       public port/protocol, Safari/UI journey) and asserts on observable
       return values, state transitions, files, or external boundary outputs;
     - limits test doubles strictly to **external boundaries** (injected clock,
       random source, native message bridge boundary, isolated fixture HTTP
       host, temporary filesystem/git repository).
   - **Reject** a test when it:
     - mocks, patches, spies on, or asserts calls/arguments against an
       **internal collaborator** (for example `unittest.mock.patch` /
       `MagicMock` / `assert_called_*`, `vi.mock` / `vi.spyOn` on internal
       modules, or internal helper mock/spy protocols in Swift);
     - bypasses the public boundary by calling private/internal helpers
       directly (`_helper`, internal-only implementation hooks) instead of
       observing public behavior;
     - only mentions an entry ID or `@task-<ID>` without asserting observable
       behavior, or marks assertions skipped/disabled to turn a run green.
   - **Stop condition:** If a behavior has no public observation point, report
     the unobservable behavior explicitly as a defect rather than faking a test
     or asserting on an internal mock.

4. **Emit a structured verdict report:**
   For **every rejected test**, report:
   - the changelog entry ID (`@entry-...`) and/or `@task-<ID>` tag,
   - the test file path and test name/ID,
   - the exact reason it was rejected (naming the mocked internal collaborator
     or missing public observation point).

   For **every accepted test**, report:
   - the changelog entry ID and/or `@task-<ID>` tag,
   - the test file path and test name/ID,
   - the public interface or external boundary it exercises.

   Conclude with `VERDICT: PASS` only if `check-behavioral-coverage` exited `0`
   and zero tests were rejected; otherwise conclude with `VERDICT: FAIL` and
   fix or replace the rejected tests before opening the trail.
