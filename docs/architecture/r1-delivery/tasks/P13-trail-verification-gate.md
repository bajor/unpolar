---
id: "P13"
trail: P
repository: github.com/bajor/unpolar
depends_on: []
status: Withdrawn
---
# P13. Gate trail creation on recorded verification

**[withdrawn, 2026-12-10 UTC]** Withdrawn by [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16): retired from the R1 backlog. Do not execute this card.

**[user requirement, 2026-11-18]** One root `AGENTS.md` requires the root skills
and every affected component's skills to pass before a trail is created.
Evidence goes to `verification/history/`, with separate UX and visual reports,
bound to the trail and the exact code tested. Failures are fixed first.

## Read first

- [Agent protocol](../agent-protocol.md#verification-and-publication)
- [Requirement-to-merge chain](../../17-entire-architecture.md#requirement-to-merge-chain)
- [Working rules](../../17-entire-architecture.md#working-rules)

## Dependencies

- Root skills from P06 (readability), P07 (changelog), P08 (scenarios) and P09
  (`perf-check`); component skills from P04, P05, P10 and P12.
- P09: the tested-code identity rule this task reuses.

## Deliver

1. Add a "Before creating a trail" section to the root `AGENTS.md`, the only
   list of required skills: every root skill, the drift skill of each affected
   component and, for each affected app, its UX and visual skills. Affected
   means owning a changed file; a `root` set change affects all; task 009 adds
   dependents. Skills do not repeat the list. For a skill-only change (task
   P03a), run the base revision of each modified skill, never the edited one;
   the maintainer block reviews the edit.
2. Create `verification/history/`, registered as a `docs` evidence module. One
   directory per run, named by date and tested commit, holds a machine-readable
   summary (skills and their locked versions, outcomes, findings with
   dispositions, tested code, branch) plus `ux-<app>.md` and `visual-<app>.md`.
   Failed runs stay as history.
3. Commit evidence in evidence-only commits after the tested commit. After
   `entire trail create`, an evidence-only commit adds the trail and change URL.
4. Add `tools/repo check-verification` to `make check`: fail when the required
   set is incomplete, an outcome is not pass, a dismissal has no reason, or the
   record names another branch or other code. Once the record holds a change
   URL, it must be the change for this branch.
5. Add the gate row to the catalog.

## Verification and evidence

Use fixture branches: an affected app without its visual report; a failing
drift outcome; a code change after the record; an evidence-only commit after
it; a record bound to another change.

## Stop conditions

Do not record a skill as passed from a summary without its executed evidence.
A required skill that cannot run blocks the trail.

## Acceptance

- Each fixture fails with the missing skill or mismatch named, except the
  evidence-only commit, which passes.
- This task's own trail is created only after a passing record for its final
  commit, and that record names the trail change.
- `verification/history/` keeps UX and visual reports as separate files per app.
