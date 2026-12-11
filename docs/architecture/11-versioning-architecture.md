---
type: Architecture View
status: Proposed
---
# 11. Versions, immutable state and recovery

**[design choice]** Domain values are immutable. Pure transition functions describe
new state and declared effects; adapters commit those transitions transactionally.
Persist causal operations and bounded snapshots only where offline replay,
synchronization or recovery requires them. Do not build a general event-sourcing
framework or use Git/Entire as an application data store.

| Subject | Version/identity | Recovery and compatibility |
|---|---|---|
| Feedback | Immutable operation ID/digest plus observed causal heads | Duplicate delivery is idempotent; undo is explicit; missing predecessor remains pending; conflicts are explicit |
| Settings and filters | Device-local immutable revision; each filter keeps a stable `FilterId` and per-question digests ([ADR-0063](adr/0063-icloud-syncs-only-collected-data.md)) | Pure validation and atomic file replacement per device; never synced or merged; a changed question makes its cached probabilities stale |
| Dataset | Exact snapshot membership/digests and projection revision | Reproduce the same input independently; new/unsynced events do not mutate an in-flight snapshot |
| Model tuple | Weights (stock or fused), tokenizer, chat template, calibration file, runtime/quantization, profile and purpose digests and the basal lineage (base and any fused adapter); derived artifacts add the parent primary digest | Validate as one tuple; preserve previous valid tuple; compatibility rechecked on rollback |
| Activation | Device-local monotonically advancing generation | Compare-and-swap and crash journal; remote metadata never silently selects active weights |
| Contract | Schema + semantic version + golden fixtures per released app version | Tested mixed-version support; additive expand/migrate/remove, because devices update at different times |
| Shared skills and pipelines | Exact source Git SHA + approved release/payload digests | Reviewable update; no floating branch; local drift or independent edit fails |
| Pinned repositories | The live architecture commit in the product's `architecture.lock.json` (`ADR-0067`); the DecisionKit tag and revision in the product's `Package.resolved`; the inference tag, contract `VERSION` and tree hashes in the training repository's `model-import.lock.json`; the product commit in its `product.lock.json` | A pin moves only in its own reviewed change; an untagged revision or a hash mismatch fails MODEL-08; a moved product pin reruns the pinned checks on the bundled defaults ([ADR-0037](adr/0037-inference-repository.md)) |
| Verification result | GitHub Actions run of the exact head commit | A new commit needs a new run; an older green run never carries over |

## Required pure-state properties

1. Replay of the same valid operation set yields the same effective state.
2. Duplicate and reordered delivery converges, including revoke-before-mark.
3. Clock skew cannot change conflict authority or train on a revoked mark.
4. An acknowledged durable transaction survives process restart.
5. Account/erasure generation changes cannot resurrect or reassign old content.
6. Only validated compatible artifact tuples become active; interruption leaves
   one valid active generation or an explicit unavailable state.
7. A stale effect cannot execute after consent or state-generation changes.

[Property and mutation verification](27-functional-core-verification.md) must test
these properties against the actual transition implementation. Formal models in
[section 23](23-feature-maps-and-formal-verification.md) record assumptions and
bounded scope; a diagram alone does not verify convergence or crash behavior.

## Migration protocol

1. The owner specifies supported old/new versions and approved behavior requirements.
2. Add a compatible producer/consumer representation and migration fixtures.
3. Test mixed-version payloads and failure semantics using released bindings.
4. Publish immutable artifacts before external consumers adopt them.
5. Observe supported consumers, then remove old behavior in a later reviewed major
   release. Persisted-data migrations must support recovery from interruption.

Erasure deliberately overrides payload immutability under a separately specified
retention protocol. Keep a minimal tombstone that prevents replay resurrection;
do not retain sensitive text solely to make an append-only claim true.

**Acceptance:** each versioned state has one owner, deterministic migration/recovery
fixtures and a failing seeded defect. A monorepo PR is atomic in source, not in
deployment; persisted data must stay readable by every supported app version.

## Component changelogs and versions

1. Every active module in `modules.yaml` except `docs` modules (`docs`,
   `website`, `performance`) keeps a `CHANGELOG.md` in its module root (`P07`).
2. Each `CHANGELOG.md` starts with an `## Unreleased` section grouping entries
   under `### Added`, `### Changed`, `### Fixed`, or `### Removed`. Each entry
   carries a unique entry ID (`<module>-<YYYYMMDD>-<seq>`) and the capability ID
   it implements or modifies; released sections below `Unreleased` are immutable.
3. Under `P08` (`BDD-01`), every new `Unreleased` entry links to at least one
   passing native behavioral test (`@Test`, Vitest, `pytest`, or XCUITest)
   carrying both the entry ID and `@task-<ID>` (plus active `REQ-*` tags).
   Internal refactors without behavior change use a documented
   no-behavior-change declaration instead of inventing a capability entry.
4. Component release versions (`P16`) follow Semantic Versioning (`MAJOR.MINOR.PATCH`)
   derived from the module's `Unreleased` sections when cutting a release
   manifest: breaking contract changes bump `MAJOR`, `Added` entries bump
   `MINOR`, and `Changed`/`Fixed`/`Removed` compatibility updates bump `PATCH`.
