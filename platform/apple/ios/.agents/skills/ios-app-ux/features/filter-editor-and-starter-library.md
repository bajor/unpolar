# Filter editor and starter library

R1 filter management (`074`) lets the user write, edit, replace, toggle, and delete one filter per domain, browse starter filters, and run "Try it" on typed text while preserving VoiceOver/keyboard focus and keeping every delete/edit action visibly labeled.

## Sub-features

- `filter-editor` edits a domain's question, 2 to 5 answers, hiding answers, and threshold, with visible labeled delete controls and focus preserved after edit or removal.
- `starter-library` lets the user adopt a starter filter explicitly without silent presets.
- `try-it` tests a draft filter on typed text before saving.

## How to get to it (user POV)

- Open the `Unpolar` iOS app and navigate to Filters, then open a domain filter editor, Starter Library, or Try it.

## Driving it with ios-app-ux

Preconditions:

- `ux_verify.py --doctor` exits `0`.
- Until task `074` lands, none of these screens exist in the shell.

- **Check R1 screen presence.** Run `.venv/bin/python platform/apple/ios/.agents/skills/ios-app-ux/scripts/ux_verify.py --routes static --output-dir build/ux-verification/ios`. `r1-need-filter-editor`, `r1-need-starter-library`, and `r1-need-try-it` report `status: "not_present"`, never `pass`.
- **Check focus preservation and discoverability once implemented.** `focus-preservation` fails any row/filter deletion that drops `@AccessibilityFocusState` / `@FocusState`, and `discoverable-labeled-controls` fails any swipe-only delete without a visible labeled control.

## Gotchas

- Swipe-to-delete alone fails `discoverable-labeled-controls`; a visible, labeled delete control must also exist.
- Removing a row without moving focus to the adjacent element fails `focus-preservation`.
