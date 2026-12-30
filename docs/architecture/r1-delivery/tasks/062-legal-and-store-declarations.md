---
id: "062"
trail: H
repository: github.com/bajor/unpolar
depends_on: ["061b", "061"]
owner_gate: true
status: Planned
---
# 062. Reconcile legal documents and beta/store declarations

**[design choice]** Ship declarations that describe observed R1 behavior and actual assets for TestFlight external beta distribution ([ADR-0069](../../adr/0069-r1-testflight-beta-and-website-invitations.md)).

## Read first

- [Agent protocol](../agent-protocol.md)
- [Documents and store declarations](../../31-privacy-consent-and-legal-notices.md#316-documents-and-store-declarations)
- [License obligations](../../14-licensing-strategy.md)
- [APP-01 and LEGAL-01](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Compare completed behavior, storage/traffic evidence and dependency inventory
   with the versioned agreement, Terms (explicitly covering R1 TestFlight
   external beta distribution per [ADR-0069](../../adr/0069-r1-testflight-beta-and-website-invitations.md)),
   Privacy Policy and generated acknowledgments.
2. Verify packaged document digests, audit all built app, extension,
   `DecisionKit`, and `UnpolarBundledModel.framework` binaries/XCFrameworks
   against Apple's full Required Reason API symbol list inside
   `make check-apple-submission` (verifying `FileTimestamp` `C617.1`,
   `SystemBootTime` `35F9.1`, `DiskSpace` `E174.1` if used for `docs/32.5`
   disk-space checks, `UserDefaults` `CA92.1`/`1C8F.1` if invoked by SwiftUI/App
   Group code, `NSPrivacyTracking = false`, preventing `ITMS-91053`), Apple
   TestFlight / App Store Connect packaging assets and Info.plist compliance
   keys (`AppIcon`, `UILaunchScreen`, `ITSAppUsesNonExemptEncryption = NO`,
   `LSApplicationCategoryType`, Safari `manifest.json` icons, EN/PL
   localization parity), Beta App Information / age-rating answers, and the
   current App Privacy record; record EU Digital Services Act (DSA, Articles
   30–31) trader/non-trader status as `deferred_until_app_store` (or owner-supplied
   status) since R1 ships via TestFlight external beta rather than public EU
   App Store publication.
3. After reconciling `platform/apple/shared/legal/` texts (`en` and `pl`) and
   incorporating task `061`'s finalized user guide link, trigger an explicit
   rebuild and republish of `github.com/bajor/unpolar-website` (the task `061a`/`061d`/`061b`
   site, preserving default EN `/`, `/pl/` switch, house style, and `basal` credits) so
   the live hosted English and Polish Privacy Policy pages match packaged
   document digests before checking the live public privacy-policy URL. Keep
   publishing/access needs explicit and outside app data flow.
4. Describe R1's local classification, user filters, bundled default sites, and
   user-pasted declarative site documents (unreviewed, never fetched or
   auto-updated, [ADR-0055](../../adr/0055-inference-only.md),
   [ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)). State in
   the Privacy Policy, Terms, summary and store description, in English and
   Polish, that this R1 release collects no user data and has no paid
   features, account, or subscription, and that unpolar never syncs through
   iCloud or runs subscriptions or background developer collection
   (REQ-NO-COLLECTION, REQ-CONFIG-SYNC, REQ-FREE,
   [ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
   [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md));
   describe no collection, export, training on user data, or paid feature as
   shipped in R1.
   Declare `"Data Not Collected"` in `platform/apple/shared/legal/app-privacy.yaml`
   matching [section 31.1](../../31-privacy-consent-and-legal-notices.md#311-what-the-developer-receives)
   (with on-device-only settings/filters and Privacy Manifest disclosures in
   `PrivacyInfo.xcprivacy`). Keep the release scope
   aligned with [section 25](../../25-roadmap.md#254-releases-after-bootstrap).
   Author and commit the owner-signed R1
   [section 31.9](../../31-privacy-consent-and-legal-notices.md#319-processing-authority-and-external-admission)
   release assessment record at `platform/apple/shared/legal/r1-release-assessment.yaml`
   (controller/local-processing roles, bases, TestFlight external beta scope,
   `eu_dsa_trader_status: deferred_until_app_store` or owner status, and owner
   signoff date) required by `LEGAL-01`, and record the owner's legal review
   decisions.

## Verification and evidence

Run `make check-apple-submission` (`APP-01`) and `make legal-verify` (`LEGAL-01`)
— implemented and maintained here — against actual build resources and
observed behavior. A missing notice, digest, API reason or supporting evidence
must fail. Verify no developer data collection, account or purchase is
introduced, and that every shipped document carries the no-collection and
no-paid-features statement of item 4.

## Stop conditions

Do not guess legal identity/contact fields, create a new service/account or change
store answers without the authorized owner. Missing required declarations block release.

## Acceptance

Actual packaged documents, public policy access and store declarations agree with
the R1 binary's measured privacy behavior and shipped dependency licenses, and
each states that unpolar collects nothing and has no paid features in any
release.
