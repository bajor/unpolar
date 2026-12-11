---
name: changelog-entry
description: Record component CHANGELOG.md entries (or No-Behavior-Change commit trailers for pure internal refactors) for every affected R1 module in github.com/bajor/unpolar and verify them with tools/repo check-changelog (CHG-01) before opening a trail or pull request.
---

# Component Changelog Entry (`unpolar`)

Mandatory pre-trail verification skill for `github.com/bajor/unpolar` (`P07`,
`CHG-01`). Ensures every new or modified capability records one entry in every
component whose behavior changes, following the single authoritative format in
[docs/architecture/11-versioning-architecture.md](../../../docs/architecture/11-versioning-architecture.md#component-changelogs-and-versions).

## When to run

Run this skill from the root of `github.com/bajor/unpolar` **before** creating
or updating an Entire trail or pull request whenever any tracked file changed.

## Procedure

1. **Inspect changed files and affected components:**
   - Run `make impact` (once provided by task `009`) to list directly changed
     modules and transitive dependents.
   - Until `make impact` exists, inspect changed paths with:
     ```sh
     .venv/bin/python tools/repo changed-files --include-deleted
     ```
     and map each path to its owning module in `modules.yaml` (checking
     `depends_on` in `modules.yaml` for any dependent component whose observable
     behavior also changes).
   - **Exempt paths (need no changelog entry):**
     - Any file inside a `kind: docs` module (such as `docs`, `website`, or
       `performance`).
     - A non-docs module's own Markdown (`*.md`, including `AGENTS.md` and
       `CHANGELOG.md`) and its own skills (`.agents/skills/**`,
       `.claude/skills`).
     - Pure `root_set` files outside every module path. Note: editing a
       `root_set` file **never** exempts changed module-owned files in the same
       diff.

2. **Name the capability and decide entry vs. no-behavior-change declaration:**
   - Choose one stable `<capability-id>` (`[A-Za-z0-9][A-Za-z0-9._-]*`, for
     example `cap-consent-agreement` or `010-consent-domain`) for the capability
     being delivered or changed.
   - A capability that changes behavior in multiple components receives one
     entry in **each** changed component's `CHANGELOG.md`, sharing the same
     `<capability-id>` and using a distinct module-scoped `<entry-id>`.
   - **Stop condition:** Do **not** invent a user capability for a pure internal
     refactor that leaves observable component behavior unchanged. Instead,
     record a commit trailer in `<merge-base>..<head>`:
     ```text
     No-Behavior-Change: <module-id>: <concise factual reason>
     ```
     Never combine a `No-Behavior-Change` trailer and a new `Unreleased` entry
     for the same module in the same diff.

3. **Write entries in each changed component's `CHANGELOG.md`:**
   - Edit `<module-path>/CHANGELOG.md` under `## Unreleased` and the
     appropriate H3 heading (`### Added`, `### Changed`, `### Fixed`, or
     `### Removed`) using the exact format defined in
     [section 11](../../../docs/architecture/11-versioning-architecture.md#component-changelogs-and-versions):
     ```markdown
     - [<module-id>-<YYYYMMDD>-<seq>] (<capability-id>) <summary>
     ```
   - Never edit released sections (`## <MAJOR>.<MINOR>.<PATCH> - <YYYY-MM-DD>`)
     below `## Unreleased`.
   - Ensure every `<entry-id>` is unique across the entire repository and uses a
     valid calendar date and positive sequence (`01`, `02`, ...).

4. **Verify with `tools/repo check-changelog` (`CHG-01`):**
   ```sh
   make check-changelog
   ```
   (or `.venv/bin/python tools/repo check-changelog --base <base-ref>` when
   checking against a specific base commit).
   - Confirm exit code `0` and `CHG-01: OK (...)`.
   - If any `No-Behavior-Change` declaration was used, confirm it appears in
     stdout with its module ID and reason.
   - If the check fails, fix the missing entry, malformed format, duplicate ID,
     or released-section edit and re-run until exit `0`.

5. **Report before opening the trail:**
   Include in your trail / PR summary:
   - The `<capability-id>` (or internal-refactor scope).
   - Every added `<entry-id>` (grouped by component) and/or every
     `No-Behavior-Change` declaration printed by `tools/repo check-changelog`.
   - The exact `make check-changelog` command and its `CHG-01: OK` output on the
     final commit.
