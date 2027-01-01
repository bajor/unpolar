# iOS/iPadOS visual verification map

This directory is the maintained feature map for `ios-app-visual` (`UnpolarIOS` + `UnpolarIOSSafariExtension`). Read this index before reviewing screenshots, then follow each feature file.

## Baseline preconditions

- Run `.venv/bin/python platform/apple/ios/.agents/skills/ios-app-visual/scripts/visual_review.py --doctor` and confirm `visual_check_ok == true` and `xcodeproj_present == true`.
- Never review screenshots if `make visual-check` (`STYLE-01`) fails; fix typography/token violations first.
- Capture iPhone and iPad (using physical `floor-mobile` — `iPhone Air` first, `iPad Air M3` fallback per `ADR-0099` — or iOS Simulator recorded as `simulated` per `ADR-0078`) across light and dark mode and default (`L`) vs largest accessibility text size (`AccessibilityXXXL`).
- Never delete proof artifacts under `build/visual-verification/ios/` during cleanup.

## Driving conventions

- Review strictly against the six P12 criteria: `hierarchy`, `grouping`, `saturated-color`, `borders`, `no-truncated-text`, and `squint-test`.
- Every finding must name `screenshot`, `region`, `criterion`, and `concrete_change`.
- Never report UX behavior rules here; UX behavior belongs to `ios-app-ux` (task `P10`).

## Proof and skip reporting

- Every run writes `ios-app-visual-report.json` and `ios-app-visual-report.md` listing every screenshot reviewed and every finding.
- Runtime runs retain `captures/visual-*.png`, `captures/visual-metrics-*.json`, and blurred `squint/squint-visual-*.png`.
- Missing dark-mode captures or incomplete matrix slots fail the report.

## Feature entry contract

Each feature file starts with an H1 title and one-paragraph user summary, followed by `Sub-features`, `How to get to it (user POV)`, `Driving it with ios-app-visual`, and `Gotchas`.

## Features

- [Inert shell and extension popup](./inert-shell-and-popup.md) covers the delivered R1 iOS/iPadOS inert shell and Safari extension popup across iPhone, iPad, light/dark, and default/AccessibilityXXXL text sizes.
- [Agreement and site switches](./agreement-and-site-switches.md) covers future R1 agreement and X/Instagram site switch visual layout (`032`/`042`).
- [Filter editor and starter library](./filter-editor-and-starter-library.md) covers future R1 filter editor, starter library, and Try-it visual layout (`074`).
- [Decision-wait and dim/reveal controls](./decision-wait-and-dim-reveal.md) covers future R1 decision-wait settings and dim/reveal overlays (`042`/`074`).
