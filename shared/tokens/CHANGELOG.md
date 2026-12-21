# Changelog: tokens

Format: [Component changelogs and versions](../../docs/architecture/11-versioning-architecture.md#component-changelogs-and-versions).

## Unreleased

### Added
- [tokens-20261221-01] (typography-tokens-and-visual-check) Add shared typography token source (`shared/tokens/tokens.json`), deterministic Swift/CSS code generation (`make gen-tokens`, `make check-tokens`, `GEN-01`), and AST-based per-app `make visual-check` (`STYLE-01`) powered by pinned `tree-sitter-swift` and `postcss` (task P11).
