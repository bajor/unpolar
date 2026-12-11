---
id: "P02-bdd"
trail: P
repository: github.com/bajor/unpolar
depends_on: []
verifies: "P02"
status: Merged
merged_into: "P02"
---
# P02-bdd. Behavioral spec for P02: R1 component layout and owners

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `P02` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `P02`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that
[P02](P02-r1-component-layout.md) laid out the R1 components so
that every tracked file has exactly one owner, and that no module the
architecture keeps out of this repository exists, under the
[inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task P02](P02-r1-component-layout.md) and the sources its Read first
  lists

## Execution order

Runs directly with `P02` in `github.com/bajor/unpolar` ([order](../bdd-follow-ups.md#order-and-execution)).

## Behavior checks

Every behavioral check carries `@task-P02`.

- **B1.** Given each module of task P02's table, when its path is listed,
  then the folder exists with a nested `AGENTS.md`, and `modules.yaml` lists
  the module under `target_release: R1`.
- **B2.** Given a file outside every module and outside the `root` set, when
  `make check-fast` runs, then OWN-01 fails naming the file and the rule.
- **B3.** Given a fixture registry in which two modules claim one path, when
  OWN-01 runs, then it fails naming the path, both modules and the rule.
- **B4.** Given the current tree, when OWN-01 runs, then it passes.
- **B5.** Given a fixture diff that changes `target_release` in
  `modules.yaml`, when the protected-path policy check runs on it, then it
  reports the field as protected.

## Architecture checks

- **A1.** Given `modules.yaml`, when its modules are listed, then it includes
  R1 `content-filtering` (plugin host only; zero local site plugin code,
  because `x` and `instagram` live in `github.com/bajor/unpolar-sites` and arrive via
  `github.com/bajor/unpolar-sites`) and `model-management` under
  `target_release: R1`, and excludes `training`, `training-export`,
  `feedback-collection`, `device-sync`, and `decision-runtime` (lives in
  `github.com/bajor/unpolar-inference`) (`REL-01`,
  [ADR-0036](../../adr/0036-separate-training-repository.md),
  [ADR-0037](../../adr/0037-inference-repository.md),
  [ADR-0064](../../adr/0064-architecture-review-hardening.md),
  [ADR-0068](../../adr/0068-sites-repository-in-r1-and-github-releases.md)).
- **A2.** Given `tools/repo/`, the `Makefile` and the root lock files, when
  OWN-01 classifies them, then each belongs to the `root` set and to no
  module.
- **A3.** Given section 5.3 and `modules.yaml`, when Apple module paths are
  checked, then `platform/apple/shared/`, `platform/apple/ios/`, and
  `platform/apple/macos/` are strictly disjoint owned paths (`OWN-01`).

## Seeded deviations

On disposable branches:

- Let OWN-01 accept a path that two modules claim: B3 fails.
- Count an unowned file as part of the `root` set: B2 fails.
- Add a training module entry to `modules.yaml`: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above.
