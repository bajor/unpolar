---
id: "062-bdd"
trail: H
repository: github.com/bajor/unpolar
depends_on: []
verifies: "062"
status: Merged
merged_into: "062"
---
# 062-bdd. Behavioral spec for 062: Legal and beta/store declarations

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `062` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `062`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
packaged documents, the rebuilt `github.com/bajor/unpolar-website` site policy page,
and the store declarations reconciled by [062](062-legal-and-store-declarations.md)
agree with the R1 binary's observed privacy behavior and shipped licenses, and
that a missing declaration fails, under the
[inline test protocol](../bdd-follow-ups.md). Owner hosting and App Store Connect
access remain preconditions.

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 062](062-legal-and-store-declarations.md) and the sources its Read
  first lists
- [Documents and store declarations](../../31-privacy-consent-and-legal-notices.md#316-documents-and-store-declarations)

## Behavior checks

Every behavioral check carries `@task-062`; B1 also carries `@REQ-INFORMED-CONSENT`,
and B5 `@REQ-NO-COLLECTION` and `@REQ-FREE`.

- **B1.** Given the release build, when its packaged legal documents are
  compared with the versioned texts in `platform/apple/shared/legal/`, then each
  digest matches the document set the consent record names, and one changed
  byte fails the check (LEGAL-01).
- **B2.** Given the app, extension, `DecisionKit`, and
  `UnpolarBundledModel.framework` privacy manifests (`PrivacyInfo.xcprivacy`)
  plus the bundle `AppIcon`, `UILaunchScreen`, `ITSAppUsesNonExemptEncryption`,
  `LSApplicationCategoryType`, and Safari `manifest.json` icons, when checked
  against the built code and Apple submission rules, then every required-reason
  API and packaging declaration is present and valid, and any missing manifest
  reason or submission asset/key fails `make check-apple-submission` (APP-01).
- **B3.** Given the generated Acknowledgements, when they are compared with
  root `licenses.yaml` and the lock files, then every shipped asset and
  dependency has its license text and notice, and a missing notice fails.
- **B4.** Given the release build, when the privacy-policy URL it carries
  is compared with the URL and the policy version recorded in
  `platform/apple/shared/legal/`, then they match.
- **B5.** Given the observed storage and traffic evidence of task 057, when
  the shipped documents and store declarations are compared with it, then
  they declare no data the developer collects, no account and no purchase,
  and each states that unpolar collects no user data and has no paid
  features in this and every later release (ADR-0081).
- **B6.** Given the shipped Terms, Privacy Policy and summary, when they are
  compared with the R1 scope, then they describe local classification,
  user filters and R1 TestFlight external beta distribution
  ([ADR-0069](../../adr/0069-r1-testflight-beta-and-website-invitations.md))
  as shipped, say that settings and filters stay on each device and never
  sync, disclose R1's user-pasted declarative site documents (unreviewed,
  never fetched or auto-updated, [ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)),
  claim no custom model import in R1, and present no iCloud
  sync, collection, export, training on user data or paid tier as present or
  coming ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
- **B7.** Given `platform/apple/shared/legal/app-privacy.yaml`, when it is read,
  then it declares no iCloud storage, because no release syncs anything.

## Architecture checks

- **A1.** Given `platform/apple/shared/legal/app-privacy.yaml`, the privacy
  manifests, and the R1 section 31.9 release assessment record, when
  LEGAL-01's release verification runs, then they match section 31.1's
  statement that the developer receives no data, and a missing 31.9 R1
  assessment fails release.
- **A2.** Given a fixture diff that changes a file under
  `platform/apple/shared/legal/`, when the protected-path policy check runs on it,
  then it reports the path as protected, so the change waits for a
  maintainer (POL-01).

## Seeded deviations

On disposable branches:

- Package a document that differs from its recorded digest: B1 fails.
- Remove the reason of one required-reason API: B2 fails.
- Drop the bundled `pico-t` or `DecisionKit` notice from Acknowledgements:
  B3 fails.
- Describe iCloud sync in the summary as a setting the user can turn on:
  B6 fails.
- Declare iCloud storage of synced data in `app-privacy.yaml`: B7 fails.
- Drop the no-collection statement from the Privacy Policy, or announce a
  paid tier for a later release in the Terms: B5 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B7, A1, A2 and the deviations above. The scenarios check agreement between
declarations and observed behavior; they establish no legal conclusion. The
live fetch of the hosted policy and the policy link in the App Store Connect
record are recorded once in the handoff, because a plain scenario reaches
neither service.
