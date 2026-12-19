---
id: "066l"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["066c", "P00", "P00a"]
status: Done
completed_at: 2026-12-18
completed_commit: "d508e19dd0e5552f9482b2284d97a68231094335"
completed_ref: "https://entire.com/gh/bajor/-/trails/83/changes/unpolar-inference/9"
---
# 066l. Lock simplicity-and-reuse and Apple skills in unpolar-inference

**[design choice]** Card `066c` initializes `github.com/bajor/unpolar-inference` with
the generic skills already published on `github.com/bajor/skills` `main`. Once
`P00` (`simplicity-and-reuse`) and `P00a` (the four generic Apple verification
skills) land in `github.com/bajor/skills`, this card syncs and locks them in
`github.com/bajor/unpolar-inference` before `069` builds Apple XCFrameworks.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Task 066c](066c-inference-repository.md), [Task P00](P00-simplicity-and-reuse-verification.md), and [Task P00a](P00a-migrate-generic-apple-skills.md)
- [Skill rules](../../21-skills.md#211-rules)
- [SKL-01 and SKL-02](../../20-enforcement.md#203-gate-catalog)

## Dependencies

- `066c`: `github.com/bajor/unpolar-inference` repository, `skills.lock.json`, and
  `make skills-sync` / `make check-skills` (`SKL-01`, `SKL-02`) infrastructure.
- `P00`: `simplicity-and-reuse` merged to `github.com/bajor/skills` `main`.
- `P00a`: `apple-build-verify`, `apple-debug`, `apple-smoke-test`, and
  `apple-performance` merged to `github.com/bajor/skills` `main`.

## Deliver

1. Update `skills.lock.json` in `github.com/bajor/unpolar-inference` to pin
   `simplicity-and-reuse` (from `P00`) and the four migrated Apple skills
   (`apple-build-verify`, `apple-debug`, `apple-smoke-test`,
   `apple-performance` from `P00a`) from `github.com/bajor/skills` (`bajor/agents`
   under `skills/<name>/`).
2. Run `make skills-sync` (and regenerate harness discovery links such as
   `.claude/skills`), verify `SKL-01` and `SKL-02` pass, and commit the updated
   `skills.lock.json` and vendored skill files before `069` starts XCFramework
   builds.

## Inline behavioral checks (`@task-066l`)

Implement directly inside `066l`'s PR using native tests (`pytest` / shell
fixtures, no external Gherkin runner):

- **B1.** Given a clean checkout, when `make check-skills` runs, then
  it exits `0` and all five added skills (`simplicity-and-reuse`,
  `apple-build-verify`, `apple-debug`, `apple-smoke-test`,
  `apple-performance`) exist in `.agents/skills/` with matching pinned tree
  SHAs in `skills.lock.json`.
- **B2.** Given `make check`, when `SKL-01` and `SKL-02` run, then both pass.
- **A1.** Given harness discovery links, when checked, then `.claude/skills` and
  installed harness links resolve all five locked skills.

## Seeded deviations

- Modify 1 byte inside any vendored skill file without updating
  `skills.lock.json`: **B1** / `SKL-01` fails naming the skill and file.
- Pin a nonexistent commit or tree SHA in `skills.lock.json`: `make check-skills` fails.

## Stop conditions

Do not hand-edit vendored skill files locally; missing upstream skill changes
require a PR in `github.com/bajor/skills`.

## Acceptance

- `skills.lock.json` in `github.com/bajor/unpolar-inference` locks
  `simplicity-and-reuse` and all four generic Apple skills, and
  `make check-skills`, `SKL-01`, and `SKL-02` pass.
