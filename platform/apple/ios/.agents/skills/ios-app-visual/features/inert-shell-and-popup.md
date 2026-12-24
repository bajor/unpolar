# Inert shell and extension popup

The delivered R1 iOS/iPadOS shell (`UnpolarInertStatusView`) and Safari Web Extension popup (`popup.html` + `popup.css`) establish typographic hierarchy through shared tokens, group text through spacing, avoid saturated backgrounds and redundant borders, and scale cleanly to AccessibilityXXXL / 32px root text size.

## Sub-features

- `ios-iphone-shell-visual` captures `UnpolarInertStatusView` on iPhone Simulator across light/dark and default (`L`) / `AccessibilityXXXL`.
- `ios-ipad-shell-visual` captures `UnpolarInertStatusView` on iPad across light/dark and default (`L`) / `AccessibilityXXXL`.
- `ios-popup-visual` captures the bundled Safari extension popup in WebKit across light/dark and `16px` / `32px` root font size.

## How to get to it (user POV)

- Launch `Unpolar` on iPhone or iPad in light and dark mode at default and AccessibilityXXXL text sizes.
- Open the Safari Web Extension toolbar popup on light and dark themes at default and enlarged text sizes.

## Driving it with ios-app-visual

Preconditions:

- `visual_review.py --doctor` exits `0` with `visual_check_ok: true`.
- An iOS 26.x Simulator runtime with iPhone and iPad device types is available.

- **Doctor check.** Run `.venv/bin/python platform/apple/ios/.agents/skills/ios-app-visual/scripts/visual_review.py --doctor`. Exit code `0` confirms `STYLE-01` and simulator availability.
- **Full iOS visual review.** Run `.venv/bin/python platform/apple/ios/.agents/skills/ios-app-visual/scripts/visual_review.py --routes simulator --output-dir build/visual-verification/ios`. Exit code `0`; `ios-app-visual-report.json` lists all 12 screenshots (`iphone` 4, `ipad` 4, `popup` 4), generates 12 `squint-*.png` blurred copies, and reports 0 findings.

## Gotchas

- Never skip dark-mode captures; omitting dark mode fails `B4`.
- If `make visual-check` fails, the review stops immediately without reviewing screenshots (`B3`).
