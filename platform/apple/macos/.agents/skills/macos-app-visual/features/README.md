# macOS visual verification map

This directory is the maintained feature map for `macos-app-visual` (`UnpolarMacOS` + `UnpolarMacOSSafariExtension`). Read this index before reviewing screenshots, then follow each feature file.

## Baseline preconditions

- Run `.venv/bin/python platform/apple/macos/.agents/skills/macos-app-visual/scripts/visual_review.py --doctor` and confirm `visual_check_ok == true` and `xcodeproj_present == true`.
- Never review screenshots if `make visual-check` (`STYLE-01`) fails; fix typography/token violations first.
- Capture the macOS shell in light (`Aqua`) and dark (`DarkAqua`) appearance using pure native `Font.TextStyle` (per `P11 Deliver item 1`'s `MacOSX26.5.sdk` clarification) and the Safari extension popup in light/dark at `16px` default and `32px` largest text size.
- Never delete proof artifacts under `build/visual-verification/macos/` during cleanup.

## Driving conventions

- Review strictly against the six P12 criteria: `hierarchy`, `grouping`, `saturated-color`, `borders`, `no-truncated-text`, and `squint-test`.
- Every finding must name `screenshot`, `region`, `criterion`, and `concrete_change`.
- Never report UX behavior rules here; UX behavior belongs to `macos-app-ux` (task `P10`).

## Proof and skip reporting

- Every run writes `macos-app-visual-report.json` and `macos-app-visual-report.md` listing every screenshot reviewed and every finding.
- Runtime runs retain `captures/visual-*.png`, `captures/visual-metrics-*.json`, and blurred `squint/squint-visual-*.png`.
- Missing dark-mode captures or incomplete matrix slots fail the report.

## Feature entry contract

Each feature file starts with an H1 title and one-paragraph user summary, followed by `Sub-features`, `How to get to it (user POV)`, `Driving it with macos-app-visual`, and `Gotchas`.

## Features

- [Inert shell and extension popup](./inert-shell-and-popup.md) covers the delivered R1 macOS inert shell and Safari extension popup across light/dark and default/32px popup text sizes.
- [Agreement and site switches](./agreement-and-site-switches.md) covers future R1 agreement and X/Instagram site switch visual layout (`032`/`042`).
- [Filter editor and starter library](./filter-editor-and-starter-library.md) covers future R1 multi-question filter editor, starter library, and Try-it visual layout (`074`).
- [Decision-wait and dim/reveal controls](./decision-wait-and-dim-reveal.md) covers future R1 decision-wait settings and dim/reveal overlays (`042`/`074`).
