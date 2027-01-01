---
name: verify-unpolar
description: Drive the real unpolar iOS/iPadOS and macOS apps and Safari Web Extension through explicit-destination Apple build/test (make apple-test, APL-01) and observable smoke journeys (make apple-smoke, SMK-01), verifying inert launch, absent-consent state, typed CON-01 bridge responses, and zero collection with exact-commit .xcresult evidence. Use whenever touching UI, Safari, or model changes in github.com/bajor/unpolar.
---

# Verify `unpolar` (Initial R1 Skeleton — Task 022)

Project-local verification runbook for `github.com/bajor/unpolar` (`SKL-02`,
`POL-01`, `APL-01`, `SMK-01`). Task `022` seeds this runbook with the currently
shipped R1 skeleton capabilities (inert launch, absent-consent state, typed
`CON-01` native bridge, and isolated Debug Safari fixture route); later R1
tasks append features as they land before task `061` finalizes the runbook.

Never weaken assertions, invent unbuilt screens, or accept a screenshot or
process launch alone as behavioral evidence.

## When to Run (Relevance Gate)

Run `verify-unpolar` (`make apple-test`, `make apple-smoke`) **only** on tickets
that change Apple app UI, lifecycle, Safari Web Extension, Swift native bridge,
`project.yml` / `Unpolar.xcodeproj`, or bundled model/inference behavior. **Skip
it completely** on docs-only, CI/workflow, Python tooling (`tools/repo/**`),
skills-only, or pure non-Apple TypeScript tickets; do not run Simulator or
physical device builds when no Apple target is affected.

## Launch

Run from the root of `github.com/bajor/unpolar` on macOS with full Xcode:

```sh
# 1. Explicit-destination build + unit/UI suites (APL-01)
make apple-test

# 2. Observable smoke journey: inert launch, absent consent, typed CON-01 bridge (SMK-01)
make apple-smoke
```

Filter to one destination group when iterating locally:

```sh
make apple-test TARGET=ios-simulator
make apple-test TARGET=macos
make apple-smoke TARGET=ios-simulator
make apple-smoke TARGET=macos
```

Both commands enforce `SWIFT_TREAT_WARNINGS_AS_ERRORS=YES` and
`GCC_TREAT_WARNINGS_AS_ERRORS=YES`, fail closed on empty test selectors or
missing destinations, and pass `--unpolar-fixture-mode` plus an isolated
temporary `--unpolar-app-group-temp-dir=<tmp>` directory so runs never touch
production App Group state.

## Doctor

Run read-only preflight before driving the app:

```sh
make preflight
xcodebuild -project Unpolar.xcodeproj -scheme UnpolarIOS -showdestinations
xcrun xcresulttool --version
automationmodetool
```

Expected:

- `make preflight` exits `0` with `xcodebuild`, `simctl`, `devicectl`,
  `xcresulttool`, `swift`, and `swift-format` `[PASS]`.
- `UnpolarIOS -showdestinations` lists at least one eligible iOS 26+ iPad
  simulator (`floor-mobile` class per ADR-0065).
- For local macOS `XCUITest`, the desktop GUI session is unlocked and
  `automationmodetool` reports that Automation Mode does not require user
  authentication. When macOS GUI / TCC Accessibility is unavailable, both
  `make apple-test` and `make apple-smoke` preserve the canary `.xcresult`
  alongside a separate `-fallback` Swift unit/bridge run and mark macOS
  `blocked` until `device-lab` `floor-mac` XCUITest dispatch with exact-commit
  `.xcresult` evidence is wired in task `017b`.

## Drive

Follow the feature map under [features/README.md](features/README.md):

1. **Inert launch and absent-consent state:**
   [features/inert-launch-and-consent.md](features/inert-launch-and-consent.md)
   -> `make apple-smoke` (`UnpolarIOSSmokeTests`, `UnpolarMacOSSmokeTests`,
   `UnpolarIOSSmokeBridgeTests`, `UnpolarMacOSSmokeBridgeTests`).
2. **Typed `CON-01` native bridge and isolated Debug Safari fixture route:**
   [features/native-bridge-and-safari-fixture.md](features/native-bridge-and-safari-fixture.md)
   -> `make apple-test` (`UnpolarIOSNativeBridgeTests`,
   `UnpolarMacOSNativeBridgeTests`, `UnpolarIOSSafariFixtureRouteTests`,
   `UnpolarMacOSSafariFixtureRouteTests`).

Features not yet implemented in R1 (consent acceptance flow `032`/`041`,
site controls `037`/`042`, filter editor `073`/`074`, bundled model inference
`071a`/`072a`) remain marked `not_yet_built` in [features/README.md](features/README.md)
until their cards land.

## Evidence

Every `make apple-test` and `make apple-smoke` run stores separate destination
artifacts under `build/xcresult/`:

- `build/xcresult/ios-simulator/`:
  - `UnpolarIOS-<short-sha>.xcresult`, `UnpolarIOS-<short-sha>.result.json`,
    `UnpolarIOS-<short-sha>.raw.log` (`APL-01`)
  - `smoke-UnpolarIOS-<short-sha>.xcresult`,
    `smoke-UnpolarIOS-<short-sha>.result.json`,
    `smoke-UnpolarIOS-<short-sha>.raw.log` (`SMK-01`)
- `build/xcresult/macos/`:
  - `UnpolarMacOS-<short-sha>.xcresult`, `UnpolarMacOS-<short-sha>.result.json`,
    `UnpolarMacOS-<short-sha>.raw.log` (`APL-01`)
  - `smoke-UnpolarMacOS-<short-sha>.xcresult`,
    `smoke-UnpolarMacOS-<short-sha>.result.json`,
    `smoke-UnpolarMacOS-<short-sha>.raw.log` (`SMK-01`)

Inspect each `*.result.json` before claiming a pass:

- `commit` equals the exact 40-character `git rev-parse HEAD` SHA and `dirty == false`.
- `exit_code == 0`, `status == "pass"`, `executed_tests > 0`, `passed_tests > 0`, `failed_tests == 0`.
- `xcresult_id` is non-empty and binds `target`, `commit`, and bundle metadata.
- For `ios-simulator`, `ipad_destination_covered == true` (`floor-mobile` class).

## Cleanup

Each `XCUITest` and direct-launch smoke test creates a unique temporary App
Group fixture directory under `FileManager.default.temporaryDirectory` and
removes it in `defer`, terminating only the `XCUIApplication` instance it
launched. Never kill processes by name and never delete `build/xcresult/`
before recording evidence. To discard stale local scratch bundles after
recording proof:

```sh
rm -rf build/xcresult/
```

## Helpers

- `make apple-test` (`tools/repo apple-test`): explicit-destination `APL-01`
  build and test runner with `xcresulttool` inspection and fail-closed selector
  and destination validation.
- `make apple-smoke` (`tools/repo apple-smoke`): observable `SMK-01` smoke
  runner with hosted `macos-26` Aqua/TCC Accessibility canary fallback.
- `make check-memory-ledger` (`tools/repo check-memory-ledger`, `PERF-03`) and
  `make check-budgets` (`tools/repo check-budgets`, `BUDGET-03`): portable
  pre-commit / CI validators for `perf/memory-ledger.yaml` and
  `perf/budgets.yaml` measurement citations.
- [features/README.md](features/README.md): live R1 feature verification map.
