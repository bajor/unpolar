---
id: "018"
trail: P
repository: github.com/bajor/unpolar
depends_on: ["007"]
status: Done
completed_at: 2026-12-17
completed_commit: "6978a8e631d5ab7b88c56fb03e778d20252a54ab"
completed_ref: "https://entire.com/gh/bajor/-/trails/61/changes/unpolar/14"
---
# 018. Create the app and native extension skeletons

**[design choice]** Build native targets with inert defaults and no product backend.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Feature and platform ownership](../../04-component-architecture.md#ownership-and-volatility)
- [Apple preflight](../../22-apple-verification.md#222-native-preflight-builds-and-result-inspection)
- [Distribution settings](../../29-device-performance.md#295-device-coverage)
- [Qualified lab readiness](017a-device-lab-readiness.md)

## Deliver

1. Establish iOS/iPadOS and native macOS app/extension targets in the task P02
   app components (`platform/apple/shared/`, `platform/apple/ios/`,
   `platform/apple/macos/`), plus the embedded read-only
   `UnpolarBundledModel.framework` target skeleton (`MACH_O_TYPE = mh_dylib`,
   `APPLICATION_EXTENSION_API_ONLY = YES`, never `framework.static`, with native
   versioned macOS bundle layout `Versions/A/Resources` + symlinks, shared by
   `.app` and `.appex` for task 071a, ADR-0064 decision 11), with explicit
   XcodeGen `project.yml` at the repository root (owned in `root_set` under
   `OWN-01` and protected by `POL-01`, so `P09`/`017`/`071a` never conflict)
   and composition entry points. Task 017 adds the root Swift package
   later and integrates it with these targets.
2. Lock concrete bundle IDs (`app.unpolar.ios`, `app.unpolar.ios.safari`,
   `app.unpolar.macos`, `app.unpolar.macos.safari`, and the sandboxed macOS
   persistent XPC service `app.unpolar.macos.inference-xpc` embedded under
   `Unpolar.app/Contents/XPCServices/` for [ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md) / card `072m`), platform-specific App
   Group IDs (`group.app.unpolar.shared` on iOS/iPadOS;
   `$(TeamIdentifierPrefix)app.unpolar.shared` in macOS `.entitlements` only —
   never via `Info.plist`, where `$(TeamIdentifierPrefix)` expands empty — read
   at runtime via `SecTaskCopyValueForEntitlement(..., "com.apple.security.application-groups", nil)`
   and paired with a Mac Development provisioning profile on `floor-mac` so
   macOS TCC prompts never block unattended `device-lab` runs; keep production
   `AppGroupStore` fail-closed `Unavailable` with zero fallback, and isolate
   unsigned OSS `swift test` builds via injected temporary-directory DI in unit
   tests, plus a Debug/Test-only launch-argument App Group temp directory
   override (gated by `#if DEBUG` + `020a` fixture mode and strictly excluded
   from Release builds by `SITE-01`/`REL-01`) so unsigned macOS `XCUITest`
   smoke runs on hosted `macos-26` succeed without `$(TeamIdentifierPrefix)`
   or TCC prompts),
   `com.apple.security.app-sandbox = true` with zero
   `com.apple.security.network.client` on macOS app, extension, and XPC service
   (`SEC-01`), Required Reason API
   `PrivacyInfo.xcprivacy` manifests (`NSPrivacyAccessedAPICategoryFileTimestamp`
   `C617.1`, `NSPrivacyAccessedAPICategorySystemBootTime` `35F9.1`,
   `NSPrivacyTracking = false`) on app, extension, and
   `UnpolarBundledModel.framework`, App Store / Safari packaging scaffolding
   (`Assets.xcassets/AppIcon.appiconset` for iOS/iPadOS/macOS, `UILaunchScreen`
   on iOS/iPadOS, `ITSAppUsesNonExemptEncryption = NO` on both platforms,
   `LSApplicationCategoryType` on macOS, extension `Info.plist` keys
   `NSExtensionPointIdentifier = com.apple.Safari.web-extension` and
   `NSExtensionPrincipalClass = $(PRODUCT_MODULE_NAME).SafariWebExtensionHandler`,
   and `APPLICATION_EXTENSION_API_ONLY = YES` on extension-linked targets), EN/PL
   localization catalog
   scaffolding (`Localizable.xcstrings` for `en` and `pl`, plus `knownRegions`),
   and approved deployment targets (`iOS 26.0`,
   `iPadOS 26.0`, `macOS 26.0`), matching [section 29.5](../../29-device-performance.md#295-device-coverage)
   and [ADR-0026](../../adr/0026-app-store-device-restriction.md). Use cross-volume-safe
   APFS clonefile (`cp -c "$SRC" "$DST" 2>/dev/null || cp "$SRC" "$DST"`,
   avoiding `EXDEV` when `DerivedData` sits on an external volume) with explicit
   input/output file lists when packaging `UnpolarBundledModel.framework` (and
   skip heavy GGUF resources in `swift test`).
   Keep private signing identities outside shared files and CI logs.
3. Make launch/extension activation inert: no page extraction, capture or external
   traffic. Do not add model resources, cloud entitlements or Premium packages.
4. Create initial R1 `perf/budgets.yaml` (with explicit bootstrap tolerances for
   `P09` launch/idle cold/warm baselines and locked `distribution` settings) and
   initial `perf/memory-ledger.yaml` with `handler-baseline` (`max_bytes`
   initially matching `measured_standalone_bytes`, then zeroed in task `072a`
   when `decision-engine` entries land so idle handler footprint is not
   double-counted), plus
   maintained native launch/idle smoke benchmarks and `make check-r1-performance`
   (PERF-09). Simulator and macOS build checks run cleanly here without waiting
   on physical hardware; task P09 joins `018` and `017a` to capture and lock the
   first physical baselines on `floor-mobile` (iPad Air M3) and `floor-mac`.
   (Task 026 is deferred by ADR-0055.)

## Verification and evidence

Build the declared simulator and macOS destinations with warnings as errors.
Inspect product membership, nested extensions and entitlements. Record the actual
toolchain and command outputs; signed physical device baselines run next in
task P09 using task 017a's approved route (task P17's Store qualification is not
a prerequisite for those runs). Run a **recommended early owner TestFlight
canary (`33.12`)** right after `018` to confirm
`UIRequiredDeviceCapabilities = [iphone-performance-gaming-tier]` installs on
`iPad Air M3` ahead of `P17`'s mandatory release gate
([ADR-0026](../../adr/0026-app-store-device-restriction.md)). Show the app builds from a clean public clone without Premium secrets and needs no
purchase or account; tasks 008 and 010 later add the OSS-01 and FREE-01 checks.
Do not claim future model journeys.

## Stop conditions

Missing signing access or unknown group-identifier semantics needs owner/platform
qualification, not an invented identifier, entitlement or broader permission.

## Acceptance

All native skeleton targets, `perf/budgets.yaml`, `perf/memory-ledger.yaml`,
concrete bundle/App Group IDs, and `make check-r1-performance` build cleanly from
the public repository with zero external traffic or unconsented behavior.
