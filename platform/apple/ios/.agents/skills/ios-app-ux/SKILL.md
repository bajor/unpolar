---
name: ios-app-ux
description: "Verify UX behavior of the unpolar iOS/iPadOS app and its Safari Web Extension UI through the accessibility tree on physical floor-mobile (single device: iPhone Air first, iPad Air M3 fallback per ADR-0099) and iOS Simulator fallback (ADR-0078). Checks native-first Apple components against platform/apple/ios/UX-DECISIONS.md, iOS/iPadOS conventions, usable defaults, VoiceOver/keyboard focus preservation, visible labeled controls, shared interaction parity across app and extension UI, and R1 screen presence (reporting unbuilt screens as not_present, never pass). Use whenever touching platform/apple/ios, platform/apple/shared/UI, or Safari extension UI."
---

# ios-app-ux

Per-app UX verification skill for the iOS/iPadOS app (`UnpolarIOS` + `UnpolarIOSSafariExtension`, task `P10`, `SKL-02`). Drives the real app through the accessibility tree on physical `floor-mobile` (`iPhone Air` `iPhone18,4` first, falling back to `iPad Air M3` `iPad15,3` per `ADR-0099`) and iOS Simulator (`ADR-0078`), captures each checked screen, and emits one structured UX report (`ios-app-ux-report.json` + `ios-app-ux-report.md`).

> **Scope boundary:** This skill verifies **UX behavior**, not visual styling (visual styling/layout belongs to `ios-app-visual`, task `P12`). Any R1 screen need without a screen yet MUST be reported as `not_present`, never as `pass`.
>
> **When to run (relevance gate):** Run only on tickets that change `platform/apple/ios`, `platform/apple/shared/UI`, or iOS Safari extension UI. Skip on docs, tooling, CI, macOS-only, pure domain/SwiftPM, or E2E harness-only tickets.

## Launch

Build and launch `UnpolarIOS` through `UnpolarIOSUITests/UnpolarIOSUXAccessibilityTests` using isolated external `apple-dev` DerivedData, an isolated fixture App Group directory (`--unpolar-fixture-mode --unpolar-app-group-temp-dir=<tmp>`), and per-device OS locks (`/tmp/unpolar-device-locks/floor-mobile.lock` for physical `floor-mobile`):

```sh
# From repository root (or resolve repo root from platform/apple/ios):
.venv/bin/python platform/apple/ios/.agents/skills/ios-app-ux/scripts/ux_verify.py \
  --routes simulator,device \
  --output-dir build/ux-verification/ios
```

- **Simulator route:** Selects an available iOS Simulator via `xcrun simctl list devices available --json`, builds and runs `UnpolarIOSUITests/UnpolarIOSUXAccessibilityTests`, and verifies `unpolar.inert.status` is visible in the live accessibility tree.
- **Physical device route (task `017a` `devicectl`, `ADR-0099`):** Discovers one paired `floor-mobile` device via `xcrun devicectl list devices --json-output` (`iPhone Air` `iPhone18,4` first, falling back to `iPad Air M3` `iPad15,3`; USB or local network, Auto-Lock off, UI Automation ON), acquires `/tmp/unpolar-device-locks/floor-mobile.lock`, runs `xcodebuild -scheme UnpolarIOS -allowProvisioningUpdates -only-testing:UnpolarIOSUITests/UnpolarIOSUXAccessibilityTests test`, and exports accessibility + screenshot attachments via `xcrun xcresulttool export attachments`.
- **Static-only audit mode (host/CI without simulator or device):** Pass `--routes static` to audit SwiftUI views, Safari extension resources, and `platform/apple/ios/UX-DECISIONS.md` deterministically.
- **Isolation:** Never run two physical `floor-mobile` sessions concurrently; the helper acquires `/tmp/unpolar-device-locks/floor-mobile.lock` exclusively.

## Doctor

Run the read-only doctor check before driving Simulator or physical `floor-mobile` (or whenever a run looks off):

```sh
.venv/bin/python platform/apple/ios/.agents/skills/ios-app-ux/scripts/ux_verify.py --doctor
```

Confirms `Unpolar.xcodeproj` exists, `platform/apple/ios/UX-DECISIONS.md` parses with zero schema errors, an iOS Simulator is available, and physical `floor-mobile` (`iPhone Air` first, `iPad Air M3` fallback) pairing status via `xcrun devicectl`.

## Drive

Read [`features/README.md`](features/README.md) first, then run the full UX verification sequence:

1. **Native-first & `UX-DECISIONS.md` enforcement (`native-first-justification`):**
   - Inspect every SwiftUI view in `platform/apple/ios/App/` and `platform/apple/shared/UI/` plus Safari extension UI in `platform/apple/ios/Extension/Resources/`.
   - Every R1 need with a screen must use native Apple SwiftUI/UIKit/Web controls wherever one meets the need.
   - Any custom replacement MUST have a complete entry in `platform/apple/ios/UX-DECISIONS.md` specifying `Screen`, `Element`, `Need`, `Native option tried`, `Concrete shortfall`, and `Evidence`. A custom replacement without a complete entry **fails**.
2. **Focus preservation (`focus-preservation`):**
   - After toggle, reveal, filter edit/delete, row removal, or refresh, VoiceOver and keyboard focus MUST remain on or move to the adjacent element (`@AccessibilityFocusState`, `@FocusState`, or `AccessibilityNotification.LayoutChanged` / `.ScreenChanged` focus target) — never lost to `nil` or window root.
3. **Discoverability (`discoverable-labeled-controls`):**
   - Every action MUST be reachable through a visible, labeled control. Swipe-only deletes (`.swipeActions` without a visible labeled delete control), long-press-only actions, hover-only actions, or unlabeled interactive controls **fail**.
4. **Shared interaction parity (`shared-interaction-parity`):**
   - The same user need (such as site switches) MUST use one consistent interaction across the iOS app and its Safari Web Extension popup UI. Divergent controls for the same need **fail**.
5. **iOS/iPadOS conventions & usable defaults (`platform-conventions`, `usable-defaults`):**
   - Native SwiftUI `@main App`, Dynamic Type text styles (no unscaled fixed-point-only fonts), MV3 Safari extension manifest (exact `optional_host_permissions: ["https://*/*"]` per ADR-0098, zero `<all_urls>`), localized EN/PL copy, and immediate usable launch with zero sign-in/purchase/setup blockers.
6. **R1 screen presence (`r1-screen-presence`):**
   - Check all seven R1 inference needs (`agreement`, `site-switches`, `filter-editor`, `starter-library`, `try-it`, `decision-wait-settings`, `dim-reveal-controls`; ADR-0055, ADR-0064). Any need without a screen yet MUST be reported as `not_present`, **never** as `pass`.
7. **Live accessibility capture (`runtime-accessibility-capture`):**
   - Run `--routes device` (or `--routes simulator,device`) when a physical `floor-mobile` device (`iPhone Air` first, `iPad Air M3` fallback) is available, falling back to `--routes simulator` (`ADR-0078`) when neither physical device is available, to drive the app through XCTest accessibility APIs and capture both `ux-accessibility-tree.txt` / `ux-accessibility-snapshot.json` and `ux-screen-*.png` per checked screen.

## Evidence

- **Output directory:** `build/ux-verification/ios/` (or custom `--output-dir`), attached as GitHub Actions / Entire trail evidence:
  - `ios-app-ux-report.json` — machine-readable UX report (`app: "ios"`, `overall_status`, `routes`, `screens_captured`, `summary`, and `checks[]` where every check includes `id`, `status`, `screen`, `element`, `rule`, `evidence`).
  - `ios-app-ux-report.md` — human-readable summary table for PR/trail attachment.
  - `captures/<route>/` — exported accessibility tree dumps (`ux-accessibility-tree.txt`), snapshots (`ux-accessibility-snapshot.json`), and screen captures (`ux-screen-*.png`).
- **Privacy hygiene:** Never persist raw device UDIDs, CoreDevice hostnames, Team IDs, signing identities, `/Users/...` machine paths, or user text in reports or exported captures.

## Cleanup

Terminate only the simulator/device test app instance launched by XCUITest (`app.terminate()` in `defer`) and remove scratch temp App Group directories; **never delete `build/ux-verification/ios/` proof artifacts** during cleanup. Verify `ios-app-ux-report.json`, `ios-app-ux-report.md`, and `captures/` remain intact after cleanup.

## Helpers

| Command | Purpose |
|---|---|
| `.venv/bin/python platform/apple/ios/.agents/skills/ios-app-ux/scripts/ux_verify.py --doctor` | Read-only check of `UX-DECISIONS.md`, `Unpolar.xcodeproj`, iOS Simulator, and `floor-mobile` (`iPhone Air` / `iPad Air M3`) |
| `.venv/bin/python platform/apple/ios/.agents/skills/ios-app-ux/scripts/ux_verify.py --routes static --output-dir build/ux-verification/ios` | Deterministic static UX audit of iOS app + extension UI + `UX-DECISIONS.md` |
| `.venv/bin/python platform/apple/ios/.agents/skills/ios-app-ux/scripts/ux_verify.py --routes simulator --output-dir build/ux-verification/ios` | Full iOS UX audit + live Simulator accessibility tree and screen capture |
| `.venv/bin/python platform/apple/ios/.agents/skills/ios-app-ux/scripts/ux_verify.py --routes simulator,device --output-dir build/ux-verification/ios` | Full iOS UX audit + Simulator + physical `floor-mobile` (`iPhone Air` first, `iPad Air M3` fallback) accessibility capture |

## Stop Conditions

- Do not mistake visual styling for UX behavior (that is `ios-app-visual`, task `P12`).
- Never report an R1 need without a screen yet as `pass`; report it as `not_present`.
- Never ignore or bypass `platform/apple/ios/UX-DECISIONS.md` for custom controls.
- Use at most one physical `floor-mobile` device per run (`iPhone Air` first, `iPad Air M3` fallback per `ADR-0099`).
