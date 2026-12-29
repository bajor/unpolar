---
id: "037"
trail: E
repository: github.com/bajor/unpolar
depends_on: ["036g", "020a"]
status: Done
completed_at: 2026-12-27
completed_commit: "8be7800c95ca0d6406c9a6f7fdb70c1d889fe09c"
completed_ref: "https://entire.com/gh/bajor/-/trails/247/changes/unpolar/46"
---
# 037. Implement the site catalog and manifest generator

**[design choice]** One registry entry owns each implemented site's declared scope.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Site plugins](../../06-plugin-architecture.md#site-plugins)
- [Registry fields](../../05-monorepo.md#54-module-registry)
- [GEN-01 and SITE-01](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Pin the initial `@unpolar/sites` release (`v1.0.0`, contract-only release
   published in `036g`) in `package.json` and `pnpm-lock.yaml` via its immutable
   HTTPS tarball URL on `github.com/bajor/unpolar-sites` and SRI hash
   (zero `entire://` credentials in CI, `OSS-01`, `ADR-0068`). Introduce
   `tools/repo check-pins` (`PIN-01`, later extended for `DecisionKit` in `072a`)
   validating that `package.json` and `pnpm-lock.yaml` pin an immutable
   `vMAJOR.MINOR.0` release on `github.com/bajor/unpolar-sites` matching
   `SHA256SUMS` / `release.json` and a tag on `unpolar-sites` `main` (failing on
   `entire://`, branch URLs, `file:`, or mismatched hashes).
2. Bundle the pinned Public Suffix List snapshot (`public_suffix_list.dat`,
   recorded in `licenses.yaml` under `LIC-01`) and implement `tools/repo gen-sites`
   from live `sites` entries in `modules.yaml` and each listed plugin's
   `plugin.json` inside the installed `@unpolar/sites` package (never from a
   local `features/content-filtering/sites/` directory) into
   `shared/contracts/sites/catalog.json` ([example](../../specs/site-catalog.example.json), recording each pattern's
   canonical `RegistrableDomain` from the bundled PSL snapshot and applying
   `canonicalDomainAliases` such as `{"twitter.com": "x.com"}`) and the
   Manifest V3 extension manifest (`"manifest_version": 3`,
   `"permissions": ["nativeMessaging", "storage", "tabs"]`,
   `"background": { "scripts": ["background.js"], "persistent": false }`,
   rejecting any `optional_host_permissions` in R1,
   [ADR-0064](../../adr/0064-architecture-review-hardening.md)). Qualify the
   generator with a fixture `plugin.json`; the live catalog stays empty until
   task 045a bumps the `@unpolar/sites` pin and bundles `x` and `instagram`
   ([ADR-0062](../../adr/0062-r1-bundles-x-and-instagram.md)).
3. Validate host patterns, site IDs, plugin ownership and the declared read fields.
   Do not keep separate manually maintained host/site lists in popup or app code.
4. Keep the no-implemented-site state explicit during development. Do not add
   placeholder live hosts or advertise an unfinished plugin as working.
   Preserve task 020a's isolated fixture route: fixture manifests/catalogs are
   test inputs, never additional production hosts or release resources. Qualify
   the generator against both configurations without duplicating production lists.

## Verification and evidence

Seed `<all_urls>`, an undeclared host, orphan directory, duplicate ID,
an `entire://` or untagged `@unpolar/sites` pin (`PIN-01`), and stale
generated output. The maintained fast check must reject each. Verify that a
catalog addition defaults on when no choice is stored and preserves any
stored off (SITE-01). Safari access still gates reading.

## Stop conditions

Adding hosts widens reading scope and needs protected-path review. Do not use
runtime plugin downloads or a permissive global content script as a shortcut.

## Acceptance

Catalog and manifest derive from one protected declaration, reject unsafe drift,
and preserve explicit off choices while a new site defaults on behind Safari access.
