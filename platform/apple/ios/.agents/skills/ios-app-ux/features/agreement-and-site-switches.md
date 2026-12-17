# Agreement and site switches

R1 local-inference agreement (`032`) and per-site X/Instagram switches plus global filtering switch (`042`) must use native controls, preserve VoiceOver/keyboard focus on toggle, and share one consistent switch interaction across the iOS app and Safari extension popup.

## Sub-features

- `agreement` presents the mandatory R1 local-inference agreement before filtering can activate.
- `site-switches` exposes per-site and global switches with one consistent interaction in the iOS app and Safari extension popup.

## How to get to it (user POV)

- Open the `Unpolar` iOS app on first launch for the agreement screen, then open Sites settings.
- Open Safari on X or Instagram and tap the `unpolar` extension popup toolbar button.

## Driving it with ios-app-ux

Preconditions:

- `ux_verify.py --doctor` exits `0`.
- Until tasks `032` and `042` land, neither screen exists in the shell.

- **Check R1 screen presence.** Run `.venv/bin/python platform/apple/ios/.agents/skills/ios-app-ux/scripts/ux_verify.py --routes static --output-dir build/ux-verification/ios`. Both `r1-need-agreement` and `r1-need-site-switches` report `status: "not_present"`, never `pass`.
- **Check shared interaction parity once implemented.** Once both app and Safari extension popup render site switches, `shared-interaction-parity` verifies both sides use the same interaction (native switch) and fails any divergent control (such as a picker or separate buttons in the popup).

## Gotchas

- Never report `agreement` or `site-switches` as `pass` before their screens exist; `not_present` is mandatory.
- A site switch built differently in the Safari popup vs the iOS app must fail `shared-interaction-parity`.
