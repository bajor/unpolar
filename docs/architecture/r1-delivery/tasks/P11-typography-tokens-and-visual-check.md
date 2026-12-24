---
id: "P11"
trail: P
repository: github.com/bajor/unpolar
depends_on: ["017", "019"]
status: Done
completed_at: 2026-12-24
completed_commit: "083ec5e461e1ed92ce286d2312768cd0b4584f84"
completed_ref: "https://entire.com/gh/bajor/-/trails/175/changes/unpolar/33"
---
# P11. Add shared typography tokens and the visual-check gate

**[user requirement, 2026-11-18; amended 2026-12-09 by ADR-0064]** An
advisory/nightly `visual-check` (`STYLE-01`) caps each app, including its
extension UI, at three base font sizes, enforces shared typography tokens and
preserves accessibility text scaling (subject to the macOS `MacOSX26.5.sdk`
clarification in [Deliver item 1](#deliver)).

## Read first

- [Agent protocol](../agent-protocol.md)
- [Layout](../../05-monorepo.md#53-layout)
- [GEN-01 and failure behavior](../../20-enforcement.md#203-gate-catalog)

## Dependencies

- 017: root Swift package, strict SwiftPM checks (`DEP-01`/`PKG-01`), and Swift UI targets (`018` provides the app/extension shells).
- 019: TypeScript and extension CSS workspace.
- P07: component changelog rule.

## Deliver

1. Add one typography token source in a new shared component (`tokens`),
   registered in `modules.yaml` with its changelog. It defines at most three
   base sizes, each bound to a platform text style: Dynamic Type on iPhone and
   iPad, native `Font.TextStyle` on Mac, and relative CSS units (`rem`) in
   extension pages. Generate the Swift and CSS forms from it and add
   `make check-tokens` (`GEN-01`).
   - **[verified, executed checks 2026-12-24: `MacOSX26.5.sdk` header scan (`0`
     public matches for `TextContentSizeCategory|preferredContentSizeCategory`
     in `AppKit.framework/Headers` and `Accessibility.framework/Headers`;
     private `_AXTextContentSizeCategoryDidChangeNotification` only in
     `Accessibility.tbd`) and `swift` `ImageRenderer` probe (`Font.system(.body)`
     height `16` at both `.medium` and `.accessibility5` on macOS)]**
     `MacOSX26.5.sdk` exposes no public API for sandboxed third-party macOS apps
     to read System Settings -> Accessibility -> Display -> Text size, and
     SwiftUI `Font.system(textStyle)` ignores `.environment(\.dynamicTypeSize, ...)`
     on macOS.
   - **[user requirement, 2026-12-24]** On Mac, keep pure native
     `Font.system(textStyle)` with zero `#if DEBUG` scaling hooks. Verify B5
     with (a) iOS native Dynamic Type screenshot pairs
     (`UICTContentSizeCategoryL` vs `UICTContentSizeCategoryAccessibilityXXXL`),
     (b) Safari extension popup WebKit `rem` root `16px` vs `32px` screenshot
     pairs, and (c) macOS shell native `Font.TextStyle` hierarchy with
     fixed-size exclusion enforced by `STYLE-01`.
2. Add `make visual-check`, run per app over the app's Swift UI code and
   extension CSS (and extended to `website/` by task 061b). It fails when an app
   uses more than three base sizes, a font or size not from the tokens, or a
   fixed size that ignores the user's text size. Parse Swift with a maintained
   AST parser qualified under `PKG-01` (such as Apple's `swift-syntax` or
   `tree-sitter-swift`); an unparseable file fails.
3. Run `make visual-check` as an advisory/nightly check (`STYLE-01` on
   `macos-26` in `nightly.example.yml`,
   [ADR-0064](../../adr/0064-architecture-review-hardening.md) decision 16; not
   a blocking `pre-commit` hook); verify `shared/tokens/` is recorded in synced
   `docs/architecture/05-monorepo.md` section 5.3.

## Verification and evidence

Use fixtures per app: a fourth size, `.font(.system(size: 15))`, a pixel
`font-size` in the popup, token-only code, and the same token used in the app
and its extension (counted once).

## Stop conditions

Do not count sizes with text search; a missed size is a false pass. Do not
lower accessibility scaling to fit a layout.

## Acceptance

- Each failing fixture fails `make visual-check` with app, file, line and the
  sizes found; token-only code passes.
- The check runs in the nightly/advisory visual step (STYLE-01, ADR-0064).
- On the largest accessibility text size, the shells' text scales, shown by a
  screenshot pair per app (subject to the macOS `MacOSX26.5.sdk` clarification
  in [Deliver item 1](#deliver)).
