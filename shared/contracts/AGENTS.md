# AGENTS.md: shared/contracts

- **Module / owned path:** `shared-contracts` (`shared/contracts/`, kind `shared`).
- **Purpose:** Cross-language wire message schemas, shared pure value primitives (bounded decoding, digests), golden round-trip fixtures (`CON-01`), and the generated site catalog (`sites/catalog.json`).
- **Layers & dependencies:** Pure Swift and TypeScript contracts; zero dependencies on features, `platform/*`, or `perf`. May be imported by any layer (`Domain`, `Application`, `Adapters`, `UI`, `platform/*`).
- **Architecture:** [section 4](../../docs/architecture/04-component-architecture.md#dependency-direction), [section 5.3](../../docs/architecture/05-monorepo.md#53-layout), [section 7](../../docs/architecture/07-module-catalog-contracts.md#important-boundaries).
- **Local red lines:**
  - Never place feature business logic, mutable state, platform frameworks, or `DecisionKit`/llama.cpp code here (`PURE-01`).
  - Every cross-language message requires a synthetic golden fixture round-tripped by both Swift and TypeScript (`CON-01`).
  - Never hand-edit generated `sites/catalog.json` (`GEN-01`), and never add real user content to golden fixtures.
  - Keep R1 schemas free of R2+ collection, capture-sync, export, or imported-site fields (`REL-01`).
