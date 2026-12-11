# AGENTS.md: platform/apple/macos

- **Module / owned path:** `platform-apple-macos` (`platform/apple/macos/`, kind `platform`; disjoint from `platform/apple/shared/` and `platform/apple/ios/`).
- **Purpose:** macOS containing app entry points, Safari Web Extension target shell, and macOS platform configuration and visual/UX verification assets.
- **Layers & dependencies:** Depends strictly on `platform-apple` (`DEP-01`); never import feature modules directly and never import `platform-apple-ios`.
- **Architecture:** [section 5.3](../../../docs/architecture/05-monorepo.md#53-layout), [section 5.6](../../../docs/architecture/05-monorepo.md#56-allowed-dependencies), [section 30.4](../../../docs/architecture/30-inference-placement.md#304-macos-profile-macos-decision).
- **Local red lines:**
  - Composition shell only: no domain decisions, no direct feature `Composition` or `Domain` imports, and arm64-only macOS distribution (`DEV-01`).
  - Respect the macOS handler footprint cap (`730 MB`), 9-question cap, and stock `basal-omni-pico-Q8_0` Metal profile (`ADR-0066`, `PERF-08`).
  - Never configure llama.cpp directly here or link a second runtime; never add iCloud entitlements or training code in R1.
  - Signing, entitlements, and App Group IDs change only in release tasks.
