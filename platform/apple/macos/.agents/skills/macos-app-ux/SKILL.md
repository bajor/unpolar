---
name: macos-app-ux
description: "Verify UX behavior of the unpolar macOS app and its Safari Web Extension UI through the macOS accessibility tree. Checks native-first Apple components against platform/apple/macos/UX-DECISIONS.md, macOS conventions, usable defaults, VoiceOver/keyboard focus preservation, visible labeled controls, shared interaction parity across app and extension UI, and R1 screen presence (reporting unbuilt screens as not_present, never pass). Use whenever touching platform/apple/macos, platform/apple/shared/UI, or Safari extension UI."
---

# macos-app-ux

Per-app UX verification skill for the macOS app (`UnpolarMacOS` + `UnpolarMacOSSafariExtension`, task `P10`, `SKL-02`). Drives the real app through the macOS accessibility tree via XCUITest (`UnpolarMacOSUITests/UnpolarMacOSUXAccessibilityTests`), captures each checked screen, and emits one structured UX report (`macos-app-ux-report.json` + `macos-app-ux-report.md`).

> **Scope boundary:** This skill verifies **UX behavior**, not visual styling (visual styling/layout belongs to `macos-app-visual`, task `P12`). Any R1 screen need without a screen yet MUST be reported as `not_present`, never as `pass`.
>
> **When to run (relevance gate):** Run only on tickets that change `platform/apple/macos`, `platform/apple/shared/UI`, or macOS Safari extension UI. Skip on docs, tooling, CI, iOS-only, pure domain/SwiftPM, or E2E harness-only tickets.

## Launch

Build and launch `UnpolarMacOS` through `UnpolarMacOSUITests/UnpolarMacOSUXAccessibilityTests` using isolated external `apple-dev` DerivedData and an isolated fixture App Group directory (`--unpolar-fixture-mode --unpolar-app-group-temp-dir=<tmp>`):

```sh
# From repository root (or resolve repo root from platform/apple/macos):
.venv/bin/python platform/apple/macos/.agents/skills/macos-app-ux/scripts/ux_verify.py \
  --routes macos \
  --output-dir build/ux-verification/macos
```

- **macOS runtime route:** Builds and runs `UnpolarMacOSUITests/UnpolarMacOSUXAccessibilityTests` on `platform=macOS,arch=arm64`, verifies `unpolar.inert.status` is accessible and usable without blocking prompts, and exports `ux-accessibility-tree.txt`, `ux-accessibility-snapshot.json`, and `ux-screen-*.png` via `xcrun xcresulttool export attachments`. Requires an unlocked macOS GUI session with Automation Mode enabled (`automationmodetool enable-automationmode-without-authentication`).
- **Static-only audit mode (host/CI without GUI session):** Pass `--routes static` to audit SwiftUI views, Safari extension resources, and `platform/apple/macos/UX-DECISIONS.md` deterministically.
- **Isolation:** Each run uses a disposable temp App Group directory and terminates only the `XCUIApplication` instance it launched.

## Doctor

Run the read-only doctor check before driving the macOS app (or whenever a run looks off):

```sh
.venv/bin/python platform/apple/macos/.agents/skills/macos-app-ux/scripts/ux_verify.py --doctor
```

Confirms `Unpolar.xcodeproj` exists, `platform/apple/macos/UX-DECISIONS.md` parses with zero schema errors, and macOS Automation Mode readiness.

## Drive

Read [`features/README.md`](features/README.md) first, then run the full UX verification sequence:

1. **Native-first & `UX-DECISIONS.md` enforcement (`native-first-justification`):**
   - Inspect every SwiftUI view in `platform/apple/macos/App/` and `platform/apple/shared/UI/` plus Safari extension UI in `platform/apple/macos/Extension/Resources/`.
   - Every R1 need with a screen must use native Apple SwiftUI/AppKit/Web controls wherever one meets the need.
   - Any custom replacement MUST have a complete entry in `platform/apple/macos/UX-DECISIONS.md` specifying `Screen`, `Element`, `Need`, `Native option tried`, `Concrete shortfall`, and `Evidence`. A custom replacement without a complete entry **fails**.
2. **Focus preservation (`focus-preservation`):**
   - After toggle, reveal, filter edit/delete, row removal, or refresh, VoiceOver and keyboard focus MUST remain on or move to the adjacent element (`@AccessibilityFocusState`, `@FocusState`, `AccessibilityNotification.LayoutChanged` / `.ScreenChanged`, or `NSAccessibility.post(..., notification: .focusedUIElementChanged)`) — never lost to `nil` or window root.
3. **Discoverability (`discoverable-labeled-controls`):**
   - Every action MUST be reachable through a visible, labeled control. Swipe-only deletes (`.swipeActions` without a visible labeled delete control), long-press-only actions, hover-only actions, or unlabeled interactive controls **fail**.
4. **Shared interaction parity (`shared-interaction-parity`):**
   - The same user need (such as site switches) MUST use one consistent interaction across the macOS app and its Safari Web Extension popup UI. Divergent controls for the same need **fail**.
5. **macOS conventions & usable defaults (`platform-conventions`, `usable-defaults`):**
   - Native SwiftUI `@main App`, explicit minimum window size (`minWidth`/`minHeight`), Dynamic Type/system font styles, MV3 Safari extension manifest (exact `optional_host_permissions: ["https://*/*"]` per ADR-0098, zero `<all_urls>`), localized EN/PL copy, and immediate usable launch with zero sign-in/purchase/setup blockers.
6. **R1 screen presence (`r1-screen-presence`):**
   - Check all seven R1 inference needs (`agreement`, `site-switches`, `filter-editor`, `starter-library`, `try-it`, `decision-wait-settings`, `dim-reveal-controls`; ADR-0055, ADR-0064). Any need without a screen yet MUST be reported as `not_present`, **never** as `pass`.
7. **Live accessibility capture (`runtime-accessibility-capture`):**
   - Run `--routes macos` to drive the built macOS app through XCTest accessibility APIs and capture both `ux-accessibility-tree.txt` / `ux-accessibility-snapshot.json` and `ux-screen-*.png` per checked screen.

## Evidence

- **Output directory:** `build/ux-verification/macos/` (or custom `--output-dir`), attached as GitHub Actions / Entire trail evidence:
  - `macos-app-ux-report.json` — machine-readable UX report (`app: "macos"`, `overall_status`, `routes`, `screens_captured`, `summary`, and `checks[]` where every check includes `id`, `status`, `screen`, `element`, `rule`, `evidence`).
  - `macos-app-ux-report.md` — human-readable summary table for PR/trail attachment.
  - `captures/macos/` — exported accessibility tree dumps (`ux-accessibility-tree.txt`), snapshots (`ux-accessibility-snapshot.json`), and screen captures (`ux-screen-*.png`).
- **Privacy hygiene:** Never persist Team IDs, signing identities, `/Users/...` machine paths, UUIDs, or user text in reports or exported captures.

## Cleanup

Terminate only the macOS `XCUIApplication` instance launched by the test (`app.terminate()` in `defer`) and remove scratch temp App Group directories; **never delete `build/ux-verification/macos/` proof artifacts** during cleanup. Verify `macos-app-ux-report.json`, `macos-app-ux-report.md`, and `captures/` remain intact after cleanup.

## Helpers

| Command | Purpose |
|---|---|
| `.venv/bin/python platform/apple/macos/.agents/skills/macos-app-ux/scripts/ux_verify.py --doctor` | Read-only check of `UX-DECISIONS.md`, `Unpolar.xcodeproj`, and macOS Automation Mode |
| `.venv/bin/python platform/apple/macos/.agents/skills/macos-app-ux/scripts/ux_verify.py --routes static --output-dir build/ux-verification/macos` | Deterministic static UX audit of macOS app + extension UI + `UX-DECISIONS.md` |
| `.venv/bin/python platform/apple/macos/.agents/skills/macos-app-ux/scripts/ux_verify.py --routes macos --output-dir build/ux-verification/macos` | Full macOS UX audit + live macOS accessibility tree and screen capture |

## Stop Conditions

- Do not mistake visual styling for UX behavior (that is `macos-app-visual`, task `P12`).
- Never report an R1 need without a screen yet as `pass`; report it as `not_present`.
- Never ignore or bypass `platform/apple/macos/UX-DECISIONS.md` for custom controls.
