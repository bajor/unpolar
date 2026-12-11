---
id: "037-bdd"
trail: E
repository: github.com/bajor/unpolar
depends_on: []
verifies: "037"
status: Merged
merged_into: "037"
---
# 037-bdd. Behavioral spec for 037: Site catalog generation

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `037` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `037`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
merged task [037](037-site-catalog-generation.md) derives the catalog and the
manifest from one protected declaration, rejects unsafe drift, cannot make
an incomplete site active and holds no site's on or off choice, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 037](037-site-catalog-generation.md) and the sources its Read first
  lists
- [Site plugins](../../06-plugin-architecture.md#site-plugins)

## Behavior checks

Every behavioral check carries `@task-037`; B1 to B5 also carry `@REQ-SITE-CHOICE`.

- **B1.** Given the live `sites` entries, when `tools/repo gen-sites` runs,
  then the catalog lists exactly the sites those entries name, which before
  task 045a is none, and the manifest holds no host outside them.
- **B2.** Given a fixture `plugin.json` in the fixture configuration, when
  the generator runs, then the fixture catalog lists its `SiteId`, name,
  match patterns and declared reads, and the release catalog is unchanged.
- **B3.** Given in turn `<all_urls>`, an undeclared host, an orphan plugin
  directory, a duplicate site ID, an `entire://` or untagged `@unpolar/sites`
  pin, and a stale generated file, when `make check-fast` runs, then each fails
  naming the file and the rule (`SITE-01`, `PIN-01`, `GEN-01`).
- **B4.** Given a catalog that gains a fixture site, when the regenerated
  entry is read, then it declares scope only and carries no activation
  state or default, because `filter-settings` alone owns the site choice.
- **B5.** Given the generated manifest, when its content scripts are read,
  then none matches every site and none loads code from outside the bundle.

## Architecture checks

- **A1.** Given the extension and app sources at the commit under test, when
  they are scanned for match patterns and site IDs, then each one they use
  comes from the generated catalog derived from the pinned `@unpolar/sites`
  package (`github.com/bajor/unpolar-sites`).
- **A2.** Given a change that updates `@unpolar/sites` in `package.json` /
  `pnpm-lock.yaml` or adds a host to a `sites` entry, when the protected-path
  policy check runs on it, then the build waits for a maintainer (`POL-01`,
  `PKG-01`).
- **A3.** Given the release configuration, when its manifest and resources
  are inspected, then they hold no fixture host, fixture catalog or test
  route of task 020a (REL-01).

## Seeded deviations

On disposable branches:

- Hand-write a host in the popup source: A1 fails.
- Skip the stale-output comparison: B3 fails.
- Generate the fixture catalog into the release configuration: A3 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above.
