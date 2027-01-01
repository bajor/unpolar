---
name: macos-app-visual
description: "Visual review of unpolar macOS app screenshots and Safari Web Extension popup captures across light and dark appearance (native Font.TextStyle per P11 Deliver item 1 MacOSX26.5.sdk clarification, plus 16px default vs 32px largest text size on the extension popup). Runs STYLE-01 make visual-check first (stopping immediately on failure), generates squint-test blurred copies, and reviews strictly against P12 visual criteria: hierarchy through weight and contrast, grouping through spacing, restrained saturated color, minimal borders, zero truncated/clipped accessibility text, and squint-test identifiability. Use whenever touching platform/apple/macos, platform/apple/shared/UI, or Safari extension UI."
---

# macos-app-visual

Per-app visual review skill for the macOS app (`UnpolarMacOS` + `UnpolarMacOSSafariExtension`, task `P12`, `SKL-02`). Runs `make visual-check` first, captures every existing R1 macOS screen (`UnpolarInertStatusView` in light and dark mode with native `Font.TextStyle` per `P11 Deliver item 1`'s `MacOSX26.5.sdk` clarification) and the Safari Web Extension popup (`popup.html` + `tokens.css` + `popup.css` in light/dark at `16px` default and `32px` largest text size), generates blurred squint-test copies, and emits one structured visual report (`macos-app-visual-report.json` + `macos-app-visual-report.md`).

> **Scope boundary:** This skill reviews **visual design and layout** against the six P12 criteria only. UX behavior, native-first control justification, and accessibility-tree journeys belong exclusively to `macos-app-ux` (task `P10`). Do not invent style rules beyond the six P12 criteria.
>
> **When to run (relevance gate):** Run only on tickets that change `platform/apple/macos`, `platform/apple/shared/UI`, `shared/tokens`, or macOS Safari extension UI/CSS. Skip on docs, tooling, CI, iOS-only, pure domain/SwiftPM, or E2E harness-only tickets.

## Launch

Run `macos-app-visual` from the repository root (or from `platform/apple/macos/`):

```sh
.venv/bin/python platform/apple/macos/.agents/skills/macos-app-visual/scripts/visual_review.py \
  --routes macos \
  --output-dir build/visual-verification/macos
```

- **Pre-gate (`make visual-check`):** Always executes `STYLE-01` `visual-check` for `macos` first. Any failure immediately stops the review before capturing or evaluating any screenshot and exits non-zero.
- **macOS capture route (`--routes macos`):** Executes `UnpolarMacOSUITests/UnpolarMacOSVisualCaptureTests` on `platform=macOS,arch=arm64` using isolated external `apple-dev` DerivedData and a disposable temp App Group directory (`--unpolar-fixture-mode --unpolar-app-group-temp-dir=<tmp>`), capturing the macOS shell in `-NSRequiresAquaSystemAppearance YES` (light) and `-NSRequiresAquaSystemAppearance NO -AppleInterfaceStyle Dark` (dark) plus the bundled WebKit Safari extension popup in `.aqua` (light) and `.darkAqua` (dark) at `16px` and `32px` root text sizes, then generates `squint-*.png` blurred copies. Requires an unlocked macOS GUI session with Automation Mode enabled.
- **Static-source / pre-captured mode:** Pass `--routes static` on Linux CI (or `--captures-dir <dir>` to evaluate pre-captured PNGs and metrics JSON deterministically).
- **Isolation:** Each run uses a disposable temp App Group directory and terminates only the `XCUIApplication` instance it launched.

## Doctor

Run the read-only doctor check before capturing screenshots:

```sh
.venv/bin/python platform/apple/macos/.agents/skills/macos-app-visual/scripts/visual_review.py --doctor
```

Confirms `Unpolar.xcodeproj` exists, `STYLE-01` `visual-check` passes for `macos`, and macOS Automation Mode is ready.

## Drive

Read [`features/README.md`](features/README.md) first, then run the full visual review sequence:

1. **Run `make visual-check` first:** If `STYLE-01` fails, stop immediately, report the exact `visual-check` errors, and review zero screenshots.
2. **Capture the full macOS screenshot matrix (6 screenshots + 6 squint-blurred copies):**
   - `Mac` (`UnpolarInertStatusView`): `light/default`, `dark/default` (pure native `Font.TextStyle` with zero `#if DEBUG` hooks per `P11 Deliver item 1`'s `MacOSX26.5.sdk` clarification).
   - `SafariExtensionPopup` (`popup.html` + `tokens.css` + `popup.css`): `light/default` (`16px`), `light/accessibility-max` (`32px`), `dark/default` (`16px`), `dark/accessibility-max` (`32px`).
   - Skipping dark-mode captures or any required slot fails the review.
3. **Review every screenshot strictly against the six P12 criteria:**
   - `hierarchy` — hierarchy through weight and contrast, not color alone.
   - `grouping` — grouping through spacing.
   - `saturated-color` — saturated color only for state or one primary action (never saturated canvas/container backgrounds).
   - `borders` — borders only where spacing leaves grouping unclear (never boxing every row).
   - `no-truncated-text` — zero truncated or clipped text at the largest accessibility text size (`32px` popup root and unbounded wrapping on macOS SwiftUI views).
   - `squint-test` — on the blurred `squint-*.png` copy, the primary action and content groups remain identifiable.
4. **Structured finding contract:** Every finding names `screenshot`, `region`, `criterion` (strictly one of the six values above), `concrete_change`, and `evidence`. Never emit UX behavior criteria from `macos-app-ux`.

## Evidence

- **Output directory:** `build/visual-verification/macos/` (or custom `--output-dir`), attached as GitHub Actions / Entire trail evidence:
  - `macos-app-visual-report.json` — machine-readable report listing `visual_check`, every entry in `screenshots_reviewed[]`, `findings[]`, `platform_note`, and `overall_status`.
  - `macos-app-visual-report.md` — human-readable summary table listing every reviewed screenshot and any findings.
  - `captures/` — raw PNG screenshots (`visual-*.png`) and sanitized layout metrics (`visual-metrics-*.json`).
  - `squint/` — Gaussian-blurred squint-test PNG copies (`squint-visual-*.png`).
- **Privacy hygiene:** Never persist Team IDs, signing identities, `/Users/...` paths, UUIDs, or user text in reports or exported JSON.

## Cleanup

Terminate only the macOS `XCUIApplication` instance launched by XCUITest (`app.terminate()` in `defer`) and remove scratch temp App Group directories; **never delete `build/visual-verification/macos/` proof artifacts** during cleanup. Verify `macos-app-visual-report.json`, `macos-app-visual-report.md`, `captures/`, and `squint/` remain intact after cleanup.

## Helpers

| Command | Purpose |
|---|---|
| `.venv/bin/python platform/apple/macos/.agents/skills/macos-app-visual/scripts/visual_review.py --doctor` | Read-only check of `Unpolar.xcodeproj`, `visual-check`, and macOS Automation Mode |
| `.venv/bin/python platform/apple/macos/.agents/skills/macos-app-visual/scripts/visual_review.py --routes static --output-dir build/visual-verification/macos` | Deterministic pre-gate + AST visual audit (CI / portable host) |
| `.venv/bin/python platform/apple/macos/.agents/skills/macos-app-visual/scripts/visual_review.py --routes macos --output-dir build/visual-verification/macos` | Full macOS shell + WebKit popup screenshot capture, squint blur, and visual review |

## Stop Conditions

- Stop immediately if `make visual-check` fails; never review screenshots after a failing `visual-check`.
- Never replace `macos-app-ux` (task `P10`) behavior checks with visual review, and never cite behavior rules in findings.
- Do not invent style rules beyond the six P12 criteria.
- Keep pure native `Font.system(textStyle)` on macOS with zero `#if DEBUG` text-scaling hooks (`P11 Deliver item 1`).
