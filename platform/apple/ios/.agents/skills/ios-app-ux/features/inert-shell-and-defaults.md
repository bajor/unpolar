# Inert shell and defaults

The delivered iOS/iPadOS shell launches immediately into a readable, localized inert status screen with zero sign-in, purchase, or configuration prompts and an inert MV3 Safari Web Extension.

## Sub-features

- `ios-launch-defaults` opens directly into `UnpolarInertStatusView` with localized EN/PL copy and zero blocking prompts.
- `ios-native-first` confirms every rendered view uses native Apple SwiftUI controls or has a complete `UX-DECISIONS.md` entry.
- `ios-accessibility-capture` captures the live accessibility tree and screen PNG on Simulator and physical `iPad Air M3`.

## How to get to it (user POV)

- Open the `Unpolar` app on iPad or iPhone (Simulator or physical `iPad Air M3`).
- Inspect the Safari Web Extension manifest bundled inside `UnpolarSafariExtension.appex`.

## Driving it with ios-app-ux

Preconditions:

- `ux_verify.py --doctor` exits `0` with `ux_decisions: "ok"`.
- Simulator is available (and `iPad Air M3` is paired for physical device captures).

- **Doctor check.** Run `.venv/bin/python platform/apple/ios/.agents/skills/ios-app-ux/scripts/ux_verify.py --doctor`. Exit code `0` confirms `UX-DECISIONS.md` and `Unpolar.xcodeproj` readiness.
- **Run Simulator capture and audit.** Run `.venv/bin/python platform/apple/ios/.agents/skills/ios-app-ux/scripts/ux_verify.py --routes simulator --output-dir build/ux-verification/ios`. Exit code `0`; `ios-app-ux-report.json` shows `overall_status: "pass"`, `unpolar.inert.status` captured, and zero unjustified custom controls.
- **Run physical iPad Air M3 capture.** Run `.venv/bin/python platform/apple/ios/.agents/skills/ios-app-ux/scripts/ux_verify.py --routes device --output-dir build/ux-verification/ios`. Exit code `0`; `captures/device/` contains `ux-accessibility-tree.txt`, `ux-accessibility-snapshot.json`, and `ux-screen-inert-status.png`.

## Gotchas

- Never run physical captures on an iPhone; `ux_verify.py` targets only `iPad15,3`.
- Do not delete `build/ux-verification/ios/` after the run; attach the report and sanitized captures as trail/CI evidence.
