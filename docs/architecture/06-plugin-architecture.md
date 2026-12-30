---
type: Architecture View
status: Proposed
---
# 6. Site plugins and site choice

**[user requirement, 2026-12-21 UTC; amended 2026-12-26 UTC by ADR-0087]**
Across R1–R6 the plugin contract exposes item extraction and presentation only,
with no minus/undo control, OK-sample pool, or collection path
([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)); in
R7+ only an explicit per-device opt-in (`OFF` by default) adds a subtle local
dislike icon with undo (`R7-02`, `LCOL-01`,
[ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)).

**[design choice]** unpolar acts on a website only through a site plugin for
that website, and a plugin is one of two kinds.

| Kind | What it is | Who writes it | Where it lives |
|---|---|---|---|
| Bundled | TypeScript and fixtures, reviewed in `github.com/bajor/unpolar-sites` under `plugins/<site>` ([ADR-0038](adr/0038-site-plugins-repository.md), [ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md)) | The project | `plugins/<site>` in `github.com/bajor/unpolar-sites`, pinned via `github.com/bajor/unpolar-sites` in `package.json` / `pnpm-lock.yaml` (`sites` field in `modules.yaml`) |
| Imported | One JSON site document, read by the bundled site-document engine | Anyone, including the project, which publishes documents in the sites repository; the user pastes the text into the app | The imported-site revision in the App Group store |

A bundled plugin is reviewed code: one each for X and Instagram in R1
([ADR-0062](adr/0062-r1-bundles-x-and-instagram.md)) authored in
`github.com/bajor/unpolar-sites` ([ADR-0038](adr/0038-site-plugins-repository.md),
[ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md)) and pinned
into `github.com/bajor/unpolar` over immutable HTTPS releases from
`github.com/bajor/unpolar-sites` (and, later, one for each further site
the project writes), which the extension builds and signs
([section 5.1](05-monorepo.md#51-repository-set),
[section 5.4](05-monorepo.md#54-module-registry)). No plugin code is
downloaded or remotely installed, in either kind. An imported plugin adds a
site the project did not write, and it is data, not code: the user pastes a
document, the app validates it, and one bundled engine reads it. Each
supported website resolves to one effective plugin of either kind. The user
turns each one on or off in the extension popup or in the app, and every site
is on until the user turns it off (REQ-SITE-CHOICE, REQ-IMPORTED-SITES).
Decision records: [ADR-0028](adr/0028-site-plugins-and-site-choice.md),
[ADR-0035](adr/0035-imported-site-plugins.md),
[ADR-0038](adr/0038-site-plugins-repository.md) and
[ADR-0041](adr/0041-sites-on-by-default.md).

## Official platform constraints

**[verified]** Safari Web Extensions have a containing app and native extension.
The supported message path is content script, background/extension page, then
native app extension. The containing iOS app is not an arbitrary RPC server.
In R1, `manifest.json` uses Manifest V3 with `"manifest_version": 3`,
`"permissions": ["nativeMessaging", "storage", "tabs"]`, and
`"background": { "scripts": ["background.js"], "persistent": false }`
(nonpersistent MV3 event page; `"nativeMessaging"` is required for
`browser.runtime.sendNativeMessage`).
[Apple messaging](https://developer.apple.com/documentation/safariservices/messaging-between-the-app-and-javascript-in-a-safari-web-extension).

**[verified]** iOS backgrounds are nonpersistent; restart-safe listeners and
storage are necessary. [Apple lifecycle guidance](https://developer.apple.com/documentation/safariservices/optimizing-your-web-extension-for-safari).

**[design choice, 2026-12-24 UTC, amended 2026-12-26 UTC and 2026-12-27 UTC, [ADR-0085](adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md), [ADR-0089](adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md), [ADR-0093](adr/0093-r3-add-firefox-desktop-and-android-companion.md)]**
**Cross-browser transport boundary (`NativeTransport`):** R1–R3 ship Safari
only (`manifest.json` `"background": { "scripts": ["background.js"],
"persistent": false }` + `browser.runtime.sendNativeMessage`), without altering
frozen R1 `shared/contracts` names. To keep R4 desktop Google Chrome
(`Windows 11 x64`, `macOS Apple Silicon`, `Linux x86_64`), desktop Mozilla
Firefox (`Windows 11 x64`, `macOS Apple Silicon`, `Linux x86_64`), and Firefox
for Android (`Android arm64`; `Android × Chrome`, `iOS/iPadOS × Firefox`, and
`Edge` excluded per [section 37](37-cross-platform-and-browser-limits.md))
decoupled from the inference engine, `platform/web-extension` separates logical
`requestId`-correlated messages from a thin `NativeTransport` port:
- Safari (R1–R3): `browser.runtime.sendNativeMessage`;
- Desktop Chrome (R4): MV3 `"service_worker"` + persistent
  `chrome.runtime.connectNative` multiplexed 4-byte length-prefixed stdio under
  a conservative `<= 1,000,000`-byte host-to-extension cap (`allowed_origins`)
  talking to local Rust `unpolar-host` wrapping `unpolar-ffi` (because
  `sendNativeMessage` spawns and kills a child process per message on Chrome);
- Desktop Firefox (R4): MV3 `"background": { "scripts": [...] }` (event page) +
  fixed `browser_specific_settings.gecko.id` + `browser.runtime.connectNative`
  to the same `unpolar-host` (`allowed_extensions`, with explicit ungranted
  `host_permissions` handling);
- Firefox for Android (R4, `R4-07`): MV3 `"background": { "scripts": [...] }`
  (`gecko_android`) issuing background-only `fetch()` calls (never from content
  scripts; zero WebSocket assumption) to the paired local Android companion app
  on `127.0.0.1:<port>` with mutual HMAC authentication before transmitting any
  post text.
Apple-specific `PreparationStamp`, App Group, and XPC concepts stay strictly
inside Swift `DecisionKit` / `platform-apple`, never entering `unpolar-core` or
`unpolar-ffi`.

**[verified, Apple documentation, 2026-11-13]** Safari asks the user for access
per website. A content script's `matches` patterns and the manifest's
`host_permissions` request access to the matching sites. On a site without
access Safari shows a badge; the user grants access once, for the day or for
all websites, or denies it. Later the user sets each website to Ask, Allow or
Deny in Safari's settings on macOS or in the Settings app on iOS. From Safari
17, access granted to a site applies in every profile and in private browsing.
[Apple permissions](https://developer.apple.com/documentation/safariservices/managing-safari-web-extension-permissions).

**[verified, Apple documentation, 2026-11-13]** `scripting.registerContentScripts`
and its companion methods, and `storage.session`, are supported from Safari
16.4, below the 26.0 deployment target.
[Apple compatibility](https://developer.apple.com/documentation/safariservices/assessing-your-safari-web-extension-s-browser-compatibility).

**[verified, MDN, 2026-11-25]** A content script registered at run time runs
only packaged code: the `js` property of a registered content script is an
"Array of path to JavaScript files in the extension package to inject into
matching pages", and no property takes inline code
([RegisteredContentScript](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/API/scripting/RegisteredContentScript)).
Manifest V3 removes the other routes: "all of your extension's logic must be
part of the extension package", "You can no longer execute external logic using
`executeScript()`, `eval()`, and `new Function()`", and `script-src` in the
`extension_pages` content security policy admits only `self`, `none` and
`wasm-unsafe-eval`
([Chrome documentation, 2026-11-25](https://developer.chrome.com/docs/extensions/develop/migrate/improve-security)).

**[verified, MDN, 2026-11-25]** Optional access is requested from the
extension, by a user action: "The permissions requested must be listed in the
extension's `optional_permissions` key of its manifest.json file for `origins`
and `permissions`" and "The extension can only make the request inside the
handler for a user action"
([permissions.request](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/API/permissions/request)).

**[design choice]** Bundle reviewed site code in the signed extension. Do not
fetch executable plugin updates, and keep every imported document data that
bundled code reads (the two rules above, and guideline 2.5.2 quoted in
[ADR-0035](adr/0035-imported-site-plugins.md)). Distribution review must apply
the actual current
[App Store guidelines](https://developer.apple.com/app-store/review/guidelines/)
and platform-specific packaging rules, rather than assume that a model weight
or downloaded data is automatically approved executable functionality.

```text
Legend: --> bounded typed message; [ ] adapter or process

[site DOM] --> [content script] --> [background] --> [native extension]
     ^                ^                                  |
     |                +--- current-generation result ----+
     +--- dim/reveal only after identity and generation checks
```

## Site plugins

| Plugin | Matches | Items it reads | Release |
|---|---|---|---|
| `x` | `https://x.com/*`, `https://mobile.x.com/*`, `https://www.x.com/*`, `https://twitter.com/*` (`canonicalDomainAliases: {"twitter.com": "x.com"}`, [ADR-0064](adr/0064-architecture-review-hardening.md)) | Post text | R1 |
| `instagram` | `https://www.instagram.com/*`, `https://instagram.com/*` (Home feed, single-post/reel permalinks, and expanded post comment views; Explore/Profile grids excluded, [ADR-0064](adr/0064-architecture-review-hardening.md)) | Post captions and expanded post comments (`EmptyText` skips without `Degraded`) | R1 ([ADR-0062](adr/0062-r1-bundles-x-and-instagram.md)) |
| `youtube` | `https://www.youtube.com/*`, `https://m.youtube.com/*` | Video titles and comment text | After R1, no release scheduled ([ADR-0062](adr/0062-r1-bundles-x-and-instagram.md)) |
| Each later site | Declared in its `sites` entry | Declared in its `sites` entry | After R1, one at a time |

**[design choice, amended by ADR-0064 and ADR-0068]** The match patterns and
item lists above are proposals that each plugin's own change confirms against
its fixtures. Bundled site plugins (`x` and `instagram` in R1) live exclusively
in `github.com/bajor/unpolar-sites` (`plugins/<site>/`,
[ADR-0038](adr/0038-site-plugins-repository.md),
[ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md)), never
under `features/content-filtering/sites/` inside `github.com/bajor/unpolar`, and reach
the product via immutable HTTPS releases in
`github.com/bajor/unpolar-sites` pinned in `package.json` and
`pnpm-lock.yaml`. Each plugin is one directory: its `plugin.json` ([example](specs/plugin.example.json)), its TypeScript and its synthetic DOM fixtures.
A `plugin.json` may declare `canonicalDomainAliases` (a JSON object mapping alias `RegistrableDomain` keys to canonical `RegistrableDomain` values, e.g., `{"twitter.com": "x.com"}`, never redundant subdomains) so one site does not split into duplicate filter slots. Through the
[SitePlugin contract](#siteplugin-contract) it supplies DOM knowledge only:
which elements are items, their bounded text, their identity, and where the
host dims each one. The host in
`content-filtering` renders the dimming and owns every
behavior. A plugin makes no decisions: no inference, policy, persistence,
presentation or settings logic.

An imported plugin has no row above and no `sites` entry: its patterns and the
elements it reads come from its own document.

A bundled plugin's identity is written once, in its `plugin.json`. The `sites`
entry lists which plugins this product bundles and in which release.
`tools/repo gen-sites` reads the listed plugins' `plugin.json` files from the
installed `@unpolar/sites` release package pinned in `pnpm-lock.yaml`
(`github.com/bajor/unpolar-sites`) and generates two files, and GEN-01
fails when either differs from them:

1. `shared/contracts/sites/catalog.json` ([example](specs/site-catalog.example.json)): each plugin's `SiteId`, display
   name, match patterns with each pattern's registrable domain under the
   app's pinned Public Suffix List snapshot
   ([ADR-0045](adr/0045-one-filter-per-domain.md)), and the items it reads. The popup, the app's Settings
   and the `filter-settings` domain read this catalog; none keeps its own list.
2. The extension manifest's `content_scripts`: one entry per plugin, matching
   only that plugin's patterns. The manifest has no `<all_urls>` and no host
   outside the catalog (SITE-01).

Adding or updating a bundled site in R1 spans `github.com/bajor/unpolar-sites` (the
plugin directory `plugins/<site>/`, its `plugin.json` and fixtures, released to
`github.com/bajor/unpolar-sites` on green `main`) and a
maintainer-approved protected change in `github.com/bajor/unpolar` (the bumped
`package.json` / `pnpm-lock.yaml` pin, the `sites` entry in `modules.yaml`, the
journeys and the regenerated catalog and manifest). Both the `sites` field and
`pnpm-lock.yaml` are protected ([section 20.4](20-enforcement.md#204-protected-paths))
because they widen what the extension can read. A new plugin starts on for every
user who has not turned that site off, and it reads nothing until Safari allows
unpolar on the site ([Choosing sites](#choosing-sites)).

## The site document

**Promoted to R1, 2026-12-30 ([ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)).**
Imported site documents, the site-document engine, uniform removal of bundled
defaults with **Restore defaults**, one adapter per registrable domain, and the
in-app `(i)` AI authoring sheet (`SITE-02`, `URL-01`) ship in R1 (`080`–`082a`).

**[design choice]** An imported plugin is one JSON document. The app decodes it
strictly: an unknown key, a duplicate key, a wrong type, a missing field or any
limit below fails the import and names the field that failed. This table is the
only definition of its shape. Example:
[site-document.example.json](specs/site-document.example.json).

| Field | Type | Limits |
|---|---|---|
| `format` | integer | Exactly 1, the version the engine reads. A newer document is refused as unsupported, never guessed |
| `name` | string | 1 to 60 characters after NFC normalization, from letters, digits, spaces and `.,:;!?()&'+/-`; no control, formatting or bidirectional character; no leading, trailing or repeated space |
| `matches` | array of strings | 1 to 4 patterns, each `https://<host>/<path>`: a literal lowercase host of 4 to 253 characters with at least one dot, a registrable domain under the pinned Public Suffix List (so `co.uk` or `github.io` alone is refused) and no wildcard, port, credentials or IP literal, and a path whose only wildcard is a final `*` |
| `items` | array of objects | 1 to 8 rules, each `{"container": <selector>, "text": [<selector>, ...]}` with 1 to 4 text selectors |

The whole document is at most 8,192 UTF-8 bytes. A selector is 1 to 120
characters of this grammar and nothing else:

```text
Legend: | is a choice; [ ] is optional; { }0,3 repeats zero to three times.

selector   = simple { (" " | " > ") simple }0,3
simple     = [type] { class | id | attribute }0,3   (never empty)
type       = 1 to 16 lowercase letters or digits, starting with a letter
class      = "." name
id         = "#" name
attribute  = "[" attrname "=" quoted "]"
attrname   = 1 to 32 characters of a-z and "-"
quoted     = a double-quoted value of 1 to 64 characters, with no quote,
             backslash or control character
name       = 1 to 64 characters of letters, digits, "_" and "-"
```

No `*`, pseudo-class, pseudo-element, sibling combinator or comma is allowed, so
one selector names one kind of element and the work per page stays bounded
(PERF-06). An attribute is matched for equality only.

At most 32 documents are saved at once. **One active site adapter per
registrable domain ([ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)):**
across all active sites (non-removed bundled defaults plus saved imported
documents), no `RegistrableDomain` may belong to more than one site adapter.
Pasting a document whose patterns resolve to any `RegistrableDomain` already
owned by an active bundled plugin (e.g. `x.com` or `twitter.com` while bundled
`x` is active, or `instagram.com` while bundled `instagram` is active) or by an
existing saved imported document is refused, naming the colliding domain and
existing site so the user removes the existing adapter first before importing.

Every site — bundled default or imported document — is treated as a removable
primitive in the Sites list. Removing a bundled default records a tombstone in
`ImportedSiteRevision.removedBundledSiteIds`, releases its domain(s) so a
pasted replacement document can take over immediately, keeps the bundled static
content script `inert` (`0` DOM reads), and reveals dimmed items on open tabs.
**Restore defaults** (with explicit confirmation naming any conflicting
imported documents on default domains that will be replaced) clears all bundled
tombstones and removes only colliding imported documents for default domains,
leaving all non-colliding imported sites and all saved domain filters intact.
**App updates refresh active bundled defaults only ([ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)):**
when an app update ships updated bundled plugins (e.g. a DOM fix for `x` or
`instagram`), any active bundled default the user has not removed automatically
runs the updated code while preserving its `On`/`Off` switch and domain filter
questions; removed defaults (`removedBundledSiteIds`) and user-imported
documents are never overwritten or re-enabled by an app update.
If a future app release introduces a new bundled plugin for a domain already
owned by a saved imported document, the user's imported document stays active
until the user removes it or clicks **Restore defaults** — there is no
`Superseded` state. Filters always belong to `RegistrableDomain`
([ADR-0045](adr/0045-one-filter-per-domain.md)) and are **never deleted** when
removing a site adapter: uncovered filters stay preserved and inactive under
"No site covers this domain" until a replacement adapter is imported or
defaults are restored.

## Importing a site

**[user requirement, 2026-11-25, amended 2026-11-26, 2026-12-26, and 2026-12-30 by [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)]**
The containing app imports; the extension never does. The app has no
downloader: it shows a link to the format guide in
`github.com/bajor/unpolar-sites`, an accessible **`(i)`** help button opening a
sheet with a one-tap local **"Copy AI instructions"** button (verified by
`URL-01`, [ADR-0086](adr/0086-in-app-ai-authoring-prompts-and-url-freshness.md)),
step-by-step paste and Safari-access setup instructions, and the
one-adapter-per-domain rule, and a paste box where the user pastes the JSON
text ([ADR-0035](adr/0035-imported-site-plugins.md),
[ADR-0038](adr/0038-site-plugins-repository.md),
[ADR-0070](adr/0070-github-hosting-and-github-actions-cicd.md)).

```text
Legend: --> next step; [ ] what the user sees; ( ) what the app does

[(i) AI instructions / guide]
         |
         v
    [paste box] --> (decode, validate, check 1-per-domain)
                         |         |
        refused: field,  |         v
        limit, or domain |    [preview: name, patterns,
        collision        |     selectors, digest, and that
                         |     the app checked only its format]
                                   |
                                   v
                               [confirm] --> (save, site on)
                                                 |
                                                 v
                        [site listed On; reads nothing until
                         Safari allows its hosts]
```

1. **Validation refuses, it never repairs.** A document that fails any rule or
   collides on any `RegistrableDomain` with an active bundled or imported site
   is not saved, and nothing partial is stored.
2. **The preview is the document.** The app shows the name, every match
   pattern, every selector and the digest, because the document carries no
   prose of its own that could describe it falsely. It states that the app
   checked the document's format and not where it came from, that its selectors
   decide which elements are read and can
   name any text on the page, including a person's name, which is read in
   memory for inference and never stored
   ([section 31.1](31-privacy-consent-and-legal-notices.md#311-what-the-developer-receives)).
3. **Saved on.** A confirmed import commits a new imported-site revision
   holding the document and its digest. No site choice is written,
   so the new site is on (REQ-SITE-CHOICE). It reads nothing until Safari
   allows its hosts, which the app cannot request: the confirmation screen
   says to allow them with the popup's Allow button or in Safari's settings
   ([the engine](#the-site-document-engine), item 4), and the site's row
   shows its status line from the wording table
   ([Choosing sites](#choosing-sites) item 6). Turning it off is the same act
   as for a bundled site.
4. **One import, kept.** Nothing re-reads the source, so an imported site
   cannot change behind the user. Text pasted again with any change is a
   different site, because identity is the document's SHA-256. Because at most
   one active adapter may own each `RegistrableDomain`, pasting a new document
   for a domain that already has an adapter (imported or bundled) is refused
   until the user removes the old one first.
5. **Removal and Restore defaults.** Removing any site (bundled or imported)
   commits a new `ImportedSiteRevision` (dropping the imported document or
   recording a bundled tombstone) and drops its stored `Off` choice, unregisters
   the engine (for imported sites) or transitions the bundled content script to
   `inert`, and reveals everything it dimmed. **Saved domain filters are kept
   intact** (inactive under "No site covers this domain" until another adapter
   covers that domain) so replacing an adapter never destroys user questions.
   **Restore defaults** clears bundled tombstones and, after explicit
   confirmation naming any colliding imported documents on default domains,
   replaces only those colliding documents with bundled defaults while keeping
   all other imported sites and all domain filters intact.
6. **The name is not the user's.** The app shows the document's `name` with its
   digest prefix and offers no rename (ADR-0035 item 4).

## The site-document engine

**[design choice]** One bundled content script reads every imported document.
It comes from the sites repository with the plugins, at the same pinned commit,
and it is not a plugin directory, so the `sites` registry field and the
generated catalog keep listing bundled plugins only (GEN-01,
[ADR-0038](adr/0038-site-plugins-repository.md)).

1. **The same contract.** The engine implements the
   [SitePlugin contract](#siteplugin-contract) exactly as a bundled plugin
   does, so the host gives an imported site the same inert start, bounded
   extraction, snapshot before a virtualized element is reused, dim and
   reveal without deleting content, and identity and generation checks.
2. **The document decides only what to read.** For each `items` rule the engine
   takes the elements its `container` selector names, and inside each of them
   the text its `text` selectors name, in order, joined with one newline and
   bounded by `item_text_byte_cap` before any large page string is built
   ([capture window](09-data-architecture.md#capture-window)). Item identity
   is the engine's; dimming and inference are the host's; neither is the
   document's.
3. **Registration.** The background registers the engine with
   `scripting.registerContentScripts` for the patterns of each imported site
   that is on and whose host access is granted, and unregisters it when that
   site goes off or is removed, so a site that is off loads no unpolar code.
4. **Host access.** An imported site that is on and `NeedsSafariAccess` shows
   an Allow button in the popup. Pressing it, or turning the site back on in
   the popup, asks Safari for that document's patterns with
   `permissions.request` inside that control's own handler, which is where the
   API allows it (platform constraints above). The app cannot ask, so an
   imported site stays `NeedsSafariAccess` after its import, and after the user
   turns it on in the app, until the user uses the popup or Safari's settings.
   Because a requested origin must already be declared, **from R1**
   ([ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)),
   the manifest's optional host access is exactly one
   entry, `https://*/*`, and nothing else: no `http`, and no required host
   outside the catalog (SITE-01). Because it is optional, it grants nothing
   until the user agrees in Safari, and the extension requests only the
   patterns of a saved imported document that is on, from the user's press in
   the popup, never a wider pattern and never a pattern of its own (SITE-02).
5. **Degraded, not guessed.** A rule that matches no element, or an element
   with no text, makes the engine report degraded extraction for that page: it
   dims nothing there, other plugins continue, and an empty extraction never
   means the page is safe.
6. **Its own caps.** The engine carries one PERF-04 content-script byte cap,
   like a bundled plugin, and PERF-06's bounded work per page is measured with
   the worst allowed document: 8 rules of one container and four text
   selectors, so 40 queries per pass, over the synthetic 200-item feed.

## Choosing sites

**[design choice]** The global and per-site switches enable classification
and dimming.
Until a model is activated the UI asks the user to open the app (`NeedsPreparation`);
if `pico-t` fails R1 qualification, R1 ships **macOS only** rather than
submitting a non-functional iOS/iPadOS binary without inference
([ADR-0064](adr/0064-architecture-review-hardening.md) decision 15).
Each registrable domain has at most one filter, of up to three questions on
iPhone and iPad and up to nine on the Mac ([ADR-0066](adr/0066-three-ios-nine-macos-questions.md)): the app's site settings and
the filter editor show, for each site, the filter of each of its domains,
and adding a filter for a domain that has one offers to replace it
([section 30.5](30-inference-placement.md#305-filters-at-inference),
[ADR-0045](adr/0045-one-filter-per-domain.md)). The filter of a domain no
site of this version covers, such as one a later catalog's plugin names, is
listed under "No site covers this domain", where it never runs and the user
can delete it.

The effective plugin for a page is the one `effectivelyActive` adapter matching
it — either a saved imported document or a bundled catalog plugin that is
neither in `removedBundledSiteIds` nor claiming any `RegistrableDomain` held by
a saved imported document (authoritative predicate in
[section 7](07-module-catalog-contracts.md#important-boundaries), ensuring at
most one active adapter per `RegistrableDomain`,
[ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md);
REQ-SITE-CHOICE). Four conditions must hold before the
effective plugin does anything on a page. The first three are unpolar
settings; the fourth belongs to Safari. On a fresh install, the agreement and
Safari's access are the only ones that do not yet hold.

```text
Legend: --> checked next, only when the previous condition holds
        [ ] condition; below it, its default and where the user changes it

[agreement accepted] --> [filtering on] --> [site on] --> [Safari allows site]
 not accepted; app,       on; popup or       on; popup     Safari's choice;
 first launch             app                or app        Safari settings
                                                           or popup Allow
                                                                 |
                                                                 v
                                          plugin reads the page when it has
                                          work: it dims an item only when the
                                          active filter of the page's domain
                                          covers it; with no active filter
                                          nothing is read or dimmed
```

1. **Where the user chooses.** The extension popup shows the current tab's
   site first with one switch, then every plugin with its switch, its status
   and what it reads, and a switch for all filtering. The bundled plugins come
   from the catalog with the items they read; the imported ones come from the
   imported-site revision with their patterns and selectors and the statement
   that the app checked only their format. The app's Settings shows the same list and
   is also where a document is pasted and removed. After the agreement
   ([section 31.5](31-privacy-consent-and-legal-notices.md#315-notices-and-consent-before-first-use)),
   onboarding shows the list with every site on, lets the user turn off any
   site they do not want, and then explains how to allow the sites left on in
   Safari.
2. **Default.** Every effective plugin is on until the user turns it off: each
   bundled site on a fresh install, a plugin added by a later update and a
   document the user has just imported. The switch for all filtering is also
   on by default **[design choice]**. The popup and the app mark a site added
   by an update or an import as new until the user has seen it in the list:
   this device's `DeviceSiteState` records the `SiteId`s the user has seen
   listed, outside the preferences revision, and onboarding's list records
   every catalog site, so on a fresh install no
   site is marked new. An explicit off is kept through every update (item 3).
3. **Ownership.** `filter-settings` owns the choices: one on/off value for all
   filtering and, per `SiteId`, the user's explicit choice, inside the
   immutable preferences revision; a site with no stored choice is on. It
   also owns `ImportedSiteRevision` holding saved imported documents and
   `removedBundledSiteIds` tombstones
   ([section 7](07-module-catalog-contracts.md#important-boundaries)). A switch
   sends `SetSiteFiltering(siteId, on | off, expectedRevision)` from the popup
   through the background script to the native extension, which commits the
   new revision to the App Group store. Removing any site (bundled default or
   imported document) drops its stored choice so restoring defaults or pasting
   the same text again starts on. **Restore defaults** clears
   `removedBundledSiteIds` and replaces only imported documents whose
   `RegistrableDomain` collides with a bundled default.
   The popup and the background
   display and relay that revision; they keep no second copy that could
   disagree.
4. **No sync.** Site choices, imported documents and filters stay on the
   device where they were set and never sync, in any release
   ([ADR-0056](adr/0056-filters-stay-on-their-device.md),
   [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
   [section 9](09-data-architecture.md#configuration-sync-and-restorable-history)).
   A site imported on one device is imported again on each other device.
   Safari's website access is also set per device.
5. **Status.** The native extension computes one `SiteStatus` per
   `effectivelyActive` plugin (each saved imported document and each bundled
   catalog site that is neither in `removedBundledSiteIds` nor claiming a
   domain held by a saved imported document; see
   [section 7](07-module-catalog-contracts.md#important-boundaries)) with a pure
   function in `filter-settings`; the popup and the app only display
   it. `SiteStatus` is `Unsupported(format)`,
   `Paused(locked | storageError | agreementMissing | filteringOff | settingsPending | needsPreparation | warmingUp)`,
   `Off`, `ModelUnavailable(ModelUnavailableReason)`, `NeedsSafariAccess`,
   `Degraded(DegradedReason)` or `On`, decided in that order (`Off` precedes `ModelUnavailable` so an explicitly disabled site still shows `Off` during a memory/thermal/Low Power Mode pause; closed enum variants for `ModelUnavailableReason` (`memory | thermal | lowPowerMode | repeatedCrashes | slowDevicePause | noMetal | invalidArtifact`) and `DegradedReason` (`extractionBroken | slowDevice | memoryPressure`) live in [section 7](07-module-catalog-contracts.md#important-boundaries)). `Paused(locked)` occurs when iOS/iPadOS file protection denies reading `Sensitive/` while the screen is locked (`NSFileReadNoPermissionError` 257, failing open without OOM step-down); `Paused(storageError)` occurs when stored files are corrupt or hold an unknown future schema version (`058`, failing open without wiping data). `Unsupported` is a
   saved document whose `format` this version does not read. `Degraded` means the plugin reported broken
   extraction on the current page (never emitted for `EmptyText` or out-of-scope
   Instagram views, ADR-0064); it dims nothing there. Safari denying
   access yields `NeedsSafariAccess` and never changes the stored choice.
   With each status the native extension sends the number of active questions
   for the site's canonical domain (up to 3 on iOS/iPadOS, up to 9 on macOS,
   ADR-0066), so the popup can say truthfully when nothing will be dimmed.
6. **Popup and app wording [design choice].** Each status has one line, the
   same in the popup and in the app's site list. The text is the R1 English
   source string (R1 ships with bundled models active, ADR-0055).

| Status | Line shown under the site's switch |
|---|---|
| `On`, Safari's access `unknown` and no plugin report from the current tab | "On where Safari allows unpolar." |
| `On`, no active filter for this domain | "On. No active filters for this site, so nothing is dimmed." |
| `On`, active filter with `N` questions (`1..3` iOS/iPadOS, `1..9` macOS) | "On. Questions active: N." |
| `Paused(locked)` | "Paused while device is locked. Nothing is dimmed." |
| `Paused(storageError)` | "Paused: unpolar settings could not be read. Open the unpolar app to reset or update." |
| `Paused(needsPreparation)` | "Paused: open the unpolar app to prepare the on-device model." |
| `Paused(warmingUp)` | "Warming up on-device model..." |
| `Off` | "Off. unpolar reads nothing here." |
| `ModelUnavailable(reason)` | "Paused: on-device model unavailable (reason). Nothing is dimmed." |
| `NeedsSafariAccess` | "On, but Safari has not allowed unpolar here. Allow it in Safari to start." On macOS the app offers `SFSafariApplication.showPreferencesForExtension`; on iOS/iPadOS inline step-by-step Safari Settings instructions are shown (no private `App-Prefs:` URL link). For imported sites, the popup also offers an `Allow` button calling `permissions.request` for that document's exact patterns (R1+, [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)). |
| `Paused(filteringOff)` | "Paused: all filtering is off." |
| `Paused(agreementMissing)` | "Paused: accept the agreement in the unpolar app." |
| `Paused(settingsPending)` | "Paused while unpolar updates this site's settings." |
| `Degraded(extractionBroken)` | "On, but unpolar cannot read this page. Nothing is dimmed." |
| `Degraded(slowDevice | memoryPressure)` | "On (reduced rate: reason). Visible posts are still filtered." |
| `Unsupported(format)` | "Needs a newer unpolar to read this site document." |

A site added by an update or an import also shows "New" beside its name until
the user has seen it in the list (`MarkSeen(SiteId[])` runs as a native control message outside the serial inference executor). Content scripts report page extraction health via JS↔JS `ReportPluginHealth`, which the background caches per tab and forwards as `pluginHealth` inside `GetSiteStatus(safariAccess, pluginHealth)`.

### Activation on a page

**[design choice]** Authoritative freshness rules, message counts, lifecycle
mechanisms, interleavings, and unverified Safari assumptions live here, in
[section 7](07-module-catalog-contracts.md#state-machines-and-side-effect-authority),
and in machine-readable
[state-freshness-contract.yaml](specs/state-freshness-contract.yaml) (task
`003`). The App Group container (`Sensitive/`), read through
`SafariWebExtensionHandler`, is the sole runtime authorization authority;
**browser cache state never authorizes reading, inference, or presentation after
a durable authorization change** (`REQ-SITE-CHOICE`, `REQ-INFORMED-CONSENT`).

1. **Inert start and immediate pre-read check.** A plugin's content script
   starts inert. Its first act is one JS↔JS `GetPageState(siteId, origin)`
   message asking the background for its site's state. **Immediately before
   reading a page**, the background must resolve that handshake against the
   native handler via **at most 1 bounded native `GetSiteStatus(safariAccess,
   pluginHealth)` control check** (coalesced if an identical status check is
   already in flight, executing outside the serial inference executor without
   loading model weights). Until that native-backed answer is `On` (and in R1
   `activeQuestions > 0` for the page's canonical domain), the content script
   performs `0` DOM queries, attaches `0` observers, extracts `0` items, sends
   `0` `ItemBatch`/`Warmup`/`Window` messages and dims nothing. For the R1
   site-document engine, that
   answer also carries the document of the imported site it was registered for.
   For a removed or suppressed bundled plugin (absent from native
   `GetSiteStatus.sites` because it is in `removedBundledSiteIds` or its domain
   is held by a saved imported document), the background replies to JS↔JS
   `GetPageState(siteId, origin)` with explicit `{ kind: "inert", reason:
   "siteNotActive", effectiveRevision }` (keeping the closed UI `SiteStatus`
   enum strictly for `effectivelyActive` sites), so the bundled static content
   script remains completely `inert` (`0` DOM queries, `0` observers).
2. **Browser cache is non-authoritative.** The nonpersistent background's
   in-memory routing snapshot (`effectiveRevision`, per-tab `pluginHealth`,
   activation tokens), its display-only local `warmingUp` flag during a
   serialized `Warmup(token)` (section 30.2, returning `Paused(warmingUp)` to
   the popup only), and `browser.storage.session`'s opaque manual-reveal LRU
   are **never authorization sources**. Even when the background stays alive in
   memory with cached state, a new tab or navigation on a supported site still
   runs the bounded native `GetSiteStatus` handshake of step 1 before
   authorizing `On` (and if durable state changed, the background updates its
   routing snapshot and broadcasts `SiteStateChanged` to older open tabs as
   well). An unloaded background loses nothing because its fresh instance starts
   with `effectiveRevision = null` and queries native `GetSiteStatus` before
   its first `GetPageState`, popup reply, or `Activated` dispatch.
3. **Popup changes.** Turning a site off or all filtering off in the popup
   sends `SetSiteFiltering` / `SetFiltering` with `expectedRevision` to the
   native handler. Once committed to the App Group store, the background sends
   `SiteStateChanged(stopAndReveal)` to every open tab of the affected sites.
   The plugin synchronously reveals everything it dimmed, detaches observers,
   drops transient snapshots and pending requests, and returns to `inert`; the
   new `EffectiveStateRevision` makes every older presentation command stale
   (`REQ-REVEAL-PRECEDENCE`). Turning a site on starts a new page session.
4. **App-side changes, lifecycle cases, and bounded refresh [amended by
   ADR-0064 and task 003].** The containing app writes atomic monotonic
   revisions to the shared App Group container (`Sensitive/`) and cannot push
   directly to Safari pages: the containing iOS app is not an RPC server and
   the MV3 background is nonpersistent (`"persistent": false`). The single
   combined **effective state revision** covers the 6 R1 components
   `(preferencesRevision, consentRevision, filterRevision,
   decisionSettingsRevision, modelGeneration, importedSiteRevision)` using
   strictly monotonic `previousRevision + 1` increments on reset (no
   separate `resetEpoch` field; `consentRevision` increments on both `Accept`
   and `Withdraw`; [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)). None of the four lifecycle refresh mechanisms below relies
   on app-to-page push, constant polling (`Timer`/`setInterval`, banned by
   `PERF-05`), or an always-running containing app:

   | Lifecycle case | Bounded mechanism & stale-response behavior | Gates | Closing `023` experiment |
   |---|---|---|---|
   | App-side change while Safari stays visible on macOS *(iPadOS Split View: `missing`/unobserved in task `023`)* | Window/tab focus refresh (`windows.onFocusChanged`, `tabs.onActivated`, `window.focus` -> at most `1` coalesced native `GetSiteStatus` check) **paired with** native durable revision enforcement on every `ItemBatch` / `Warmup` / `Window` `beginRequest` (if an unfocused page dispatches work, native rejects it with zero inference and returns current authoritative state -> `SiteStateChanged(stopAndReveal)`). Pending refresh suspends new dimming; while an unfocused window remains completely idle with zero focus, tab, or `ItemBatch` activity, already-dimmed items clear on the first focus/visibility/tab-activation return or next native reply | `SITE-01`, `LEGAL-01`, `PERF-06` | `023` macOS side-by-side canary (`023-bdd` B3; iPadOS Split View `missing`) |
   | New tab or navigation with a live cached background | Inert `GetPageState(siteId, origin)` always triggers at most `1` coalesced native `GetSiteStatus` check against durable App Group state before authorizing `On`; if durable state became `Off`, `Paused(...)`, or `activeQuestions == 0`, the new tab stays `inert` (`0` DOM reads, `0` dimming) and background broadcasts `SiteStateChanged(stopAndReveal)` to older open tabs | `SITE-01`, `LEGAL-01`, `PERF-06` | `023` cached-background new-tab canary (`023-bdd` B4) |
   | Return from another app (iOS/iPadOS/macOS) | On `visibilitychange` to `visible` (plus `windows.onFocusChanged`, `tabs.onActivated`, `window.focus`), the returning page sets `refreshPending` (applying no new dimming while in flight) and background runs at most `1` coalesced native `GetSiteStatus` check; any revision component mismatch broadcasts `SiteStateChanged` (`stopAndReveal`, `reEvaluateCached`, `reClassify`, or `updateWaitSettings`) | `SITE-01`, `LEGAL-01`, `PERF-06` | `023` mobile return-to-Safari canary (`023-bdd` B2, B5) |
   | Native handler or nonpersistent background termination | Restarted background begins with empty routing cache (`effectiveRevision = null`) and runs `GetSiteStatus` before its first `GetPageState`, popup reply, or `Activated` dispatch. Restarted `.appex` reads durable App Group state directly on its first and every subsequent `beginRequest` without requiring a running containing app. Lost in-flight requests fail open (`undecided`, retried at most once only if `activationToken` and `effectiveRevision` stay current, section 30.6) | `SITE-01`, `LEGAL-01`, `PERF-06` | `023` cold-restart & app-stopped canary (`023-bdd` B1, B2, B6) |

   Whenever any component of `EffectiveStateRevision` differs, the background
   sends `SiteStateChanged` with the explicit transition action:
   `stopAndReveal` (on disablement, withdrawal, or `activeQuestions == 0`),
   `reEvaluateCached` (threshold/hiding-answer edits — prompting content
   scripts to re-submit visible items for `dim` or `clearDim` from cached
   probabilities without inference; when `cacheEntries == 0` or an item is
   absent from cache, emit `clearDim` fail-open without silently decoding so
   no obsolete dim remains), `reClassify` (question/answer/model
   changes — synchronously dispatching `revealAll` while preserving manual
   reveals in `browser.storage.session` before re-sending visible items under
   the new `filterRevision`), or `updateWaitSettings` (propagating the unified
   `DecisionWaitSettingsDTO` without clearing the probability cache except
   trimming/clearing when `cacheEntries` shrinks or equals `0`). Every
   `GetSiteStatus` answer carries the device's `DecisionWaitSettingsDTO`
   ([section 29.9.1](29-device-performance.md#2991-per-post-wait-deadline-window-and-decision-cache),
   [ADR-0097](adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)).
   **Immediately before presenting a decision or applying a dim**, the native
   handler re-reads durable App Group `EffectiveStateRevision` after decode and
   before returning any `ItemDecision` (suppressing stale dims and returning
   `StaleRevision`/`Unauthorized` with `stopAndReveal` — native decides last),
   and the content script presentation guard verifies `effectiveRevision`,
   `activationToken`, `pageSessionId`, `contentRevision`, manual-reveal
   precedence, deadline (enforced under default `keepVisibleCacheOnly` alongside
   native `lateCacheOnly`, and bypassed only when `lateDecisionAction == dimWhenReady`),
   and `refreshPending == false` before mutating the DOM
   ([section 7](07-module-catalog-contracts.md#state-machines-and-side-effect-authority)).
   Stopping page extraction, preventing stale inference or dimming, and
   preventing durable writes are separate invariants with separate mechanisms
   and separate gates; proving one never proves another.
5. **Aligned message counts (`SITE-01`, `LEGAL-01`, `PERF-06`).** On a
   supported site that is `Off`, `Paused(agreementMissing | filteringOff |
   ...)`, or has `0` active questions (where Safari allowed script injection),
   the cost per page load is `1` small content script within its `PERF-04` byte
   cap, `1` JS↔JS `GetPageState` message, and at most `1` coalesced native
   `GetSiteStatus` control check, with `0` extracted items, `0` inference/item
   native messages (`ItemBatch`, `Warmup`, `Window`), and `0` dimming. When
   Safari denies host access (`NeedsSafariAccess` with Safari set to Deny),
   Safari injects `0` scripts (`0` messages). Once active, an open page sends
   at most `1` coalesced native `GetSiteStatus` per visibility/focus/tab-activation
   change, `0` per-item native status messages (effective revision travels
   piggybacked on `ItemBatch`), `0` polling timers, and `0` app-to-page push
   messages.
6. **On, with no filter.** On a site that is on with no active filter
   (`activeQuestions == 0`), the host sends `0` items to inference and dims
   nothing. The plugin has no work after the handshake and keeps only the
   revision check of step 4. Adding or switching on the filter of the page's
   domain takes effect at the next filter revision, like any filter change
   ([section 30.5](30-inference-placement.md#305-filters-at-inference)).

**[verified, task 023 observation, 2026-12-25 UTC]** Task `023` tested all
seven R1 Safari lifecycle assumptions on the two required physical floor
devices (`floor-mobile` = `iPad Air M3`, `iPad15,3`, iPadOS `27.2.1` `24B156`;
`floor-mac` = `MacBook Air M4`, `Mac16,12`, macOS `26.5.2` `25F84`) alongside
a supplementary non-qualifying `iPad Air 11-inch (M4)` Simulator run (`iOS 26.5`,
`18/18` unit/container tests; never substituting for physical Safari per
`ADR-0078`): **4 verified**, **2 partial** (`missing` cases listed below), and
**1 refuted** (activating the section 6 fallback). Product qualification record
is merged at `github.com/bajor/unpolar@9d8ed9bf77f31841e1d233692bcd99eb536b0e16`
(`docs/safari-lifecycle-qualification.md`,
[ADR-0065](adr/0065-single-mobile-floor-device.md),
[state-freshness-contract.yaml](specs/state-freshness-contract.yaml)):

- **[partial, task 023 observation, 2026-12-25 UTC]** *Popup access and badge
  (`023-bdd` B1):* on `floor-mobile` (iPadOS `27.2.1`), Safari pins the Unpolar
  button in the address bar, tapping it opens `action.default_popup`
  (`popupOpenedCount = 1`; default popover is narrow without explicit CSS
  `min-width`, tracked for task `039`), and `browser.action.setBadgeText({ text: "!" })`
  renders a visible blue circular status dot on the icon (not the literal `"!"`
  glyph). On `floor-mac` (macOS `26.5.2`), `setBadgeText({ text: "!" })`
  succeeds (`getBadgeText` returns `"!"`) and `WebExtension-app.unpolar.macos.safari`
  is registered in `TB Default Item Identifiers`, but customized Safari toolbars
  do not auto-insert newly enabled extension buttons into `TB Item Identifiers`,
  hiding the toolbar button and badge until added via Customize Toolbar (`missing`:
  live macOS toolbar-click popup open without modifying user Safari preferences).
  Therefore `NeedsPreparation` and status guidance stay surfaced in both the
  containing app and popup, never relying solely on a toolbar badge.
- **[refuted, task 023 observation, 2026-12-25 UTC]** *Per-site permission
  reporting (`023-bdd` B1):* `browser.permissions.contains` is available on
  both floor devices and `optional_host_permissions` remains absent in R1
  (ADR-0064 decision 12), returning `true` for the granted fixture origin
  `http://127.0.0.1/*`. However, when the user grants Safari *"Always Allow on
  Every Website"* (`*://*/*`), `permissions.contains` also returns `true` for
  origins absent from `manifest.json` `host_permissions`
  (`https://example.invalid/*`), refuting the assumption that it isolates
  manifest-declared site grants. Active section 6 fallback: `SITE-01` manifest
  scope and content-script reporting remain authoritative, and the popup falls
  back to `NeedsSafariAccess` with platform Safari Settings guidance when a
  supported tab's content script did not report.
- **[partial, task 023 observation, 2026-12-25 UTC]** *macOS side-by-side and
  iPadOS Split View focus (`023-bdd` B3):* on `floor-mac` (macOS `26.5.2`),
  switching to the containing app fires `windows.onFocusChanged(-1)` and
  returning focus to Safari fires both `windows.onFocusChanged(windowId)` and
  `window.focus`, refreshing the visible fixture page to `inert`
  (`rev=2:off:stopAndReveal`); an unfocused `ItemBatch` carrying stale
  `expectedEffectiveRevision` is rejected natively with
  `stateTransition = stopAndReveal` and current `rev=2`. `missing`: iPadOS
  Split View side-by-side focus was not exercised in task `023` and is not
  implicitly supported (full-screen iPadOS return-to-Safari was verified in
  `B5`).
- **[verified, task 023 observation, 2026-12-25 UTC]** *New tab with live
  cached background (`023-bdd` B4):* on both `floor-mobile` and `floor-mac`,
  opening a new tab while the nonpersistent MV3 background stayed alive in
  memory (identical background instance ID across Tab 1 and Tab 2) executed a
  fresh native `GetSiteStatus` on `GetPageState` and adopted durable App Group
  `rev=2:off` without trusting cached state.
- **[verified, task 023 observation, 2026-12-25 UTC]** *Mobile return-to-Safari
  and window IDs (`023-bdd` B2, B5):* on `floor-mobile` (iPadOS `27.2.1`),
  `browser.windows` is present with `WINDOW_ID_NONE = -1`; leaving Safari to
  the containing app fired `windows.onFocusChanged(-1)`, and returning to
  Safari after durable `rev=2:off` mutation fired `window.focus` immediately
  (transitioning the page to `inert:rev=2:off:stopAndReveal`) followed `788 ms`
  later by `windows.onFocusChanged(activeWindowId)`
  ([section 30.9](30-inference-placement.md#309-measurements-and-decisions-still-needed)
  item 11).
- **[verified, task 023 observation, 2026-12-25 UTC]** *Background/native
  restart without containing app (`023-bdd` B6):* on both `floor-mobile` and
  `floor-mac` with the containing app terminated (`0` running app processes),
  Safari cold-launched `.appex`, recovered durable App Group state on
  `GetPageState`, and completed the concurrent native probe. Negative case
  noted on macOS: stale duplicate `pluginkit` registrations from prior build
  directories can cause Safari to load multiple `.appex` copies concurrently
  until duplicates are unregistered and Safari restarts.
- **[verified, task 023 observation, 2026-12-25 UTC]** *Concurrent native
  messaging (`023-bdd` B2):* Safari strictly **serializes**
  `browser.runtime.sendNativeMessage` per extension on **both** `floor-mobile`
  (`iPad Air M3`, iPadOS `27.2.1`: `Warmup` hold `805 ms`, queued
  `GetSiteStatus`/`Supersede`/`ItemBatch` entered `beginRequest` `3–4 ms` after
  `Warmup` exited) and `floor-mac` (`MacBook Air M4`, macOS `26.5.2`: `Warmup`
  hold `801 ms`, queued calls entered `beginRequest` `6–14 ms` after `Warmup`
  exited). The pre-specified section `30.2` fallback is therefore **active**
  for R1: JS local `warmingUp` flag for display-only `Paused(warmingUp)` popup
  replies, ~3 s synchronous iPadOS `Warmup` cap without closing
  `NSExtensionContext` mid-load, and single-decode early `deferred` `ItemBatch`
  replies bounding queued control-message delay during `ItemBatch` to at most
  one decode (queued native toggles still wait for an active `Warmup`).

*(Verified in R1 task `082a`, [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md):*
`"optional_host_permissions": ["https://*/*"]` with popup-gesture
`permissions.request` for imported site documents, and persistence of
`scripting.registerContentScripts` registrations across Safari restarts for
imported sites.*)*

## SitePlugin contract

Both kinds of plugin implement this contract, the bundled ones directly and
every imported document (R1+, [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md))
through the engine. It is a versioned TypeScript
package (`@unpolar/sites-contract` + `VERSION`) in `github.com/bajor/unpolar-sites`
([ADR-0038](adr/0038-site-plugins-repository.md),
[ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md)), pinned by
the product in `package.json` / `pnpm-lock.yaml` from
`github.com/bajor/unpolar-sites`. A plugin provides
capability/version, page matching, item discovery, bounded text-source
extraction, identity/revision, a snapshot hook for virtualized elements, and
the presentation anchors where the host dims an item. The host calls it and
owns lifecycle events and presentation. A request names
page session, content revision, request ID, deadline, preferences revision,
inference/policy generations and the activation token of the active tab. No
method exposes messaging, arbitrary native invocation, storage access or a
model loader to plugin code.

- Send eligible items to native code in the order of
  [section 29.9.1](29-device-performance.md#2991-per-post-wait-deadline-window-and-decision-cache),
  visible ones in bounded batches, never one message per visible item,
  posts below the viewport one at a time, one per message, and only from the foreground
  active tab
  ([active-tab scheduling](30-inference-placement.md#active-tab-scheduling)
  owns the queue bounds, the switch and the token rules).
- Snapshot an item's content before a virtualized element can be reused.
- Reject delayed results after navigation, text edits, reveal, turning the
  site or all filtering off, a model/policy generation change, or a change of
  the active tab, including a return to the same tab. Reveal and disable take
  precedence. Within a Safari browser session, keep manually revealed items
  revealed across same-tab reloads via a bounded per-tab/per-origin LRU of
  opaque `(incognito, tabId, origin, siteId, itemId)` keys in `browser.storage.session`
  (zero raw text or filter text; because Safari uses `spanning` mode across
  normal and Private Browsing windows, keying by `(sender.tab.incognito, sender.tab.id, origin)`
  and purging entries on `tabs.onRemoved` — especially when `incognito === true` —
  prevents private-tab reveals from persisting or leaking across tabs;
  the only `browser.storage.session` write allowed in the browser workspace).
- Render dim/reveal without deleting content, wrapping/moving React-owned
  child nodes, or breaking keyboard/accessibility access. Use a non-invasive
  attribute + CSS/Shadow-DOM host attached at a React-safe boundary, tracking
  **all mounted containers** (not only currently dimmed ones) in a
  `WeakMap<Element, { itemId, contentRevision, state }>`: on any
  `MutationObserver` event where a tracked container's extracted `itemId` or
  `contentRevision` changed (in-place DOM recycling on virtualized feeds such as
  X and Instagram), synchronously strip any existing dimming immediately,
  `unobserve` + re-`observe` the element with `IntersectionObserver`, and
  schedule fresh evaluation ([ADR-0064](adr/0064-architecture-review-hardening.md)).
  Assert behavior rather than a particular color or DOM structure.
- Separate **`EmptyText`** (valid item container found, caption/text absent —
  normal on Instagram photo posts: skip inference and do **not** dim or mark
  the page `Degraded`) from **`Degraded`** (supported view matched, zero
  valid containers after feed load or structural extraction contract broken,
  which dims nothing on that page while other plugins continue;
  [ADR-0064](adr/0064-architecture-review-hardening.md)). Missing/ambiguous
  text yields an explicit unsupported representation. A video's available
  captions/title are text evidence, not audiovisual classification; on
  Instagram, truncated `... more` captions and image/video-only posts are
  disclosed as caption-only limits.
- Bound extraction to the item text byte cap
  ([capture window](09-data-architecture.md#capture-window))
  before constructing a large page string. Apply cross-language Unicode and
  UTF-8 fixtures here; the rendered format-2 prompt is checked against the
  model's context separately (TOK-01, DEC-02).
- A broken site plugin reports degraded extraction and dims nothing. Other site
  plugins continue. Do not infer that an empty extraction means the page is safe.
- **Live-site verification gate (Desktop + Mobile, added 2026-12-30):** synthetic
  unit fixtures alone cannot detect upstream DOM migrations (such as X's move
  to XDS without legacy `data-testid` attributes or Instagram's headerless Home
  cards and dialog-portal comments). Every release of a bundled plugin in
  `github.com/bajor/unpolar-sites` must be verified against live logged-in
  Desktop macOS Safari and Mobile iPadOS Safari sessions across every supported
  surface (feed, thread/permalink, and expanded comments where supported),
  confirming zero `Degraded` outcomes on valid posts, zero author/chrome leaks
  (`SITE-01`), and stable item identities/anchors across passes, while
  committing strictly synthetic EN+PL DOM fixtures (`HYG-01`, never real user
  text, handles, cookies, or screenshots).

## Compatibility and resilience

A new enum case or optional field is not automatically compatible. Test old and
new producers/consumers and capability negotiation with real generated bindings.
Unknown required capability means unsupported, not guessed behavior. A site ID
this app version does not know follows the rule in
[section 7](07-module-catalog-contracts.md#common-contract-vocabulary). A saved
document whose `format` this version does not read, for example one stored by a
newer version of the app, is unsupported, not guessed: its status is
`Unsupported(format)` and it does not run even while its switch is on. Platform
permission loss, private browsing/profile separation, service-worker unload,
request cancellation, app-not-running and native extension termination are required
scenarios, alongside each site's captured synthetic DOM fixtures.

**Acceptance:** delayed inference cannot re-dim manually revealed or replaced
content; bridge retries do not duplicate work; no model/network/persistence
logic exists in a site plugin; on a site that is off, a plugin of either kind
reads, sends and dims nothing; turning a site off on an open page
reveals its dimmed items and no late result re-dims them; adding a bundled site changes only its plugin directory, `plugin.json` and
fixtures (in `github.com/bajor/unpolar-sites`), the pinned `pnpm-lock.yaml` / `sites`
entry in `github.com/bajor/unpolar`, its journeys and the generated catalog and
manifest, without a new global implementation directory.

For defaults (REQ-SITE-CHOICE, [ADR-0041](adr/0041-sites-on-by-default.md)),
each case gives the starting state, the event and the expected result:

| Case | Given | When | Then |
|---|---|---|---|
| Fresh install | No stored preferences; X and Instagram in the catalog ([ADR-0062](adr/0062-r1-bundles-x-and-instagram.md)) | The user accepts the agreement and opens the popup | Filtering is on, both X and Instagram are on and not marked new, each shows `NeedsSafariAccess` (or "On where Safari allows unpolar." while Safari's access is `unknown`) and reads nothing until Safari allows it |
| Fresh install, allowed (R1 free inference) | As above, Safari allows x.com or instagram.com, no filter on that domain | A feed loads on x.com or instagram.com | The plugin has no work: it reads nothing, sends no inference request, dims nothing, and keeps only the revision check of item 4; the popup shows the no-filter line |
| Agreement missing | Fresh install, agreement not accepted | A page loads on x.com | `Paused(agreementMissing)`; only the bounded authorization handshake (`1` JS↔JS `GetPageState` + at most `1` coalesced native `GetSiteStatus` control check); `0` extracted items, `0` inference/item native messages and `0` dimming |
| Filtering off | X on | The user turns all filtering off | X shows `Paused(filteringOff)`; dimmed items are revealed; the site switches stay on |
| Denied permission | X on; Safari set to Deny for x.com | A page loads on x.com | `NeedsSafariAccess`; no unpolar code reads the page; the stored choice is unchanged, and allowing it in Safari later starts the site without another unpolar switch |
| Denied import access | A confirmed import, the user declines Safari's prompt from Allow | A page loads on the document's host | `NeedsSafariAccess`; the engine is not registered; the switch stays on |
| Upgrade, new site | The user turned X off; an update adds plugin Z | The updated extension first answers site state | Z is on and marked new; X stays off |
| Upgrade, Safari allows all websites | Safari set to allow the extension on every website; an update adds plugin Z | The first page loads on Z's site | Z reads the page at once, before the user has seen its "New" marker; the run records that first load ([section 18](18-risks-and-unknowns.md)) |
| Upgrade, active bundled default fixed | User uses bundled X (effectively active: not in `removedBundledSiteIds` and no domain held by a saved import; `On` or `Off`) | An app update ships an updated bundled X plugin covering the same domains | Active bundled X automatically refreshes to the updated plugin code while preserving its stored `On`/`Off` switch and domain filter questions ([ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)) |
| Upgrade, active bundled default adds a domain already held by an import | User uses bundled X (`x.com`) and also has a saved imported document covering `d` (`On` or `Off`) | An app update expands bundled X's `matches` to also claim `d` | By the `effectivelyActive` predicate ([section 7](07-module-catalog-contracts.md#important-boundaries)), the user's saved imported document stays active (app updates never touch imported documents) and conflicting bundled X is suppressed until the user removes the colliding import or confirms **Restore defaults**, preserving the one-adapter-per-domain invariant |
| Upgrade, removed default or imported override | User removed bundled X (`removedBundledSiteIds` contains `x`), optionally replacing `x.com` with an imported JSON document | An app update ships an updated bundled X plugin | The update leaves `removedBundledSiteIds` and the imported document untouched; bundled X stays removed/inert until the user explicitly confirms **Restore defaults** |
| Upgrade, new bundled plugin on occupied imported domain | User already saved an imported document covering domain `d` (`On` or `Off`); an update adds bundled plugin Z covering `d` | The updated app or extension evaluates site state | The user's imported document stays active (no `Superseded` state) and conflicting bundled plugin Z stays suppressed until the user removes the imported document or confirms **Restore defaults** |
| Removal and re-import | An imported site (or bundled default) the user turned off, then removed | The user pastes the same text again and confirms (or confirms **Restore defaults**) | Its stored `Off` choice was dropped after committing the removal/tombstone, so the site starts on; domain filter questions stayed preserved throughout |
| Local reset | User has imported documents and removed-default tombstones | User runs local reset (`041a`) | `ImportedSiteRevision` resets atomically to empty `documents: []` and `removedBundledSiteIds: []` with `previousRevision + 1`, restoring fresh-install defaults |
| Downgrade | A stored choice names a `SiteId` this version does not know | Any | The choice is preserved and inactive, and no site runs for it |

For imported sites: a document that breaks any rule of
[the shape above](#the-site-document) is refused with the field that failed and
nothing is stored; a document whose patterns overlap another plugin's is
refused; a confirmed import is saved on and reads nothing until Safari grants
its hosts; the same text always gives the same site and
changed text gives a different one; no code path evaluates, compiles or injects
a document's text; the app issues no request to import; and removing an
imported site reveals its dimmed items.
