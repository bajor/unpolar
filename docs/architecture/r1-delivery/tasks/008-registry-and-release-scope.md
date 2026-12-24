---
id: "008"
trail: B
repository: github.com/bajor/unpolar
depends_on: ["P08", "P03d", "P03e", "026c"]
status: Done
completed_at: 2026-12-19
completed_commit: "ee9d839f7e9eb90caa97fb9444138294b40d0c10"
completed_ref: "https://entire.com/gh/bajor/-/trails/130/changes/unpolar/20"
---
# 008. Implement registry ownership and R1 scope

**[design choice]** Make the live registry describe real source, not future modules.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Registry](../../05-monorepo.md#54-module-registry)
- [Colocation](../../04-component-architecture.md#mechanical-colocation-enforcement)
- [OWN-01 and REL-01](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Sync `architecture.lock.json` to the approved `github.com/bajor/unpolar-architecture`
   commit from `026c` (`tools/repo sync-architecture`, keeping read-only
   `docs/architecture/` matching the lock under `GEN-01` per
   [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)),
   and extend task P02's `modules.yaml` and OWN-01 check. Keep protected
   `target_release: R1`, root-set ownership (including `architecture.lock.json`)
   and only existing module paths and languages. Do not copy the full-R2
   registry verbatim. Record product tier independently of release: in R1,
   `REL-01` must reject collection, capture sync, export, model import and
   training workflows (`ADR-0055`, `ADR-0063`); in R2 Free, opt-in collection,
   private iCloud capture sync, local self-export and compliant custom model
   import (`BYOM`) are admitted while `REL-01` continues to reject paid
   closed-source Premium workflows (`unpolar-premium`, managed cloud training,
   consented provider upload and billing) in every free build (`ADR-0058`
   amended by [ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).
2. Validate schema, stable IDs, unique ownership, path traversal, case aliases and
   symlink escapes. Include tools and documentation in the ownership policy.
3. Permit only implemented requirement portions and actual imports. Reject unknown
   IDs/dependencies, an R1 edge to `feedback-collection`, `training-export` or
   `device-sync`, any CloudKit dependency or iCloud entitlement
   ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md),
   [ADR-0058](../../adr/0058-premium-collection-and-training.md),
   [ADR-0063](../../adr/0063-icloud-syncs-only-collected-data.md)) and any
   training module (deferred to R2 `github.com/bajor/unpolar-training`,
   [ADR-0036](../../adr/0036-separate-training-repository.md); no training pin
   exists in R1).
4. Implement `tools/repo check-release` (`REL-01`), initial `make check-repo`
   (`CHG-01` and static `BDD-01` tag checks, extended by `016` with `TRACE-01`
   and `TINV-01`), wire `make check` to invoke `make check-repo` (so local
   Stage-`P` pushes never skip `CHG-01`/`TRACE-01`/`TINV-01`/`BDD-01`), and add
   `OSS-01`'s `tools/repo check-open-source`: require Apache-2.0 and reject
   private Premium repository/credential references in modules, locks and
   pipelines.

## Verification and evidence

Introduce the ownership/release checks through `make check-fast`. Use focused
fixtures for overlapping roots, unowned source, invalid paths and a forbidden
future dependency. Keep one passing minimal registry as a positive control.
Seed a wrong license and private repository reference; both fail OSS-01.
(Task `017` extends OSS-01 verification to task `018`'s app targets once both
paths join.)

## Stop conditions

Unclear ownership is not permission to add a generic shared directory. Missing
schema semantics return to task 001 rather than an allow-all fallback.

## Acceptance

Each tracked path has one owner and the registry cannot admit a later-release
dependency into the R1 product closure unnoticed.
