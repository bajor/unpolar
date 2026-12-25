---
id: "080"
trail: J
repository: github.com/bajor/unpolar-sites
depends_on: ["045-bdd", "BYOM-01", "ENG-05"]
status: Deferred
release: R3
---
# 080. Define the site document format, its validator and its fixtures

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R3 (gated by `BYOM-01`, after R2 and the owner's June 2027 talk, or earlier if R2 finishes ahead of schedule; [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)), and does not run in R1 or R2.

**[design choice]** A pasted document is either completely valid or refused with the field that failed, and one fixture set holds every validator to that rule.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Release scope](../../25-roadmap.md#254-releases-after-bootstrap), [ADR-0035](../../adr/0035-imported-site-plugins.md) and [ADR-0038](../../adr/0038-site-plugins-repository.md)
- [The site document](../../06-plugin-architecture.md#the-site-document) and [importing a site](../../06-plugin-architecture.md#importing-a-site)
- [SITE-02 and the sites repository's gates](../../20-enforcement.md#209-the-sites-repository)
- [Site document example](../../specs/site-document.example.json)

## Deliver

1. Add the machine-readable format: the schema, the limits and the selector
   grammar of [section 6](../../06-plugin-architecture.md#the-site-document),
   with conformance fixtures holding the valid example and one refusal per rule,
   each naming the field and the limit it breaks.
2. Implement the TypeScript validator as a pure function that passes every
   fixture: strict decoding, every field limit and the grammar.
3. Add `documents/` with the format guide and the fixture example document,
   each document with a synthetic fixture page from which it extracts at least
   one item, and the check that runs on every document there.

## Verification and evidence

SITE-02's validator cases, with one seeded violation per rule recorded with the input that failed; the published-document check fails a document that does not validate or extracts nothing from its fixture page.

## Stop conditions

Do not loosen a limit to admit a document, add a field the section 6 table does not define, or publish a document that carries a question, an answer, a threshold or prose beyond its name.

## Acceptance

The format, its validator and its fixtures exist in one versioned place, every rule has a refusal fixture, and the documents folder holds only validated documents.
