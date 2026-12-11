---
id: "P03a-bdd"
trail: P
repository: github.com/bajor/unpolar
depends_on: []
verifies: "P03a"
status: Merged
merged_into: "P03a"
---
# P03a-bdd. Behavioral spec for P03a: Protect verification skills via `POL-01`

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `P03a` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `P03a`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC; amended 2026-12-09 by ADR-0064]** Verify with
behavioral tests that [P03a](P03a-verification-skill-immutability.md) protects
verification skills via GitHub Actions `POL-01` maintainer approval (`policy-gate`)
over `verification_skills` and `skills.lock.json` without blocking local
`pre-commit`, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task P03a](P03a-verification-skill-immutability.md) and the sources its
  Read first lists

## Execution order

Runs directly with `P03a` in `github.com/bajor/unpolar` ([order](../bdd-follow-ups.md#order-and-execution)).

## Behavior checks

Every behavioral check carries `@task-P03a`.

- **B1.** Given a branch that edits one line of an existing verification
  skill together with a product file, when GitHub Actions `policy-gate` runs, then
  `POL-01` blocks the build for maintainer approval while local `pre-commit`
  accepts the commit (`ADR-0064`).
- **B2.** Given a skill deletion or rename (alone or alongside a product file),
  when `policy-gate` runs, then `POL-01` blocks the build for maintainer
  approval.
- **B3.** Given a skill edit together with its `skills.lock.json` entry,
  when `SKL-01` and `policy-gate` run, then `SKL-01` passes and `POL-01`
  reports the protected-path change for maintainer review.
- **B4.** Given a branch adding a new skill alongside its pattern in
  `tools/repo/protected-paths.yaml`, when `policy-gate` runs, then it blocks
  once for the protected-path change without forcing a separate skill-only PR.
- **B5.** Given an unrelated branch without edits matching `verification_skills`
  or protected paths, when `policy-gate` runs, then it passes without blocking.

## Architecture checks

- **A1.** Given the hook, pipeline and `tools/repo` files, when they are
  searched for verification-skill path patterns, then `verification_skills`
  in `tools/repo/protected-paths.yaml` is the only list, and GEN-01 reports
  no second copy.
- **A2.** Given the verification skills created in R1 (`simplicity-and-reuse`,
  `changelog-entry`, `scenario-coverage`, `perf-check`, per-app UX/visual
  skills, `architecture-diagram`, `perf-report`), when `verification_skills`
  is read as those tasks land, then each path matches a listed pattern.

## Seeded deviations

On disposable fixture runs:

- Omit `verification_skills` from `policy-gate` matching: B1 and B2 fail.
- Block mixed skill edits in local `pre-commit`: B1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1, A2 and the deviations above.
