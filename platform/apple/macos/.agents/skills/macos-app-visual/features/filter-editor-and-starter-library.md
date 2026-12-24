# Filter editor and starter library

When R1 card `074` lands the macOS multi-question (up to 3 per domain) filter editor, starter library, and Try-it typed-text screen, `macos-app-visual` reviews them in light and dark windows for spacing-based grouping, restrained saturated color, and zero truncated labels.

## Sub-features

- `macos-filter-editor-visual` reviews question groups, answer dim switches, and threshold help controls without per-row borders or clipping (scheduled for `074`).
- `macos-starter-library-and-try-it-visual` reviews starter filter rows and Try-it result states without saturated canvas fills (scheduled for `074`).

## How to get to it (user POV)

- Open the Filters view in `Unpolar` on macOS, add or edit a domain filter (up to three questions), browse the starter library, and test typed text in Try-it.

## Driving it with macos-app-visual

Preconditions:

- Card `074` has landed the filter editor, starter library, and Try-it views.

- **Extend capture matrix.** Add macOS light and dark captures to `UnpolarMacOSVisualCaptureTests`.
- **Run visual review.** Run `visual_review.py --routes macos --output-dir build/visual-verification/macos` and verify zero findings on all six P12 criteria including squint-test grouping.

## Gotchas

- Keep multi-question sections separated by spacing rather than boxing every question or answer row with strokes.
