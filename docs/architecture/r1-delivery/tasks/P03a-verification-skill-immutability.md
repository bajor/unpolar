---
id: "P03a"
trail: P
repository: github.com/bajor/unpolar
depends_on: ["P03"]
status: Done
completed_at: 2026-12-11
completed_commit: "7d82712e5a2175787293b43612d257812c510d2c"
completed_ref: "https://entire.com/gh/bajor/-/trails/26/changes/unpolar/4"
---
# P03a. Protect verification skills via `POL-01` maintainer review (`SKL-02`)

**[user requirement, 2026-11-18; amended 2026-12-09 by ADR-0064]** Changes to
existing verification skills are gated by protected-path maintainer approval
(`POL-01` in GitHub Actions `policy-gate`), rather than blocking local `pre-commit`
or requiring a separate skill-only PR whenever a gate is added.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Skill rules](../../21-skills.md#211-rules)
- [Protected paths](../../20-enforcement.md#204-protected-paths)
- [SKL-02 in the gate catalog](../../20-enforcement.md#203-gate-catalog)
- [Task P03](P03-skill-lock-and-discovery.md)

## Dependencies

- P03: `skills.lock.json`, `tools/repo check-skills` (SKL-01) and the
  `.agents/skills/` folders. SKL-01 only compares vendored copies with the lock,
  so a change that edits a skill and its lock entry together passes it.
- P01: `.githooks`, installed by `make bootstrap`, and `make check-fast`.

## Deliver

**[amended 2026-12-09 by ADR-0064]** `SKL-02` is enforced via protected-path
maintainer review (`POL-01` in GitHub Actions `policy-gate`) over
`verification_skills` and `skills.lock.json`, rather than forcing a separate
pre-commit/skill-only PR block for every added gate (`docs/20-enforcement.md`).

1. Add `verification_skills` to `tools/repo/protected-paths.yaml`: the path
   patterns of every verification skill, root and component folders. It is the
   only list. Tasks P03b to P12 each add their skill's path in the task that
   creates it. A skill vendored from `bajor/skills` that
   `create-verification-skill` or `maintain-verification-skill` produced is
   listed when it is vendored.
2. Add `verification_skills` to the `policy-gate` protected patterns (POL-01)
   so any edit, delete or rename of an existing verification skill blocks the
   GitHub Actions run for maintainer review, without blocking local `pre-commit`
   or requiring a separate skill-only PR when introducing a new gate.
3. Verify that the SKL-02 row and section 20.4 bullet in synced
   `docs/architecture/20-enforcement.md` match what the tool does; if they
   differ, update `github.com/bajor/unpolar-architecture` first and refresh via
   `tools/repo sync-architecture` (never edit `docs/architecture/` directly).

## Verification and evidence

On disposable branches, run GitHub Actions `policy-gate` (`POL-01`) and record the
result:

- edit, delete or rename an existing verification skill (alone or alongside a
  product file): `policy-gate` blocks the build until a maintainer unblocks it;
- add a new skill with its `verification_skills` pattern: `policy-gate` blocks
  for the protected `protected-paths.yaml` change, while local `pre-commit`
  accepts the commit without blocking mixed edits;
- rebase a branch that does not touch a skill or protected path: `policy-gate`
  passes without blocking.

## Stop conditions

Do not exempt a skill, a path or an author by an environment variable or a
flag. Do not weaken `POL-01` or edit an unrelated verification skill to bypass a
review block.

## Acceptance

- Any edit, delete or rename of a path matching `verification_skills` (alone or
  mixed with product files) blocks GitHub Actions via `POL-01` until a maintainer
  approves it, without blocking local `pre-commit` (`ADR-0064`).
- An unrelated branch without protected-path edits passes `policy-gate` cleanly.
- The skill list lives only in `tools/repo/protected-paths.yaml`; GEN-01 and
  the gate catalog report no second copy.
