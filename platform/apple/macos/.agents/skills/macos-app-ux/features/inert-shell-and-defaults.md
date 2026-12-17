# Inert shell and defaults

The delivered macOS shell launches immediately into a readable, properly sized native window (`minWidth: 360, minHeight: 220`) with localized EN/PL copy, zero blocking prompts, and an inert MV3 Safari Web Extension.

## Sub-features

- `macos-launch-defaults` opens directly into `UnpolarInertStatusView` with localized EN/PL copy and zero sign-in/purchase blockers.
- `macos-native-first` confirms every rendered view uses native Apple SwiftUI/AppKit controls or has a complete `UX-DECISIONS.md` entry.
- `macos-accessibility-capture` captures the live macOS accessibility tree and window screenshot via XCUITest.

## How to get to it (user POV)

- Open `Unpolar.app` on macOS (`arm64`).
- Inspect the Safari Web Extension manifest bundled inside `UnpolarSafariExtension.appex`.

## Driving it with macos-app-ux

Preconditions:

- `ux_verify.py --doctor` exits `0` with `ux_decisions: "ok"`.
- macOS GUI session is unlocked with Automation Mode enabled for `--routes macos`.

- **Doctor check.** Run `.venv/bin/python platform/apple/macos/.agents/skills/macos-app-ux/scripts/ux_verify.py --doctor`. Exit code `0` confirms `UX-DECISIONS.md` and `Unpolar.xcodeproj` readiness.
- **Run macOS runtime capture and audit.** Run `.venv/bin/python platform/apple/macos/.agents/skills/macos-app-ux/scripts/ux_verify.py --routes macos --output-dir build/ux-verification/macos`. Exit code `0`; `macos-app-ux-report.json` shows `overall_status: "pass"`, `unpolar.inert.status` captured, and `captures/macos/` contains `ux-accessibility-tree.txt`, `ux-accessibility-snapshot.json`, and `ux-screen-inert-status.png`.

## Gotchas

- Headless/locked macOS sessions cannot run XCUITest UI captures; use `--routes static` on headless hosts and run `--routes macos` on an unlocked macOS GUI host or hosted `macos-26` CI runner.
- Do not delete `build/ux-verification/macos/` after the run; attach the report and sanitized captures as trail/CI evidence.
