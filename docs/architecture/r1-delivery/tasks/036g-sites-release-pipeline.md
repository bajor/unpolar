---
id: "036g"
trail: E
repository: github.com/bajor/unpolar-sites
depends_on: ["036d", "036e", "036f"]
owner_gate: false
owner_approved_at: 2026-12-27
status: Done
completed_at: 2026-12-27
completed_commit: "45cbc5d7eb556f43cc59ef44a7bd3834319fc88e"
completed_ref: "https://entire.com/gh/bajor/-/trails/236/changes/unpolar-sites/7"
---
# 036g. Publish immutable @unpolar/sites GitHub releases from every green main

**[user requirement + design choice, 2026-12-10 UTC; owner approved 2026-12-27 UTC, [ADR-0038](../../adr/0038-site-plugins-repository.md), [ADR-0068](../../adr/0068-sites-repository-in-r1-and-github-releases.md)]**
Every green merge to `main` in `github.com/bajor/unpolar-sites` that changes a shipped
path publishes an immutable release tarball, checksum manifest, and `release.json`
to `github.com/bajor/unpolar-sites` (`REL-02`), so `github.com/bajor/unpolar`
pins `@unpolar/sites` over public HTTPS without `entire://` credentials in CI
(`OSS-01`).

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0038](../../adr/0038-site-plugins-repository.md),
  [ADR-0052](../../adr/0052-engine-releases-flow-into-the-app.md), and
  [ADR-0068](../../adr/0068-sites-repository-in-r1-and-github-releases.md)
- [The sites repository](../../20-enforcement.md#209-the-sites-repository) and
  [REL-02](../../20-enforcement.md#203-gate-catalog)
- [Sites GitHub Actions workflow spec](../../specs/sites-ci.example.yml)

## Deliver

1. Add the `release-publish` job (`if: github.event_name == 'push' && github.ref == 'refs/heads/main'`,
   `needs: [ci-gate]`, `permissions: contents: write`) in
   `github.com/bajor/unpolar-sites`'s `.github/workflows/ci.yml` on
   `ubuntu-latest` using native `GITHUB_TOKEN` (zero external mirror or
   cross-repo PAT needed per [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)):
   - On a docs-only merge to `main` (no change to shipped paths
     `packages/contract/**`, `plugins/**`, `package.json`, `pnpm-lock.yaml`,
     `pnpm-workspace.yaml`, `tsconfig*.json`), exit `0` without creating a tag
     or release.
   - When a shipped path changed, compute the next immutable tag `vMAJOR.MINOR.0`
     (`MAJOR` rises iff `packages/contract/VERSION` rose since the previous
     release; `MINOR` rises otherwise; refuse moved, deleted, or reused tags).
   - Build a deterministic tarball `unpolar-sites-v<MAJOR>.<MINOR>.0.tgz` via
     `pnpm pack` (excluding `devDependencies` and synthetic DOM test fixtures,
     while keeping `packages/contract`, built plugin bundles, and each plugin's
     `plugin.json` plus `LICENSE`/`NOTICE`), compute `SHA256SUMS`, and generate
     `release.json` containing `tag`, `commit_sha`, `contract_version`, `plugins`
     (with each `plugin.json` SHA-256 digest), `tarball_sha256`,
     `tarball_sri_sha512`, and `req_tags` (all `REQ-*` tags extracted from
     `unpolar-sites` tests so `github.com/bajor/unpolar`'s `TRACE-01` validates
     offline without auth).
   - Tag `v<MAJOR>.<MINOR>.0` directly on the green `main` commit in
     `github.com/bajor/unpolar-sites` and create the immutable native GitHub
     Release uploading `unpolar-sites-v<MAJOR>.<MINOR>.0.tgz`, `SHA256SUMS`, and
     `release.json`.
2. Add `REL-02` enforcement to `make check` / `tools/sites check-contract-version`:
   fail an unbumped `packages/contract/VERSION` on a contract diff, a MINOR tag
   whose `contract/VERSION` changed, a tag on a commit outside `main`, or a
   moved/reused `vMAJOR.MINOR.0` tag.
3. Publish the initial contract-only release `v1.0.0` (exporting `SitePlugin`
   without plugins yet) to `github.com/bajor/unpolar-sites` and qualify
   that `pnpm install --frozen-lockfile` resolves the exact HTTPS tarball URL
   and SRI hash in a clean environment with zero `entire://` credentials (`OSS-01`).

## Inline behavioral checks (`@task-036g`)

Implement directly inside `036g`'s PR using Vitest / shell fixtures (no
external Gherkin runner):

- **B1.** Given a green merge to `main` touching only `docs/` or `README.md`,
  when `release-publish` runs, then it exits `0` and creates no tag or release.
- **B2.** Given a green merge changing `packages/contract/VERSION`, when version
  resolution runs, then it selects `v(MAJOR+1).0.0` and rejects tagging as
  `MINOR` (`REL-02`).
- **B3.** Given a green merge changing a plugin implementation without changing
  `packages/contract/VERSION`, when version resolution runs, then it selects
  `vMAJOR.(MINOR+1).0`.
- **B4.** Given the same tagged commit packed twice, when `tarball_sha256` and
  `release.json` (including `req_tags`) are compared, then both are
  byte-identical and exclude `devDependencies` / test fixtures.
- **B5.** Given the published `v1.0.0` URL on `github.com/bajor/unpolar-sites`,
  when `pnpm install --frozen-lockfile` runs in a clean environment without
  Entire credentials, then installation succeeds and integrity matches `SHA256SUMS`.

## Architecture checks

- **A1.** Given `release-publish` pipeline scripts and `release.json`, when
  scanned for consumer names (`unpolar`, `unpolar-inference`, `unpolar-post-training`, legacy `unpolar-training`),
  then zero consumer references appear (`ADR-0038`, `ADR-0052`).
- **A2.** Given a pre-existing `vMAJOR.MINOR.0` tag on `github.com/bajor/unpolar-sites`
  or a tag outside `main`, when `REL-02` runs, then it fails refusing overwrite
  or reuse.

## Seeded deviations

On disposable branches:

- Pack test fixtures or omit `req_tags` from `release.json`: B4 fails.
- Skip `packages/contract/VERSION` check on a contract diff: B2 fails.
- Allow overwriting an existing release tag: A2 fails.

## Stop conditions

Never release from a branch or a red build, never move/delete/reuse a tag, and
never name a consumer repository inside `unpolar-sites`.

## Acceptance

- `v1.0.0` is published on `github.com/bajor/unpolar-sites` with
  `unpolar-sites-v1.0.0.tgz`, `SHA256SUMS`, and `release.json`, verified
  installable via headless `pnpm` without `entire://` auth, and `REL-02` enforces
  immutable tagging on `main`.
