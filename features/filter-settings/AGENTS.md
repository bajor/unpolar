# AGENTS.md: filter-settings

- **Module / owned path:** `filter-settings` (`features/filter-settings/`, kind `feature`).
- **Purpose:** Filtering enable/reveal policy, per-site on/off switches, user-authored `DomainFilter` and `QuestionDefinition` management (at most one per `RegistrableDomain`), starter library, "Try it" preview (`FilterPreviewPort`), and immutable revision transitions.
- **Layers & dependencies:** `swift/{Domain,Application,Adapters,UI,Composition,Tests}`, `ts/{src,test}`, `fixtures/`. Allowed feature `Domain` deps: `shared-contracts`, `consent`; external callers enter strictly via `Composition` (or `Domain` when declared).
- **Architecture:** [section 4](../../docs/architecture/04-component-architecture.md#ownership-and-volatility), [section 5.6](../../docs/architecture/05-monorepo.md#56-allowed-dependencies), [section 6](../../docs/architecture/06-plugin-architecture.md#choosing-sites).
- **Local red lines:**
  - Never preset, auto-enable, or silently edit a user's filters; expose only an inert port for R2+ collection.
  - Never add imported site-document UI, collection switches, or setting sync in R1.
  - Enforce the R1 per-domain question caps (3 on iOS/iPadOS, 9 on macOS) and single-revision atomic writes.
  - Keep filter text out of logs, diagnostics, and printable descriptions (`PRIV-03`).
