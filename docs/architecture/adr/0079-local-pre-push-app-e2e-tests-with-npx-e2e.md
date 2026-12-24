---
type: ADR
status: Accepted
amends: "0064 (adds local-only pre-push app E2E verification gate SMK-02 with npx e2e)"
---
# ADR-0079: Local pre-push iOS and macOS app E2E tests with `npx e2e`

## Context

`SMK-01` runs native `XCUITest` smoke journeys through `xcodebuild`, and
`P10`/`P12` verify native component usage and visual tokens. Those checks
exercise structural contracts and scripted UI trees, but do not yet drive the
complete user-visible iOS and macOS app flows end-to-end the way a person uses
the apps across fresh install, agreement, onboarding, settings, filter editing,
starter templates, "Try it" preview, withdrawal, and local reset.

On 2026-12-20 UTC the owner decided to add behavioral end-to-end tests for both
the iOS/iPadOS app and the macOS app using `npx e2e` (`e2e`), placed at the
points in R1 where those app behaviors land, and executed **only locally on
`pre-push`** (never in GitHub Actions CI).

**[verified]** Package metadata queried from the npm registry on 2026-12-20:

- `e2e` (`0.26.1`, `Apache-2.0`, `https://registry.npmjs.org/e2e/latest`,
  `https://e2e.com`, `https://github.com/e2e-inc/e2e`): SDK, runner, and CLI
  for agentic end-to-end testing combining natural-language agent actions with
  deterministic assertions and replay caching (`npx e2e run`, `npx e2e doctor`,
  `npx e2e cache`).
- `@e2e-dev/mobile` (`0.13.1`, `Apache-2.0`,
  `https://registry.npmjs.org/@e2e-dev/mobile/latest`): mobile engine for iOS
  built on `agent-device`.
- `@e2e-dev/desktop` (`0.1.1`, `Apache-2.0`,
  `https://registry.npmjs.org/@e2e-dev/desktop/latest`): desktop engine driving
  native macOS apps through the macOS Accessibility tree (`AX` API).

## Decision

1. **Adopt `npx e2e` for local behavioral app E2E verification (`SMK-02`) [owner decision, 2026-12-20].**
   Pin `e2e`, `@e2e-dev/mobile`, and `@e2e-dev/desktop` as dev-only dependencies
   in `github.com/bajor/unpolar`'s `package.json`, `pnpm-lock.yaml`, and
   `licenses.yaml` (`LIC-01`, `OSS-01`). None of these packages may enter any
   built app, Safari extension, or release archive (`REL-01`).
   Keep root `e2e.config.ts` in `modules.yaml` `root_set` and
   `tools/repo/protected-paths.yaml` (`POL-01`). Register `tests/e2e` as a
   dedicated `e2e` module (`kind: tool`, `languages: [typescript]`,
   `depends_on: []`, `release: R1`, `device_perf: false`) in `modules.yaml`
   rather than in `root_set` (so editing an E2E spec never triggers every
   module per [section 5.4](../05-monorepo.md#54-module-registry)), keeping
   `platform-apple-ios` and `platform-apple-macos` purely `languages: [swift]`.
   Store platform suites under `tests/e2e/ios/` and `tests/e2e/macos/`, with
   pure Vitest helper tests under `tests/e2e/helpers/*.test.ts` (and `*.e2e.ts`
   excluded from `vitest.config.ts`).
   **[assumption]** `@e2e-dev/desktop` (`0.1.1`, in-process Rust AX driver)
   compatibility with signed macOS hardened-runtime Debug builds of
   `UnpolarMacOS.app` is unverified until card `041c` qualifies it locally.
2. **Run strictly locally on `pre-push`, never in CI [owner decision, 2026-12-20].**
   - Define gate **`SMK-02`** in [section 20.3](../20-enforcement.md#203-gate-catalog)
     with command `make check-e2e` and **Stage `P` only** (never Stage `B`, `N`,
     or `R`).
   - `.githooks/pre-push` invokes `make check-e2e` alongside `make check`,
     preserving `GEN-01` make-target delegation (`check-hooks-and-ci`).
   - No GitHub Actions workflow (`.github/workflows/ci.yml`, `nightly.yml`,
     `release.yml`) may invoke `make check-e2e`, `make check-e2e-ios`,
     `make check-e2e-macos`, or `npx e2e`.
   - `make check-e2e` selects suites strictly from directly changed files and
     non-`root_set` affected modules (ignoring unrelated `root_set` files such
     as `AGENTS.md`, `.agents/**`, `licenses.yaml`, or `docs/**` so non-app
     pushes never fire GUI suites, while still triggering on app- and
     harness-defining root files `e2e.config.ts`, `project.yml`,
     `*.xcodeproj/**`, `Package.swift`, `Package.resolved`, `package.json`,
     `pnpm-lock.yaml`, `Makefile`, and `.githooks/pre-push`):
     - runs `make check-e2e-ios` when any shared app/harness root file above,
       `tests/e2e/helpers/**`, `tests/e2e/ios/**`, or any non-`root_set` file
       whose transitive affected modules include `platform-apple-ios` changed;
     - runs `make check-e2e-macos` when any shared app/harness root file above,
       `tests/e2e/helpers/**`, `tests/e2e/macos/**`, or any non-`root_set` file
       whose transitive affected modules include `platform-apple-macos` changed.
     Docs-only, unrelated `root_set`, and non-app pushes skip cleanly with an
     explicit notice.
   - When an app suite is selected on macOS, missing local prerequisites
     (`npx e2e doctor`, iOS Simulator/device per
     [ADR-0078](0078-simulator-fallback-for-functional-device-checks.md), or
     macOS Accessibility permission for `@e2e-dev/desktop`) fail closed rather
     than passing silently.
3. **Place four R1 tickets at the two natural app-capability milestones [design choice].**
   - Group E (after `041a`, parallel to `074` so `@e2e-dev/desktop` `0.1.1`
     qualification never stalls filter/inference delivery):
     [`041b`](../r1-delivery/tasks/041b-ios-app-e2e-shell-and-pre-push-hook.md)
     (iOS harness, `pre-push` hook, `GEN-01` CI-exclusion guard, and shell E2E)
     and [`041c`](../r1-delivery/tasks/041c-macos-app-e2e-shell-pre-push.md)
     (macOS `@e2e-dev/desktop` qualification and shell E2E).
   - Group I (after `074` + `041b` for iOS, and `074a` + `041c` + `072m` for
     macOS, joining into `061` before release):
     [`074a`](../r1-delivery/tasks/074a-ios-app-e2e-filters-and-try-it.md)
     (iOS bundled sites, filters, starter library, "Try it", and
     `ModelPreparation` E2E) and
     [`074b`](../r1-delivery/tasks/074b-macos-app-e2e-filters-and-try-it.md)
     (macOS equivalent over the persistent XPC service `072m`).
4. **Privacy and credential hygiene.**
   All `npx e2e` fixtures use synthetic text only, never personal accounts or
   real user content. Model-provider credentials stay outside git (`HYG-01`),
   and any committed replay cache stores only synthetic test steps.

## Enforcement

- `GEN-01` ([section 20.3](../20-enforcement.md#203-gate-catalog),
  `tools/repo check-hooks-and-ci`) confirms `.githooks/pre-push` delegates to
  `make check-e2e` (`SMK-02`, Stage `P` only) and enforces the CI exclusion
  rule declared in its catalog row.
- `LIC-01`, `OSS-01`, `REL-01`, and `HYG-01` enforce Apache-2.0 dev-only
  pinning, zero bundle leakage, and zero committed credentials.

## Trade-offs and consequences

- **Earlier behavioral confidence on real app binaries:** every local push
  touching iOS or macOS app code exercises user-visible journeys before code
  reaches GitHub Actions.
- **Accepted trade-off (local-only authority & hook-bypass gap):** because
  `SMK-02` runs only on local `pre-push` and has no CI mirror, GitHub Actions
  merge authority remains on `APL-01`, `SMK-01`, `BDD-01`, and `TEST-01`
  ([section 20.2](../20-enforcement.md#202-layers)). A push path that bypasses
  local Git hooks (for example if `entire trail create` pushes without
  invoking `.githooks/pre-push`) skips `SMK-02`; the workflow mitigates this
  by running ordinary `git push` (with hooks enabled) before creating or
  updating a trail, keeping CI free of third-party LLM credentials,
  interactive macOS GUI/AX permissions, and extra macOS runner minutes.
- **Host and GUI session requirement:** pushing app-affecting changes from a
  developer Mac requires local Xcode Simulator availability (`ADR-0078`),
  configured `e2e` replay cache or local provider login (`npx e2e doctor`),
  and — for macOS-affecting pushes — an unlocked local macOS GUI session with
  Accessibility permission (as previously noted in `ADR-0073` for
  `UnpolarMacOSUITests`). Pushing macOS-affecting changes while the Mac screen
  is locked fails closed in `.githooks/pre-push`; unlock the session and push
  again rather than bypassing hooks with `--no-verify`.
