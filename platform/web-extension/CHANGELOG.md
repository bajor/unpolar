# Changelog: platform-web-extension

Format: [Component changelogs and versions](../../docs/architecture/11-versioning-architecture.md#component-changelogs-and-versions).

## Unreleased

### Added
- [platform-web-extension-20261221-01] (typography-tokens-and-visual-check) Bundle generated `tokens.css` from `shared/tokens/` into extension resources and enforce shared CSS typography token rules in `popup.html` and `popup.css` (STYLE-01, task P11).
- [platform-web-extension-20261220-01] (typescript-workspace) Add pinned pnpm/TypeScript Safari Web Extension workspace with Manifest V3 (`nativeMessaging`, `storage`, `tabs`, non-persistent `background.js`), toolbar icons, EN/PL `_locales` scaffolding, inert `background`/`popup`/`content` entry points, dedicated trusted-background `revealLru` session adapter, deterministic `esbuild` metafile PERF-04 byte-cap reporting, pinned `postcss` CSS parsing, and strict browser-storage boundary enforcement (task 019).
