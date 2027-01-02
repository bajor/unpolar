# Changelog: content-filtering

Format: [Component changelogs and versions](../../docs/architecture/11-versioning-architecture.md#component-changelogs-and-versions).

## Unreleased

### Fixed
- [content-filtering-20270101-01] (x-instagram-lifecycle-isolation) Harden `boundedObserver.ts`, `snapshot.ts`, and `Composition/index.ts` for pre-inference X/Instagram lifecycle isolation: bind `siteId` onto `ObservedItemSnapshot`, suppress `ItemBatch` dispatch while hidden or blurred (`setForeground`/`isForeground`) with live `updateActivationToken`, detect SPA route URL changes and mid-snapshot identity/revision drift cleanly, and add `@task-050` Vitest coverage in `ts/test/lifecycleIsolation050.test.ts` (`B1`, `B2`, `B6`, `A2`, `A3`, task 050).
- [content-filtering-20261230-01] (bundle-x-and-instagram) Bump `@unpolar/sites` to `v1.2.0` (`de21fe6534cf`) supporting live X XDS DOM and live Instagram Home/permalink/expanded comment DOM, and verify independent nested post and comment `dimTarget` tracking in `boundedObservation.test.ts` (task 045a).

### Added
- [content-filtering-20261230-03] (primitive-imported-sites) Bump `@unpolar/sites` to immutable GitHub Release `v2.1.0` and add `ts/src/Adapters/siteDocumentHost.ts` (`createSiteDocumentPluginFromJson`, `createValidatedHostPublicSuffixResolver`) as the sole `DEP-01` import of `@unpolar/sites/site-document-engine` re-exported through `Composition/index.ts` (`SITE-02`, ADR-0098, task 082a).
- [content-filtering-20261230-02] (advanced-settings-and-tuning-stats) Respect `DecisionWaitSettingsDTO` v2 `windowItems: 0..20`, `lookaheadItems: 0..10 <= windowItems`, and `maxVisibleItems: 1..16` bounds in `ts/src/Domain/observationBounds.ts` (task 040a).
- [content-filtering-20261229-02] (bundle-x-and-instagram) Bump `@unpolar/sites` to `v1.1.0` and report healthy/idle (`ok`, never `Degraded`) in `boundedObserver.ts` when `matchesPage` returns `Idle` (out-of-scope Instagram Explore/Profile grids and login walls), keeping `EmptyText` skipped without `Degraded` and genuine breakage reported as `Degraded(extractionBroken)` (ADR-0064 decision 13, task 045a).
- [content-filtering-20261229-01] (bounded-browser-observation) Add TypeScript bounded DOM/viewport observation feature module (`ts/src/Domain/{observationBounds,sha256,snapshot,outboundWindow}.ts`, `ts/src/Adapters/{domTypes,boundedObserver}.ts`, `ts/src/Composition/index.ts`) tracking all mounted containers in a `WeakMap` with synchronous dim-strip and `unobserve` + re-`observe` on in-place DOM recycling, byte-bounded immutable snapshots (`item_text_byte_cap = 2,400 B`), early `native_batch.max_bytes` (`32,768 B`) `ItemBatch` splitting, clean observer/snapshot teardown, and `@task-044` Vitest suite (`ts/test/boundedObservation.test.ts`) verifying `B1`–`B6` and `A1`–`A3` (task 044).
