---
id: "080a"
trail: J
repository: github.com/bajor/unpolar
depends_on: ["038", "045a", "080"]
status: Done
completed_at: 2026-12-30
completed_commit: "9933de564a111f2fe179545ac0798895dae84aaa"
completed_ref: "https://entire.com/gh/bajor/-/trails/333/changes/unpolar/59"
---
# 080a. Validate site documents in the app and keep their revision

**Promoted to R1, 2026-12-30** ([ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)):
active in R1 right after `038`, `045a`, and `080`, enforcing one active site
adapter per `RegistrableDomain`, uniform removal of bundled defaults via
tombstones, `RestoreDefaultSites`, and filter preservation on adapter removal.

**[design choice]** The app's own validator decides what is saved, and it agrees with the sites repository's validator because both pass the same pinned fixtures.

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0035](../../adr/0035-imported-site-plugins.md) and [ADR-0038](../../adr/0038-site-plugins-repository.md)
- [The site document](../../06-plugin-architecture.md#the-site-document)
- [`SiteDocument` and `ImportedSiteTransition`](../../07-module-catalog-contracts.md#important-boundaries)
- [SITE-02 in the gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Move the sites pin to the tag of task 080 (or 082) in a protected change.
2. Implement `SiteDocument` construction in `filter-settings` Domain: strict
   decoding, every field limit, the selector grammar, the pinned Public Suffix
   List `RegistrableDomain` resolution, the **one-adapter-per-domain**
   collision check against active (non-removed) bundled catalog plugins and
   currently saved imported documents, the SHA-256 identity and the imported
   `SiteId` namespace, which nothing else constructs. It passes the pinned
   conformance fixtures with the field and limit each one names.
3. Implement `ImportedSiteRevision` (`Sensitive/imported-sites.v1.json`,
   `PRIV-03`, part of R1's 6-component `EffectiveStateRevision`) and
   `ImportedSiteTransition`: at most 32 imported documents saved, every
   confirmed import saved with no stored choice (so it starts **On**),
   identical bytes idempotent, `RemoveImportedSite(SiteId)` leaving no copy,
   `RemoveBundledSite(SiteId)` recording a tombstone in
   `removedBundledSiteIds` that frees the bundled default's domain(s) for
   custom imports while keeping domain filters intact, and
   `RestoreDefaultSites(catalog)` clearing tombstones and replacing only
   colliding imported documents on default domains (while preserving all
   non-colliding imported sites and all domain filters). Update `SiteStatus`
   to cover `Unsupported(format)` and drop `Superseded(SiteId)`.

## Verification and evidence

SITE-02's construction and property cases, with one seeded violation per rule recorded with the input that failed; the Swift validator passes every pinned fixture; `SiteStatus` property tests cover a saved document whose `format` this version does not read.

## Stop conditions

Do not add a fetch, a rename command, a repair or default-filling path, or a third validator. Do not relax a limit to admit a fixture.

## Acceptance

Every rule of section 6 is enforced at construction in the app, each rejection names its field and limit, the pinned fixtures pass, and an imported `SiteId` exists only for a document the user confirmed.
