# Changelog: platform-web-extension

Format: [Component changelogs and versions](../../docs/architecture/11-versioning-architecture.md#component-changelogs-and-versions).

## Unreleased

### Fixed
- [platform-web-extension-20261224-01] (ios-app-visual-review) Replace `min-width: 16rem` in `popup.css` with viewport-bounded `box-sizing: border-box; width: 100%; max-width: 100%; overflow-wrap: anywhere` so popup text wraps without right-edge clipping at 32px largest accessibility root text size (task P12).

### Added
- [platform-web-extension-20261225-01] (safari-lifecycle-qualification) Add bounded R1 lifecycle freshness coordinator (`src/background/lifecycleFreshness.ts`), Debug fixture-only MV3 background/popup/content canary entries (`fixtureLifecycleBackground.ts`, `fixtureLifecyclePopup.ts`, `/lifecycle-canary` route in `fixtureBridgeProbe.ts`), and `B1`–`B6`/`A3` Vitest verification (`safariLifecycleQualification.test.ts`) without altering Release `dist/` artifacts or adding `optional_host_permissions` (task 023).
- [platform-web-extension-20261224-03] (native-bridge) Implement content-to-background-to-native typed bridge adapters (`src/bridgeTypes.ts`, `src/background/batching/nativeTransport.ts`, `src/background/bridgeAdapter.ts`, `src/background/nativeRelay.ts`, `src/content/bridgeClient.ts`) enforcing trusted `MessageSender` origin validation, CON-01 schema/bound/deadline/duplicate guards, timeout/cancellation/late-reply/background-restart handling with bounded retry ownership, privacy-safe errors, and Debug loopback bridge probes (task 021).
- [platform-web-extension-20261224-02] (safari-fixture-route) Add isolated Debug/Test-only Safari fixture test inputs (`test/fixtures/fixture-catalog.json`, `manifest.fixture.json` locked to `http://127.0.0.1/*`, and inert read-nothing `fixtureCanary.ts` enforcing port `41973`), dual-mode Debug/Release extension packaging reusing the native `esbuild` + `copy-extension-resources.sh` pipeline, and `SITE-01`/`REL-01` Release exclusion checks (task 020a).
- [platform-web-extension-20261221-01] (typography-tokens-and-visual-check) Bundle generated `tokens.css` from `shared/tokens/` into extension resources and enforce shared CSS typography token rules in `popup.html` and `popup.css` (STYLE-01, task P11).
- [platform-web-extension-20261220-01] (typescript-workspace) Add pinned pnpm/TypeScript Safari Web Extension workspace with Manifest V3 (`nativeMessaging`, `storage`, `tabs`, non-persistent `background.js`), toolbar icons, EN/PL `_locales` scaffolding, inert `background`/`popup`/`content` entry points, dedicated trusted-background `revealLru` session adapter, deterministic `esbuild` metafile PERF-04 byte-cap reporting, pinned `postcss` CSS parsing, and strict browser-storage boundary enforcement (task 019).
