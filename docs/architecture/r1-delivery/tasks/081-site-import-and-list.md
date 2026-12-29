---
id: "081"
trail: J
repository: github.com/bajor/unpolar
depends_on: ["080a-bdd"]
status: Deferred
release: R5
---
# 081. Paste, preview and manage imported sites in the app

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R5 (gated by `BYOM-01`, after R2 and the owner's June 2027 talk, or earlier if R2 finishes ahead of schedule; [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)), and does not run in R1, R2 or R3.

**[design choice]** The user sees exactly what the document says before it is saved, and the app never renames it or fetches it; a confirmed import is on, like every site.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Importing a site](../../06-plugin-architecture.md#importing-a-site) and [ADR-0035](../../adr/0035-imported-site-plugins.md)
- [Product intent](../../02-product-business-architecture.md#20-product-intent-and-user-control), REQ-IMPORTED-SITES
- [Sensitive by default](../../31-privacy-consent-and-legal-notices.md#sensitive-by-default) and [notices](../../31-privacy-consent-and-legal-notices.md#315-notices-and-consent-before-first-use)
- [SITE-02 and PRIV-03 in the gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Build the import screen in the containing app: the link to the published
   documents and the format guide in `github.com/bajor/unpolar-sites`
   (extended in [SITE-R5-01](../../r2-delivery/tasks/SITE-R5-01-sites-ui-copy-ai-instructions-and-url-check.md)
   with a local "Copy AI instructions to create your own site" button and
   `URL-01` freshness check), the paste box, the refusal with its field and
   limit, and the preview that shows
   the name, every pattern, every selector and the digest with the statement
   that the app checked the document's format and not where it came from, then
   the confirmation ([ADR-0038](../../adr/0038-site-plugins-repository.md),
   [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)).
2. Persist the imported-site revision in the App Group store under PRIV-03's
   protection class and backup exclusion, and list imported sites in the app's
   Settings and in the popup beside the bundled ones, each with its switch,
   status and removal. The removal's confirmation names the filters of
   the site's domains that no other site covers, and the same configuration
   revision removes them. For a document a bundled plugin superseded, its
   domains' filters run on the bundled plugin's pages, and a filter of a
   domain no other site covers is listed under "No site covers this domain",
   as [section 6](../../06-plugin-architecture.md#the-site-document)
   describes ([ADR-0045](../../adr/0045-one-filter-per-domain.md)).
3. Extend the onboarding site list and the agreement summary text to imported
   sites ([section 31.5](../../31-privacy-consent-and-legal-notices.md#315-notices-and-consent-before-first-use)).

## Verification and evidence

SITE-02's journey: paste a fixture document, read the preview, confirm, find the site on and reading nothing until Safari allows it, in both lists, turn it off and on, write a filter for its domain, find a second one for that domain refused, and remove it after a confirmation that names the filter, which is gone afterwards; with a second saved document on the same domain, the removal keeps the filter. SITE-02's supersession journey: with a fixture catalog whose bundled plugin supersedes a saved document on the same domain, the domain's filter covers an item on the bundled plugin's fixture page, and the filter of a domain only the document named is listed under "No site covers this domain". PRIV-03 file-protection and backup-flag checks for the new store. Per-app UX and visual checks of tasks P10 and P12. Observation evidence that no network request is made on any import path.

## Stop conditions

Do not offer a rename, an update-from-source action, a document index, a rating or a recommendation. Do not pre-tick anything, store a document before the user confirms, or request Safari access from the app.

## Acceptance

A user pastes a document, sees exactly what it declares, confirms it, finds the site on everywhere it is listed, with the Safari access it still needs, and can remove it.
