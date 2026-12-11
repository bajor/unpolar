---
id: "P00"
trail: P
repository: github.com/bajor/skills
depends_on: []
status: Done
completed_at: 2026-12-10
completed_commit: "f5e4018a011754cd7bd904426cde5cda65cf0ef4"
completed_ref: "https://github.com/bajor/agents/pull/11"
---
# P00. Create the simplicity and reuse verification skill

**[user requirement, 2026-11-18]** Before creating a trail, verify that the
change uses the simplest correct implementation that meets the request.
Check existing code before accepting new utilities, helpers or abstractions.
Apply DRY (Don't Repeat Yourself) to behavior and rules, not just similar text.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Generic skill ownership](../../21-skills.md#211-rules)
- [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md) (readability folded into `P00`; `P06` and `P13` withdrawn)

## Dependencies

- None in the backlog. Create and qualify the generic skill in `bajor/skills`
  before P01; this does not authorize product-repository creation.
- Read `skills/create-verification-skill/SKILL.md` from the cloned canonical
  `github.com/bajor/skills` (`bajor/agents`) repository before using it.
  Missing access to that repository or skill blocks this task.

## Deliver

1. Use `create-verification-skill` to create `simplicity-and-reuse` in
   `github.com/bajor/skills`. Inspect existing skills first and reuse their
   checks where they meet this task, rather than creating a second review
   implementation. Publish through that repository's review workflow.
2. Review the change against its merge base, request and acceptance criteria.
   Inspect affected callers and search the repository, standard library,
   platform APIs and installed dependencies for existing solutions. Record
   what was inspected; an empty search alone is not proof of no reusable code.
3. Check for unnecessary layers, indirection, configuration and dependencies.
   For each new utility, helper or abstraction, identify why existing code
   cannot meet the requirement. Flag copied rules, parallel implementations
   and new code that merely joins duplicated pieces instead of reusing the
   authoritative implementation.
4. Compare the implementation with a concrete simpler alternative that meets
   the same requirements, and check readability on touched code: intent-revealing
   names, shallow nesting, single responsibility/abstraction level per function,
   unexplained literals, dead code, and types that forbid invalid states
   (absorbing `P06`, [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)).
   Do not trade correctness, readability, security or
   measured performance for fewer lines. Do not demand a shared helper merely
   because two unrelated operations look alike.
5. Report reviewed files, the base and source commits, reuse candidates and
   findings with file, line, evidence and a simpler alternative. Each retained
   helper or duplication needs a reason. Missing context or an unresolved
   finding blocks publication; the skill does not certify a mathematical
   minimum or accept an author's unsupported claim of simplicity.
6. In P01, run the pinned upstream skill before creating the first product
   trail and add it to the root pre-trail instructions. In P03, vendor and
   lock that same skill and register it in `verification_skills`, reusing the
   GitHub Actions/trail evidence format (`P13` withdrawn by ADR-0064). Update the
   gate documentation in `github.com/bajor/unpolar-architecture`'s
   [section 20](../../20-enforcement.md) (synced to `github.com/bajor/unpolar` via
   `tools/repo sync-architecture`, [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md))
   when implementing enforcement.

## Verification and evidence

Run the skill in fresh sessions on disposable changes with known outcomes:
a copied validator when a suitable shared validator exists; a new helper that
duplicates a platform API; unnecessary strategy layers for one fixed behavior;
and a change that joins a second implementation instead of reusing the first.
Also check a clean reuse change and a justified new helper for distinct behavior.
Record the input revisions, findings and dispositions for each case.

## Stop conditions

Do not create the product repository, change a vendored skill in place or
claim this planning card implements enforcement. Missing source access, an
unexamined reuse candidate or a failed qualification case blocks completion.

## Acceptance

- P00 is first; P01 depends on its reviewed, pinned skill.
- All four problematic changes produce actionable findings with evidence and
  a simpler alternative. The clean reuse and justified helper changes pass
  without forcing an incorrect abstraction or hiding a real finding.
- P01 uses the skill before its first trail; P03 incorporates the same skill
  without a second implementation or evidence store.
- A failed, missing or stale review blocks trail creation. A later source
  change requires another review against the final source commit.
