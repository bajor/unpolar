# macOS UX verification map

This directory is the maintained feature map for `macos-app-ux` (`UnpolarMacOS` + `UnpolarMacOSSafariExtension`). Read this index before driving the app, then follow each feature file.

## Baseline preconditions

- Run `.venv/bin/python platform/apple/macos/.agents/skills/macos-app-ux/scripts/ux_verify.py --doctor` and confirm `ux_decisions == "ok"` and `Unpolar.xcodeproj` is present.
- Launch `UnpolarMacOS` with `--unpolar-fixture-mode --unpolar-app-group-temp-dir=<disposable-dir>` so App Group state stays isolated.
- Live macOS XCUITest captures require an unlocked macOS GUI session with Automation Mode enabled (`automationmodetool enable-automationmode-without-authentication`).
- Never delete proof artifacts under `build/ux-verification/macos/` during cleanup.

## Driving conventions

- Drive every window and control through XCTest accessibility identifiers and labels, never raw coordinates.
- Verify native-first controls against `platform/apple/macos/UX-DECISIONS.md` on every screen.
- Report any R1 need without a screen yet as `not_present`, never as `pass`.
- Separate UX behavior (`macos-app-ux`) from visual styling (`macos-app-visual`, task `P12`).

## Proof and skip reporting

- Every check writes one row to `macos-app-ux-report.json` and `macos-app-ux-report.md` with `status`, `screen`, `element`, `rule`, and `evidence`.
- Live captures attach `ux-accessibility-tree.txt`, `ux-accessibility-snapshot.json`, and `ux-screen-*.png`.
- Report an unbuilt R1 screen as `not_present` with its scheduled delivery task ID.

## Feature entry contract

Each feature file starts with an H1 title and one-paragraph user summary, followed by `Sub-features`, `How to get to it (user POV)`, `Driving it with macos-app-ux`, and `Gotchas`.

## Features

- [Inert shell and defaults](./inert-shell-and-defaults.md) covers the delivered R1 macOS shell launch, native controls, window sizing conventions, usable defaults, and live accessibility capture.
- [Agreement and site switches](./agreement-and-site-switches.md) covers R1 `agreement` and `site-switches` parity across the macOS app and Safari extension popup (`not_present` until `032`/`042`).
- [Filter editor and starter library](./filter-editor-and-starter-library.md) covers R1 `filter-editor`, `starter-library`, and `try-it` on typed text (`not_present` until `074`).
- [Decision-wait and dim/reveal controls](./decision-wait-and-dim-reveal.md) covers R1 `decision-wait-settings` and `dim-reveal-controls` (`not_present` until `042`/`074`).
