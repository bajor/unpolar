# Changelog: shared-contracts

Format: [Component changelogs and versions](../../docs/architecture/11-versioning-architecture.md#component-changelogs-and-versions).

## Unreleased

### Changed
- [shared-contracts-20261230-01] (bundle-x-and-instagram) Regenerate `sites/catalog.json` from pinned `@unpolar/sites` `v1.2.0` (`de21fe6534cf`), recording owner-authorized Instagram `reads: ["post captions", "post comments"]` (`GEN-01`, `SITE-01`, task 045a).

### Added
- [shared-contracts-20261229-02] (bundle-x-and-instagram) Regenerate `sites/catalog.json` from pinned `@unpolar/sites` `v1.1.0` (`5969b996fe26`) bundling `x` (including `twitter.com` -> `x.com` canonical domain alias and `mobile.x.com`/`www.x.com`) and `instagram` (`GEN-01`, `SITE-01`, task 045a).
- [shared-contracts-20261229-01] (page-activation-and-refresh) Add tree-shakable `decodeSiteStateChangedObject` (`src/contentCodec.ts`), shared 5-field revision comparators (`EFFECTIVE_REVISION_KEYS`, `revisionsEqual`, `isOlderRevision` in `src/primitives.ts`), and direct plain-object `CON-01` IPC validators (`src/plainObjectHelpers.ts`) so `background.js` and `content.js` enforce full `CON-01` invariants within `PERF-04` bundle caps (task 042).
- [shared-contracts-20261228-01] (app-site-settings) Add pure strict `SiteCatalogCodec.decode(utf8Bytes:)` in Swift `SharedContracts` rejecting unknown fields and activation-state keys so native app Settings decodes generated site catalogs without duplicating catalog schema rules (`SITE-01`, task 040).
- [shared-contracts-20261227-03] (extension-popup) Add tree-shakable `decodeInboundExtensionMessageObject` (`src/inboundExtensionCodec.ts`) and `decodeControlNativeResponseObject` (`src/controlResponseCodec.ts`) sharing `CON-01` validators so `background.js` stays within its 32 KiB `PERF-04` budget, plus Swift/TypeScript `A3` parity tests decoding popup preference commands (`GetSiteStatus`, `SetSiteFiltering`, `SetFiltering`, `MarkSeen`, task 039).
- [shared-contracts-20261227-02] (site-catalog-generation) Bundle pinned Public Suffix List snapshot (`public_suffix_list.dat`, `a41d764`, MPL-2.0) and `test_psl.txt`, generate empty scope-only `sites/catalog.json` via `tools/repo gen-sites`, and add pure Swift `SiteCatalog` value types and strict TypeScript `decodeSiteCatalogObject` decoder rejecting activation-state or unknown fields (`GEN-01`, `SITE-01`, `FILTER-02`, task 037).
- [shared-contracts-20261227-01] (consent-state-and-record) Add `valid/get_site_status_consent_outdated.json` golden fixture and `@task-032` Swift/TypeScript `CON-01` parity tests proving agreement on `missing`, `current`, and `outdated` consent statuses (`A3`, task 032).
- [shared-contracts-20261224-01] (native-bridge) Add tree-shakable plain-object R1 wire decoders and encoders (`decodeExtensionMessageObject`, `decodeNativeRequestObject`, `decodeNativeResponseObject`, `decodePageStateResponseObject`, `encodeContractMessageObject`) reusing CON-01 contract validation for Safari Web Extension IPC within PERF-04 bundle budgets (task 021).
- [shared-contracts-20261221-01] (r1-message-contracts) Add R1 JS<->Native and JS<->JS message schemas, strict handwritten Swift/TypeScript decoders and canonical encoders, 5-field effective state revisions, fixture-only release limit guard, and shared CON-01 golden fixtures (task 020).
- [shared-contracts-20261220-02] (typescript-workspace) Add pinned `@unpolar/shared-contracts` strict TypeScript package mirroring `ContractSchemaVersion` (`1.0.0`) and explicit `EMPTY_SITE_CATALOG_STATE` with `fast-check` property tests (`PROP_BUDGET=nightly` support) and `eslint-plugin-functional` purity enforcement (task 019).
- [shared-contracts-20261220-01] (swift-targets-and-properties) Add root Swift 6 package target SharedContracts with pure immutable ContractSchemaVersion value type, pinned swift-property-based 2.1.0 property tests with PROP_BUDGET=nightly support, and strict TYPE-01/PURE-01/PROP-01/DEV-01 native validation (task 017).
