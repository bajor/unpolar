# Filter editor and starter library

R1 filter management (`074`) lets the macOS user write, edit, replace, toggle, and delete one filter per domain, browse starter filters, and run "Try it" on typed text while preserving VoiceOver and keyboard focus and keeping every delete/edit action visibly labeled.

## Sub-features

- `filter-editor` edits a domain's question, 2 to 5 answers, hiding answers, and threshold, with visible labeled delete controls and focus preserved after edit or removal.
- `starter-library` lets the user adopt a starter filter explicitly without silent presets.
- `try-it` tests a draft filter on typed text before saving.

## How to get to it (user POV)

- Open `Unpolar.app` on macOS, navigate to Filters via mouse or keyboard, and open a domain filter editor, Starter Library, or Try it.

## Driving it with macos-app-ux

Preconditions:

- `ux_verify.py --doctor` exits `0`.
- Until task `074` lands, none of these screens exist in the shell.

- **Check R1 screen presence.** Run `.venv/bin/python platform/apple/macos/.agents/skills/macos-app-ux/scripts/ux_verify.py --routes static --output-dir build/ux-verification/macos`. `r1-need-filter-editor`, `r1-need-starter-library`, and `r1-need-try-it` report `status: "not_present"`, never `pass`.
- **Check focus preservation and discoverability once implemented.** `focus-preservation` fails any row/filter deletion that drops `@AccessibilityFocusState` / `@FocusState` / `NSAccessibility` focus, and `discoverable-labeled-controls` fails any swipe-only or hover-only delete without a visible labeled control.

## Gotchas

- Swipe-only or hover-only actions fail `discoverable-labeled-controls`; every action needs a visible, labeled control reachable by keyboard and VoiceOver.
- Removing a row without restoring keyboard/VoiceOver focus to the adjacent element fails `focus-preservation`.
