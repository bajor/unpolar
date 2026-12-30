---
id: "080"
trail: J
repository: github.com/bajor/unpolar-sites
depends_on: ["045"]
status: Done
completed_at: 2026-12-30
completed_commit: "b0ba01737b99be2dd01eb3e09058119ac6786b76"
completed_ref: "https://entire.com/gh/bajor/-/trails/324/changes/unpolar-sites/12"
---
# 080. Define the site document format, its validator and its fixtures

**Promoted to R1, 2026-12-30** ([ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)):
active in R1 immediately after `045`, shipping the declarative `format: 1`
site-document contract, strict validator, conformance fixtures, and
`documents/` format guide in `github.com/bajor/unpolar-sites`.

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
4. Bump `packages/contract/VERSION` (`1` -> `2`), `CONTRACT_VERSION`, and
   `packages/contract/package.json` major version (`REL-02`), and extend
   `tools/sites/{release_tags.py,release.py,protected-paths.yaml,source_checks.py}`
   and `.agents/skills/verify-sites-contract` so R1 admits and protects
   `SiteDocument`, `packages/contract/conformance/**`, and `documents/**`
   while packing conformance fixtures and `documents/` into the immutable
   `v2.0.0` `@unpolar/sites` release tarball (still forbidding
   `plugins/youtube`, collection/minus controls, dynamic code, and
   `optional_host_permissions` inside `plugin.json`).

## Verification and evidence

SITE-02's validator cases, with one seeded violation per rule recorded with the input that failed; the published-document check fails a document that does not validate or extracts nothing from its fixture page.

## Stop conditions

Do not loosen a limit to admit a document, add a field the section 6 table does not define, or publish a document that carries a question, an answer, a threshold or prose beyond its name.

## Acceptance

The format, its validator and its fixtures exist in one versioned place, every rule has a refusal fixture, and the documents folder holds only validated documents.
