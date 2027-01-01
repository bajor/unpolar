# AGENTS.md: tests/e2e

- **Module / owned path:** `e2e` (`tests/e2e/`, kind `tool`, `languages: [typescript]`, `depends_on: []`; outside `root_set`).
- **Purpose:** Local pre-push `npx e2e` behavioral app verification specs and pure TypeScript helper tests (`ADR-0079`, `SMK-02`).
- **Layers & dependencies:** Depends on nothing (`depends_on: []`, `DEP-01`); never imported by app, feature, shared, or extension modules (`REL-01`).
- **Architecture:** [ADR-0079](../../docs/architecture/adr/0079-local-pre-push-app-e2e-tests-with-npx-e2e.md), [section 20.3](../../docs/architecture/20-enforcement.md#203-gate-catalog).
- **Local red lines:**
  - Keep `tests/e2e/**/*.e2e.ts` excluded from Vitest and GitHub Actions CI (`GEN-01`, `SMK-02` Stage `P` only); pure helper tests live in `tests/e2e/helpers/*.test.ts`.
  - Use synthetic fixtures only; never commit model-provider tokens, personal accounts, or real user text into tests or replay caches (`HYG-01`).
  - Never treat a screenshot alone as a behavioral assertion; assert visible user-facing UI outcomes and persisted state across relaunch (`ADR-0079`).
