# AGENTS.md: shared/tokens

- **Module / owned path:** `tokens` (`shared/tokens/`, kind `shared`).
- **Purpose:** Single authoritative typography token source (`tokens.json`) plus generated Swift and CSS forms (`GEN-01`, `STYLE-01`).
- **Layers & dependencies:** Shared token definitions; zero dependencies on features, `platform/*`, or `perf`. May be imported by `platform/*`, `website/`, and UI targets.
- **Architecture:** [section 5.3](../../docs/architecture/05-monorepo.md#53-layout), [gate catalog](../../docs/architecture/20-enforcement.md#203-gate-catalog).
- **Local red lines:**
  - Never define more than three base typography sizes in `tokens.json` (`STYLE-01`).
  - Never hand-edit generated Swift or CSS token files; regenerate with `make gen-tokens` and verify with `make check-tokens` (`GEN-01`).
  - Every typography size must bind to a platform text style (Dynamic Type on iPhone/iPad, native `Font.TextStyle` on Mac per the `MacOSX26.5.sdk` clarification in P11 Deliver item 1) and a relative CSS `rem` unit in extension pages (`STYLE-01`).
