# Filter editor and starter library

When R1 card `074` lands the user filter editor, starter library, and Try-it typed-text screen, `ios-app-visual` reviews them across iPhone and iPad in light/dark and default/AccessibilityXXXL sizes for spacing-based grouping, restrained saturated color, and zero truncated labels.

## Sub-features

- `ios-filter-editor-visual` reviews question, answer dim switches, and threshold controls at AccessibilityXXXL (scheduled for `074`).
- `ios-starter-library-and-try-it-visual` reviews starter filter rows and Try-it result states without per-row borders or saturated canvas fills (scheduled for `074`).

## How to get to it (user POV)

- Open the Filters tab in `Unpolar` on iPhone or iPad, add or edit a domain filter, browse the starter library, and test typed text in Try-it.

## Driving it with ios-app-visual

Preconditions:

- Card `074` has landed the filter editor, starter library, and Try-it views.

- **Extend capture matrix.** Add iPhone and iPad light/dark/default/AccessibilityXXXL captures to `UnpolarIOSVisualCaptureTests`.
- **Run visual review.** Run `visual_review.py --routes simulator --output-dir build/visual-verification/ios` and verify zero findings on all six P12 criteria including squint-test grouping.

## Gotchas

- Keep answer labels and threshold help text unwrapped and scrollable at AccessibilityXXXL; never use `.lineLimit(1)` on filter questions or answers.
