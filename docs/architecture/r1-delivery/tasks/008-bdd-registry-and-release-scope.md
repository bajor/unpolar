---
id: "008-bdd"
trail: B
repository: github.com/bajor/unpolar
depends_on: []
verifies: "008"
status: Merged
merged_into: "008"
---
# 008-bdd. Behavioral spec for 008: Registry and R1 scope

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `008` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `008`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
merged task [008](008-registry-and-release-scope.md) gives each tracked path
one owner and lets no later-release dependency into the R1 closure
unnoticed, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 008](008-registry-and-release-scope.md) and the sources its Read
  first lists

## Behavior checks

Every behavioral check carries `@task-008`; B5 also carries `@REQ-OPEN-SOURCE`. B1
to B4 and B6 run the registry checks of `make check-fast` on small fixture
registries.

- **B1.** Given a registry whose module paths overlap, and another with a
  source file no module owns, when OWN-01 runs, then each fails naming the
  file and the modules or the missing owner.
- **B2.** Given a path that leaves the repository, a path that differs from
  another only by case, and a symlink that escapes its module, when the
  registry check runs, then each fails naming the path and the rule.
- **B3.** Given an R1 module that depends on `training-export`, and a
  registry that declares a training module, when the registry check runs,
  then each fails naming the forbidden entry, and the same R1 module
  depending on `device-sync` (deferred to Free R2) also fails (REL-01,
  [ADR-0063](../../adr/0063-icloud-syncs-only-collected-data.md),
  [ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).
- **B4.** Given an unknown requirement ID, and a dependency on a module ID
  that does not exist, when the registry check runs, then each fails naming
  the ID.
- **B5.** Given a fixture with a license other than Apache-2.0, and another
  with a private Premium repository reference in a lock file, when
  `tools/repo check-open-source` runs, then OSS-01 fails naming the file; on
  the repository itself at this stage, it passes (task `017` extends this to
  `018`'s app targets).
- **B6.** Given the minimal valid registry, when the registry check runs,
  then it passes.

## Architecture checks

- **A1.** Given the registry, when its modules' `requirements` are compared
  with the portions the release matrix assigns to the training repository,
  then no module here lists one of them.
- **A2.** Given a diff that lowers `target_release` or edits a module's
  `requirements`, when the protected-path policy check runs on it, then it
  reports the field, so the build waits for a maintainer (POL-01).
- **A3.** Given a file under `tools/repo/` and one under `docs/architecture/`,
  when OWN-01 runs, then the first belongs to the `root` set and the second
  to the `docs` module.

## Seeded deviations

On disposable branches:

- Treat a case alias as a distinct path: B2 fails.
- Allow an R1 edge to `training-export`: B3 fails.
- Allow an R1 edge to `device-sync`: B3 fails.
- Accept a license other than Apache-2.0: B5 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1 to A3 and the deviations above.
