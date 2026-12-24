# Changelog: platform-apple-macos

Format: [Component changelogs and versions](../../../docs/architecture/11-versioning-architecture.md#component-changelogs-and-versions).

## Unreleased

### Added
- [platform-apple-macos-20261224-02] (safari-fixture-route) Wire Debug-only `127.0.0.1:41973` fixture manifest and inert `fixture-canary.js` packaging into `UnpolarMacOSSafariExtension` (strictly excluded from Release by `SITE-01`/`REL-01`) and add native `UnpolarMacOSSafariFixtureRouteTests` exercising the in-process `NWListener` fixture host and real Safari inert content-script canary (task 020a).
- [platform-apple-macos-20261224-01] (macos-app-visual-review) Add `macos-app-visual` verification skill (`platform/apple/macos/.agents/skills/macos-app-visual/`), native XCUITest light/dark shell & WebKit popup 16px/32px capture (`UnpolarMacOSVisualCaptureTests`), squint-test blur review, and `SKL-02` `verification_skills` registration (task P12).
- [platform-apple-macos-20261221-01] (typography-tokens-and-visual-check) Link root Swift package product `Tokens` into `UnpolarMacOS` and add native `Font.TextStyle` shell hierarchy verification plus extension popup `rem` text-scaling screenshot-pair tests (`UnpolarMacOSTypographyScalingTests`, B5, task P11).
- [platform-apple-macos-20261220-02] (typescript-workspace) Bundle built inert MV3 Safari Web Extension assets (scripts, icons, EN/PL `_locales`, and `manifest.json`) into `UnpolarMacOSSafariExtension.appex` via sandbox-safe `Copy Web Extension Resources` build phase and verify resource membership in `make check-apple` (task 019).
- [platform-apple-macos-20261220-01] (swift-targets-and-properties) Link root Swift package product `SharedContracts` into `UnpolarMacOS` and `UnpolarMacOSSafariExtension` under Swift 6 strict concurrency with warnings as errors and assert `contractSchemaVersion` in `UnpolarMacOSSkeletonTests` (task 017).
- [platform-apple-macos-20261217-01] (macos-target-skeletons) Add inert arm64-only macOS containing app (`app.unpolar.macos`), Safari Web Extension (`app.unpolar.macos.safari`), embedded sandboxed persistent XPC service (`app.unpolar.macos.inference-xpc`, ADR-0072), `$(TeamIdentifierPrefix)app.unpolar.shared` entitlements with zero network access, Required Reason privacy manifests, and native Swift Testing skeleton suite with XCUITest launch/idle smoke target.
- [platform-apple-macos-20261217-02] (macos-app-ux-verification) Add `macos-app-ux` verification skill (`platform/apple/macos/.agents/skills/macos-app-ux/`), `platform/apple/macos/UX-DECISIONS.md`, and native XCUITest accessibility capture (`UnpolarMacOSUXAccessibilityTests`) verifying native-first controls, focus preservation, discoverability, app/extension interaction parity, and R1 screen presence on macOS.
