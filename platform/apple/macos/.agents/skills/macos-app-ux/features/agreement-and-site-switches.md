# Agreement and site switches

R1 local-inference agreement (`032`) and per-site X/Instagram switches plus global filtering switch (`042`) must use native macOS/Web controls, preserve VoiceOver and keyboard focus on toggle, and share one consistent switch interaction across the macOS app and Safari extension popup.

## Sub-features

- `agreement` presents the mandatory R1 local-inference agreement before filtering can activate.
- `site-switches` exposes per-site and global switches with one consistent interaction in the macOS app and Safari extension popup.

## How to get to it (user POV)

- Open `Unpolar.app` on macOS for the agreement screen, then open Sites settings.
- Open Safari on X or Instagram and click the `unpolar` toolbar extension popup.

## Driving it with macos-app-ux

Preconditions:

- `ux_verify.py --doctor` exits `0`.
- Until tasks `032` and `042` land, neither screen exists in the shell.

- **Check R1 screen presence.** Run `.venv/bin/python platform/apple/macos/.agents/skills/macos-app-ux/scripts/ux_verify.py --routes static --output-dir build/ux-verification/macos`. Both `r1-need-agreement` and `r1-need-site-switches` report `status: "not_present"`, never `pass`.
- **Check shared interaction parity once implemented.** Once both app and Safari extension popup render site switches, `shared-interaction-parity` verifies both sides use the same interaction (native switch) and fails any divergent control (such as a `<select>` or separate Enable/Disable buttons in the popup).

## Gotchas

- Never report `agreement` or `site-switches` as `pass` before their screens exist; `not_present` is mandatory.
- A site switch built differently in the Safari popup vs the macOS app must fail `shared-interaction-parity`.
