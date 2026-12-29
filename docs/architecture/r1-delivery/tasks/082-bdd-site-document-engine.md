---
id: "082-bdd"
trail: J
repository: github.com/bajor/unpolar-sites
depends_on: ["082"]
verifies: "082"
status: Deferred
release: R5
---
# 082-bdd. Gherkin scenarios for 082: The site-document engine

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R5 (gated by `BYOM-01`, after R2 and the owner's June 2027 talk, or earlier if R2 finishes ahead of schedule; [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)), and does not run in R1, R2 or R3.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [082](082-site-document-engine.md) extracts items from any valid
document within the caps, reports degraded extraction instead of guessing,
and holds no host behavior, under the
[follow-up protocol](../bdd-follow-ups.md). The scenarios run on the runner
that [036a-bdd](036a-bdd-sites-repository.md) qualified for this repository,
over synthetic DOM fixtures without a browser.

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 082](082-site-document-engine.md) and the sources its Read first lists
- [The site-document engine](../../06-plugin-architecture.md#the-site-document-engine)

## Behavior scenarios

Every scenario carries `@task-082` and `@REQ-IMPORTED-SITES`.

- **B1.** Given the valid example document and its synthetic fixture page,
  when the engine runs one pass, then each item's text is the text of its
  `text` selectors in order, joined with one newline, and each item has its
  own identity.
- **B2.** Given an item whose text is longer than `item_text_byte_cap`, when
  the engine extracts it, then the extracted text holds at most
  `item_text_byte_cap` bytes.
- **B3.** Given the worst allowed document, 8 rules of one container and
  four text selectors, over the synthetic 200-item feed, when the engine
  runs one pass, then it makes 40 queries and every extraction stays within
  the cap (PERF-06).
- **B4.** Given a rule that matches no element, and separately an element
  with no text, when the engine runs, then it reports `Degraded` for the
  page and never an empty extraction as a safe page.
- **B5.** Given a document holding a selector outside the grammar, when it
  is handed to the engine, then the engine refuses it through the task 080
  validator and no DOM query runs.

## Architecture scenarios

- **A1.** Given the engine's source and built bundle, when SITE-02's lint
  runs, then it finds no `eval`, `new Function`, `Blob` or `data:` script
  URL and no dynamic import of document text.
- **A2.** Given the engine package, when it is type checked against the
  `SitePlugin` contract, then it implements the contract as a bundled
  plugin does and imports no messaging, storage or presentation API.
- **A3.** Given a document that the task 080 validator refuses for any rule,
  when it is handed to the engine, then the engine refuses it with the same
  field and limit, because it re-validates through that validator and holds
  no second decoder.
- **A4.** Given an engine pass over the fixture feed with fakes at the
  network and storage boundaries, when the pass completes, then neither fake
  received a call.

## Seeded deviations

On disposable branches:

- Join the text selectors' text with a space: B1 fails.
- Query the selectors once per item instead of once per pass: B3 fails.
- Return an empty extraction for a rule that matches nothing: B4 fails.
- Skip re-validation before the first DOM query: B5 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A4 and the deviations above.
