#if DEBUG
    import ConsentComposition
    import FilterSettingsComposition
    import Foundation
    import SharedContracts

    /// Test-only pre-inference `020a` native bridge/status stub (`045a` Deliver 3, `045a-bdd` B3/B4).
    /// Drives the real `ConsentAuthority`, `PreferencesStateAuthority`, and `SiteStatusEvaluator`
    /// against the isolated App Group `Sensitive/` directory while injecting fixture
    /// `ModelReadiness = .ready` and `hasActiveFilter = true` so pre-inference bundled-plugin health
    /// (`On` vs `Degraded` vs `NeedsSafariAccess` vs `Off`) is verified end to end.
    /// Strictly compiled out of Release builds under `SITE-01`/`REL-01` (`#if DEBUG` only).
    public enum PreInferenceFixtureBridgeStub {
        private static let markerFileName = "pre-inference-045a.flag"

        private static func markerURL(appGroupOverride: URL? = nil) -> URL? {
            LifecycleCanaryStore.directoryURL(appGroupOverride: appGroupOverride)?
                .appendingPathComponent(markerFileName)
        }

        /// Arms the Debug-only pre-inference `020a` bridge stub inside the isolated App Group directory.
        public static func enableInAppGroup(appGroupOverride: URL? = nil) throws {
            guard let dir = LifecycleCanaryStore.directoryURL(appGroupOverride: appGroupOverride),
                let marker = markerURL(appGroupOverride: appGroupOverride)
            else {
                throw AppGroupResolutionFailure.containerNotProvisioned
            }
            try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
            try Data("ready\n".utf8).write(to: marker, options: .atomic)
        }

        /// Disarms and deletes the Debug-only pre-inference `020a` bridge marker.
        public static func disableInAppGroup(appGroupOverride: URL? = nil) {
            if let marker = markerURL(appGroupOverride: appGroupOverride) {
                try? FileManager.default.removeItem(at: marker)
            }
        }

        /// Returns whether the Debug-only pre-inference `020a` bridge stub is currently armed.
        public static func isEnabledInAppGroup(appGroupOverride: URL? = nil) -> Bool {
            guard let marker = markerURL(appGroupOverride: appGroupOverride) else { return false }
            return FileManager.default.fileExists(atPath: marker.path)
        }

        /// Applies Debug-only launch arguments (`--unpolar-045a-arm-stub`, `--unpolar-045a-disarm-stub`)
        /// so isolated `020a` Safari XCUITests can arm and disarm the pre-inference bridge cleanly.
        public static func applyLaunchArguments(
            _ arguments: [String] = ProcessInfo.processInfo.arguments,
            appGroupOverride: URL? = nil
        ) {
            if arguments.contains("--unpolar-045a-disarm-stub") {
                disableInAppGroup(appGroupOverride: appGroupOverride)
            } else if arguments.contains("--unpolar-045a-arm-stub") {
                try? enableInAppGroup(appGroupOverride: appGroupOverride)
            }
        }

        /// Seeds a synthetic active filter for each unique canonical domain in `catalog` when
        /// no `FilterRevision` exists yet in `stores`.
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

        /// Builds a real `SiteStatusNativeBridgeEffectSink` with fixture `ModelReadiness = .ready`,
        /// accepted consent, and synthetic active filters (`#if DEBUG`).
        public static func makeEffectSink(
            currentDocuments: ConsentStoreComposition.DocumentSet,
            catalog: SiteCatalog,
            appGroupOverride: URL? = nil
        ) throws -> SiteStatusNativeBridgeEffectSink {
            let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: appGroupOverride)
            let consentAuthority = stores.consentAuthority(currentDocuments: currentDocuments)
            let auth = consentAuthority.currentAuthorization()
            if case .denied(let denial) = auth, denial.consentRevision == 0 {
                _ = try consentAuthority.accept(
                    recordedAtUtc: "2026-12-29T12:00:00Z",
                    appVersion: "0.1.0"
                ).get()
            }
            _ = try seedSyntheticActiveFiltersIfNeeded(in: stores, catalog: catalog)
            return SiteStatusNativeBridgeEffectSink(
                consentAuthority: consentAuthority,
                preferencesAuthority: stores.preferencesAuthority(catalog: catalog),
                modelReadinessProvider: { .ready },
                modelGenerationProvider: { 1 }
            )
        }

        /// Routes non-023 Debug requests: preserves `fixture-loopback` probes on the synthetic sink,
        /// routes armed `045a` fixture requests through `PreInferenceFixtureBridgeStub`, and otherwise
        /// delegates to the live consent/preferences sink.
        public static func routeNonCanaryRequest(
            _ request: NativeRequest,
            catalog: SiteCatalog,
            appGroupOverride: URL?,
            profileIdentifier: UUID?,
            liveSink: SiteStatusNativeBridgeEffectSink
        ) -> NativeBridgeOutcome {
            if isFixtureLoopbackProbe(request) {
                return SyntheticNativeBridgeEffectSink().execute(
                    request, profileIdentifier: profileIdentifier)
            }
            if let armed = executeIfArmed(
                request,
                catalog: catalog,
                appGroupOverride: appGroupOverride,
                profileIdentifier: profileIdentifier
            ) {
                return armed
            }
            return liveSink.execute(request, profileIdentifier: profileIdentifier)
        }

        /// Executes `request` via the Debug-only pre-inference stub when armed in the App Group,
        /// returning `nil` otherwise so `LifecycleCanaryNativeBridgeEffectSink` continues normal routing.
        public static func executeIfArmed(
            _ request: NativeRequest,
            catalog: SiteCatalog,
            appGroupOverride: URL?,
            profileIdentifier: UUID?
        ) -> NativeBridgeOutcome? {
            guard isEnabledInAppGroup(appGroupOverride: appGroupOverride),
                let sink = try? makeEffectSink(
                    currentDocuments: UnpolarAppComposition.defaultR1AgreementDocuments(),
                    catalog: catalog,
                    appGroupOverride: appGroupOverride
                )
            else { return nil }
            return sink.execute(request, profileIdentifier: profileIdentifier)
        }

        /// Returns whether a Debug request is an isolated `020a`/`026a` `fixture-loopback` bridge probe.
        public static func isFixtureLoopbackProbe(_ request: NativeRequest) -> Bool {
            guard case .getSiteStatus(let statusReq) = request else { return false }
            return statusReq.safariAccess.contains { $0.siteId.rawValue == "fixture-loopback" }
        }

        /// Builds a real `NativeBridgeHandler` wired to `SiteStatusNativeBridgeEffectSink` with
        /// fixture `ModelReadiness = .ready`, accepted consent, and synthetic active filters (`#if DEBUG`).
        public static func makeBridgeHandler(
            currentDocuments: ConsentStoreComposition.DocumentSet,
            catalog: SiteCatalog,
            appGroupOverride: URL? = nil
        ) throws -> NativeBridgeHandler {
            let sink = try makeEffectSink(
                currentDocuments: currentDocuments,
                catalog: catalog,
                appGroupOverride: appGroupOverride
            )
            return NativeBridgeHandler(effectSink: sink, originPolicy: .safariNativeExtensionBoundary)
        }
    }
#endif
