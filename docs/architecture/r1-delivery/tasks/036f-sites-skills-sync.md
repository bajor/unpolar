---
id: "036f"
trail: E
repository: github.com/bajor/unpolar-sites
depends_on: ["036a", "P00"]
status: Done
completed_at: 2026-12-19
completed_commit: "44792cd8e9f73f9ce51f2fc8fcc40d37ebf1ef2f"
completed_ref: "https://entire.com/gh/bajor/-/trails/120/changes/unpolar-sites/5"
---
# 036f. Lock simplicity-and-reuse skill in unpolar-sites

**[design choice, [ADR-0068](../../adr/0068-sites-repository-in-r1-and-github-releases.md)]**
Card `036a` initializes `github.com/bajor/unpolar-sites` with the generic skills already
published on `github.com/bajor/skills` `main`. Once `P00` (`simplicity-and-reuse`)
lands in `github.com/bajor/skills`, this card syncs and locks it in
`github.com/bajor/unpolar-sites` before `036g` qualifies the release pipeline and `045`
authors the X and Instagram plugins.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Task 036a](036a-sites-repository.md) and [Task P00](P00-simplicity-and-reuse-verification.md)
- [Skill rules](../../21-skills.md#211-rules)
- [SKL-01 and SKL-02](../../20-enforcement.md#203-gate-catalog)

## Dependencies

- `036a`: `github.com/bajor/unpolar-sites` repository, `skills.lock.json`, and
  `make skills-sync` / `make check-skills` (`SKL-01`, `SKL-02`) infrastructure.
- `P00`: `simplicity-and-reuse` merged to `github.com/bajor/skills` `main`.

## Deliver

1. Update `skills.lock.json` in `github.com/bajor/unpolar-sites` to pin
   `simplicity-and-reuse` (from `P00`) from `github.com/bajor/skills`
   (`bajor/agents` under `skills/simplicity-and-reuse/`).
2. Run `make skills-sync` and regenerate harness discovery links (including
   `.claude/skills`), verify `SKL-01` and `SKL-02` pass, and commit the updated
   `skills.lock.json` and vendored skill files before `036g` and `045`.

## Inline behavioral checks (`@task-036f`)

Implement directly inside `036f`'s PR using native Vitest / shell fixtures (no
external Gherkin runner):

- **B1.** Given a clean checkout, when `make check-skills` runs, then it exits
  `0` and `simplicity-and-reuse` exists in `.agents/skills/` with matching pinned
  tree SHA in `skills.lock.json`.
- **B2.** Given `make check-fast`, when `SKL-01` and `SKL-02` run, then both
  pass.
- **A1.** Given harness discovery links, when checked, then `.claude/skills` and
  installed harness links resolve all locked skills.

## Seeded deviations

- Modify 1 byte inside any vendored skill file without updating
  `skills.lock.json`: B1 / `SKL-01` fails naming the skill and file.
- Pin a nonexistent commit or tree SHA in `skills.lock.json`: `make check-skills`
  fails.

## Stop conditions

Do not hand-edit vendored skill files locally; missing upstream skill changes
require a PR in `github.com/bajor/skills`.

## Acceptance

- `skills.lock.json` in `github.com/bajor/unpolar-sites` locks `simplicity-and-reuse`,
  and `make check-skills`, `SKL-01`, and `SKL-02` pass.
