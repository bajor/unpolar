---
id: "041b"
trail: E
repository: github.com/bajor/unpolar
depends_on: ["041a"]
status: Planned
---
# 041b. Add local `npx e2e` iOS app E2E suite and `pre-push` hook

**[user requirement, 2026-12-20 UTC; ADR-0079]** Verify user-visible iOS/iPadOS
app behaviors end-to-end with `npx e2e` (`e2e` + `@e2e-dev/mobile`) and run the
suite strictly locally on `pre-push` (never in GitHub Actions CI) from the
moment the R1 app shell exists (`041a`).

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0079](../../adr/0079-local-pre-push-app-e2e-tests-with-npx-e2e.md)
- [ADR-0078](../../adr/0078-simulator-fallback-for-functional-device-checks.md)
- [Enforcement layers and SMK-02](../../20-enforcement.md#202-layers)
- [Apple smoke and E2E verification](../../22-apple-verification.md#223-debugging-and-observable-smoke-verification)
- [Task 041a](041a-app-shell-setup-and-reset.md)

## Deliver

1. Pin `e2e` and `@e2e-dev/mobile` (both Apache-2.0) as dev-only dependencies
   in `package.json` and `pnpm-lock.yaml`, register them in `licenses.yaml`
   (`LIC-01`, `OSS-01`), and verify they never enter any app, Safari extension,
   or release archive (`REL-01`).
2. Add root `e2e.config.ts` (registered in `modules.yaml` `root_set` and
   `tools/repo/protected-paths.yaml` under `OWN-01`/`POL-01`) and a dedicated
   `e2e` module (`path: tests/e2e`, `kind: tool`, `languages: [typescript]`,
   `depends_on: []`, `release: R1`, `device_perf: false` — never in `root_set`,
   keeping `platform-apple-ios` purely `languages: [swift]` and avoiding
   full-monorepo selection on E2E spec edits). Configure the `@e2e-dev/mobile`
   target in `e2e.config.ts` against the built `UnpolarIOS` app on local iOS
   Simulator (`iPad Air 11-inch (M3)` and compact `iPhone Air`) or paired
   physical `floor-mobile` (`iPad Air M3`) per
   [ADR-0078](../../adr/0078-simulator-fallback-for-functional-device-checks.md).
   Keep pure Vitest helper tests under `tests/e2e/helpers/*.test.ts` (so the
   `e2e` module satisfies `TEST-01` cleanly) and exclude `tests/e2e/**/*.e2e.ts`
   from `vitest.config.ts` so CI `make check-ts` never executes `npx e2e` specs.
3. Add `Makefile` targets `make check-e2e-ios` and `make check-e2e` (gate
   `SMK-02`, Stage `P` only):
   - `make check-e2e` implements the platform-suite selection rule of
     [ADR-0079](../../adr/0079-local-pre-push-app-e2e-tests-with-npx-e2e.md)
     (Decision 2), running `make check-e2e-ios` only when an iOS-affecting
     change or shared app/harness root trigger is present and skipping cleanly
     with an explicit notice on docs-only, unrelated `root_set`, or non-app
     pushes.
   - When selected, `make check-e2e-ios` runs `npx e2e doctor` preflight,
     builds/installs the current `UnpolarIOS` simulator/device binary, and runs
     `npx e2e run` on `tests/e2e/ios/*.e2e.ts` with replay caching enabled so
     unchanged steps stay fast and repeatable on cache hits (falling back to
     the configured model provider only when a step changes or misses cache);
     missing local prerequisites fail closed.
   - Wire `make check-e2e` into `.githooks/pre-push` right after `make check`
     (`GEN-01` make-target delegation) and extend `tools/repo check-hooks-and-ci`
     (`GEN-01`) to enforce the CI exclusion rule of
     [section 20.3](../../20-enforcement.md#203-gate-catalog).
4. Author behavioral E2E journeys under `tests/e2e/ios/` covering all Group E
   iOS/iPadOS app capabilities (`040`, `041`, `041a`):
   - **Agreement gate (EN & PL):** fresh install starts with missing agreement;
     declining keeps the app locked; accepting enters the main shell.
   - **Safari setup & empty-filter handoff:** post-agreement screen shows
     inline iOS/iPadOS Safari setup instructions (zero private URL schemes) and
     leads to the Filters empty state.
   - **Sites & Advanced `DecisionSettings` (`040`, `040a`):** global filtering
     switch, live-catalog site rows matching the currently generated
     `shared/contracts/sites/catalog.json` (empty-catalog state before `045a`,
     or bundled sites on by default once `045a` has landed) plus per-site toggle
     persistence under the `020a` fixture catalog configuration, and navigating
     **Settings → Advanced** (`Default` / `Custom`) to verify all 7
     `DecisionSettings` controls + tap info buttons, confirmation-gated
     **Reset to defaults** (cancel preserves custom values; confirm restores
     defaults), and **Tuning Stats** empty/reset state persist cleanly across
     app relaunch.
   - **Legal & About:** renders active agreement + version, local consent
     record summary, local-inference AI Notice, and generated Acknowledgements.
   - **Withdrawal & confirmed local reset:** withdrawing agreement refuses
     filtering while keeping "Delete all local filters and reset settings"
     reachable; confirming local reset restores clean defaults across relaunch.
   - **R1 scope guard:** zero collection, minus/undo, iCloud sync,
     imported-site, model-import, or Premium UI controls appear anywhere.

## Verification and evidence

Native unit/tooling tests (`@task-041b`, `@REQ-INFORMED-CONSENT`,
`@REQ-AGENCY`, `@REQ-SITE-CHOICE`, `@REQ-SENSITIVE-BY-DEFAULT`, `@REQ-FREE`,
`@REQ-CONFIG-SYNC`) plus real local `npx e2e` execution on `UnpolarIOS`:
- **B1.** Given a fresh `UnpolarIOS` launch, when the iOS `npx e2e` suite runs
  through decline, accept, Safari setup guide, Sites & `DecisionSettings` edits
  across relaunch, Legal & About, withdrawal, and confirmed local reset, then
  every behavioral assertion passes with zero R2, collection or paid-feature
  controls visible.
- **B2.** Given an iOS-app-affecting change in a local git push, when
  `.githooks/pre-push` runs, then `make check-e2e` executes `make check-e2e-ios`
  and blocks the push on a failing E2E assertion; given a docs-only or
  unrelated `root_set` push (such as `AGENTS.md`), `make check-e2e` skips
  cleanly without invoking `npx e2e`.
- **B3.** Given missing `npx e2e doctor` prerequisites on an app-affecting
  push, when `make check-e2e-ios` runs, then it exits non-zero (fail-closed)
  with actionable diagnostics instead of passing silently.
- **A1.** Given `.github/workflows/*.yml`, when `tools/repo check-hooks-and-ci`
  (`GEN-01`) runs, then it enforces the CI exclusion rule in
  [section 20.3](../../20-enforcement.md#203-gate-catalog) (`SMK-02` stays
  local `pre-push` Stage `P` only), while `.githooks/pre-push` delegates
  strictly via `make check-e2e`.
- **A2.** Given `package.json`, `licenses.yaml`, `modules.yaml`, and
  `tools/repo/protected-paths.yaml`, when `LIC-01`, `OWN-01`, `POL-01`, and
  `REL-01` run, then `e2e` and `@e2e-dev/mobile` are Apache-2.0 dev-only
  dependencies, `e2e.config.ts` is owned and protected, `tests/e2e` is owned
  by the dedicated `e2e` module (not `root_set`), `platform-apple-ios` stays
  `languages: [swift]`, and zero `e2e` code enters built app or extension
  bundles.

## Seeded deviations

- Break a Group E app behavior (for example hide the local-reset control after
  agreement withdrawal or fail to persist a site toggle across relaunch):
  **B1** and **B2** fail and block local `pre-push`.
- Add `make check-e2e` into `.github/workflows/ci.yml`: **A1** fails.
- Remove `e2e.config.ts` from `protected-paths.yaml` or `licenses.yaml`:
  **A2** fails.

## Stop conditions

Never add `make check-e2e` or `npx e2e` to GitHub Actions CI. Never commit
model-provider tokens, personal accounts, or real user text into fixtures or
replay caches (`HYG-01`). Never treat a screenshot alone as a behavioral
assertion.

## Acceptance

`make check-e2e-ios` runs real `npx e2e` behavioral assertions against
`UnpolarIOS` locally on `.githooks/pre-push` for app-affecting pushes, blocks
broken Group E behaviors, skips docs-only pushes cleanly, and stays absent from
CI workflows.
