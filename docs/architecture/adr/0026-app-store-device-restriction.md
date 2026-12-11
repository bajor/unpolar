---
type: ADR
status: Proposed
supersedes: "0023 (device coverage only)"
amended_by: "0069 (R1 ships via TestFlight external beta; store/TestFlight capability restrictions still apply via DEV-01)"
---
# ADR-0026: Restrict installs at the App Store; no in-app device check

**Amended on 2026-12-10 UTC by [ADR-0069](0069-r1-testflight-beta-and-website-invitations.md):**
R1 ships via TestFlight external beta with website invitations rather than public
App Store submission; TestFlight enforces the same `UIRequiredDeviceCapabilities`
and arm64-only build restrictions verified by `DEV-01`, while public App Store
publication moves after R1.

## Context

[ADR-0023](0023-device-coverage-and-model-caps.md) let every device the
deployment target supports install unpolar. On 2026-11-11 the product owner
narrowed that to devices like the tested ones (iPhone Air, iPad Air M3,
MacBook Air M4) and then decided how: restrict it only at the App Store,
Apple silicon only, and never tell a user after download that their device
is not supported.

What the App Store can express:

- **[verified 2026-11-11]** Apple's
  [`UIRequiredDeviceCapabilities`](https://developer.apple.com/documentation/bundleresources/information-property-list/uirequireddevicecapabilities)
  list has two performance keys: `iphone-ipad-minimum-performance-a12` and
  `iphone-performance-gaming-tier` ("equivalent to the iPhone 15 Pro and iPhone
  15 Pro Max"). "For app updates, you can only maintain or relax capability
  requirements."
- **[verified, developer report]** A build with only
  `iphone-performance-gaming-tier` installed on iPhone 15-class and newer
  iPhones and on M1 and newer iPads
  ([forum thread 773898](https://developer.apple.com/forums/thread/773898)).
  Apple publishes no device list for the key.
- **[verified, secondary]** Since 2026-09-01 the Mac App Store accepts
  arm64-only apps that require macOS 13 or later
  ([9to5Mac](https://9to5mac.com/2026/09/01/apple-tells-mac-app-store-developers-they-can-now-drop-intel-support/)),
  which leaves out Intel Macs.

## Decision

**[design choice]** Settings defined once in
[section 29.5](../29-device-performance.md#295-device-coverage):

1. macOS ships arm64-only: every Apple silicon Mac on macOS 26 or later can
   install it; Intel Macs cannot.
2. iOS and iPadOS require `iphone-performance-gaming-tier`: iPhone 15 Pro
   class and later, M1 and later iPads. An optional owner-triggered early
   TestFlight canary (`33.12`) may run right after task `018` confirms the app
   skeleton on `iPad Air M3`, while `P17` remains the mandatory pre-submission
   blocking gate confirming admission, because the key can be removed in an
   update but never added. **Fallback (Plan B):** if TestFlight ever rejects
   `iPad Air M3` under `iphone-performance-gaming-tier`, remove the capability key
   in the universal binary or split iOS/iPadOS store settings with explicit owner
   approval before `P17`.
3. Deployment target 26.0 on all three platforms.
4. The app has no device check: no allowlist, no model-identifier or memory
   test and no "not supported" screen. Every device the store admits gets the
   whole app.
5. The floor devices stay the tested reference for caps and budgets. Admitted
   devices below them run under the same caps and the runtime governor, and fail open.
6. Release verification compares the archive with these settings.

The caps, envelope and model profiles of ADR-0023 are unchanged.

## Consequences

- iPhone 15 Pro and 16 models, M1 and M2 iPads and M1 to M3 Macs, including
  8 GB Macs, can install unpolar but are not measured; the device lab has none
  of them. Section 18 tracks this.
- The app is free (ADR-0027), so a user on a slower admitted device has paid
  nothing.
- Adding a device class to the tested matrix needs that device in the lab and
  a `handler-limit-probe` and `device-perf` run. Relaxing the store settings
  is a protected change after such a run.

## Verification

Gate DEV-01 in [section 20](../20-enforcement.md): release verification of the
archive ([section 22.5](../22-apple-verification.md#225-release-evidence-and-acceptance))
and a lint rule that rejects device checks in app code.
