---
id: "P11-bdd"
trail: P
repository: github.com/bajor/unpolar
depends_on: []
verifies: "P11"
status: Merged
merged_into: "P11"
---
# P11-bdd. Behavioral spec for P11: Typography tokens and visual-check

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `P11` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `P11`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC; amended 2026-12-09 by ADR-0064]** Verify with
behavioral tests that [P11](P11-typography-tokens-and-visual-check.md) caps each app
at three base sizes from one token source that follows the user's text size, and
that advisory/nightly `make visual-check` (`STYLE-01`) finds sizes by AST parsing,
not by text search, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task P11](P11-typography-tokens-and-visual-check.md) and the sources its
  Read first lists

## Behavior checks

Every behavioral check carries `@task-P11`.

- **B1.** Given fixture code per app with a fourth base size, a
  `.font(.system(size: 15))` call and a pixel `font-size` in the popup,
  when `make visual-check` runs, then each fails naming the app, the file,
  the line and the sizes found.
- **B2.** Given token-only code, and one token used in an app and in its
  extension, when the check runs, then it passes and counts that token
  once.
- **B3.** Given an unparseable Swift or CSS file, when the check runs, then
  it fails naming the file.
- **B4.** Given a string literal that holds `.font(.system(size: 15))` as
  text, when the check runs, then it counts no size, because it parses the
  source instead of searching its text.
- **B5.** Given each app's shells at the largest accessibility text size,
  when their screens are captured, then their text is larger than at the
  default size (subject to the macOS `MacOSX26.5.sdk` clarification recorded in
  [P11 Deliver item 1](P11-typography-tokens-and-visual-check.md#deliver)).
- **B6.** Given a hand edit to a generated Swift or CSS token file, when
  GEN-01 runs, then it fails naming the file.

## Architecture checks

- **A1.** Given `modules.yaml`, when the `tokens` component is looked up, then
  it is a registered shared module with its changelog (`CHANGELOG.md`), and
  section 5.3 records the component.
- **A2.** Given B1's fixture code, when advisory/nightly `make visual-check`
  (`STYLE-01`) runs, then it fails naming app, file, line and sizes, while
  local `pre-commit` remains unblocked (`ADR-0064`).
- **A3.** Given the tooling lock, when the AST parser that `visual-check` uses
  for Swift is listed (`swift-syntax` / `tree-sitter-swift` qualified under
  `PKG-01`), then it is pinned there.

## Seeded deviations

On disposable branches:

- Count sizes with a text search: B4 fails.
- Let a fixed size that ignores the user's text size pass: B1 fails.
- Make `visual-check` pass on B1's violations or drop AST parsing: A2/B3 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1 to A3 and the deviations above.
