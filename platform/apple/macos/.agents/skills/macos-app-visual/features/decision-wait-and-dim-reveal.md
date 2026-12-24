# Decision-wait and dim/reveal controls

When R1 cards `042` and `074` land decision-wait settings and Safari dim/reveal controls, `macos-app-visual` verifies clear typographic hierarchy, restrained status color, and readable labels in light and dark appearance.

## Sub-features

- `macos-decision-wait-visual` reviews wait-behavior preference layout in light and dark macOS windows (scheduled for `042`).
- `macos-dim-reveal-visual` reviews dimmed-item notice and reveal button contrast and squint-test identifiability (scheduled for `042`/`074`).

## How to get to it (user POV)

- Open Settings in `Unpolar` on macOS to inspect decision-wait options, and inspect a dimmed post overlay with its Reveal control in Safari.

## Driving it with macos-app-visual

Preconditions:

- Cards `042` and `074` have landed decision-wait and dim/reveal UI.

- **Extend capture matrix.** Capture decision-wait settings and dim/reveal overlay fixtures across light and dark modes.
- **Run visual review.** Run `visual_review.py --routes macos --output-dir build/visual-verification/macos` and verify zero truncation or saturated-background findings.

## Gotchas

- Keep dim/reveal verification focused strictly on visual criteria; reveal precedence behavior belongs to `macos-app-ux` and native behavioral tests.
