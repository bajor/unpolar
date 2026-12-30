---
id: "062a"
trail: H
repository: github.com/bajor/unpolar
depends_on: ["062"]
owner_gate: true
status: Planned
---
# 062a. Prepare TestFlight beta metadata, What to Test notes and Beta App Review Notes

**[design choice]** Apple Beta App Review evaluates an on-device Safari Web
Extension with a 576–812 MB bundled model and zero default filters; clear
TestFlight Beta metadata, localized EN/PL `What to Test` notes and step-by-step
**Beta App Review Notes** prevent avoidable Guideline 2.1 and 4.2 rejections
([ADR-0069](../../adr/0069-r1-testflight-beta-and-website-invitations.md)).

## Read first

- [Agent protocol](../agent-protocol.md)
- [Task 062](062-legal-and-store-declarations.md) and [task 065](065-authorized-release.md)
- [Supported languages](../../adr/0053-english-and-polish-filters.md)
- [Legal and store declarations](../../31-privacy-consent-and-legal-notices.md#316-documents-and-store-declarations)

## Deliver

1. Author versioned **TestFlight External Beta** metadata in English and Polish
   under `platform/apple/shared/store/`: Beta App Description, `What to Test`
   testing instructions (X, Instagram, `"Try it"`, and pasting/removing/restoring
   declarative `format: 1` site documents per
   [ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)), owner-controlled beta
   feedback email, Marketing URL and localized privacy policy URLs
   (English `/` from task `061a`/`061b` for EN metadata; Polish `/pl/` from task `061d` for PL
   metadata) and R1 beta release notes, matching the shipped R1 inference-only
   scope (zero mention of model import or training). The Beta App Description
   states that this R1 release collects no user data and has no paid features,
   and that unpolar never syncs through iCloud or runs subscriptions, and no
   text presents collection, iCloud sync, or paid features as shipped in R1
   ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
   [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)). Add the `062` `r1-release-assessment.yaml` reference (full
   App Store marketing keywords and EU DSA storefront publication move after R1).
2. Capture and commit deterministic helper screenshots only as needed for beta
   documentation or review notes (light and dark, English and Polish) using
   synthetic fixtures only (zero real third-party posts or handles); full
   multi-size App Store marketing screenshot sets defer until post-R1 App Store
   publication ([ADR-0069](../../adr/0069-r1-testflight-beta-and-website-invitations.md)).
3. Write concise **Beta App Review Notes** covering:
   - offline verification **first** via the in-app `"Try it"` screen (zero
     account, zero network, deterministic synthetic text), followed by exact
     steps to accept the agreement, enable the Safari extension on iOS,
     iPadOS and macOS, grant access to `x.com` / `instagram.com`, add a starter
     filter, and verify dimming and reveal in live Safari using the reviewer's
     own X/Instagram session while **unpolar itself requires no login,
     sign-in, or account** (`REQ-FREE`, `REQ-NO-COLLECTION`);
   - plain explanation of the ~576 MB (iOS/iPadOS) and ~812 MB (macOS) bundled
     on-device open-weights model (`basal-omni-pico` / `pico-t`, Apache-2.0)
     and why inference runs strictly offline with zero network calls;
   - **Guideline 5.2.2 rationale** explaining why client-side Safari Web
     Extension DOM dimming is strictly a user-configured reading-accessibility
     filter (user-initiated, per-site explicit Safari permission, strictly
     reversible via Reveal, zero scraping, zero remote servers, zero ad-bypass,
     and zero credential reading);
   - **X/Instagram login-wall contingency**: include an owner-recorded unlisted
     walkthrough/live-demo video link showing Safari dimming/reveal on X and
     Instagram in case the Beta App Review team lacks or declines to sign into
     a personal X/Instagram account (since X blocks logged-out feeds);
   - **Guideline 2.5.2 & `optional_host_permissions` rationale (Experiment
     [33.17](../../33-r1-experiments.md#3317-beta-review-of-the-paste-import-screen-r1),
     [ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)):**
     explain that user-pasted site documents are strictly passive `format: 1`
     JSON CSS selectors (max `8,192` bytes, zero executable JS/TS, zero `eval`,
     zero downloaded scripts) interpreted exclusively by the bundled
     `site-document-engine`, that `"optional_host_permissions": ["https://*/*"]`
     grants zero background access until the user explicitly taps `Allow` for
     that document's exact host pattern(s) inside the Safari popup, and that
     task `065` records Beta App Review's outcome for Experiment `33.17` (if
     review refuses paste-import, imported sites are withdrawn cleanly without
     affecting bundled plugins);
   - note that no iCloud sync, data collection, analytics, tracking,
     subscriptions, or in-app purchases exist in this R1 release.

## Website links

**[design choice]** Use <https://unpolar.app/> as the Marketing URL for
[TestFlight](https://developer.apple.com/documentation/appstoreconnectapi/betaapplocalization/attributes-data.dictionary)
and future store listings. Keep `/beta/` and `/pl/beta/` for invitations.
Use the localized policy URLs in the app and metadata only once the pages
display the shipped policy ([Apple guideline 5.1.1](https://developer.apple.com/app-store/review/guidelines/#privacy)).
After R1, choose a [Support URL](https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information/)
that shows actual contact details before submitting to the App Store.

## Verification and evidence

Native check (`@task-062a`, `@REQ-INFORMED-CONSENT`, `@REQ-FREE`,
`@REQ-NO-COLLECTION`) verifies that TestFlight beta metadata and review notes
match the shipped R1 scope, link the live EN (`/`, task `061a`/`061b`) and PL
(`/pl/`, task `061d`) Privacy Policy URLs, contain zero forbidden R2,
collection or paid-feature claims and use only synthetic screenshot fixtures:
- **B1.** Given EN/PL TestFlight beta metadata under `platform/apple/shared/store/`,
  when scanned, then both Marketing URLs match the project homepage and
  the privacy links resolve on that domain to the EN policy at `/` and the
  PL policy at `/pl/`. Each Beta App Description states that this R1 release
  collects no user data and has no paid features (and zero subscriptions or
  iCloud sync), and neither mentions model import or training nor presents
  collection, iCloud sync, or paid features as shipped in R1.
- **B2.** Given any committed light/dark EN/PL screenshots, when inspected, then
  only synthetic fixtures appear with zero real user handles or third-party posts.
- **B3.** Given Beta App Review Notes, when checked, then they document offline
  `"Try it"` verification first, Safari setup, bundled ~576/812 MB open-weights
  explanation, Guideline 5.2.2 user-controlled accessibility/dimming rationale,
  Guideline 2.5.2 declarative-JSON paste-import and user-gesture
  `optional_host_permissions` rationale (Experiment `33.17`),
  the login-wall walkthrough video contingency, and zero account/login
  requirement.
- **A1.** Given `verify-r1-boundaries`, when run over store/beta metadata, then
  zero R2-only keywords or links appear.

## Seeded deviations

- Offer or announce iCloud sync, collection, or Premium features in EN/PL `What to Test` or beta release notes: **B1** fails.
- Drop the no-collection, no-paid-features statement from the PL Beta App Description: **B1** fails.
- Omit offline `"Try it"` instructions from Beta App Review Notes: **B3** fails.

## Stop conditions

Do not submit to TestFlight External Beta App Review or App Store Connect in
this task (task 065 owns authorized TestFlight external beta publication). Do
not include real social-media screenshots or user handles.

## Acceptance

Localized EN/PL TestFlight beta metadata, `What to Test` notes, synthetic
screenshots (if used) and complete Beta App Review Notes are reviewed and ready
for task 063's sealed release candidate.
