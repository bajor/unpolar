---
id: "080a-bdd"
trail: J
repository: github.com/bajor/unpolar
depends_on: ["080a"]
verifies: "080a"
status: Deferred
---
# 080a-bdd. Gherkin scenarios for 080a: Validate site documents in the app

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [080a](080a-site-document-in-the-app.md) enforces every rule of
the site document at construction in the app, agrees with the sites
repository's validator on the pinned fixtures, and saves an imported site
with no site choice, so it is on, under the
[follow-up protocol](../bdd-follow-ups.md). The import screen arrives with
task 081, so these scenarios drive `SiteDocument` and
`ImportedSiteTransition` through the module's public API.

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 080a](080a-site-document-in-the-app.md) and the sources its Read
  first lists

## Behavior scenarios

Every scenario carries `@task-080a` and `@REQ-IMPORTED-SITES`; B6 also
carries `@REQ-SITE-CHOICE`.

- **B1.** Given each conformance fixture at the pinned sites tag, when a
  `SiteDocument` is constructed from its bytes, then the valid example is
  accepted, and each refusal fixture is refused naming the field and the
  limit that the fixture names, with nothing stored.
- **B2.** Given a document whose match pattern overlaps a bundled plugin's
  in the generated catalog, and another that overlaps a saved imported
  document, when each is constructed, then it is refused naming the plugin
  it collides with.
- **B3.** Given 32 saved imported documents, when a 33rd valid document is
  saved through `ImportedSiteTransition`, then it is refused naming the
  limit, and the 32 stay unchanged.
- **B4.** Given a valid document saved twice with identical bytes, when the
  saved sites are listed, then one imported site exists, with one `SiteId`,
  and it is on, because the import wrote no site choice; given the same
  document with one changed byte, saved once the first is removed, then it
  has a different `SiteId` and is also on.
- **B5.** Given a saved imported site and fixture collected rows that carry
  its `SiteId`, when the site is removed through `ImportedSiteTransition`,
  then no copy of the document remains and every one of those rows remains.
- **B6.** Given a saved imported document turned off and a fixture catalog
  that gains a bundled plugin matching one of its patterns, when
  `AdoptCatalog` runs, then the bundled plugin is off and the document is
  `Superseded`, and removing the document leaves the bundled plugin off.

## Architecture scenarios

- **A1.** Given the commit under test, when DEP-01 and PURE-01 run, then
  `SiteDocument` and `ImportedSiteTransition` live in the `filter-settings`
  Domain and import no platform, network, storage or clock API.
- **A2.** Given a fixture source file in another module that constructs an
  imported `SiteId` directly, when it is compiled, then the build fails,
  because only `SiteDocument` construction creates one.
- **A3.** Given a fixture diff that moves the sites pin in `pnpm-lock.yaml`,
  when the protected-path policy check runs on it, then it reports the pin
  as protected, so the build waits for a maintainer (POL-01, PKG-01).
- **A4.** Given the construction of every conformance fixture, when the
  app's network traffic is observed, then it makes no request, because the
  app fetches no document.

## Seeded deviations

On disposable branches:

- Accept a document of 8,193 bytes: B1 fails.
- Skip the overlap check against the generated catalog: B2 fails.
- Write an off choice for a new import: B4 fails.
- Delete the site's collected rows on removal: B5 fails.
- Derive the bundled plugin's off from the document, not commit it: B6 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1 to A4 and the deviations above.
