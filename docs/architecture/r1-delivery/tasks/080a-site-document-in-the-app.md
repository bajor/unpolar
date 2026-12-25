---
id: "080a"
trail: J
repository: github.com/bajor/unpolar
depends_on: ["079-bdd", "080-bdd"]
status: Deferred
release: R3
---
# 080a. Validate site documents in the app and keep their revision

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R3 (gated by `BYOM-01`, after R2 and the owner's June 2027 talk, or earlier if R2 finishes ahead of schedule; [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)), and does not run in R1 or R2.

**[design choice]** The app's own validator decides what is saved, and it agrees with the sites repository's validator because both pass the same pinned fixtures.

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0035](../../adr/0035-imported-site-plugins.md) and [ADR-0038](../../adr/0038-site-plugins-repository.md)
- [The site document](../../06-plugin-architecture.md#the-site-document)
- [`SiteDocument` and `ImportedSiteTransition`](../../07-module-catalog-contracts.md#important-boundaries)
- [SITE-02 in the gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Move the sites pin to the tag of task 080 in a protected change.
2. Implement `SiteDocument` construction in `filter-settings` Domain: strict
   decoding, every field limit, the selector grammar, the overlap check against
   the generated catalog and the current revision, the SHA-256 identity and the
   imported `SiteId` namespace, which nothing else constructs. It passes the
   pinned conformance fixtures with the field and limit each one names.
3. Implement `ImportedSiteTransition`: at most 32 saved, every import saved
   off, identical bytes idempotent, and removal that leaves no copy.

## Verification and evidence

SITE-02's construction and property cases, with one seeded violation per rule recorded with the input that failed; the Swift validator passes every pinned fixture; `SiteStatus` property tests cover a saved document whose `format` this version does not read.

## Stop conditions

Do not add a fetch, a rename command, a repair or default-filling path, or a third validator. Do not relax a limit to admit a fixture.

## Acceptance

Every rule of section 6 is enforced at construction in the app, each rejection names its field and limit, the pinned fixtures pass, and an imported `SiteId` exists only for a document the user confirmed.
