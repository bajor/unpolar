# AGENTS.md: consent

- **Module / owned path:** `consent` (`features/consent/`, kind `feature`).
- **Purpose:** Mandatory pre-use agreement document set (versions and SHA-256 digests), device-local consent record, pure `AgreementState` (`missing`, `current`, `outdated`), and consent withdrawal.
- **Layers & dependencies:** `swift/{Domain,Application,Adapters,UI,Composition,Tests}`, `ts/{src,test}`, `fixtures/`. Depends only on `shared-contracts`; external callers enter strictly via `Composition` (or `Domain` when declared in `modules.yaml`).
- **Architecture:** [section 4](../../docs/architecture/04-component-architecture.md#ownership-and-volatility), [section 5.6](../../docs/architecture/05-monorepo.md#56-allowed-dependencies), [section 31.5](../../docs/architecture/31-privacy-consent-and-legal-notices.md#315-notices-and-consent-before-first-use).
- **Local red lines:**
  - Keep consent records device-local in the App Group store; never sync them across devices.
  - Keep R1 consent notices strictly scoped to local inference (no collection, training, or Premium text).
  - Never allow filtering or site activation before `AgreementState == .current`.
  - Keep `Domain` and `Application` pure with no clocks, storage IO, or platform frameworks.
