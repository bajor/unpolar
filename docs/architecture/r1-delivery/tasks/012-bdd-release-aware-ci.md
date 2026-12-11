---
id: "012-bdd"
trail: B
repository: github.com/bajor/unpolar
depends_on: []
verifies: "012"
status: Merged
merged_into: "012"
---
# 012-bdd. Behavioral spec for 012: Release-aware CI planning

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `012` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `012`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
merged task [012](012-release-aware-ci.md) generates CI that agrees with
local validation, cannot silently omit a current check and pulls no future
export or training work into R1, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 012](012-release-aware-ci.md) and the sources its Read first lists

## Behavior checks

Every behavioral check carries `@task-012` and runs on a small fixture registry and
diff.

- **B1.** Given a fixture registry and diff, when `tools/repo gen-steps`
  runs, then each generated step's label names the gate IDs it runs, and
  every applicable stage-B gate has a step (GEN-01).
- **B2.** Given a committed `steps.yml` that differs from a fresh
  generation, when `make check-fast` runs, then GEN-01 fails naming the file.
- **B3.** Given `UNPOLAR_RELEASE` set to lower the protected
  `target_release`, when the checks run, then they fail naming the variable
  and the protected scope.
- **B4.** Given a release validation over a registry that lacks an R1
  module, when it runs, then it fails naming the missing R1 portion, although
  the missing module selects no work.
- **B5.** Given a module whose check selects no tests, when its generated job
  runs, then the job fails instead of passing empty.

## Architecture checks

- **A1.** Given the same fixture diff, when the closure is computed by
  `make impact` and by the generated pipeline, then both select the same
  modules.
- **A2.** Given the generated pipeline, when its steps are listed, then task
  P01's unconditional validation, `make check-fast-portable`, `make check-fast-swift`,
  the POL-01 and PKG-01 block, and task P15's evidence steps are present.
- **A3.** Given the R1 registry, when steps are generated, then no step runs
  an export, training or CloudKit sync case (REL-01).

## Seeded deviations

On disposable branches:

- Make GEN-01 skip `steps.yml` when it compares regenerated files: B2 fails.
- Let `UNPOLAR_RELEASE` lower the scope: B3 fails.
- Let a registry without an R1 module pass release validation: B4 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above. The official schema validation of the
changed pipeline and the real foundation build run on the GitHub Actions runner, so
the handoff records them instead of a scenario.
