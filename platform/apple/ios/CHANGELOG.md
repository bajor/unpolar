# Changelog: platform-apple-ios

Format: [Component changelogs and versions](../../../docs/architecture/11-versioning-architecture.md#component-changelogs-and-versions).

## Unreleased

### Added
- [platform-apple-ios-20261224-03] (native-bridge) Wire `NativeBridgeHandler` into `UnpolarIOSSafariExtension` (`SafariWebExtensionHandler.swift`) without containing-app transport dependency and add native Swift Testing + real-Safari closed-app bridge tests (`UnpolarIOSNativeBridgeTests`, `UnpolarIOSSafariFixtureRouteTests`, task 021).
- [platform-apple-ios-20261224-02] (safari-fixture-route) Wire Debug-only `127.0.0.1:41973` fixture manifest and inert `fixture-canary.js` packaging into `UnpolarIOSSafariExtension` (strictly excluded from Release by `SITE-01`/`REL-01`) and add native `UnpolarIOSSafariFixtureRouteTests` exercising the in-process `NWListener` fixture host and real Safari inert content-script canary (task 020a).
- [platform-apple-ios-20261224-01] (ios-app-visual-review) Add `ios-app-visual` verification skill (`platform/apple/ios/.agents/skills/ios-app-visual/`), native XCUITest light/dark/AccessibilityXXXL & WebKit popup capture (`UnpolarIOSVisualCaptureTests`), squint-test blur review, and `SKL-02` `verification_skills` registration (task P12).
- [platform-apple-ios-20261221-01] (typography-tokens-and-visual-check) Link root Swift package product `Tokens` into `UnpolarIOS` and add native XCUITest Dynamic Type scaling screenshot-pair verification (`UnpolarIOSTypographyScalingTests`, B5, task P11).
- [platform-apple-ios-20261220-02] (typescript-workspace) Bundle built inert MV3 Safari Web Extension assets (scripts, icons, EN/PL `_locales`, and `manifest.json`) into `UnpolarIOSSafariExtension.appex` via sandbox-safe `Copy Web Extension Resources` build phase and verify resource membership in `make check-apple` (task 019).
- [platform-apple-ios-20261220-01] (swift-targets-and-properties) Link root Swift package product `SharedContracts` into `UnpolarIOS` and `UnpolarIOSSafariExtension` under Swift 6 strict concurrency with warnings as errors and assert `contractSchemaVersion` in `UnpolarIOSSkeletonTests` (task 017).
- [platform-apple-ios-20261217-01] (ios-target-skeletons) Add inert iOS/iPadOS containing app (`app.unpolar.ios`), Safari Web Extension (`app.unpolar.ios.safari`), `group.app.unpolar.shared` entitlements, `26.0` deployment target, `iphone-performance-gaming-tier`, AppIcon/UILaunchScreen, Required Reason privacy manifests, and native Swift Testing skeleton suite with XCUITest launch/idle smoke target.
- [platform-apple-ios-20261217-02] (ios-app-ux-verification) Add `ios-app-ux` verification skill (`platform/apple/ios/.agents/skills/ios-app-ux/`), `platform/apple/ios/UX-DECISIONS.md`, and native XCUITest accessibility capture (`UnpolarIOSUXAccessibilityTests`) verifying native-first controls, focus preservation, discoverability, app/extension interaction parity, and R1 screen presence on Simulator and physical `iPad Air M3`.
