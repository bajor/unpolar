# AGENTS.md: model-management

- **Module / owned path:** `model-management` (`features/model-management/`, kind `feature`).
- **Purpose:** Selected prebuilt starting model per platform, signer trust and key enrollment (`trust/`), staged activation, rollback generation, `PreparationStamp` orchestration in the containing app, and `InferencePort` adapter over pinned `DecisionKit`.
- **Layers & dependencies:** `swift/{Domain,Application,Adapters,UI,Composition,Tests}`, `fixtures/`. Allowed deps: `shared-contracts`; sole monorepo importer of `DecisionKit` (`Domain` may import pure `DecisionContract`/`ModelAdmission`; only `Adapters`/`Composition` import `BasalRuntime`/`ModelPreparation`).
- **Architecture:** [section 4](../../docs/architecture/04-component-architecture.md#ownership-and-volatility), [section 5.6](../../docs/architecture/05-monorepo.md#56-allowed-dependencies), [section 30.2](../../docs/architecture/30-inference-placement.md#302-shared-design).
- **Local red lines:**
  - Never embed llama.cpp, format-2 rules, or a second copy of the model import contract here (`ADR-0037`).
  - Map bundled GGUF weights read-only directly from `UnpolarBundledModel.framework`; never copy weights into App Group.
  - Never download, prepare, or validate models inside the Safari extension handler; return `Unavailable(needsPreparation)` when unstamped.
  - Never add model import UI, non-basal models, or training paths in R1; `features/model-management/trust/**` is protected.
