# Inert Launch and Absent-Consent State

## Sub-features

- Inert app launch on iOS/iPadOS (`UnpolarIOS`) and macOS (`UnpolarMacOS`) with
  zero account, sign-in, purchase, or external network prompts (`REQ-FREE`,
  `REQ-NO-COLLECTION`).
- Explicit absent-consent indicator (`ConsentStatus.missing` rendered via
  `unpolar.inert.consent`) confirming filtering stays inactive before the user
  accepts the local-inference agreement (`REQ-INFORMED-CONSENT`).
- Zero files written to the isolated App Group fixture container on launch.

## How to get to it (user POV)

Open the `Unpolar` app on iOS/iPadOS or macOS from a clean install (no accepted
agreement). The main view (`UnpolarInertStatusView`) immediately displays the
app title (`unpolar`), inactive skeleton status, absent-consent notice, and
no-account/no-network privacy statement without modal gates.

## Driving it with `make apple-smoke`

Run from the repository root:

```sh
make apple-smoke
```

This executes:

- `UnpolarIOSUITests/UnpolarIOSSmokeTests` on an explicit iOS 26+ iPad
  Simulator (`floor-mobile` class), asserting `unpolar.inert.status.body`,
  `unpolar.inert.consent`, `unpolar.inert.privacy`, absence of blocking
  account/purchase buttons, and `0` files created in the isolated temporary App
  Group container.
- `UnpolarMacOSUITests/UnpolarMacOSSmokeTests` on `platform=macOS,arch=arm64`
  (when Automation Mode and an unlocked GUI session are active; otherwise
  `UnpolarMacOSTests/UnpolarMacOSSmokeBridgeTests` plus direct inert launch
  smoke with `canary_mode: "fallback_device_lab_floor_mac"`).
- `UnpolarIOSSmokeBridgeTests` and `UnpolarMacOSSmokeBridgeTests`, asserting
  `UnpolarAppComposition.makeInertSnapshot` returns `.missing` consent and
  `NativeBridgeHandler` returns a valid `CON-01` `GetSiteStatusResponse` with
  `consentStatus: "missing"` and `globalFilteringEnabled: false`.

Confirm `build/xcresult/ios-simulator/smoke-UnpolarIOS-*.result.json` and
`build/xcresult/macos/smoke-UnpolarMacOS-*.result.json` both report
`status: "pass"`, `executed_tests > 0`, `failed_tests: 0`, and the exact
40-character `HEAD` commit SHA.

## Gotchas

- Never treat a screenshot or successful process launch alone as passing
  `SMK-01`; the smoke suite must assert the accessibility identifiers and zero
  written files inside the isolated App Group fixture directory.
- On macOS, an unlocked desktop session with
  `automationmodetool enable-automationmode-without-authentication` is required
  to run `UnpolarMacOSUITests` locally.
