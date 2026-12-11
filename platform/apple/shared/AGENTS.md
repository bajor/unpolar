# AGENTS.md: platform/apple/shared

- **Module / owned path:** `platform-apple` (`platform/apple/shared/`, kind `platform`; disjoint from `platform/apple/ios/` and `platform/apple/macos/`).
- **Purpose:** Shared Apple composition wiring, App Group store/legal files (`shared/legal/`, `shared/store/`), and assembled coordinators/factories consumed exclusively by `platform-apple-ios` and `platform-apple-macos`.
- **Layers & dependencies:** May import feature `Composition` targets and `shared/*` only. Never imported by features, `shared/*`, or `platform-web-extension`.
- **Architecture:** [section 5.3](../../../docs/architecture/05-monorepo.md#53-layout), [section 5.6](../../../docs/architecture/05-monorepo.md#56-allowed-dependencies), [section 30.2](../../../docs/architecture/30-inference-placement.md#302-shared-design), [section 30.6](../../../docs/architecture/30-inference-placement.md#306-lifecycle-fallback-and-recovery).
- **Local red lines:**
  - Wiring only: no domain decisions, no persistence rules, no training/collection/CloudKit/iCloud dependencies.
  - Swift 6 strict concurrency with warnings as errors; never use blanket `@MainActor` or `@unchecked Sendable`.
  - Live inference runs only in the native extension handler via read-only mmap after verifying `PreparationStamp` (never route through the containing app, never use SQLite WAL or `App-Prefs:` in `.appex`).
  - One serial executor owns each loaded model; write the in-flight marker before each item, drop cache on `.warning`, and unload on `.critical` or memory-cap pressure.
  - Enforce `DEV-01` via store distribution settings in `perf/budgets.yaml`; never add in-app device checks or allowlists.
  - `platform/apple/shared/legal/**` is protected; use Apple tooling (`xcodebuild`, `simctl`, `devicectl`, `xcresulttool`, `xctrace`) only.
