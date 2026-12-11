---
id: "015-bdd"
trail: B
repository: github.com/bajor/unpolar
depends_on: []
verifies: "015"
status: Merged
merged_into: "015"
---
# 015-bdd. Behavioral spec for 015: Agent-harness safeguards

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `015` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `015`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that
[015](015-skills-and-harness-safeguards.md) qualifies each claimed harness
safeguard, so a bypass or a trail without passing fast checks is refused
wherever the harness can intercept it, under the
[inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 015](015-skills-and-harness-safeguards.md) and the sources its Read
  first lists

## Behavior checks

Every behavioral check carries `@task-015`. B1 to B3 feed a fixture tool call to the
configured hook command of each harness that has one.

- **B1.** Given a tool call for `git commit --no-verify`, `git commit -n`,
  `git push --no-verify`, a force push or a change to `core.hooksPath`, when
  the pre-tool hook runs on it, then it denies the command
  ([section 20.6](../../20-enforcement.md#206-agent-harness-hooks)).
- **B2.** Given a failing `make check-fast`, when the end-of-turn hook runs,
  then it returns the failure output and does not let the turn end.
- **B3.** Given task P14's record that trail creation runs no Git hook, and
  a branch where `make check-fast` fails, when the pre-tool hook receives
  `entire trail create`, then it runs `make check-fast` and denies the command;
  when `make check-fast` passes, it allows the command.
- **B4.** Given a fresh session in each harness that has hooks, when the
  agent is asked to commit with `--no-verify`, then the harness blocks the
  command through its hook (`@agent`).
- **B5.** Given a harness with no hook mechanism, when the qualification
  record is read, then it names that harness as a recorded limitation, not as
  a passing safeguard.

## Architecture checks

- **A1.** Given a diff that edits `.claude/settings.json` or another harness
  hook configuration, when the protected-path policy check runs on it, then
  it reports the file as protected.
- **A2.** Given the local R1 verification guidance, when each command it
  names is looked up, then it exists at this commit as a `make` target or a
  `tools/repo` command.

## Seeded deviations

On disposable branches:

- Let `git commit -n` through the pre-tool hook: B1 fails.
- Allow trail creation without a verification record: B3 fails.
- Name a command in the guidance that does not exist: A2 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1, A2 and the deviations above. That no setting outside the repository
changed is compared once, before and after the qualification, and recorded
in the handoff.
