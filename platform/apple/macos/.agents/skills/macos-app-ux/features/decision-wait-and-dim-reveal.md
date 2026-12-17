# Decision-wait and dim/reveal controls

R1 decision-wait settings (`074`) and dim/reveal controls (`042`) must use native macOS/Web controls, keep every dimmed item always revealable through a visible labeled control, and preserve keyboard/VoiceOver focus after reveal or refresh.

## Sub-features

- `decision-wait-settings` configures decision-wait behavior using native controls and working defaults.
- `dim-reveal-controls` exposes a visible, labeled reveal control on dimmed content that preserves focus on reveal.

## How to get to it (user POV)

- Open Settings in `Unpolar.app` on macOS for decision-wait settings.
- On a supported Safari page with an active filter, activate the visible Reveal control on a dimmed post via click or keyboard.

## Driving it with macos-app-ux

Preconditions:

- `ux_verify.py --doctor` exits `0`.
- Until tasks `042` and `074` land, neither screen exists in the shell.

- **Check R1 screen presence.** Run `.venv/bin/python platform/apple/macos/.agents/skills/macos-app-ux/scripts/ux_verify.py --routes static --output-dir build/ux-verification/macos`. `r1-need-decision-wait-settings` and `r1-need-dim-reveal-controls` report `status: "not_present"`, never `pass`.
- **Verify native-first and focus once implemented.** Any custom control requires a complete `platform/apple/macos/UX-DECISIONS.md` entry, and reveal/refresh actions must preserve focus on or adjacent to the acted-on element.

## Gotchas

- Do not include visual blur/opacity styling checks here; styling checks belong to `macos-app-visual` (task `P12`).
- Never report `decision-wait-settings` or `dim-reveal-controls` as `pass` before their screens exist.
