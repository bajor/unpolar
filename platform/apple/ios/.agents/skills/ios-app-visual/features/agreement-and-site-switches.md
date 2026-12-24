# Agreement and site switches

When R1 cards `032` and `042` land the informed-consent agreement screen and X/Instagram site switch views, `ios-app-visual` extends capture coverage to verify hierarchy, spacing-based grouping, restrained accent color, minimal borders, and zero accessibility text truncation.

## Sub-features

- `ios-agreement-visual` checks consent copy hierarchy, single primary action accent restraint, and scrollable AccessibilityXXXL legibility (scheduled for `032`).
- `ios-site-switches-visual` checks X and Instagram switch rows in app and extension popup without per-row box borders or truncated labels (scheduled for `042`).

## How to get to it (user POV)

- Open `Unpolar` on first launch to see the mandatory local-inference agreement, then inspect site controls in the app and Safari extension popup.

## Driving it with ios-app-visual

Preconditions:

- `032` and `042` have landed the agreement and site-switch screens.

- **Extend capture matrix.** Add screen captures for agreement and site switches to `UnpolarIOSVisualCaptureTests` and `expected_screenshot_slots("ios")` across light/dark and default/AccessibilityXXXL.
- **Run visual review.** Run `visual_review.py --routes simulator --output-dir build/visual-verification/ios` and verify zero findings across all six P12 criteria.

## Gotchas

- Until `032`/`042` land, these screens do not exist yet; do not fabricate synthetic placeholder screenshots for unbuilt screens.
