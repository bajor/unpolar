# AGENTS.md: content-filtering

- **Module / owned path:** `content-filtering` (`features/content-filtering/`, kind `feature`).
- **Purpose:** Shared host for bundled R1 site plugins (`x`, `instagram`), extraction identity, active-filter inference requests via `InferencePort`, pure `FilterGate.covers` and presentation policy, bounded probability cache, and per-page activation/generations.
- **Layers & dependencies:** `swift/{Domain,Application,Adapters,UI,Composition,Tests}`, `ts/{src,test}`, `fixtures/`. Allowed feature `Domain` deps: `shared-contracts`, `filter-settings`; external callers enter strictly via `Composition`.
- **Architecture:** [section 4](../../docs/architecture/04-component-architecture.md#ownership-and-volatility), [section 5.6](../../docs/architecture/05-monorepo.md#56-allowed-dependencies), [section 6](../../docs/architecture/06-plugin-architecture.md#site-plugins), [section 30.5](../../docs/architecture/30-inference-placement.md#305-filters-at-inference).
- **Local red lines:**
  - Never put site plugin source under `features/content-filtering/sites/`; bundled plugins live in `github.com/bajor/unpolar-sites` (`ADR-0068`).
  - Keep plugins inert until background confirms site activation; turning a site off reveals dimmed items (`SITE-01`).
  - Compare probabilities against thresholds only in `FilterGate.covers` (`FILTER-01`); never dim a visible item after its timeout.
  - Never add minus/undo controls, OK-sample pools, or TypeScript decision logic in R1.
