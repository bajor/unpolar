---
id: "013-bdd"
trail: B
repository: github.com/bajor/unpolar
depends_on: []
verifies: "013"
status: Merged
merged_into: "013"
---
# 013-bdd. Behavioral spec for 013: Protected paths and merge safeguards

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `013` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `013`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
merged task [013](013-protected-paths-and-merge-gates.md) classifies every
protected path and lock file from one policy file, so the implementation
agent cannot approve or bypass a protected change, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 013](013-protected-paths-and-merge-gates.md) and the sources its
  Read first lists

## Behavior checks

Every behavioral check carries `@task-013` and runs the protected-path policy check
on a fixture diff.

- **B1.** Given one changed file under each pattern of
  `tools/repo/protected-paths.yaml`, when the policy check runs, then each is
  reported as protected with its pattern (POL-01).
- **B2.** Given a change to each of `Package.resolved`, `pnpm-lock.yaml`,
  `uv.lock` and `skills.lock.json`, when the policy check runs, then each is
  reported, so the build waits for a maintainer (PKG-01).
- **B3.** Given a change to `target_release` or to a module's
  `requirements` in `modules.yaml`, when the policy check runs, then it
  reports the field.
- **B4.** Given a change that touches no protected path, when the policy
  check runs, then it reports nothing, and the build needs no maintainer.

## Architecture checks

- **A1.** Given a fixture policy file with one added pattern, when the
  policy check runs on a diff under it, then the file is reported with no
  change to the pipeline, because the step reads only
  `tools/repo/protected-paths.yaml`.
- **A2.** Given each path of
  [section 20.4](../../20-enforcement.md#204-protected-paths) that exists at
  the commit under test, when it is looked up in the policy file, then a
  pattern there matches it.

## Seeded deviations

On disposable branches:

- Remove `uv.lock` from the patterns: B2 fails.
- Stop protecting the `target_release` field: B3 fails.
- Hard-code the patterns in the pipeline step: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B4, A1, A2 and the deviations above. The host behavior has no repository
observation point: that a blocked build waits for a maintainer, that the
agent cannot unblock it, and what
`entire trail merge --dry-run --json` reports for failed, blocked and
missing checks are recorded in the handoff from observed runs.
