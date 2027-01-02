# Changelog: e2e

Format: [Component changelogs and versions](../../docs/architecture/11-versioning-architecture.md#component-changelogs-and-versions).

## Unreleased

### Added
- [e2e-20270102-01] (macos-app-e2e-shell-pre-push) Pin `@e2e-dev/desktop` `0.1.1` as dev-only, extend `e2e.config.ts` with the `macos` target, add macOS launch helpers and Group E behavioral E2E suites (`tests/e2e/macos/`), add `make check-e2e-macos`, and wire macOS selection and fail-closed GUI/AX preflight into `make check-e2e` (`SMK-02`, ADR-0079, task 041c).
- [e2e-20270101-01] (ios-app-e2e-shell-and-pre-push-hook) Add root `e2e.config.ts`, dedicated `e2e` tool module (`tests/e2e/`), pure Vitest helpers (`tests/e2e/helpers/`), local `npx e2e` iOS Group E behavioral suites (`tests/e2e/ios/`), `make check-e2e` / `make check-e2e-ios`, `.githooks/pre-push` delegation, and `GEN-01` CI exclusion (`SMK-02`, ADR-0079, task 041b).
