---
id: "P06"
trail: P
repository: github.com/bajor/unpolar
depends_on: ["P03a"]
status: Withdrawn
withdrawn_by: "ADR-0067 (readability checks folded into P00 simplicity-and-reuse)"
---
# P06. Add the root readability and complexity review skill (Withdrawn by ADR-0067)

> **Withdrawn on 2026-12-10 UTC by [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md):**
> Readability checks (intent-revealing names, shallow nesting, single
> responsibility/abstraction level, dead code, unexplained literals) are folded
> into `simplicity-and-reuse` in [task P00](P00-simplicity-and-reuse-verification.md)
> so one single-repo generic skill covers both without duplicating context or
> multi-repo friction. Do not execute this card.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Skill rules](../../21-skills.md#211-rules)
- [Selected generic skills](../../21-skills.md#214-selected-generic-skills)

## Dependencies

- P03: the lock and `make skills-sync`.
- A merged pull request in `github.com/bajor/skills`. The skill names no
  unpolar module, so it is generic and has its source there (rule 21.1).
  **[verified]** Its [catalog](https://github.com/bajor/skills/blob/main/catalog.json)
  had no such skill on 2026-11-18, read through the GitHub API.

## Deliver

1. Write the skill in `bajor/skills` as a verification skill and merge it with
   that repository's pull-request workflow (rebase merge).
2. Scope: changed lines and the functions they touch, against the merge base.
   It checks names that state intent, one responsibility and one abstraction
   level per function, nesting depth, duplicated logic, abstractions or options
   with one caller, dead code, unexplained literal values, types that admit
   invalid states, and the limits stated in the repository's root `AGENTS.md`.
3. Each finding gives file, line, rule and a concrete simpler alternative. The
   report lists every file reviewed; an unreadable file is blocked, not passed.
   A dismissed finding keeps its reason.
4. Vendor it into the root `.agents/skills/` with `make skills-sync` (a
   protected lock change). List its path in `verification_skills` (SKL-02).

## Verification and evidence

On disposable branches, seed: an interface with one implementation and no
second use, a function nested four levels deep, the same validation written in
two components, and an unused parameter. Add one clean refactor. Run the skill
in fresh sessions and compare its findings with the seeded list.

## Stop conditions

Do not put unpolar thresholds into the generic skill; it reads them from the
root `AGENTS.md`. A false positive or miss is fixed upstream and re-synced in
a skill-only change (SKL-02, task P03a).

## Acceptance

- The vendored copy matches the lock and is discoverable from the root.
- Each of the four seeded problems is reported with file, line and a simpler
  alternative.
- The clean refactor produces no finding, or each finding has a recorded
  dismissal reason that a reviewer accepted.
