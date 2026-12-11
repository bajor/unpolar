---
id: "045a-bdd"
trail: F
repository: github.com/bajor/unpolar
depends_on: []
verifies: "045a"
status: Merged
merged_into: "045a"
---
# 045a-bdd. Behavioral spec for 045a: Bundle X and Instagram

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `045a` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `045a`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-12-08 UTC]** Verify with behavioral tests that
[045a](045a-bundle-x-plugin.md) bundles both plugins from the pinned
`github.com/bajor/unpolar-sites` release (`@unpolar/sites` in
`package.json` / `pnpm-lock.yaml`) and their protected `sites` entries in
`modules.yaml`, starts both on by default, reading nothing until Safari allows
each site, and reports broken extraction as `Degraded` separately from
`EmptyText`, under the [inline test protocol](../bdd-follow-ups.md). Journeys run
in Safari on task 020a's isolated fixture route.

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 045a](045a-bundle-x-plugin.md) and the sources its Read first lists

## Behavior checks

Run B1 to B6 for each of X and Instagram; `site` below is that site.
Every behavioral check carries `@task-045a`; B1 to B3, B5 and B6 also carry
`@REQ-SITE-CHOICE`. (For pre-inference B3/B4 tests on the `020a` test route, the
test bridge injects fixture `ModelReadiness = .ready` and `hasActiveFilter = true`,
excluded from Release by `SITE-01`/`REL-01`.)

- **B1.** Given a fresh profile, and an existing profile with no stored
  choice for the site, when the popup and app site settings open, then both
  list the site with its switch on.
- **B2.** Given the site off, when its synthetic fixture page loads and
  the user scrolls, then the extension reads no post text and adds no
  control to the page.
- **B3.** Given the site on and a fixture page whose post markup the
  plugin cannot read, when the page loads, then the popup shows the site
  as `Degraded`.
- **B4.** Given the site on and a supported fixture page, when the page
  loads, then the popup shows the site as `On`, not `Degraded`.
- **B5.** Given a fresh profile with the agreement accepted, while Safari
  does not allow unpolar on the site's fixture host, when a fixture page loads,
  then the popup shows the site as `NeedsSafariAccess` with its switch on, and no
  post text is read.

- **B6.** Given a stored off for the site, when a catalog update lands via a
  bumped `@unpolar/sites` pin, then the site remains off in both the popup and
  the app and reads no text.

## Architecture checks

- **A1.** Given the regenerated manifest, when SITE-01 runs, then it holds no
  `<all_urls>`, no `optional_host_permissions`, and no host outside the site
  catalog.
- **A2.** Given a `sites` entry naming a missing plugin in the pinned
  `@unpolar/sites` package, when `make check-fast` runs, then `SITE-01` fails
  naming the entry.
- **A3.** Given the commit under test, when GEN-01 regenerates the site catalog
  and the manifest's content-script entries, then they equal the committed
  files, and both plugins' entries come from the pinned `@unpolar/sites`
  package's `plugin.json` files alone (with zero local
  `features/content-filtering/sites/` directory).
- **A4.** Given the change's diff, when GitHub Actions `policy-gate` runs on it,
  then `package.json` / `pnpm-lock.yaml` (`@unpolar/sites` pin) and the
  `modules.yaml` `sites` field are reported protected (`POL-01`), so the build
  waits for a maintainer.

## Seeded deviations

On disposable branches:

- Default either site off despite no stored choice: B1 fails.
- Replace an explicit off with on during an update: B6 fails.
- Report `On` while the plugin finds no post on supported markup: B3 fails.
- Turn either site off when Safari does not allow its host: B5 fails.
- Add a host or `optional_host_permissions` to the manifest by hand: A1 fails.
- Drop `SITE-01`'s check that the pinned `@unpolar/sites` package contains each
  `sites` entry's plugin: A2 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1 to A4 and the deviations above.
