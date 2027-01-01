# AGENTS.md: platform/apple/ios

- **Module / owned path:** `platform-apple-ios` (`platform/apple/ios/`, kind `platform`; disjoint from `platform/apple/shared/` and `platform/apple/macos/`).
- **Purpose:** iPhone and iPad containing app entry points, Safari Web Extension target shell, and iOS/iPadOS platform configuration and visual/UX verification assets.
- **Layers & dependencies:** Depends strictly on `platform-apple` (`DEP-01`); never import feature modules directly and never import `platform-apple-macos`.
- **Architecture:** [section 5.3](../../../docs/architecture/05-monorepo.md#53-layout), [section 5.6](../../../docs/architecture/05-monorepo.md#56-allowed-dependencies), [section 30.3](../../../docs/architecture/30-inference-placement.md#303-ios-and-ipados-profile-ios-decision).
- **Local red lines:**
  - Composition shell only: no domain decisions, no direct feature `Composition` or `Domain` imports, and no Metal symbols/frameworks in iOS slices (`PERF-08`).
  - Respect the iOS/iPadOS handler footprint cap (`130 MB`), 3-question cap, and Metal-free `pico-t` profile (`ADR-0066`).
  - Physical verification runs on one `floor-mobile` device (`iPhone Air` first, `iPad Air M3` fallback per `ADR-0065`/`ADR-0099`); never add iCloud entitlements or in-app device checks (`DEV-01`).
  - Signing, entitlements, and App Group IDs change only in release tasks.
