# Changelog: content-filtering

Format: [Component changelogs and versions](../../docs/architecture/11-versioning-architecture.md#component-changelogs-and-versions).

## Unreleased

### Added
- [content-filtering-20261229-01] (bounded-browser-observation) Add TypeScript bounded DOM/viewport observation feature module (`ts/src/Domain/{observationBounds,sha256,snapshot,outboundWindow}.ts`, `ts/src/Adapters/{domTypes,boundedObserver}.ts`, `ts/src/Composition/index.ts`) tracking all mounted containers in a `WeakMap` with synchronous dim-strip and `unobserve` + re-`observe` on in-place DOM recycling, byte-bounded immutable snapshots (`item_text_byte_cap = 2,400 B`), early `native_batch.max_bytes` (`32,768 B`) `ItemBatch` splitting, clean observer/snapshot teardown, and `@task-044` Vitest suite (`ts/test/boundedObservation.test.ts`) verifying `B1`–`B6` and `A1`–`A3` (task 044).
