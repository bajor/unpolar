---
type: ADR
status: Accepted
amends: "0019, 0028, 0038, 0052, 0055, 0062, 0064 and 0067 (restore et/unpolar/unpolar-sites from R1 start for x and instagram only; publish immutable HTTPS releases on github.com/bajor/unpolar-site-releases)"
---
# ADR-0068: Sites repository in R1 for X and Instagram with GitHub Releases

## Context

[ADR-0064](0064-architecture-review-hardening.md) decision 16 folded the
bundled R1 site plugins (`x` and `instagram`) into `et/unpolar/unpolar` under
`features/content-filtering/sites/` and deferred `et/unpolar/unpolar-sites` to
R2+. On 2026-12-10 UTC the owner decided that site plugins should stay split from
the very beginning of R1 in their own repository `et/unpolar/unpolar-sites`
rather than living inside `et/unpolar/unpolar`, while keeping the R1 product
scope strictly limited to X and Instagram (`ADR-0062`) and publishing releases
on GitHub (`github.com/bajor/unpolar-site-releases`, matching how
`unpolar-inference` publishes immutable release assets on
`github.com/bajor/unpolar-inference-releases` under
[ADR-0067](0067-live-architecture-orchestrator-and-pre-r1-hardening.md)).

## Decision

**[user requirement, 2026-12-10 UTC; design choice where marked]**

1. **Separate `et/unpolar/unpolar-sites` from R1 day one.**
   - All bundled R1 site plugin code, `SitePlugin` contract definitions,
     `plugin.json` manifests, and synthetic DOM fixtures live exclusively in
     `et/unpolar/unpolar-sites` (`ADR-0038`).
   - `et/unpolar/unpolar` holds the shared `content-filtering` host, the
     generated `shared/contracts/sites/catalog.json`, and extension manifest
     entries (`GEN-01`), and **never** holds a local
     `features/content-filtering/sites/` plugin directory.
   - This reverses only the `unpolar-sites` folding sub-clause of
     [ADR-0064](0064-architecture-review-hardening.md) decision 16; every
     other hardening decision from `ADR-0064`, `ADR-0065`, `ADR-0066`, and
     `ADR-0067` remains in force.

2. **Strict R1 scope inside `et/unpolar/unpolar-sites` [design choice].**
   - **In R1:** `packages/contract/` (`@unpolar/sites-contract`, versioned
     `packages/contract/VERSION` exporting `SitePlugin` plus `EmptyText` /
     `Degraded`), `plugins/x/` (`x.com`, `twitter.com -> x.com` canonical domain
     alias, `mobile.x.com`, `www.x.com`), `plugins/instagram/` (Home feed and
     single-post permalinks, `EmptyText` vs `Degraded`, excluding Explore/Profile
     grids), EN+PL synthetic DOM fixtures (`1200`-char / `2400`-byte
     `BUDGET-04` bounds, no-author extraction fixtures), strict TypeScript /
     ESLint (`LINT-01`) / Vitest (`BDD-01`) / `fast-check` tooling, Buildkite
     CI/CD (`linux-small`, `bajor/buildkite-pipelines#v1.6.0`), pre-push and
     advisory verification skills (`036b`, `036d`, `036e`, `036f`), and the
     green-`main` release pipeline (`036g`).
   - **Deferred to R2+ (`ADR-0055`, `ADR-0058`, `ADR-0062`):** the imported
     site-document schema, validator, conformance fixtures (`SITE-02`,
     `REQ-IMPORTED-SITES`, cards `080`–`082a`), site-document engine,
     `documents/` folder, `plugins/youtube`, minus/collection controls, and
     `optional_host_permissions`.

3. **Immutable HTTPS GitHub Releases on `github.com/bajor/unpolar-site-releases`
   [user requirement + design choice].**
   - Every green `main` merge in `et/unpolar/unpolar-sites` touching shipped
     paths (`packages/contract/**`, `plugins/**`, `package.json`,
     `pnpm-lock.yaml`, `pnpm-workspace.yaml`, `tsconfig*.json`) computes an
     immutable `vMAJOR.MINOR.0` tag (`MAJOR` rises iff
     `packages/contract/VERSION` rose; `MINOR` otherwise; docs-only merges tag
     nothing), builds deterministic `unpolar-sites-v<MAJOR>.<MINOR>.0.tgz`
     (`pnpm pack`, zero `devDependencies`/fixtures), `SHA256SUMS`, and
     `release.json` (`tag`, `commit_sha`, `contract_version`, `plugins` with
     `plugin.json` SHA-256 digests, `tarball_sha256`, `tarball_sri_sha512`, and
     `req_tags` for offline `TRACE-01` without `entire://` auth), tags
     `et/unpolar/unpolar-sites` `main`, fast-forward mirrors `main` + tag
     read-only to `github.com/bajor/unpolar-site-releases`, and publishes the
     immutable GitHub Release (`REL-02`).
   - `et/unpolar/unpolar` pins the exact immutable HTTPS tarball URL and SRI
     hash in `package.json` and `pnpm-lock.yaml` (zero `entire://` auth in CI,
     `OSS-01`). `tools/repo check-pins` (`PIN-01`, introduced in `037` and
     extended for `DecisionKit` in `072a`) verifies the URL, digests, and
     `main` tag on `github.com/bajor/unpolar-site-releases`, while
     `tools/repo gen-sites` reads `plugin.json` from the installed pinned
     `@unpolar/sites` package (`GEN-01`).

4. **Maintainer-gated sites pin bumps [design choice].**
   - Reaffirming [ADR-0052](0052-engine-releases-flow-into-the-app.md), moving
     the `@unpolar/sites` pin in `package.json` / `pnpm-lock.yaml` remains
     blocked for a maintainer under `POL-01` / `PKG-01` (`policy-gate`),
     because plugin changes can alter `shared/contracts/sites/catalog.json` and
     the extension manifest's host permissions.

5. **Verification skills and `PERF-12` parity [design choice].**
   - `et/unpolar/unpolar-sites` ships vendored generic skills pinned in
     `skills.lock.json` (`036a` + `036f`), advisory/nightly
     `architecture-diagram` (`036b`, `DIAG-01`), pre-push
     `verify-performance-sync` (`036d`, `--branch-safe` on feature branches and
     strict `all` on `main`, tracking `source_commits["unpolar-sites"]` in
     `unpolar-performance/data/meta.json`), and pre-push
     `verify-sites-contract` (`036e`, parity with `P03e` and `066k`).
   - `unpolar-sites` writes no `PERF-12` device performance reports or
     `HIST-01` history; plugin runtime and bundle-size caps (`PERF-04`,
     `PERF-06`) are measured in `et/unpolar/unpolar` (`P01a`, `P03c`).

## Consequences

- `et/unpolar/unpolar-sites` (`036a`, `036b`, `036d`, `036e`, `036f`, `036g`,
  `045`) and `github.com/bajor/unpolar-site-releases` become active R1 delivery
  surfaces immediately after `P00b`.
- `et/unpolar/unpolar` (`037`, `045a`, `063`, `P02`, `P03e`, `P16`) drops all
  `features/content-filtering/sites/` references and consumes `@unpolar/sites`
  exclusively over immutable HTTPS GitHub Releases.
- Imported site documents (`080`–`082a`, `SITE-02`, `REQ-IMPORTED-SITES`),
  `documents/`, and YouTube remain deferred to R2+.
