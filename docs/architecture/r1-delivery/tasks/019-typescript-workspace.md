---
id: "019"
trail: C
repository: github.com/bajor/unpolar
depends_on: ["016", "018"]
status: Done
completed_at: 2026-12-20
completed_commit: "5225d1e7ea04eef281d3ee321c098de06e6c01e8"
completed_ref: "https://entire.com/gh/bajor/-/trails/157/changes/unpolar/29"
---
# 019. Establish the TypeScript workspace and bundles

**[design choice]** Browser code is a thin adapter, not a second business core.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Repository layout](../../05-monorepo.md#53-layout)
- [Purity and typing](../../27-functional-core-verification.md#272-compiler-and-syntax-aware-enforcement)
- [Plugin constraints](../../06-plugin-architecture.md#official-platform-constraints)

## Deliver

1. Add pinned pnpm/workspace, strict compiler, ESLint and the selected Vitest and
   fast-check dependencies for current browser targets.
2. Bundle minimal background, popup and inert content entry points into the signed
   extension using Manifest V3 (`"manifest_version": 3`,
   `"permissions": ["nativeMessaging", "storage", "tabs"]` where `"nativeMessaging"`
   is required for `browser.runtime.sendNativeMessage` and `"storage"` gives
   `browser.storage.session` solely from trusted background/popup contexts, and
   `"background": { "scripts": ["background.js"], "persistent": false }`),
   extension toolbar icons (`icons` + `action.default_icon` in `manifest.json`), and EN/PL
   localization scaffolding (`_locales/{en,pl}/messages.json` +
   `"default_locale": "en"` in `manifest.json`). Do not extract a
   real site's content yet.
3. Add build-metafile size reporting with enforced PERF-04 byte caps and
   TypeScript formatting/lint checks (`FMT-01`, `LINT-01`) in `make check-fast`,
   pin the maintained CSS parser that task P11's `make visual-check` uses for
   extension CSS, and add the maintained TypeScript check entry point. Keep
   domain decisions and browser storage access (`localStorage`, `sessionStorage`,
   `browser.storage.local`, `browser.storage.sync`, plus `browser.storage.session`
   outside the dedicated trusted-background reveal-LRU module) out of
   site/browser adapters.
4. Reconcile `perf/budgets.yaml` (seeded in `018` before `008` synced `026c`)
   with the synced `docs/architecture/specs/budgets.example.yaml` (`capture_profile`,
   `filter_limits`, `decision_wait`, `governor`) so downstream consumers
   (`040`, `044`, `045a`, `072a`–`076`) read locked `026c` values.

## Verification and evidence

Build and test a small real adapter/contract behavior. Seed unsafe typing and an
inline suppression; both fail. Inspect resource membership and reject undeclared
hosts or unexpected runtime downloads. Keep the no-site state explicit.

## Stop conditions

Do not add a UI/component framework, generic scraper or model client to bootstrap
the extension. Resolve unsupported Safari manifest behavior through qualification.

## Acceptance

The strict browser workspace produces an inert signed bundle with reproducible
size output and no duplicate domain implementation.
