# AGENTS.md: platform/web-extension

- **Module / owned path:** `platform-web-extension` (`platform/web-extension/`, kind `platform`).
- **Purpose:** Safari Web Extension manifest, background relay, content-script entry points, and popup shell wiring feature TypeScript `Composition` modules.
- **Layers & dependencies:** TypeScript composition only; may import feature `Composition` entries and `shared/*`. Never imported by features or `platform/apple/*`.
- **Architecture:** [section 5.3](../../docs/architecture/05-monorepo.md#53-layout), [section 5.6](../../docs/architecture/05-monorepo.md#56-allowed-dependencies), [section 6](../../docs/architecture/06-plugin-architecture.md#activation-on-a-page), [section 30.2](../../docs/architecture/30-inference-placement.md#active-tab-scheduling).
- **Local red lines:**
  - Thin relay only: zero domain decisions, zero local site plugin code, zero `<all_urls>`, and exact `optional_host_permissions: ["https://*/*"]` requested per imported document pattern only (`SITE-01`, `SITE-02`, ADR-0098).
  - Send native messages exclusively through the batching module from the active tab under its activation token; never one native message per item or `scroll` listeners (`PERF-05`, `PERF-06`).
  - Set the Safari toolbar badge via `browser.action.setBadgeText` in background on `Unavailable(needsPreparation)`.
  - Manifest content-script entries are generated from `modules.yaml` and pinned `@unpolar/sites` (`GEN-01`); never hand-edit generated entries.
