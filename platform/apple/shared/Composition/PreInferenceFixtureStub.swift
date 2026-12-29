#if DEBUG
    import ConsentComposition
    import FilterSettingsComposition
    import Foundation
    import SharedContracts

    /// Test-only pre-inference `020a` fixture configuration for task `045a` (before tasks `072a`/`073`
    /// ship real `ModelPreparation` and user filters). Strictly compiled out of Release builds under
    /// `SITE-01`/`REL-01` (`#if DEBUG` only).
    public struct PreInferenceFixtureStubConfiguration: Equatable, Sendable {
        public let modelReadiness: ModelReadiness
        public let hasActiveFilter: Bool
        public let modelGeneration: Int64

        public init(
            modelReadiness: ModelReadiness = .ready,
            hasActiveFilter: Bool = true,
            modelGeneration: Int64 = 1
        ) {
            self.modelReadiness = modelReadiness
            self.hasActiveFilter = hasActiveFilter
            self.modelGeneration = modelGeneration
        }
    }

    /// Test-only pre-inference `020a` native bridge/status stub (`045a` Deliver 3, `045a-bdd` B3/B4).
    /// Drives the real `ConsentAuthority`, `PreferencesStateAuthority`, and `SiteStatusEvaluator`
    /// against the isolated App Group `Sensitive/` directory while injecting fixture
    /// `ModelReadiness = .ready` and `hasActiveFilter = true` so pre-inference bundled-plugin health
    /// (`On` vs `Degraded` vs `NeedsSafariAccess` vs `Off`) is verified end to end.
    public enum PreInferenceFixtureBridgeStub {
        /// Seeds a synthetic active filter for each unique canonical domain in `catalog` when
        /// `hasActiveFilter == true` and no `FilterRevision` exists yet in `stores`.
        @discardableResult
        public static func seedSyntheticActiveFiltersIfNeeded(
            in stores: UnpolarR1Stores,
            catalog: SiteCatalog
        ) throws -> FilterSettingsStoreComposition.FilterRecord? {
            let existing = try stores.filterSettings.filterRevision.read().get()
            if case .present(let record) = existing {
                return record
            }
            var uniqueDomains: [RegistrableDomain] = []
            var seen: Set<RegistrableDomain> = []
            for site in catalog.sites {
                for match in site.matches where seen.insert(match.canonicalDomain).inserted {
                    uniqueDomains.append(match.canonicalDomain)
                }
            }
            let filters: [FilterSettingsStoreComposition.DomainFilter] = try uniqueDomains.enumerated()
                .map { idx, domain in
                    try FilterSettingsStoreComposition.DomainFilter(
                        filterId: try FilterId("flt-fixture-\(idx + 1)"),
                        domain: domain,
                        active: true,
                        questionIds: [try QuestionId("q-fixture-\(idx + 1)")]
                    )
                }
            let record = try FilterSettingsStoreComposition.FilterRecord(
                filterRevision: 1,
                filters: filters
            )
            return try stores.filterSettings.filterRevision.write(
                record,
                expectedRevision: 0,
                role: FilterSettingsStoreComposition.containingAppRole
            ).get()
        }

        /// Builds a real `NativeBridgeHandler` wired to `SiteStatusNativeBridgeEffectSink` with
        /// injected pre-inference `ModelReadiness` and optional synthetic active filters (`#if DEBUG`).
        public static func makeBridgeHandler(
            currentDocuments: ConsentStoreComposition.DocumentSet,
            catalog: SiteCatalog,
            configuration: PreInferenceFixtureStubConfiguration = PreInferenceFixtureStubConfiguration(),
            acceptConsentIfMissing: Bool = false,
            appGroupOverride: URL? = nil,
            arguments: [String] = ProcessInfo.processInfo.arguments
        ) throws -> NativeBridgeHandler {
            let stores = UnpolarAppComposition.makeR1Stores(
                appGroupOverride: appGroupOverride,
                arguments: arguments
            )
            let consentAuthority = stores.consentAuthority(currentDocuments: currentDocuments)
            if acceptConsentIfMissing, case .denied = consentAuthority.currentAuthorization() {
                _ = try consentAuthority.accept(
                    recordedAtUtc: "2026-12-29T12:00:00Z",
                    appVersion: "0.1.0"
                ).get()
            }
            if configuration.hasActiveFilter {
                _ = try seedSyntheticActiveFiltersIfNeeded(in: stores, catalog: catalog)
            }
            let readiness = configuration.modelReadiness
            let modelGen = configuration.modelGeneration
            let sink = SiteStatusNativeBridgeEffectSink(
                consentAuthority: consentAuthority,
                preferencesAuthority: stores.preferencesAuthority(catalog: catalog),
                modelReadinessProvider: { readiness },
                modelGenerationProvider: { modelGen }
            )
            return NativeBridgeHandler(effectSink: sink, originPolicy: .safariNativeExtensionBoundary)
        }
    }
#endif
