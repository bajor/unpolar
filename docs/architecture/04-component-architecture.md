---
type: Architecture View
status: Proposed
---
# 4. Feature ownership and component architecture

**[user requirement, 2026-12-06 UTC]** Reusable redaction mechanisms may stay
public; collection has no free implementation. Collection and training
product implementations live in the closed Premium
package and service in R2 or later. Free modules expose only inert ports for
these capabilities; the detailed rows follow this ownership boundary
([ADR-0058](adr/0058-premium-collection-and-training.md)).


**[design choice]** All feature-specific implementation lives under exactly
one `features/<id>/`, with the technical layers inside that feature. This
section owns which feature is responsible for what. Repository layout, the
`modules.yaml` registry and allowed imports are in
[section 5](05-monorepo.md); purity rules for the domain are in
[section 27](27-functional-core-verification.md).

## Ownership and volatility

| Functionality | Release | Responsibility and state authority | Private adapters and UI |
|---|---|---|---|
| `content-filtering` | R1 extraction, site controls, inference and presentation | Extraction identity, inference requests built from the active filters, the filter gate rule (`FilterGate.covers`) and pure presentation policy, ephemeral bounded probability cache, per-page generations and site activation per page | The shared host for bundled R1 site plugins (`x` and `instagram`, pinned from `github.com/bajor/unpolar-sites` via `github.com/bajor/unpolar-sites`, [section 6](06-plugin-architecture.md), [ADR-0062](adr/0062-r1-bundles-x-and-instagram.md), [ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md)): activation, observation and dim/reveal UI with the covering filter's name; the closed Premium package alone adds the OK-sample pool and minus/undo controls; Safari message adapters; the `InferencePort` it defines and composition fills from `model-management` |
| Site plugins, in `github.com/bajor/unpolar-sites` ([ADR-0038](adr/0038-site-plugins-repository.md), [ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md)) | R1 (`x`, `instagram`); R2+ (imported site documents) | The `SitePlugin` contract; each bundled plugin's identity in its `plugin.json`; in R2+, the site-document format, its validator, conformance fixtures and published site documents | The X and Instagram plugins in R1 ([ADR-0062](adr/0062-r1-bundles-x-and-instagram.md)) (DOM knowledge only: items, bounded text, identity and presentation anchors) and synthetic DOM fixtures; the site-document engine is deferred to R2+ |
| `feedback-collection` (closed Premium package) | Premium, R2+ | Bounded captures, mark/undo causal events, transactional local capture/outbox, [retention policy and expiry](09-data-architecture.md#retention-policy) | Minus/undo and retention UI, process-safe App Group persistence, capture validation |
| `consent` | R1 | The mandatory agreement: document set with versions and SHA-256 digests, the device-local consent record, and the pure `AgreementState` (`missing`, `current` or `outdated`) that the app, the extension and `filter-settings` read; withdrawal ([section 31.5](31-privacy-consent-and-legal-notices.md#315-notices-and-consent-before-first-use)) | Agreement screen, document reader, App Group persistence of the record (never synced, so each device accepts for itself) |
| `filter-settings` | R1 activation, site controls, reveal policy and user filters; R2+ imported site documents | Enable/reveal rules, filtering on/off, a port for the Premium-owned collection choice ([ADR-0058](adr/0058-premium-collection-and-training.md)), per-site on/off and site status ([section 6](06-plugin-architecture.md#choosing-sites)), the user's filters (`DomainFilter` with `QuestionDefinition`s, at most one per `RegistrableDomain`, active flags, the starter library and added suggestions; [ADR-0033](adr/0033-user-filters-with-gates.md), [ADR-0042](adr/0042-site-filters-with-answer-choices.md), [ADR-0045](adr/0045-one-filter-per-domain.md)), immutable revision transitions, and in R2+ imported site documents and validation ([ADR-0035](adr/0035-imported-site-plugins.md), [ADR-0055](adr/0055-inference-only-until-dss-2027.md)) | Settings UI and filter editor with "Try it" in the app (defining `FilterPreviewPort`, wired from `content-filtering` in `platform-apple`); site switches in the extension popup; preference persistence port; in R2+ the import screen with paste box and preview |
| `model-management` | R1 | Selected starting model per platform, signer trust and key enrollment, staged activation and device-local rollback generation, through the pinned `DecisionKit` for validation, preparation and inference ([ADR-0037](adr/0037-inference-repository.md)); the containing app validates and writes only the 5-field `PreparationStamp` in the App Group once while the extension maps GGUF weights read-only directly from `UnpolarBundledModel.framework` with zero weight copy ([section 30](30-inference-placement.md)) | Model selector, archive reader, preparation orchestration in the containing app, the adapter that provides `InferencePort` over DecisionKit's `DecisionEngine`, artifact source |
| Decision engine, in `github.com/bajor/unpolar-inference` ([ADR-0037](adr/0037-inference-repository.md)) | R1 | The decision contract and the `DecisionEngine` interface; `BasalRuntime` with the format-2 rules as pure functions (rendering, neutralization, language, calibration, answers); `ArtifactValidation`, the release schema and the register of basal bases; the preparation stamp; the model import contract with the profile caps, envelopes and engine ledger | The llama.cpp adapter and its pinned builds (Metal on the Mac, Metal-free on iPhone and iPad, and the Mac CPU reference), `ModelPreparation`, the `decisions` command (`serve` for DEC-01, `check`), the device harness `bench/` |
| `device-sync` (closed Premium package) | Premium, R2+ | Account-partitioned synchronization of Premium collection records, change state and cloud receipts | CloudKit and the Premium collection sync setting |
| `training-export` (closed Premium package) | Premium, R2+ | Export snapshots from the sync boundary `device-sync` reports, the export preview and consent-bound delivery | File/HTTPS sink, export UI, credential access |
| `local-training`, in `github.com/bajor/unpolar-training` ([ADR-0036](adr/0036-separate-training-repository.md)) | R2+ implementation dependency for Premium training; R1 trim belongs to inference | Deduplication, clustering, matching clusters to the user's filters and suggestions by basal decisions, training of the Mac model only with `basal-finetune`, `basal-fuse-adapter`, `basal-export-gguf` and `basal-calibrate`, derivation of the iOS model by vocabulary trim or distillation ([section 8.10](08-ml-architecture.md#810-one-training-derived-ios-model)), measurement of every trained model against its original and its comparison with the user's earlier releases ([section 8.9](08-ml-architecture.md#89-measurement-against-the-original)), reuse of the inference repository's device checks, built from the tag its lock pins, and release packaging | Local CLI, the basal engine pinned by tag, GGUF trim and export, file ingest and artifact production |

The authority column identifies the single owner of each persistent entity or
runtime state machine. It does not permit mutable domain objects. State is data;
transitions are pure. The narrow effect shell serializes accepted transitions,
persists them and executes declared effects. The app and extension must coordinate
one transactional store, not keep unsynchronized mutable singleton copies.

Genuinely reusable mechanisms such as bounded decoding, content digests and wire
protocol primitives may live in `shared/<module>`. The model runtime is not one
of them: `shared/*` may be imported by any `Domain`, so effectful code such as
llama.cpp stays inside the inference repository's engine, which only
`model-management`'s adapters call, and it reaches other features only through
ports that composition fills
([section 30.2](30-inference-placement.md#302-shared-design),
[section 5.6](05-monorepo.md#56-allowed-dependencies)). Each needs an explicit owner,
consumer list and permitted dependency edges. A file is not shared merely because
an agent wants to place feature logic outside its root.

## Dependency direction

Dependencies point inward: platform composition to a feature's `Composition`,
adapters and UI to application orchestration, application to pure domain
transitions, and the domain to immutable shared primitives. The allowed
imports, their diagram and the one cross-feature exception (the `Domain` of a
feature named in `depends_on`) are defined once in
[section 5.6](05-monorepo.md#56-allowed-dependencies).

A consuming feature defines the port it needs, and composition supplies a
conforming provider. Message schemas used by more than one language live in
`shared/contracts` with golden fixtures that every consumer must round-trip
(CON-01). A public barrel that re-exports private implementation is not a
contract boundary.

## Mechanical colocation enforcement

1. `modules.yaml` maps each module ID to exactly one canonical path (OWN-01).
   It covers source, tests, resources, fixtures, migrations and build inputs.
   Symlink escapes, case-folding aliases and duplicate roots fail.
2. Swift target source membership and access control isolate feature modules.
   `@testable` access is limited to that feature's tests. Tests cannot reach sibling
   internals. Domain modules do not link effectful platform frameworks.
3. TypeScript project references and package export maps expose only contracts.
   Compiler-resolved AST analysis includes aliases, re-exports, type-only edges,
   static and dynamic imports. Computed module loading is forbidden in the core.
4. Python package analysis resolves imports and re-exports; frozen types alone
   do not prove purity. Restrict reflection, `exec`, `eval`, monkeypatching and
   computed imports in verified core modules. Unknown resolution blocks the gate.
5. Analyze resolved build graphs, generated bindings and packaged outputs as well
   as source imports. Reject cycles and source falsely labeled vendor/generated.
6. Generate platform registration from the registry. Compare expected features,
   registered targets and actual packaged capabilities, including deleted files.

A parser that cannot resolve an edge reports an unsupported boundary, not success.
Compiler and AST checks are defense in depth; they are not a general proof of
referential transparency for unrestricted Swift, TypeScript or Python.

**Acceptance:** moving a helper into an unowned shared directory, importing through
an alias, adding a hidden target, registering a nonexistent feature, or leaking
training dependencies into the signed app must fail OWN-01 or DEP-01.
Concrete commands and evidence are in [section 20](20-enforcement.md).
