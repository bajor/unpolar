---
id: "082a"
trail: J
repository: github.com/bajor/unpolar
depends_on: ["042", "045a", "081", "082"]
status: Done
completed_at: 2026-12-30
completed_commit: "9933de564a111f2fe179545ac0798895dae84aaa"
completed_ref: "https://entire.com/gh/bajor/-/trails/333/changes/unpolar/59"
---
# 082a. Run imported sites through the pinned engine

**Promoted to R1, 2026-12-30** ([ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)):
active in R1 right after `042`, `045a`, `081`, and `082`, enabling
`"optional_host_permissions": ["https://*/*"]`, `scripting.registerContentScripts`,
popup `Allow` permission prompts, inert removed bundled defaults, and
cross-site isolation.

**[design choice]** The host registers the engine only for an imported site that is on and granted, and gives it the same activation, extraction and presentation as a bundled plugin.

## Read first

- [Agent protocol](../agent-protocol.md)
- [The site-document engine](../../06-plugin-architecture.md#the-site-document-engine) and [ADR-0038](../../adr/0038-site-plugins-repository.md)
- [Platform constraints and activation](../../06-plugin-architecture.md#official-platform-constraints)
- [SITE-01, SITE-02, PERF-04, PERF-06 and BUDGET-04](../../20-enforcement.md#203-gate-catalog)
- [ADR-0044](../../adr/0044-r1-bundles-only-x.md)

## Deliver

1. Move the sites pin to the tag of task 082 in a protected change (updating
   `platform/apple/shared/ai-instructions/urls.json` atomically in the same
   change so `URL-01` stays pinned to `pnpm-lock.yaml`), update
   `manifest.json`, `tools/repo gen-sites`, `SITE-01` fixtures, and
   `verify-r1-boundaries` to enforce `"optional_host_permissions":
   ["https://*/*"]` (exact single entry; rejecting missing or different entries
   and rejecting `<all_urls>` in required permissions), and run the engine
   through the same host as the bundled plugins: inert start, dim and reveal,
   and 6-component `EffectiveStateRevision` checks (including removals of an
   on-by-default site that change only `importedSiteRevision`). Keep removed
   or suppressed bundled plugins (omitted from native `GetSiteStatus.sites`
   under the `effectivelyActive` predicate in
   [section 7](../../07-module-catalog-contracts.md#important-boundaries))
   completely `inert` (`0` DOM reads, `0` observers) by replying explicit
   `{ kind: "inert", reason: "siteNotActive", effectiveRevision }` to their
   static content script's JS↔JS `GetPageState(siteId, origin)` handshake so a
   replacement imported document for `x.com` or `instagram.com` runs without
   double extraction or double dimming.
2. Register and unregister the engine with `scripting.registerContentScripts`
   for each imported site that is on and granted, and request that document's
   exact host access inside the handler of the popup's Allow button or switch
   (`SITE-02`).
3. Record the Safari behaviour checks for the request route and for
   registration surviving a restart, as
   [section 6](../../06-plugin-architecture.md#activation-on-a-page) requires
   for the bundled path, with one fixture document.
4. Prove cross-site isolation between X and the imported fixture site, the
   checks of the removed card 053: independent switches, global
   disablement, several open tabs, and degraded extraction on one site while
   the other keeps filtering. Reuse the X suite's shared mechanisms; do not
   duplicate it.

## Verification and evidence

Host fixture tests with the pinned engine and the worst allowed document over the synthetic 200-item feed: PERF-06 work counts, PERF-04 byte cap, SITE-01's off-site zero-extraction cases, BUDGET-04 equal bounded text. An SMK-01 journey dims, reveals and removes on a fixture page. Decision-cache keys show that no decision crosses sites, a site that is off does no content work, and one site's failure leaves the other's filtering working.

## Stop conditions

Do not register for a host without the user's grant, do not fall back to a broader pattern than the document declares, and do not add engine logic here. No global fallback extractor or shared raw-text cache may repair a broken plugin.

## Acceptance

An imported fixture document reads and dims a fixture page exactly as a bundled plugin does, loads no code while its site is off, and reports degraded extraction instead of guessing; X and the imported site keep independent activation, decisions and failure boundaries.
