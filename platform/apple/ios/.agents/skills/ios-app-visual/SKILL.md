---
name: ios-app-visual
description: "Visual review of unpolar iOS/iPadOS app screenshots and Safari Web Extension popup captures across iPhone and iPad, light and dark appearance, and default vs largest accessibility text size (AccessibilityXXXL). Runs STYLE-01 make visual-check first (stopping immediately on failure), generates squint-test blurred copies, and reviews strictly against P12 visual criteria: hierarchy through weight and contrast, grouping through spacing, restrained saturated color, minimal borders, zero truncated/clipped accessibility text, and squint-test identifiability. Use whenever touching platform/apple/ios, platform/apple/shared/UI, or Safari extension UI."
---

# ios-app-visual

Per-app visual review skill for the iOS/iPadOS app (`UnpolarIOS` + `UnpolarIOSSafariExtension`, task `P12`, `SKL-02`). Runs `make visual-check` first, captures every existing R1 screen and the Safari extension popup across iPhone and iPad (using iOS Simulators recorded as `simulated` per `ADR-0078` when physical capture is unavailable), light and dark mode, default (`L`) and largest accessibility text size (`AccessibilityXXXL` / `32px`), generates blurred squint-test copies, and emits one structured visual report (`ios-app-visual-report.json` + `ios-app-visual-report.md`).

> **Scope boundary:** This skill reviews **visual design and layout** against the six P12 criteria only. UX behavior, native-first control justification, and accessibility-tree journeys belong exclusively to `ios-app-ux` (task `P10`). Do not invent style rules beyond the six P12 criteria.
>
> **When to run (relevance gate):** Run only on tickets that change `platform/apple/ios`, `platform/apple/shared/UI`, `shared/tokens`, or iOS Safari extension UI/CSS. Skip on docs, tooling, CI, macOS-only, pure domain/SwiftPM, or E2E harness-only tickets.

## Launch

Run `ios-app-visual` from the repository root (or from `platform/apple/ios/`):

```sh
.venv/bin/python platform/apple/ios/.agents/skills/ios-app-visual/scripts/visual_review.py \
  --routes simulator \
  --output-dir build/visual-verification/ios
```

- **Pre-gate (`make visual-check`):** Always executes `STYLE-01` `visual-check` for `ios` first. Any failure immediately stops the review before capturing or evaluating any screenshot and exits non-zero.
- **Simulator capture route (`--routes simulator`):** Selects the latest available iOS 26+ `iPhone` (`iPhone Air` / `iPhone 17`) and `iPad` (`iPad Air`) Simulators from `xcodebuild -showdestinations`, toggles `/usr/bin/xcrun simctl ui <udid> appearance light|dark` (restoring `light` in cleanup), executes `UnpolarIOSUITests/UnpolarIOSVisualCaptureTests` for `UICTContentSizeCategoryL` and `UICTContentSizeCategoryAccessibilityXXXL` plus hosted `UnpolarIOSTests/UnpolarIOSPopupVisualTests` against the real bundled `UnpolarSafariExtension.appex` popup at `16px` and `32px` root in light/dark mode, and generates `squint-*.png` blurred copies while retaining all proof artifacts.
- **Physical device route (`--routes device`):** Physical `floor-mobile` visual capture is not implemented in R1 and fails closed; use `--routes simulator` for the `ADR-0078` simulated iPhone/iPad capture.
- **Static-source / pre-captured mode:** Pass `--routes static` on Linux CI (or `--captures-dir <dir>` to evaluate pre-captured PNGs and metrics JSON deterministically).
- **Isolation:** Disposable simulators use isolated names and temp App Group directories (`--unpolar-fixture-mode --unpolar-app-group-temp-dir=<tmp>`) and never mutate user simulators.

## Doctor

Run the read-only doctor check before capturing screenshots:

```sh
.venv/bin/python platform/apple/ios/.agents/skills/ios-app-visual/scripts/visual_review.py --doctor
```

Confirms `Unpolar.xcodeproj` exists, `STYLE-01` `visual-check` passes for `ios`, an iOS Simulator runtime with iPhone and iPad device types is available, and reports physical `floor-mobile` (`iPhone Air` first, `iPad Air M3` fallback per `ADR-0099`) availability (`ADR-0078` simulator fallback note when offline).

## Drive

Read [`features/README.md`](features/README.md) first, then run the full visual review sequence:

1. **Run `make visual-check` first:** If `STYLE-01` fails, stop immediately, report the exact `visual-check` errors, and review zero screenshots.
2. **Capture the full iOS screenshot matrix (12 screenshots + 12 squint-blurred copies):**
   - `iPhone` (`UnpolarInertStatusView`): `light/default`, `light/accessibility-max`, `dark/default`, `dark/accessibility-max`.
   - `iPad` (`UnpolarInertStatusView`): `light/default`, `light/accessibility-max`, `dark/default`, `dark/accessibility-max`.
   - `SafariExtensionPopup` (`popup.html` + `tokens.css` + `popup.css`): `light/default` (`16px`), `light/accessibility-max` (`32px`), `dark/default` (`16px`), `dark/accessibility-max` (`32px`).
   - Skipping dark-mode captures or any required slot fails the review.
3. **Review every screenshot strictly against the six P12 criteria:**
   - `hierarchy` — hierarchy through weight and contrast, not color alone.
   - `grouping` — grouping through spacing.
   - `saturated-color` — saturated color only for state or one primary action (never saturated canvas/container backgrounds).
   - `borders` — borders only where spacing leaves grouping unclear (never boxing every row).
   - `no-truncated-text` — zero truncated or clipped text at `AccessibilityXXXL` / `32px` root text size.
   - `squint-test` — on the blurred `squint-*.png` copy, the primary action and content groups remain identifiable.
4. **Structured finding contract:** Every finding names `screenshot`, `region`, `criterion` (strictly one of the six values above), `concrete_change`, and `evidence`. Never emit UX behavior criteria from `ios-app-ux`.

## Evidence

- **Output directory:** `build/visual-verification/ios/` (or custom `--output-dir`), attached as GitHub Actions / Entire trail evidence:
  - `ios-app-visual-report.json` — machine-readable report listing `visual_check`, every entry in `screenshots_reviewed[]`, `findings[]`, and `overall_status`.
  - `ios-app-visual-report.md` — human-readable summary table listing every reviewed screenshot and any findings.
  - `captures/` — raw PNG screenshots (`visual-*.png`) and sanitized layout metrics (`visual-metrics-*.json`).
  - `squint/` — Gaussian-blurred squint-test PNG copies (`squint-visual-*.png`).
- **Privacy hygiene:** Never persist device UDIDs, CoreDevice hostnames, Team IDs, signing identities, `/Users/...` paths, or user text in reports or exported JSON.

## Cleanup

Restore each simulator's appearance to `light`, terminate only the app instance launched by XCUITest (`app.terminate()` in `defer`), and remove temp App Group directories; **never delete `build/visual-verification/ios/` proof artifacts** during cleanup. Verify `ios-app-visual-report.json`, `ios-app-visual-report.md`, `captures/`, and `squint/` remain intact after cleanup.

## Helpers

| Command | Purpose |
|---|---|
| `.venv/bin/python platform/apple/ios/.agents/skills/ios-app-visual/scripts/visual_review.py --doctor` | Read-only check of `Unpolar.xcodeproj`, `visual-check`, iOS Simulator runtime/types, and `floor-mobile` (`iPhone Air` / `iPad Air M3`) |
| `.venv/bin/python platform/apple/ios/.agents/skills/ios-app-visual/scripts/visual_review.py --routes static --output-dir build/visual-verification/ios` | Deterministic pre-gate + AST visual audit (CI / portable host) |
| `.venv/bin/python platform/apple/ios/.agents/skills/ios-app-visual/scripts/visual_review.py --routes simulator --output-dir build/visual-verification/ios` | Full iPhone + iPad Simulator + popup screenshot capture, squint blur, and visual review |

## Stop Conditions

- Stop immediately if `make visual-check` fails; never review screenshots after a failing `visual-check`.
- Never replace `ios-app-ux` (task `P10`) behavior checks with visual review, and never cite behavior rules in findings.
- Do not invent style rules beyond the six P12 criteria.
- When physical hardware is checked, select at most one `floor-mobile` device (`iPhone Air` first, `iPad Air M3` fallback per `ADR-0099`).
