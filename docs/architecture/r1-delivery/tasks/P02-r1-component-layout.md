---
id: "P02"
trail: P
repository: github.com/bajor/unpolar
depends_on: ["P01"]
status: Done
completed_at: 2026-12-11
completed_commit: "bd2cee29c9edb70cbbc7ba64def8033397583282"
completed_ref: "https://entire.com/gh/bajor/-/trails/21/changes/unpolar/2"
---
# P02. Lay out the R1 components and their owners

**[user requirement, 2026-11-18]** Lay out the R1 components according to the
architecture, so later tasks can give each one its own checks and changelog.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Layout](../../05-monorepo.md#53-layout)
- [Module registry](../../05-monorepo.md#54-module-registry)
- [Ownership and volatility](../../04-component-architecture.md#ownership-and-volatility)
- [R1 scope](../../25-roadmap.md#254-releases-after-bootstrap)

## Dependencies

- P01: the repository, `make check-fast` and the protected pipeline.

## Deliver

1. Create these component folders, each with a nested `AGENTS.md` that states
   its purpose, owned paths, allowed dependencies/layers, governing
   architecture sections, and local red lines, from the `agents/unpolar/`
   templates where one exists. Keep each nested `AGENTS.md` brief (**target
   10–15 lines, max ~25 lines**) — never copy-paste root `AGENTS.md` rules into
   component files. Add no source files, empty targets or success stubs.

   | Module ID | Path | Kind |
   |---|---|---|
   | `consent` | `features/consent/` | feature |
   | `filter-settings` | `features/filter-settings/` | feature |
   | `content-filtering` | `features/content-filtering/` (shared plugin host; bundled R1 plugins live in `github.com/bajor/unpolar-sites`, [ADR-0068](../../adr/0068-sites-repository-in-r1-and-github-releases.md)) | feature |
   | `model-management` | `features/model-management/` | feature |
   | `platform-apple` | `platform/apple/shared/` (disjoint shared Apple files) | platform |
   | `platform-apple-ios` | `platform/apple/ios/` (iPhone and iPad app and its extension) | platform |
   | `platform-apple-macos` | `platform/apple/macos/` (Mac app and its extension) | platform |
   | `platform-web-extension` | `platform/web-extension/` | platform |
   | `shared-contracts` | `shared/contracts/` | shared |
   | `perf` | `perf/` | perf |
   | `docs` | `docs/` (including read-only synced `docs/architecture/`) | docs |

2. Verify that synced `docs/architecture/05-monorepo.md` section 5.3 already
   records the `platform/apple/shared/`, `platform/apple/ios/`, and
   `platform/apple/macos/` split (if `architecture.lock.json` predates that
   section, bump the lock via `tools/repo sync-architecture`; never edit
   `docs/architecture/` directly). Later tasks give each app its own
   changelog, UX and visual verification and delivery pipeline, so each needs
   its own owned path.
3. There is no training, collection or sync module here: R1 is inference
   only ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md),
   [ADR-0058](../../adr/0058-premium-collection-and-training.md),
   [ADR-0063](../../adr/0063-icloud-syncs-only-collected-data.md), amended by
   [ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)),
   so `feedback-collection`, `device-sync` and local `training-export` stay
   deferred until R2 Free (and managed cloud Premium moves to R3+), and
   `local-training` lives in `github.com/bajor/unpolar-training` from R2. The one-time R1 iOS vocabulary trim
   (`pico-t`) and the decision engine live in `github.com/bajor/unpolar-inference`
   ([ADR-0037](../../adr/0037-inference-repository.md), card 071). Bundled R1
   site plugins (`x` and `instagram`,
   [ADR-0062](../../adr/0062-r1-bundles-x-and-instagram.md)) live in
   `github.com/bajor/unpolar-sites` (`036a`–`036g`, `045`) and arrive via immutable
   HTTPS releases from `github.com/bajor/unpolar-sites`
   ([ADR-0068](../../adr/0068-sites-repository-in-r1-and-github-releases.md)),
   never locally inside `features/content-filtering/`. `model-management`
   is laid out here so group I (task 072a) consumes an existing owned module.
4. Add `modules.yaml` with protected `target_tier: Free`, `target_release: R1`
   and one entry per folder above, with empty `depends_on` and `requirements`
   until code exists. `docs/architecture/` stays in the `docs` module;
   `tools/repo/` and the other root files stay in the `root` set of section 5.4.
5. Implement OWN-01 in `tools/repo` and run it in `make check-fast`. Task 008
   extends this registry with schema, release-scope and OSS-01 validation.

## Verification and evidence

Run `make check-fast` on the clean layout. Seed one file outside every module
and outside the `root` set, and one path claimed by two modules; both fail with
the file and rule ID. Record the `modules.yaml` diff and the check output.

## Stop conditions

Unclear ownership is not permission to add a generic shared folder. A component
the architecture does not name needs an architecture change first.

## Acceptance

- Every folder in the table exists with a concise `AGENTS.md` (no root
  `AGENTS.md` duplication), and `modules.yaml` lists exactly these modules
  with `target_tier: Free` and `target_release: R1`.
- OWN-01 fails on the two seeded cases, locally and in GitHub Actions, and passes on
  the clean layout.
- The platform folders contain no source code, and no folder holds training code.
