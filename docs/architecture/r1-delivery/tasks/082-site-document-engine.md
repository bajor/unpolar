---
id: "082"
trail: J
repository: github.com/bajor/unpolar-sites
depends_on: ["080"]
status: Done
completed_at: 2026-12-30
completed_commit: "8974d87d2fcca535b07071fa74cf05e5fee9152f"
completed_ref: "https://entire.com/gh/bajor/-/trails/325/changes/unpolar-sites/13"
---
# 082. Build the site-document engine

**Promoted to R1, 2026-12-30** ([ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)):
active in R1 immediately after `080`, shipping the bundled `SitePlugin`
site-document engine in `github.com/bajor/unpolar-sites` (packed into the next
immutable `v2.*` `@unpolar/sites` release tag per `REL-02`: `v2.0.0` if merged
together with `080`, or `v2.1.0` if merged separately after `080`).

**[design choice]** One content script reads every document; the document supplies selectors and nothing else, and the engine is a plugin like any other.

## Read first

- [Agent protocol](../agent-protocol.md)
- [The site-document engine](../../06-plugin-architecture.md#the-site-document-engine), [ADR-0035](../../adr/0035-imported-site-plugins.md) and [ADR-0038](../../adr/0038-site-plugins-repository.md)
- [SitePlugin contract](../../06-plugin-architecture.md#siteplugin-contract)
- [SITE-02 and the sites repository's gates](../../20-enforcement.md#209-the-sites-repository)

## Deliver

1. Implement the engine as one `SitePlugin` that, for any valid document,
   discovers items by its `container` selectors, extracts the text of its
   `text` selectors in order, joined with one newline and bounded by
   `item_text_byte_cap`, gives each item an identity, and supplies the
   presentation anchors.
2. Report `Degraded` when a rule matches no element or an element has no text;
   never report an empty extraction as a safe page.
3. Re-validate a document with the task 080 validator before it reaches any DOM
   query.
4. Extend `tools/sites/release_tags.py` (`SHIPPED_PATH_PATTERNS`),
   `tools/sites/release.py` (tarball staging and package `exports`), and
   `tools/sites/protected-paths.yaml` so `packages/site-document-engine/**` is
   protected, triggers immutable `REL-02` releases, and ships inside the
   `@unpolar/sites` tarball.

## Verification and evidence

Engine fixture tests with the worst allowed document (8 rules of 4 selectors) over a synthetic 200-item feed: 40 queries per pass, bounded extraction, `Degraded` on a rule that matches nothing, and selectors outside the grammar never reaching a query. SITE-02's lint finds no `eval`, `new Function`, `Blob` or `data:` script URL, or dynamic import of document text.

## Stop conditions

Do not evaluate, compile, inject or dynamically import a document's text. Do not let a document widen a cap, name an address, reach storage or choose a model. Do not add messaging or presentation to the engine; the host owns them.

## Acceptance

The engine extracts items from any valid document within the caps, reports degraded extraction instead of guessing, and holds no host behavior.
