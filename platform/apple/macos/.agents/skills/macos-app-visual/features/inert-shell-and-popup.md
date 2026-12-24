# Inert shell and extension popup

The delivered R1 macOS shell (`UnpolarInertStatusView` inside `UnpolarMacOSApp`) and Safari Web Extension popup (`popup.html` + `popup.css`) establish typographic hierarchy through shared tokens, group text through spacing, avoid saturated backgrounds and redundant borders, and scale cleanly without clipping.

## Sub-features

- `macos-shell-visual` captures `UnpolarInertStatusView` on macOS in light (`Aqua`) and dark (`DarkAqua`) appearance using pure native `Font.TextStyle` (per `P11 Deliver item 1`).
- `macos-popup-visual` captures the bundled Safari extension popup in WebKit across light/dark and `16px` / `32px` root font size.

## How to get to it (user POV)

- Open `Unpolar` on macOS in light and dark system appearance.
- Open the Safari Web Extension toolbar popup on light and dark themes at default and enlarged text sizes.

## Driving it with macos-app-visual

Preconditions:

- `visual_review.py --doctor` exits `0` with `visual_check_ok: true` and `macos_automation_mode_ready: true`.

- **Doctor check.** Run `.venv/bin/python platform/apple/macos/.agents/skills/macos-app-visual/scripts/visual_review.py --doctor`. Exit code `0` confirms `STYLE-01` and macOS Automation Mode readiness.
- **Full macOS visual review.** Run `.venv/bin/python platform/apple/macos/.agents/skills/macos-app-visual/scripts/visual_review.py --routes macos --output-dir build/visual-verification/macos`. Exit code `0`; `macos-app-visual-report.json` lists all 6 screenshots (`mac` 2, `popup` 4), generates 6 `squint-*.png` blurred copies, records the `MacOSX26.5.sdk` platform note, and reports 0 findings.

## Gotchas

- Never skip dark-mode captures; omitting dark mode fails `B4`.
- If `make visual-check` fails, the review stops immediately without reviewing screenshots (`B3`).
- Keep pure native `Font.system(textStyle)` on macOS with zero `#if DEBUG` scaling hooks (`P11 Deliver item 1`).
