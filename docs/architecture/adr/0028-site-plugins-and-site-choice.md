---
type: ADR
status: Proposed
amended_by: "0035, 0038, 0041 (every site is on by default), 0044 (R1 bundles only x), 0062 (R1 bundles x and instagram), 0068 (R1 plugins live in et/unpolar/unpolar-sites, pinned via github.com/bajor/unpolar-site-releases)"
---
# ADR-0028: Site plugins and per-site choice

**Amended on 2026-12-10 by [ADR-0068](0068-sites-repository-in-r1-and-github-releases.md):**
bundled R1 plugins (`x` and `instagram`) live exclusively in `et/unpolar/unpolar-sites` and are pinned via `github.com/bajor/unpolar-site-releases`, never under `features/content-filtering/sites/`.

**Amended on 2026-11-29 by [ADR-0041](0041-sites-on-by-default.md):** every supported site is now on by default, including a plugin added by an update; an explicit off is kept.

**Amended on 2026-12-08 by [ADR-0062](0062-r1-bundles-x-and-instagram.md):**
R1 bundles X and Instagram; this replaces ADR-0044's X-only scope. YouTube
remains unscheduled. Earlier decisions below are historical.

**Amended on 2026-11-29 by [ADR-0044](0044-r1-bundles-only-x.md):** R1 bundles only the `x` plugin; YouTube is a later site with no release scheduled. The text below is kept as decided then.

## Context

On 2026-11-13 the product owner asked that the user choose, in the extension,
which websites unpolar filters. unpolar will have one plugin per website (X,
YouTube and others), and the user must be able to turn filtering on and off
for each of them easily. Before this, R1 had a "small fixed site list" with no
per-site control, and section 6 said composition manifests list sites from
`modules.yaml` without a registry field to hold them.

Safari already controls extension access per website (Ask, Allow or Deny),
but that setting is per device and sits in Safari's settings, several steps
away from the page ([section 6](../06-plugin-architecture.md#official-platform-constraints)).

## Decision

**[design choice]**

- One site plugin per website under `features/content-filtering/sites/<site>`,
  owned by `content-filtering` and bundled in the signed extension. The first
  plugins are `x`, then `youtube`, both in R1.
- The `sites` field of the `content-filtering` registry entry is the only list
  of plugins. It generates the site catalog in `shared/contracts` and one
  manifest content-script entry per plugin. `sites` is a protected field.
- `filter-settings` owns one on/off value for all filtering and one per site,
  inside the preferences revision. The extension popup and the app's Settings
  both change it. Every site starts off, including a plugin added by an update.
- A plugin's content script is inert until the background confirms that its
  site is on. Turning a site off in the popup reveals that site's dimmed
  content on open pages at once. A switch made in the app reaches open pages
  when Safari returns to the foreground, through a revision check on
  visibility change (section 6), because the app cannot push to the extension.
- Safari's per-website access stays separate and per device. unpolar shows it
  in the site status and never requests `<all_urls>`.

## Alternatives rejected

- **One registry module per plugin.** Each plugin would get its own entry, but
  the Buildkite `if_changed` glob `features/content-filtering/**` still matches
  nested plugin files, so a plugin change would not select fewer steps.
  Revisit if plugin tests make the `content-filtering` steps slow.
- **Safari's per-site access as the only switch.** It is per device and hidden
  in Safari's settings, so it is not the easy switch the owner asked for. It
  remains the fourth condition in section 6.
- **The choice in the extension's `browser.storage`.** That would be a second
  authority next to the App Group store, which the app also writes; section 4
  requires one transactional store.
- **New sites on by default.** An update would start reading a site the user
  never chose. The owner may reverse this default; REQ-SITE-CHOICE and SITE-01
  would change with it.

## Consequences

- REQ-SITE-CHOICE in section 2; gate SITE-01 and the protected `sites` field
  in section 20.
- `filter-settings` gains TypeScript for the popup, and
  `platform-web-extension` depends on it.
- The agreement and the Privacy Policy describe "the sites you turn on", so a
  new plugin changes neither document and does not show the agreement again
  ([section 31.5](../31-privacy-consent-and-legal-notices.md#315-notices-and-consent-before-first-use)).
- Five Safari behaviors are assumptions until PR [5/8] checks them (section 6).

## Verification

SITE-01 and GEN-01 in [section 20](../20-enforcement.md); SMK-01 journeys turn
a site on and off from the popup and from the app.
