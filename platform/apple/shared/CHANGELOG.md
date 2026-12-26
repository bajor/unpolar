# Changelog: platform-apple

Format: [Component changelogs and versions](../../../docs/architecture/11-versioning-architecture.md#component-changelogs-and-versions).

## Unreleased

### Added
- [platform-apple-20261226-01] (transactional-store-selection) Wire feature-owned R1 stores into `UnpolarAppComposition.makeR1Stores` via `ConsentComposition`, `FilterSettingsComposition`, and `ModelManagementComposition`, and add `#if DEBUG` cross-process App Group store qualification canary (`StoreQualificationCanary`, `StoreQualificationDebugPanel`, `StoreQualificationRunner`) (task 030).
- [platform-apple-20261225-02] (safari-lifecycle-qualification) Add `#if DEBUG` App Group lifecycle canary store, monotonic `beginRequest` trace sink, Debug panel, `/lifecycle-canary` route in `SafariFixtureHost`, and shared `SafariLifecycleCanaryRunner` for physical Safari qualification, plus macOS `SecCodeCopySigningInformation` Team ID fallback in `AppGroupContainerResolver` (task 023).
- [platform-apple-20261225-01] (apple-build-and-smoke-jobs) Expose explicit `ConsentStatus.missing` in `UnpolarAppSnapshot` and render localized absent-consent state (`unpolar.inert.consent`) in `UnpolarInertStatusView` for observable `SMK-01` smoke journeys (task 022).
- [platform-apple-20261224-02] (native-bridge) Implement shared Swift 6 `NativeBridgeHandler`, `SyntheticNativeBridgeEffectSink`, `BoundedRequestLedger`, privacy-safe `NativeBridgeError`, and trusted sender origin validation (`NativeBridgeTypes.swift`, `NativeBridgeAdapter.swift`) plus Debug loopback bridge probe support in `SafariFixtureHost` (task 021).
- [platform-apple-20261224-01] (safari-fixture-route) Add shared test-only in-process `NWListener` loopback fixture host (`platform/apple/shared/UITests/SafariFixtureHost.swift`) locked to `127.0.0.1:41973` with non-ephemeral/loopback endpoint validation, synthetic-only CSP responses, and privacy-safe request logging for iOS and macOS `XCUITest` runners (task 020a).
- [platform-apple-20261221-01] (typography-tokens-and-visual-check) Adopt shared `Tokens` (`UnpolarTextSize` Dynamic Type / system text styles) in `UnpolarInertStatusView` with accessibility identifiers for scaling verification and regenerate `ACKNOWLEDGEMENTS.md` for pinned `tree-sitter` and `tree-sitter-swift` (task P11).
- [platform-apple-20261220-02] (typescript-workspace) Regenerate packaged `ACKNOWLEDGEMENTS.md` with commercial-use attribution for all pinned TypeScript, Vitest, fast-check, ESLint, Prettier, esbuild, and PostCSS workspace dependencies (LIC-01, GEN-01, task 019).
- [platform-apple-20261220-01] (swift-targets-and-properties) Integrate root Swift package product SharedContracts into iOS and macOS app and Safari extension targets via UnpolarAppComposition under Swift 6 strict concurrency with warnings as errors (task 017).
- [platform-apple-20261219-01] (hygiene-and-licensing) Generate deterministic packaged Acknowledgements artifact from root licenses.yaml and dependency lockfiles via tools/repo gen-acknowledgements (LIC-01, GEN-01).
- [platform-apple-20261217-01] (apple-skeleton-shared) Add shared Apple inert composition, fail-closed App Group resolver with macOS SecTask entitlement lookup and Debug fixture override, EN/PL Localizable.xcstrings, and UnpolarBundledModel.framework dynamic Mach-O skeleton with cross-volume-safe APFS clonefile packaging.
