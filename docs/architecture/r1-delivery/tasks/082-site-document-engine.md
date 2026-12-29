---
id: "082"
trail: J
repository: github.com/bajor/unpolar-sites
depends_on: ["080-bdd"]
status: Deferred
release: R5
---
# 082. Build the site-document engine

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R5 (gated by `BYOM-01`, after R2 and the owner's June 2027 talk, or earlier if R2 finishes ahead of schedule; [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)), and does not run in R1, R2 or R3.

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

## Verification and evidence

Engine fixture tests with the worst allowed document (8 rules of 4 selectors) over a synthetic 200-item feed: 40 queries per pass, bounded extraction, `Degraded` on a rule that matches nothing, and selectors outside the grammar never reaching a query. SITE-02's lint finds no `eval`, `new Function`, `Blob` or `data:` script URL, or dynamic import of document text.

## Stop conditions

Do not evaluate, compile, inject or dynamically import a document's text. Do not let a document widen a cap, name an address, reach storage or choose a model. Do not add messaging or presentation to the engine; the host owns them.

## Acceptance

The engine extracts items from any valid document within the caps, reports degraded extraction instead of guessing, and holds no host behavior.
