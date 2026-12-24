# Decision-wait and dim/reveal controls

When R1 cards `042` and `074` land decision-wait settings and Safari dim/reveal controls, `ios-app-visual` verifies clear typographic hierarchy, restrained status color, and readable labels at maximum accessibility text size.

## Sub-features

- `ios-decision-wait-visual` reviews wait-behavior preference layout in light/dark and default/AccessibilityXXXL (scheduled for `042`).
- `ios-dim-reveal-visual` reviews dimmed-item notice and reveal button contrast and squint-test identifiability (scheduled for `042`/`074`).

## How to get to it (user POV)

- Open Settings in `Unpolar` to inspect decision-wait options, and inspect a dimmed post overlay with its Reveal control in Safari.

## Driving it with ios-app-visual

Preconditions:

- Cards `042` and `074` have landed decision-wait and dim/reveal UI.

- **Extend capture matrix.** Capture decision-wait settings and dim/reveal overlay fixtures across light/dark and default/AccessibilityXXXL.
- **Run visual review.** Run `visual_review.py --routes simulator --output-dir build/visual-verification/ios` and verify zero truncation or saturated-background findings.

## Gotchas

- Keep dim/reveal verification focused strictly on visual criteria; reveal precedence behavior belongs to `ios-app-ux` and native behavioral tests.
