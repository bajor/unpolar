# Toolchain Pins, Reproducible Bootstrap, and Local CI Equivalents

Authoritative machine-readable version pins live in
[tools/repo/toolchain.json](../tools/repo/toolchain.json) (protected by
`POL-01` and owned in `root_set` under `OWN-01`). Every pin records an
actually verified capability rather than an invented target, and `tools/repo`
reads the JSON pins via stdlib `json` so host pre-sync checks run before
`.venv` exists without introducing a second YAML parser; YAML files across the
repository continue to parse strictly through the single P01-approved YAML
parser (`PyYAML`, `yaml.safe_load`, section 5.3).

## Approved Toolchain Versions

### Portable Repository Tooling (Required on macOS and Linux)

| Tool / Dependency | Approved Pin | Verified Version | Purpose |
|---|---|---|---|
| Python | `3.12` (`.python-version`, `>=3.12.0,<3.15.0`) | `3.12.13` (macOS & Linux CI) | Repository tooling runtime (`tools/repo`) |
| `uv` | `>=0.11.7,<0.12.0` (`pyproject.toml`) | `0.11.7` (macOS & Linux CI) | Frozen `.venv` sync (`uv.lock`) |
| GNU Make | `>=3.81` | `3.81` (macOS), `4.4.1` (Linux CI) | Maintained check and bootstrap entry points |
| Git | `>=2.39.0` | `2.50.1` (macOS), `2.56.1` (Linux CI) | Diff inspection, staged checks, and hook installation |
| Node.js | `>=22.0.0,<26.0.0` (`package.json`) | `25.8.2` (macOS), `24.22.3` (Linux CI) | TypeScript workspace and Safari Web Extension bundler runtime (`019`) |
| `pnpm` | `>=10.0.0,<12.0.0` (`packageManager: pnpm@11.9.0`) | `11.9.0` (macOS & Linux CI) | Frozen TypeScript workspace dependency sync (`pnpm-lock.yaml`, `019`) |
| `PyYAML` | `>=6.0.2,<7.0.0` (locked `6.0.4`, MIT) | `6.0.4` (macOS & Linux CI) | Single approved YAML parser (`yaml.safe_load`) |
| `ruff` | `>=0.17.6,<0.18.0` (locked `0.17.8`, MIT) | `0.17.8` (macOS & Linux CI) | Python `FMT-01` formatting and `LINT-01` / `PURE-01` checks (`010`) |
| `typescript` + `typescript-eslint` + `eslint` + `eslint-plugin-functional` + `prettier` | `6.0.3` / `8.76.0` / `10.17.0` / `10.0.1` / `3.10.3` (`pnpm-lock.yaml`) | Exact pinned (`019`) | Strict TypeScript `TYPE-01`, `FMT-01`, `LINT-01`, `PURE-01`, `PERF-05`, `DEV-01`, and storage-boundary checks |
| `vitest` + `fast-check` | `5.1.2` / `5.0.1` (`pnpm-lock.yaml`, MIT) | Exact pinned (`019`) | Native TypeScript unit, property (`PROP-01`), and behavioral (`BDD-01`) tests |
| `e2e` + `@e2e-dev/mobile` | `0.26.1` / `0.13.1` (`pnpm-lock.yaml`, Apache-2.0, dev-only) | Exact pinned (`041b`) | Local pre-push iOS/iPadOS behavioral E2E suite (`SMK-02`, Stage `P` only; excluded from GitHub Actions CI) |
| `esbuild` + `postcss` | `0.28.2` / `8.5.35` (`pnpm-lock.yaml`, MIT) | Exact pinned (`019`) | Deterministic Safari Web Extension bundling (`PERF-04` metafile) and maintained CSS AST parsing for `P11` `make visual-check` |
| `actionlint` | `1.7.12` (SHA-256 verified) | `1.7.12` | Workflow validation (`make check-workflows`) |
| `bajor/github-workflows` | `v1.0.0` (`c8900ca9b264b6e2b0e16f14fa84e06e940b85b1`) | `v1.0.0` | Shared `HYG-01` hygiene and secrets checks (`make check-hygiene`) |
| `@stryker-mutator/{core,vitest-runner,typescript-checker}` | `10.2.0` (`pnpm-lock.yaml` + `toolchain.json`, Apache-2.0) | `10.2.0` (`025`) | Nightly TypeScript `MUT-01` mutation testing (`make module-mutation`) |
| `muter` | `17` (macOS universal, SHA-256 verified in `toolchain.json`, MIT) | `17` (`025`) | Nightly advisory Swift `MUT-01` mutation testing (`make module-mutation`) |
| `tla2tools.jar` + Eclipse Temurin JRE | `1.7.4` (`TLC 2.19`, MIT) + `21.0.13.1+2` (SHA-256 verified in `toolchain.json`) | `1.7.4` / `21.0.13.1+2` (`025`) | Nightly `FORM-01` TLC bounded state-machine canary (`make check-formal-canary`) |

### Apple-Only Toolchain (Required on macOS; Marked Unavailable on Linux)

On macOS (`darwin`), `make preflight` verifies full Xcode selection, SDKs, and
official `xcrun` capabilities (section 22.2). On Linux (`linux`), these checks
are listed explicitly as `not available on this platform` and are never
reported as passed.

| Tool / Capability | Approved Pin | Verified Capability (`floor-mac`) |
|---|---|---|
| `xcodebuild` | `>=26.0,<27.0` | `Xcode 26.6` (`Build 17F113`) |
| `swift` | `>=6.3.0,<7.0.0` | `Apple Swift 6.3.3` |
| `xcrun swift-format` | `>=6.3.0,<7.0.0` | `6.3.0` |
| `swiftlint` | `>=0.65.0,<1.0.0` | `0.65.1` (activated in task `010`) |
| `xcodegen` | `>=2.44.0,<3.0.0` | `2.44.1` (activated in task `018`) |
| `swift-property-based` | `2.1.0` (`Package.resolved`, MIT, test-only) | `2.1.0` (`fbc0b8b83afc91e159ed62ba2024da8029ab7c97`, activated in task `017`) |
| `xcode-select` | Full Xcode developer directory (not CommandLineTools-only) | `/Applications/Xcode.app/Contents/Developer` |
| Apple SDKs (`xcodebuild -showsdks`) | `macosx >= 26.0`, `iphoneos >= 26.0`, `iphonesimulator >= 26.0` | `macosx26.5`, `iphoneos26.5`, `iphonesimulator26.5` |
| Official `xcrun` tools (`xcrun --find`) | `xcodebuild`, `simctl`, `devicectl`, `xcresulttool`, `xctrace`, `swift`, `swift-format`, `mcpbridge` | All 8 resolved under active Xcode |

### Deferred Toolchains (Recorded Only; Not Installed Until Used)

All portable foundation and TypeScript toolchains (`python`, `uv`, `make`, `git`, `node`, `pnpm`) are now active (`deferred: {}` in [tools/repo/toolchain.json](../tools/repo/toolchain.json)).

Pinned parser grammars live under `parser_grammars` in
[tools/repo/toolchain.json](../tools/repo/toolchain.json) (Python `3.12` stdlib
`ast`/`tokenize` + `ruff 0.17.8`, Swift `swift-format 6.3.0` + `swiftlint 0.65.1`,
TypeScript `typescript 6.0.3` + `eslint 10.17.0` + `typescript-eslint 8.76.0` +
`eslint-plugin-functional 10.0.1` + `prettier 3.10.3`, and CSS `postcss 8.5.35`
activated in task `019`).

Training, model-conversion, and Premium packages (`REL-01`) are explicitly
excluded by `excluded_r1_packages` in
[tools/repo/toolchain.json](../tools/repo/toolchain.json) and rejected during
pre-sync preflight before `.venv` is created.

## Bootstrap and Preflight Entry Points

- **`make bootstrap`**: runs `tools.repo.toolchain --pre-sync` first (verifying
  `uv`, GNU `make`, `git`, `.python-version`, `uv.lock` sole `PyYAML` lock,
  `REL-01` R1 dependency boundaries, and Apple capabilities on macOS before
  creating `.venv`), then runs
  `uv sync --frozen --no-install-project --link-mode=copy --quiet`, executes
  the full `tools/repo preflight` inside `.venv`, and installs untracked hook
  wrappers via `tools/repo install-hooks`. Running `make bootstrap` a second
  time changes nothing and prints identical tool versions.
- **`make preflight`**: runs `tools/repo preflight` (invoking `--pre-sync`
  first on clean checkouts without `.venv` so missing or incompatible `uv`
  fails with an actionable expected-version error before `uv run`; supports
  `--platform auto|darwin|linux` and `--json`). It evaluates every required
  portable check (and Apple checks on macOS) before printing any `OK` or `PASS`
  line; if any required prerequisite is missing or incompatible, it prints
  every failure naming the tool and expected version to `stderr` and exits `1`
  without reporting any validation as passing.
- **Stop conditions**: bootstrap and preflight never install full Xcode, never
  run `xcode-select --switch`, never modify global Git configuration, and never
  modify personal agent-harness configuration or credentials.

## Local Equivalents for Current CI Checks

Every job and command in [`.github/workflows/ci.yml`](../.github/workflows/ci.yml)
maps to an explicit local `make` target, a pinned shared check whose local
equivalent is listed below, or the GitHub Actions-only `policy-gate` /
`policy-approval` protected-path block (section 24.4):

| CI Job / Step (`.github/workflows/ci.yml`) | CI Execution | Local Equivalent | Platform / Scope |
|---|---|---|---|
| `uv sync --frozen --no-install-project` (environment setup across jobs) | Pinned `astral-sh/setup-uv` (`0.11.7`, Python `3.12`) + frozen `uv sync`; pinned `pnpm/action-setup` (`v6.1.1`) + `actions/setup-node` (`v6`, Node `24`) + `make sync-ts`; macOS runners also run `make sync-macos-tools` (`swiftlint`, `xcodegen`) | `make bootstrap` (and `make sync-ts`, `make sync-macos-tools`, `make preflight`) | Portable (+ macOS CLI sync) |
| `plan` | `make plan EVENT_NAME=... REF_NAME=... BEFORE_SHA=... BASE_SHA=...` | `make plan EVENT_NAME=pull_request BASE_SHA=origin/main` | Portable |
| `check-fast-portable` | `make check-fast-portable BASE_SHA=...` (runs `tools/repo preflight` first, then `GEN-01`, `OWN-01`, `REL-01`, `SKL-01`, `DOCS-01`, `OSS-01`, `LIC-01`, `SEC-01`, `PERF-03`, `BUDGET-03`, `FMT-01`, `LINT-01`, `SIZE-01`, `PERF-04`, `PERF-05`, `PIN-01`, `SITE-01`, `DEV-01`, `PURE-01`, `DEP-01`, `FREE-01`, `TEST-01`) + `make check-pins-remote` (`PIN-01` remote `release.json`, `SHA256SUMS`, and `main` tag ancestry on `github.com/bajor/unpolar-sites`) | `make check-fast-portable` and `make check-pins-remote` (or `make check-fast` / `make check-pins` / `make check-sites` / `make check-memory-ledger` / `make check-budgets` / `make check-web-extension` / `make check-ts` / `make check-fast-swift` / `make check-licenses` / `make check-security` on macOS) | Portable (+ Apple preflight & SwiftSyntax format/lint on macOS) |
| `check-changelog` | `make check-changelog BASE_SHA=...` | `make check-changelog` | Portable |
| `check-behavioral-coverage` | `make check-behavioral-coverage BASE_SHA=... COMMIT=...` | `make check-behavioral-coverage` | Portable |
| `check-traceability` | `make check-traceability BASE_SHA=...` (`TRACE-01` requirement traceability and `TINV-01` test-inventory removal reporting) | `make check-traceability` (invoked by `make check-repo` and `make check`) | Portable |
| `hygiene` | Shared reusable workflow `bajor/github-workflows/.github/workflows/hygiene.yml@c8900ca9b264b6e2b0e16f14fa84e06e940b85b1` (`v1.0.0`) | `make check-hygiene` | Portable |
| `policy-gate` | `make policy-gate BASE_SHA=...` (evaluates `tools/repo/protected-paths.yaml` and emits `needs_maintainer_approval` for GitHub Actions) | `make policy-gate BASE_SHA=origin/main` (approval block runs only in GitHub Actions, section 24.4) | Portable (gate evaluation) / GitHub Actions-only (approval upload) |
| `policy-approval` | GitHub Environment `protected-paths` approval step | GitHub Actions-only (`protected-paths` environment gate, section 24.4) | GitHub Actions only |
| `actionlint` | `make check-workflows` | `make check-workflows` | Portable |
| `check-fast-swift` | `make check-fast-swift BASE_SHA=...` (diff-scoped Swift format/lint/purity/static guards on PRs, full on `main`/`root_set`; R1 `workflow_dispatch` advisory per `CI-R2-01`) | `make check-fast-swift` (enforced locally in `pre-commit`/`pre-push` on macOS) | Apple (`macos-26`) |
| `shared-contracts-swift` | `make module-check MODULE=shared-contracts LANG=swift` + `actions/upload-artifact` (`build/results/shared-contracts/**/*`; R1 `workflow_dispatch` advisory per `CI-R2-01`) | `make module-check MODULE=shared-contracts LANG=swift` (or `make check-swift`, `PROP_BUDGET=nightly` for expanded property sample counts) | Apple (`macos-26`) |
| `consent-swift` | `make module-check MODULE=consent LANG=swift` + `actions/upload-artifact` (`build/results/consent/**/*`; R1 `workflow_dispatch` advisory per `CI-R2-01`) | `make module-check MODULE=consent LANG=swift` (or `make check-swift`, `PROP_BUDGET=nightly` for expanded property sample counts) | Apple (`macos-26`) |
| `filter-settings-swift` | `make module-check MODULE=filter-settings LANG=swift` + `actions/upload-artifact` (`build/results/filter-settings/**/*`; R1 `workflow_dispatch` advisory per `CI-R2-01`) | `make module-check MODULE=filter-settings LANG=swift` (or `make check-swift`, `PROP_BUDGET=nightly` for expanded property sample counts) | Apple (`macos-26`) |
| `model-management-swift` | `make module-check MODULE=model-management LANG=swift` + `actions/upload-artifact` (`build/results/model-management/**/*`; R1 `workflow_dispatch` advisory per `CI-R2-01`) | `make module-check MODULE=model-management LANG=swift` (or `make check-swift`, `PROP_BUDGET=nightly` for expanded property sample counts) | Apple (`macos-26`) |
| `shared-contracts-ts` | `make module-check MODULE=shared-contracts LANG=typescript` + `actions/upload-artifact` (`build/results/shared-contracts/**/*`) | `make module-check MODULE=shared-contracts LANG=typescript` (or `make check-ts`, `PROP_BUDGET=nightly` for expanded property sample counts) | Portable (`ubuntu-latest`) |
| `content-filtering-ts` | `make module-check MODULE=content-filtering LANG=typescript` + `actions/upload-artifact` (`build/results/content-filtering/**/*`) | `make module-check MODULE=content-filtering LANG=typescript` (or `make check-ts`) | Portable (`ubuntu-latest`) |
| `tokens-swift` | `make module-check MODULE=tokens LANG=swift` + `actions/upload-artifact` (`build/results/tokens/**/*`; R1 `workflow_dispatch` advisory per `CI-R2-01`) | `make module-check MODULE=tokens LANG=swift` (or `make check-swift` and `make check-tokens`) | Apple (`macos-26`) |
| `platform-web-extension-ts` | `make module-check MODULE=platform-web-extension LANG=typescript` + `actions/upload-artifact` (`build/results/platform-web-extension/**/*`) | `make module-check MODULE=platform-web-extension LANG=typescript` (or `make check-ts` / `make check-web-extension`) | Portable (`ubuntu-latest`) |
| `e2e-ts` | `make module-check MODULE=e2e LANG=typescript` + `actions/upload-artifact` (`build/results/e2e/**/*`; pure Vitest helper tests only — `*.e2e.ts` specs stay local `pre-push` Stage `P` only per `SMK-02`) | `make module-check MODULE=e2e LANG=typescript` (or `make check-ts`; local E2E runs via `make check-e2e` / `make check-e2e-ios`) | Portable (`ubuntu-latest`) |
| `platform-apple-swift` | `make module-check MODULE=platform-apple LANG=swift` + `actions/upload-artifact` (`build/results/platform-apple/**/*`; R1 `workflow_dispatch` advisory per `CI-R2-01`) | `make module-check MODULE=platform-apple LANG=swift` | Apple (`macos-26`) |
| `platform-apple-ios-swift` | `make module-check MODULE=platform-apple-ios LANG=swift` + `actions/upload-artifact` (`build/results/platform-apple-ios/**/*`; R1 `workflow_dispatch` advisory per `CI-R2-01`) | `make module-check MODULE=platform-apple-ios LANG=swift` | Apple (`macos-26`) |
| `platform-apple-macos-swift` | `make module-check MODULE=platform-apple-macos LANG=swift` + `actions/upload-artifact` (`build/results/platform-apple-macos/**/*`; R1 `workflow_dispatch` advisory per `CI-R2-01`) | `make module-check MODULE=platform-apple-macos LANG=swift` | Apple (`macos-26`) |
| `perf-swift` | `make module-check MODULE=perf LANG=swift` + `actions/upload-artifact` (`build/results/perf/**/*`; R1 `workflow_dispatch` advisory per `CI-R2-01`) | `make module-check MODULE=perf LANG=swift` | Apple (`macos-26`) |
| `check-apple` | `make fetch-models` (`MODEL-01`/`LIC-01` with `actions/cache` reuse), `make apple-test COMMIT=...` (`APL-01`: explicit iOS Simulator `floor-mobile` + macOS arm64 builds/tests writing separate `build/xcresult/ios-simulator/**/*` and `build/xcresult/macos/**/*` artifacts), `make check-apple` (`macos-26`: `project.yml` drift check, macOS + iOS Simulator Debug/Release builds with warnings as errors, Swift Testing + XCUITest, binary/entitlement/log audits), `make model-size-built` (`MODEL-02`: built iOS 572 MiB / macOS 858 MiB cap and `ITMS-90206` layout check), `make check-ux-reports` (generates per-app `ios-app-ux` and `macos-app-ux` reports/captures uploaded via pinned `actions/upload-artifact`), `make check-visual-reports` (generates per-app `ios-app-visual` and `macos-app-visual` reports, captures, and squint copies uploaded via pinned `actions/upload-artifact`) | `make fetch-models`, `make apple-test`, `make check-apple`, `make model-size-built`, `make check-ux-reports`, and `make check-visual-reports` | Apple (`macos-26`) |
| `apple-smoke` | `make fetch-models` + `make apple-smoke COMMIT=...` (`SMK-01`: observable smoke journeys for inert launch, absent-consent state, typed `CON-01` bridge response, and zero collection with hosted `macos-26` Aqua/TCC canary fallback, uploading `build/xcresult/**/*`) | `make fetch-models` and `make apple-smoke` | Apple (`macos-26`) |
| `check-behavioral-evidence` | Downloads exact-commit `results-*-<sha>` artifacts via pinned `actions/download-artifact` (`merge-multiple: false`) and runs `make check-behavioral-evidence BASE_SHA=... COMMIT=...` (`--verify-results`) | `make check-behavioral-evidence COMMIT=$(git rev-parse HEAD)` | Portable |
| `check-r1-performance` | Hosted `ubuntu-latest` PERF-09 verification (`make check-r1-performance` on ordinary PRs/docs-only; `make check-r1-performance CHECK_COMMITTED_HISTORY=1 BASE_SHA=...` on `main`, `perf/**`, `bump/**`, and `workflow_dispatch`; release tags `vX.Y.Z` enforced locally via `.githooks/pre-push`; zero self-hosted runners per ADR-0092) | `make check-r1-performance`, `make check-pre-push-perf` (in `.githooks/pre-push`), and local physical execution via `tools/device-lock` + `make check-device-lab DEVICE_CLASS=<floor-mobile\|floor-mac>` | Portable (`ubuntu-latest` CI) / local physical floor devices |
| `ci-gate` | `make ci-gate` (aggregates GitHub Actions `needs` JSON) | `make check` (runs all local portable checks; `make ci-gate` evaluates `NEEDS_JSON`/`PLAN_JSON`/`POLICY_JSON`) | Portable / GitHub Actions aggregate |
| `check-all-portable` (`.github/workflows/nightly.yml`) | Scheduled nightly `make check-all-portable` and `make check-ai-instruction-urls-live` (`URL-01`, `0 2 * * *` UTC) | `make check-all-portable` and `make check-ai-instruction-urls-live` | Portable |
| `check-arch-diagram` (`.github/workflows/nightly.yml`) | Scheduled nightly advisory `make check-arch-diagram` (`DIAG-01`, `0 2 * * *` UTC) | `make check-arch-diagram` (and `make gen-arch-diagram`) | Portable |
| `check-visual` (`.github/workflows/nightly.yml`) | Scheduled nightly advisory `make visual-check` and `make check-visual-reports` (`STYLE-01`, `0 2 * * *` UTC, uploading `visual-verification-reports`) | `make visual-check`, `make check-visual-reports`, and `make check-tokens` | Apple (`macos-26`) |
| `nightly-formal-canary` (`.github/workflows/nightly.yml`) | Scheduled nightly `make check-formal-canary` (`FORM-01`, `0 2 * * *` UTC, uploading `formal-canary-<sha>`) | `make check-formal-canary` | Portable (`ubuntu-latest`) |
| `nightly-mutation-ts` (`.github/workflows/nightly.yml`) | Scheduled nightly `make module-mutation` for `shared-contracts` and `platform-web-extension` (`MUT-01`, `0 2 * * *` UTC, uploading `mutation-ts-<sha>`) | `make module-mutation MODULE=shared-contracts LANG=typescript` | Portable (`ubuntu-latest`) |
| `nightly-mutation-swift` (`.github/workflows/nightly.yml`) | Scheduled nightly advisory (`continue-on-error: true`) `make module-mutation` for `shared-contracts` and `consent` (`MUT-01`, `0 2 * * *` UTC) | `make module-mutation MODULE=shared-contracts LANG=swift` | Apple (`macos-26`) |
| `check-all-macos` (`.github/workflows/nightly.yml`) | `make sync-macos-tools` + `make fetch-models` + `make check-all-macos PROP_BUDGET=nightly` + `make model-size-built` + `make apple-smoke COMMIT=...` (R1 `workflow_dispatch` advisory per `CI-R2-01`; scheduled `0 2 * * *` UTC in R2) | `make sync-macos-tools`, `make fetch-models`, `make check-all-macos PROP_BUDGET=nightly`, `make model-size-built`, and `make apple-smoke` | Apple (`macos-26`) |
