---
id: "081"
trail: J
repository: github.com/bajor/unpolar
depends_on: ["040", "080a"]
status: Done
completed_at: 2026-12-30
completed_commit: "9933de564a111f2fe179545ac0798895dae84aaa"
completed_ref: "https://entire.com/gh/bajor/-/trails/333/changes/unpolar/59"
---
# 081. Paste, preview and manage primitive sites, Restore defaults, `(i)` AI instructions and `URL-01`

**Promoted to R1, 2026-12-30** ([ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)):
active in R1 right after `040` and `080a`, absorbing former R5 card `SITE-R5-01`
(Sites UI `(i)` AI authoring sheet, `platform/apple/shared/ai-instructions/urls.json`,
and `tools/repo check-ai-instruction-urls` / `URL-01`).

**[design choice]** The user sees exactly what the document says before it is saved, and the app never renames it or fetches it; a confirmed import is on, like every site.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Importing a site](../../06-plugin-architecture.md#importing-a-site) and [ADR-0035](../../adr/0035-imported-site-plugins.md)
- [Product intent](../../02-product-business-architecture.md#20-product-intent-and-user-control), REQ-IMPORTED-SITES
- [Sensitive by default](../../31-privacy-consent-and-legal-notices.md#sensitive-by-default) and [notices](../../31-privacy-consent-and-legal-notices.md#315-notices-and-consent-before-first-use)
- [SITE-02 and PRIV-03 in the gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Build the unified Sites and Import Site UI in the containing app (iOS/iPadOS
   and macOS, EN/PL):
   - Every active site on the Sites list (bundled defaults `X` and `Instagram`
     as well as pasted imported documents) offers its switch, status line, and
     a uniform **Remove** action with confirmation noting that saved domain
     filter questions remain preserved.
   - Add a **Restore defaults** button gated by an explicit confirmation dialog
     naming any colliding imported site documents on default domains that will
     be overwritten while confirming that non-colliding imported sites and all
     domain filters remain untouched.
   - Add an accessible **`(i)`** help button beside the paste box opening an
     informational sheet/popover containing: (a) a one-tap local **"Copy AI
     instructions"** button (`UIPasteboard`/`NSPasteboard`, brief *"Copied"* /
     *"Skopiowano"* feedback, zero network requests `SEC-01`, zero user data
     `REQ-NO-COLLECTION`) copying a self-contained EN/PL prompt directing an AI
     assistant to the pinned `unpolar-sites` and `unpolar-architecture` docs to
     generate a pasteable `format: 1` JSON document; (b) step-by-step paste,
     preview, confirm, and Safari permission setup instructions; and (c) the
     **one-adapter-per-domain** rule (remove an existing adapter — including
     defaults — before importing a replacement for that domain).
   - Build the paste box, strict refusal naming the failing field/limit or
     colliding domain and existing site, the preview (name, every pattern,
     every selector, digest, and the statement that the app checked only the
     format and not where it came from), and explicit confirmation saving the
     site **On** ([ADR-0038](../../adr/0038-site-plugins-repository.md),
     [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md),
     [ADR-0086](../../adr/0086-in-app-ai-authoring-prompts-and-url-freshness.md),
     [ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)).
2. Create the sole single-source URL manifest
   `platform/apple/shared/ai-instructions/urls.json` (`ref_kind`: `repo_root`
   or lockfile-matched `immutable_pin`) and `tools/repo check-ai-instruction-urls`
   (`URL-01`, offline + fake-HTTP failure fixtures in `make check-fast`,
   `--live` in Nightly/Release; later extended by R5 `BYOM-07`, R6 `D-03`, and
   R7 `R7-04`).
3. Persist `ImportedSiteRevision` (`Sensitive/imported-sites.v1.json`) in the
   App Group store under `PRIV-03` protection class and backup exclusion, and
   list all active sites (non-removed defaults + imported documents) in the
   app's Settings and in the extension popup.
4. Extend the onboarding site list and R1 agreement summary text
   ([section 31.5](../../31-privacy-consent-and-legal-notices.md#315-notices-and-consent-before-first-use))
   to cover user-pasted declarative site documents.

## Verification and evidence

SITE-02 and URL-01 journeys: open `(i)` in EN and PL and copy AI instructions
to clipboard (confirming cataloged immutable URLs and zero user data/network
calls), run `tools/repo check-ai-instruction-urls` offline + fake-HTTP negative
fixtures, paste a fixture document, read the preview, confirm, find the site on
and reading nothing until Safari allows it in both lists, turn it off and on,
remove a bundled default (`X`) and paste a custom `x.com` document while
confirming existing `x.com` filters stay preserved, verify collision refusal
when trying to import a second document for an occupied domain, and run
**Restore defaults** verifying the confirmation names the colliding `x.com`
import while preserving a non-colliding `example.com` import and all domain
filters. PRIV-03 file-protection and backup-flag checks for the new store.
Observation evidence that no network request is made on any import or prompt
copy path.

## Stop conditions

Do not offer a rename, an update-from-source action, a document index, a rating or a recommendation. Do not pre-tick anything, store a document before the user confirms, or request Safari access from the app.

## Acceptance

A user pastes a document, sees exactly what it declares, confirms it, finds the site on everywhere it is listed, with the Safari access it still needs, and can remove it.
