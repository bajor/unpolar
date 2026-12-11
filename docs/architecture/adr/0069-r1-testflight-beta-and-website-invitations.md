---
type: ADR
status: Accepted
amends: "0026, 0055, 0064 and 0067 (R1 ends with an external TestFlight beta release and website invitations; App Store publication moves after R1)"
---
# ADR-0069: R1 ends with a TestFlight external beta release and website invitations

## Context

`unpolar` R1 was originally planned to terminate with a public App Store
submission (`task 065`, `make release-submit`, App Store Connect marketing
screenshots and EU DSA public storefront publication in `062`/`062a`).

On 2026-12-10 UTC the owner decided that R1 must finish with a **public/external
test beta release via Apple TestFlight** and **testing invitations published on
the project website** (`https://bajor.github.io/unpolar/`), rather than
submitting R1 to the public App Store. Public App Store release moves after R1.

## Decision

1. **R1 ends with an external TestFlight beta release [user requirement, 2026-12-10 UTC].**
   - R1 (`task 065`) concludes with an owner-authorized **Apple TestFlight
     external beta** release (iOS/iPadOS and macOS, or macOS only if iOS `pico-t`
     fails qualification per [ADR-0064](0064-architecture-review-hardening.md)),
     not with public App Store publication.
   - Delivery keeps the same independent Buildkite pipelines
     (`unpolar-ios-delivery` and `unpolar-macos-delivery`,
     [`.buildkite/release.yml`](../specs/release.example.yml)) and one sealed
     release payload (`tools/repo release-payload`):
     - `task P17` uploads the sealed candidate to the internal testing group
       (`TESTFLIGHT_GROUP=internal`) and confirms device-lab / TestFlight
       capability parity (`DEV-01`, `33.12`);
     - `task 063` validates the full R1 release scope (`REL-01`, `SEC-01`,
       `LEGAL-01`, `WEB-01`, `APP-01`, `LIC-01`, `MODEL-*`, `DEC-*`, `PERF-*`,
       `BDD-01`);
     - behind the `approve` maintainer block, `task 065` invokes
       `make release-beta-publish TARGET="$${UNPOLAR_TARGET}" CHANNEL=testflight TESTFLIGHT_GROUP=external PAYLOAD=build/release`
       (replacing App Store `make release-submit`), clears Apple **Beta App
       Review**, and activates the owner-controlled public TestFlight invitation
       link (`https://testflight.apple.com/join/...`).
   - Public App Store submission, App Store marketing screenshot suites across
     all storefront device sizes, and EU Digital Services Act (DSA, Art. 30–31)
     storefront publication move to post-R1 / R2+ when the owner authorizes a
     public App Store listing.

2. **Website invitations on `https://bajor.github.io/unpolar/` [user requirement, 2026-12-10 UTC].**
   - The static project website (`github.com/bajor/unpolar`, tasks `061a`,
     `061c`, `061d`, `061b`, `065`) adds a dedicated **Beta / Join the beta**
     page and home-page link in both English (`/beta/`) and Polish
     (`/pl/beta/`), generated from the repository's release metadata and
     checked by `WEB-01` and `STYLE-01`.
   - The website remains 100% static HTML and CSS with zero JavaScript, zero
     `<form>` elements, zero cookies, zero email collection or waitlist forms by
     the developer, and zero third-party asset loads (`REQ-NO-COLLECTION`,
     `WEB-01`).
   - Invitations are plain hyperlinks (`<a href="https://testflight.apple.com/join/...">`)
     to Apple TestFlight alongside concise participation details (free, no
     unpolar account, X and Instagram local filtering, supported hardware per
     [ADR-0026](0026-app-store-device-restriction.md), and Apple TestFlight
     app prerequisite, with an explicit disclosure that joining via the link
     uses Apple TestFlight under Apple's terms).
   - Before `task 065` completes Beta App Review and enables the public link,
     the website renders an explicit "beta in preparation / beta w przygotowaniu"
     notice without dead or invented TestFlight URLs; `task 065` publishes the
     final release manifest, release notes, and live TestFlight invitation links
     on both `/` (`/beta/`) and `/pl/` (`/pl/beta/`).

3. **Scoped updates to `061a`–`065`, `P17`, and release gates [design choice].**
   - `061a`, `061c`, `061d`, `061b` and `WEB-01`: cover `/beta/` and `/pl/beta/`
     plus `verify-website-sync` validation of TestFlight invitation links (only
     an explicit pre-release state or verified `https://testflight.apple.com/join/...`
     URLs; zero `<form>` or email signup).
   - `062` / `062-bdd` and `LEGAL-01` ([section 31.6](../31-privacy-consent-and-legal-notices.md#316-documents-and-store-declarations)):
     reconcile legal notices, `PrivacyInfo.xcprivacy`, `app-privacy.yaml`,
     `r1-free-release-assessment.yaml`, `ITSAppUsesNonExemptEncryption`, icons,
     and localization parity for **TestFlight External Beta** distribution;
     EU DSA storefront trader status records `deferred_until_app_store` in R1.
   - `062a`: authors localized EN/PL **TestFlight Beta metadata**, `What to Test`
     instructions, live EN/PL Privacy Policy URLs, and **Beta App Review Notes**
     (offline `"Try it"` first, Safari setup, ~576/812 MB Apache-2.0 model
     rationale, Guideline 5.2.2 accessibility/dimming explanation, X/Instagram
     login-wall demo video contingency, zero account/iCloud/collection/Premium).
   - `P17`, `063`, `064`, `065` retain their existing card IDs and DAG edges;
     `065` completes R1 once Apple Beta App Review passes, the website
     invitations go live, and the published TestFlight external beta installs
     and passes core R1 journeys on `floor-mobile` + `floor-mac`.

## Consequences

- TestFlight external builds expire after 90 days and are subject to Apple's
  external tester cap, so post-R1 maintenance or subsequent App Store
  publication must refresh builds or promote to the Store when ready.
- Device restriction (`DEV-01`, [ADR-0026](0026-app-store-device-restriction.md)),
  privacy manifest (`APP-01`), legal parity (`LEGAL-01`), and all performance /
  scope gates (`PERF-*`, `REL-01`, `SEC-01`, `WEB-01`) remain mandatory for
  TestFlight external beta distribution and are not relaxed.
- No DAG dependency edges or card IDs change, preserving existing topological
  order across all 110 `Planned` R1 tasks.

## Verification

- `APP-01`, `LEGAL-01`, `WEB-01`, `DEV-01`, `SEC-01`, and `REL-01` in
  [section 20.3](../20-enforcement.md#203-gate-catalog).
- Release pipeline definition in
  [`docs/specs/release.example.yml`](../specs/release.example.yml) validated
  with Buildkite `validate_pipeline`.
- Static consistency verified via `verify_architecture.py all` and
  `next_ticket.py --check`.
