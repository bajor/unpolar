# Typed `CON-01` Native Bridge and Isolated Safari Fixture Route

## Sub-features

- Typed `CON-01` message round-trip (`GetSiteStatus` -> `GetSiteStatusResponse`,
  `SetFiltering` -> `SetFilteringResponse`) inside the Safari Web Extension
  `.appex` with fail-closed origin validation, deadline/cancellation checks,
  deduplication, and zero raw-text leakage (`021`).
- Debug-only `127.0.0.1:41973` loopback Safari fixture host (`SafariFixtureHost`)
  strictly excluded from Release builds (`020a`, `SITE-01`, `REL-01`).

## How to get to it (user POV)

With the Safari Web Extension active in Debug test builds, Safari loads a
synthetic loopback page on `http://127.0.0.1:41973`, relays a typed `CON-01`
message through the background script to `SafariWebExtensionHandler` even when
the containing app is closed, and receives a typed absent-consent response
without mutating state or leaking page text.

## Driving it with `make apple-test`

Run from the repository root:

```sh
make apple-test
```

This runs explicit-destination `xcodebuild test` for both `UnpolarMacOS`
(`platform=macOS,arch=arm64`) and `UnpolarIOS` (explicit iOS 26+ iPad
Simulator), executing:

- `UnpolarIOSTests` (`UnpolarIOSSkeletonTests`, `UnpolarIOSNativeBridgeTests`,
  `UnpolarIOSSmokeBridgeTests`, `UnpolarIOSPopupVisualTests`) and
  `UnpolarIOSUITests` (host/simulator tests including loopback fixture lifecycle
  and smoke).
- `UnpolarMacOSTests` (`UnpolarMacOSSkeletonTests`,
  `UnpolarMacOSNativeBridgeTests`, `UnpolarMacOSSmokeBridgeTests`) and
  `UnpolarMacOSUITests` (when macOS Automation Mode is enabled).

Verify separate result bundles and metadata exist under:

- `build/xcresult/ios-simulator/UnpolarIOS-<short-sha>.xcresult` and `.result.json`
- `build/xcresult/macos/UnpolarMacOS-<short-sha>.xcresult` and `.result.json`

## Gotchas

- Real Safari end-to-end tests (`@device` tests in
  `UnpolarIOSSafariFixtureRouteTests` and `UnpolarMacOSSafariFixtureRouteTests`)
  require signed Debug builds and real Safari extension enablement on physical
  `floor-mobile` (`iPhone Air` first, `iPad Air M3` fallback per `ADR-0099`) or unlocked `floor-mac`, and are skipped during
  plain simulator `APL-01` runs.
- Supplying an empty `--selector ""` or a missing/placeholder destination fails
  closed (`B3`).
