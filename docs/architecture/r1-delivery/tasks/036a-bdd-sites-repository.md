---
id: "036a-bdd"
trail: E
repository: github.com/bajor/unpolar-sites
depends_on: []
verifies: "036a"
status: Merged
merged_into: "036a"
---
# 036a-bdd. Behavioral spec for 036a: Sites repository, SitePlugin contract, and plugin.json schema

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `036a` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16) and [ADR-0068](../../adr/0068-sites-repository-in-r1-and-github-releases.md). Implement the `B*`/`A*` behavioral tests directly inside card `036a`'s PR using Vitest (`@task-036a`) rather than a separate blocking PR.

**[user requirement, 2026-11-29 UTC; amended 2026-12-09–10 by ADR-0064 and ADR-0068]**
Verify with native Vitest tests that [036a](036a-sites-repository.md) establishes
`github.com/bajor/unpolar-sites` with a versioned `SitePlugin` contract (DOM
extraction + `EmptyText`/`Degraded` + canonical domain aliases, zero
messaging/storage/presentation capabilities), `plugin.json` schema checks, and
GitHub Actions stage-`S` enforcement, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 036a](036a-sites-repository.md) and the sources its Read first lists

## Behavior checks

Every behavioral check carries `@task-036a`; B1 and B2 also carry `@REQ-SITE-CHOICE`.

- **B1.** Given a `plugin.json` that declares `<all_urls>`, and another that
  declares a wildcard host, when the `make check-fast` validator runs, then
  each fails naming the file and the field (`SITE-01`).
- **B2.** Given a `plugin.json` with a `SiteId`, a name, literal `https`
  match patterns, `canonicalDomainAliases` (e.g., `{"twitter.com": "x.com"}`
  between distinct `RegistrableDomain`s), and its declared reads, when the
  validator runs, then it passes (`SITE-01`).
- **B3.** Given a fixture plugin that imports a messaging, storage, network, or
  presentation API, when `PURE-01` / `DEP-01` runs, then `make check-fast`
  fails naming the import.
- **B4.** Given a consumer of the `SitePlugin` contract (`@unpolar/sites-contract`),
  when it is type checked (`tsc --strict`), then it exposes page matching, item
  discovery, bounded text-source extraction (`EmptyText` vs `Degraded`), identity
  and revision, snapshot hook and presentation anchors and nothing else, and the
  contract names its `VERSION`.
- **B5.** Given an inline lint suppression (`eslint-disable`) and a 1,001-line
  file in `github.com/bajor/unpolar-sites`, when `make check-fast` runs, then
  `LINT-01` and `SIZE-01` fail naming each file (while docstrings stay accepted).

## Architecture checks

- **A1.** Given `.github/workflows/ci.yml` and `tools/sites/protected-paths.yaml`,
  when checked by `POL-01` and `SKL-02`, then `packages/contract/**`,
  `plugins/**/plugin.json`, `package.json`, `pnpm-lock.yaml`, `skills.lock.json`,
  and `.agents/skills/**` are protected under `POL-01`.
- **A2.** Given a violation of `SITE-01`, `PURE-01`, `LINT-01`, `SIZE-01`, or
  `HYG-01` in `github.com/bajor/unpolar-sites`, when `make check-fast` runs locally
  and in GitHub Actions (`ubuntu-latest`), then both fail naming the rule and file.
- **A3.** Given `github.com/bajor/unpolar-sites`'s `LICENSE`, `licenses.yaml`, and
  `package.json` / `pnpm-lock.yaml`, when `OSS-01` and `LIC-01` run, then
  `LICENSE` is Apache-2.0 and there are zero consumer repository or private
  Premium dependencies.

## Seeded deviations

On disposable branches:

- Accept a wildcard host in the `plugin.json` check: B1 fails.
- Export a messaging helper from `@unpolar/sites-contract`: B4 fails.
- Omit `plugins/**/plugin.json` from protected paths: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above.
