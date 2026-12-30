---
type: ADR
status: Proposed
amends: "0028 (site plugins are bundled code only)"
amended_by: "0038, 0041 (an import is saved on; supersession keeps choices), 0044 (R1 bundles only x), 0046 (redaction also removes handles and the names the tagger finds), 0055 (deferred until after the mid-2027 milestone), 0062 (R1 bundles x and instagram), and 0098 (promoted back to R1; uniform removable defaults with Restore defaults, one adapter per registrable domain, filters kept on removal, no Superseded state, and (i) AI instructions)"
---
# ADR-0035: An imported site plugin is a document the user pastes

**Amended on 2026-11-29 by [ADR-0041](0041-sites-on-by-default.md):** a confirmed import is now saved on, and a document a bundled plugin replaces keeps the user's choice.

**Amended on 2026-12-08 by [ADR-0062](0062-r1-bundles-x-and-instagram.md):**
R1 bundles X and Instagram; this replaces ADR-0044's X-only scope. YouTube
remains unscheduled. Earlier decisions below are historical.

**Amended on 2026-11-29 by [ADR-0044](0044-r1-bundles-only-x.md):** R1 bundles only the `x` plugin; YouTube is a later site with no release scheduled.

**Amended on 2026-11-29 by [ADR-0046](0046-redact-handles-and-names.md):** redaction also removes handles and the personal names Apple's name tagger finds, which is not every name, so a document can still put a person's name in a stored row. The text below is kept as decided then.

## Context

[ADR-0028](0028-site-plugins-and-site-choice.md) gave each website one bundled
plugin: reviewed TypeScript in the signed extension, listed in the
`content-filtering` registry's `sites` field, turned on and off per site.
REQ-SITE-CHOICE said plugins are never downloaded. unpolar therefore filters
only the websites the project writes a plugin for: `x` and `youtube` in R1.

**[user requirement, 2026-11-25]** The product owner asked that the user add a
site themselves. The app shows a link to where a site filter is published; the
user copies its text and pastes it into the app; the app validates it, keeps it
once and does not fetch it again; the user switches that site on and off like
any other. The owner chose pasting over fetching ("maybe only by hand, without
those links"), asked for validation, and refused a rename: the name comes from
the pasted text.

Three published rules decide what that text can be.

**[verified, MDN, 2026-11-25]** A content script registered at run time runs
only code that is already in the extension: the `js` property of a registered
content script is an "Array of path to JavaScript files in the extension
package to inject into matching pages". There is no property for inline code
([RegisteredContentScript](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/API/scripting/RegisteredContentScript)).

**[verified, Chrome documentation, 2026-11-25]** In Manifest V3 "all of your
extension's logic must be part of the extension package", "You can no longer
execute external logic using `executeScript()`, `eval()`, and `new Function()`",
and the `extension_pages` content security policy admits only `self`, `none`
and `wasm-unsafe-eval` for `script-src`
([improve extension security](https://developer.chrome.com/docs/extensions/develop/migrate/improve-security)).
The sentence about remotely hosted files cites the Chrome Web Store policy; the
API and policy limits above are the manifest format's.

**[verified, Apple, 2026-11-25]** App Store review guideline 2.5.2: "Apps
should be self-contained in their bundles, and may not read or write data
outside the designated container area, nor may they download, install, or
execute code which introduces or changes features or functionality of the app,
including other apps."
([App Store Review Guidelines](https://developer.apple.com/app-store/review/guidelines/)).

An imported site filter therefore cannot be a script. It can only be data that
code already inside the signed extension reads.

## Decision

**[user requirement, 2026-11-25; design choice where marked]**

1. **Two kinds of site plugin.** A *bundled* plugin stays exactly what ADR-0028
   defined. An *imported* plugin is one JSON document, the **site document**,
   that the user pastes into the containing app. One bundled content script,
   the **site-document engine**, reads every imported document; no imported
   text is ever evaluated, compiled or injected as code.
2. **The document is data and nothing else [design choice].** It declares a
   format version, a name, the match patterns of the site, and the selectors of
   the items and of the text inside them. It cannot name an address to call, a
   script, a file, a store or a budget, and it carries no prose except its name,
   so it cannot describe itself falsely. Its fields, limits and selector grammar
   are defined once, in [section 6](../06-plugin-architecture.md#the-site-document).
3. **Pasted, never fetched [user requirement].** The app has no import
   downloader. It shows a link to the document format's guide in the public
   repository, and the user brings the text in by paste. Nothing re-reads the
   source later, so an imported site cannot change behind the user: a new
   version of a document is a new import that the user pastes and confirms.
4. **The name comes from the document [user requirement].** The app shows the
   document's `name` and never lets the user edit it. Identity is the SHA-256
   of the document bytes **[design choice]**, so the same text is always the
   same site and changed text is a different site, which starts off like any
   other new site (REQ-SITE-CHOICE).
5. **Validate, then show, then confirm [design choice].** The app decodes the
   document strictly, enforces every limit of section 6, refuses match patterns
   that overlap another plugin's, and then shows the user the name, the exact
   patterns, the exact selectors and the digest. The site is saved only after
   the user confirms, and it is saved off.
6. **The user's grant is the host gate.** An imported site reads a page only
   under the four conditions of
   [section 6](../06-plugin-architecture.md#choosing-sites), the fourth being
   Safari's per-website access, which the user gives for the document's hosts.
   The extension registers the engine for an imported site's patterns only
   while that site is on and its access is granted.
7. **Everything after extraction is unchanged.** An item from an imported site
   is asked the user's own filters, covered by the same filter gate, captured
   with the same byte cap, storage window, redaction and paired OK sample, and
   revealed by the same precedence rules. The document changes which page
   elements are read, nothing else.
8. **The project publishes no catalog of documents [design choice, pending
   the owner's confirmation].** Section 2.0 says the app shows a link to where
   site filters are published. The project publishes the format, the limits and
   a fixture example at that link, and nothing else: it does not host, review,
   rank or recommend anyone's document, because an endorsed list of filters is
   the authors' filter, which section 2.0 itself forbids (REQ-AGENCY). Anyone
   else publishes their document where they like. A curated list is a separate
   decision, with its own review and its own liability; section 18 tracks it.
   The app states that unpolar did not review an imported document.
9. **Imported documents are the user's sensitive data.** What a user filters
   can reveal their opinions, so the imported-site revision is stored and
   protected exactly like the filter revision: the App Group container, out of
   backups, iOS protection `complete` (REQ-SENSITIVE-BY-DEFAULT, PRIV-03).
   Whether it also syncs is an R3 question, listed in section 18: the R3 sync
   line covers settings and filters, and until the owner adds documents to it
   a document stays on the device where it was pasted.
10. **It ships in R1** with the rest of filtering
    ([section 25.4](../25-roadmap.md#254-releases-after-bootstrap)).

Rejected:

- **An imported script, in any language.** The three rules above forbid it:
  registered content scripts run packaged files only, Manifest V3 removes the
  string and `eval` routes, and guideline 2.5.2 forbids downloaded code that
  changes what the app does.
- **Fetching the document from its URL in the app.** The owner chose paste.
  Fetching adds a transport, certificate and redirect surface (SEC-02), a
  silent-update question and a source that can answer differently later, and
  buys only the typing the user avoids. A paste is also the honest description
  for review: the app downloads nothing.
- **A user-editable name.** The owner refused it. A name the user may rewrite
  separates what a document is called from what it does.
- **Signing imported documents.** The project would then decide whose
  documents run, which is the endorsement rejected in item 8, and a user key
  (as in [section 32.4](../32-secure-training-model-delivery.md#324-signed-release-and-trust))
  proves only that the user pasted it, which the import already proves.
- **A declarative document for the bundled plugins too.** X and YouTube need
  snapshotting of virtualized items and site-specific identity work that a
  selector list cannot express. One engine for imported documents and reviewed
  code for bundled plugins keeps each rule in one place without weakening the
  bundled path.
- **Per-document permissions beyond Safari's.** Safari already asks the user
  per website and keeps that setting; a second unpolar-only grant would be a
  second authority over the same decision.

## Consequences

- Section 2 adds REQ-IMPORTED-SITES and rewords REQ-SITE-CHOICE, which no
  longer says that every site plugin is bundled, and REQ-SENSITIVE-BY-DEFAULT,
  which adds imported documents.
- The extension's manifest must declare optional host access, one
  `https://*/*` entry in Manifest V3's `optional_host_permissions` (the MDN
  page quoted below names Manifest V2's `optional_permissions`; section 6
  already treats the Safari behaviour of the V3 key as an assumption to
  check), because a requested origin has to be declared in advance. SITE-01
  now reads: no `<all_urls>` and no host outside the catalog
  in the *required* host permissions, and no optional entry other than that
  one. It grants nothing by itself: Safari asks the user per website, and the
  extension requests only the patterns of a document the user saved and turned
  on (SITE-02). The widening is real and bounded there, not in the manifest.
  **[verified, MDN, 2026-11-25]** "The permissions requested must be listed in
  the extension's `optional_permissions` key" and "The extension can only make
  the request inside the handler for a user action"
  ([permissions.request](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/API/permissions/request)),
  so the request belongs to the popup's switch, not to the app.
- `filter-settings` owns the imported-site revision next to the preferences and
  filter revisions; `content-filtering` owns the engine; the site catalog stays
  generated from the registry and covers bundled plugins only (GEN-01).
- A badly written document reads the wrong elements, and a hostile one reads
  elements the user did not expect: redaction removes links, addresses, e-mail
  addresses and numbers, not names, so a document can put a person's name in a
  stored row. It cannot read more text per item, store more, send anything or
  run anything, and the site status shows degraded extraction. The preview
  states what the document reads before it is saved (section 6), the rows stay
  the user's own sensitive data (PRIV-01, PRIV-03), and the app says that
  results can be wrong (section 31.5).
- **[assumption]** Apple's review accepts a pasted declarative document
  interpreted by bundled code. Nothing is downloaded and no logic is added, but
  section 6 already requires the real current guidelines to be applied rather
  than assumed; record the review outcome before R1 ships.
- Removing an imported site unregisters its engine and reveals what it dimmed.
  It does not delete the rows collected there: those belong to the user and are
  removed on the Collected data screen
  ([section 31.7](../31-privacy-consent-and-legal-notices.md#317-collected-data-see-remove-and-count)).

## Verification

Gate SITE-02, with SITE-01, PERF-04, PERF-06, PRIV-01, PRIV-03, BUDGET-04 and
SMK-01 journeys, in [section 20](../20-enforcement.md#203-gate-catalog).
Contracts `SiteDocument`, `ImportedSiteTransition`, `SiteId` and `SiteStatus` in
[section 7](../07-module-catalog-contracts.md). Specification:
[section 6](../06-plugin-architecture.md). Delivery: tasks 080 to 082 in the
[R1 backlog](../r1-delivery/README.md).
