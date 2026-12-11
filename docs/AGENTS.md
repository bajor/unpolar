# AGENTS.md: docs

- **Module / owned path:** `docs` (`docs/`, kind `docs`, including read-only synced `docs/architecture/`).
- **Purpose:** Repository documentation and the read-only synced snapshot of `github.com/bajor/unpolar-architecture` under `docs/architecture/` (pinned by `architecture.lock.json` for offline `TRACE-01` and `WEB-01`).
- **Layers & dependencies:** Documentation only (`languages: []`, `depends_on: []`); zero code imports and never imported by code modules.
- **Architecture:** [section 5.1](architecture/05-monorepo.md#51-repository-set), [section 5.3](architecture/05-monorepo.md#53-layout), [section 5.4](architecture/05-monorepo.md#54-module-registry).
- **Local red lines:**
  - Never edit `docs/architecture/` directly; update `github.com/bajor/unpolar-architecture` first and refresh via `tools/repo sync-architecture` (`GEN-01`, `ADR-0067`).
  - Never define new `REQ-*` IDs outside synced `docs/architecture/02-product-business-architecture.md` (`DOCS-REQ`).
  - Keep every relative Markdown link and `#anchor` valid (`make check-fast`) and never add Mermaid diagrams.
  - `docs/architecture/02-product-business-architecture.md`, `32-secure-training-model-delivery.md`, and `specs/secure-delivery.schema.json` are protected (`POL-01`).
