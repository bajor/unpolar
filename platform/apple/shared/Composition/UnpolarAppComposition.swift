import ConsentComposition
import FilterSettingsComposition
import Foundation
import ModelManagementComposition
import SharedContracts

/// Feature-owned R1 stores and protected App Group boundary assembled at `platform-apple`
/// composition (`030`, `031`, `DEP-01`).
public struct UnpolarR1Stores: Sendable {
    public let appGroup: AppGroupStore
    public let consent: ConsentStoreComposition.Store
    public let filterSettings: FilterSettingsStoreComposition.Stores
    public let preparationStamp: ModelManagementStoreComposition.Store

    public init(
        appGroupOverride: URL? = nil,
        arguments: [String] = ProcessInfo.processInfo.arguments,
        psl: FilterSettingsStoreComposition.PSL? = nil
    ) {
        let resolveRoot: @Sendable () -> AppGroupResolution = {
            AppGroupContainerResolver.resolve(
                overrideDirectory: appGroupOverride,
                arguments: arguments
            )
        }
        let resolvedPSL = psl ?? UnpolarAppComposition.loadBundledPublicSuffixList()
        self.appGroup = AppGroupStore(resolutionProvider: resolveRoot)
        self.consent = ConsentStoreComposition.makeStore {
            Self.mapResolution(
                resolveRoot(), available: { .available($0) }, unavailable: { .unavailable(reason: $0) })
        }
        self.filterSettings = FilterSettingsStoreComposition.makeStores(
            locationProvider: {
                Self.mapResolution(
                    resolveRoot(), available: { .available($0) }, unavailable: { .unavailable(reason: $0) })
            },
            psl: resolvedPSL
        )
        self.preparationStamp = ModelManagementStoreComposition.makePreparationStampStore {
            Self.mapResolution(
                resolveRoot(), available: { .available($0) }, unavailable: { .unavailable(reason: $0) })
        }
    }

    public func consentAuthority(
        currentDocuments: ConsentStoreComposition.DocumentSet
    ) -> ConsentStoreComposition.Authority {
        ConsentStoreComposition.Authority(
            store: consent,
            currentDocuments: currentDocuments
        )
    }

    public func preferencesAuthority(
        catalog: SiteCatalog
    ) -> FilterSettingsStoreComposition.StateAuthority {
        filterSettings.preferencesAuthority(catalog: catalog)
    }

    private static func mapResolution<Location>(
        _ resolution: AppGroupResolution,
        available: (URL) -> Location,
        unavailable: (String) -> Location
    ) -> Location {
        switch resolution {
        case .available(let url): return available(url)
        case .unavailable(let failure): return unavailable(String(describing: failure))
        }
    }
}

/// Runtime launch state assembled by shared Apple composition for task 018/022 skeletons.
/// Performs zero App Group writes, zero network calls, and zero account/purchase prompts.
public struct UnpolarAppSnapshot: Equatable, Sendable {
    public let appGroupStatus: AppGroupResolution
    public let consentStatus: ConsentStatus
    public let contractSchemaVersion = ContractSchemaVersion.current

    public init(appGroupStatus: AppGroupResolution, consentStatus: ConsentStatus) {
        self.appGroupStatus = appGroupStatus
        self.consentStatus = consentStatus
    }
}

/// Shared Apple composition entry point for inert R1 skeleton wiring.
public enum UnpolarAppComposition {
    public typealias ConsentDocument = ConsentStoreComposition.Document
    public typealias ConsentDocumentSet = ConsentStoreComposition.DocumentSet
    public typealias ConsentStoreSchema = ConsentStoreComposition.Schema
    public typealias Digest = SHA256Digest
    public typealias Catalog = SiteCatalog
    public typealias CatalogCodec = SiteCatalogCodec
    public typealias CatalogEntry = SiteCatalogEntry
    public typealias CatalogMatch = SiteCatalogMatch
    public typealias SiteIdentifier = SiteId
    public typealias Domain = RegistrableDomain
    public typealias FilterIdentifier = FilterId
    public typealias QuestionIdentifier = QuestionId
    public typealias Readiness = ModelReadiness
    public typealias FilterRecord = FilterSettingsStoreComposition.FilterRecord
    public typealias DomainFilter = FilterSettingsStoreComposition.DomainFilter
    public typealias FilterStoreSchema = FilterSettingsStoreComposition.Schema
    public typealias TuningHint = FilterSettingsStoreComposition.TuningHint

    public static func makeInertSnapshot(
        appGroupOverride: URL? = nil,
        arguments: [String] = ProcessInfo.processInfo.arguments
    ) -> UnpolarAppSnapshot {
        let resolution = AppGroupContainerResolver.resolve(
            overrideDirectory: appGroupOverride,
            arguments: arguments
        )
        return UnpolarAppSnapshot(appGroupStatus: resolution, consentStatus: .missing)
    }

    public static func makeR1Stores(
        appGroupOverride: URL? = nil,
        arguments: [String] = ProcessInfo.processInfo.arguments,
        psl: FilterSettingsStoreComposition.PSL? = nil
    ) -> UnpolarR1Stores {
        UnpolarR1Stores(appGroupOverride: appGroupOverride, arguments: arguments, psl: psl)
    }

    public static func makeConsentAuthority(
        currentDocuments: ConsentStoreComposition.DocumentSet,
        appGroupOverride: URL? = nil,
        arguments: [String] = ProcessInfo.processInfo.arguments
    ) -> ConsentStoreComposition.Authority {
        makeR1Stores(appGroupOverride: appGroupOverride, arguments: arguments)
            .consentAuthority(currentDocuments: currentDocuments)
    }

    public static func makePreferencesAuthority(
        catalog: SiteCatalog,
        appGroupOverride: URL? = nil,
        arguments: [String] = ProcessInfo.processInfo.arguments
    ) -> FilterSettingsStoreComposition.StateAuthority {
        makeR1Stores(appGroupOverride: appGroupOverride, arguments: arguments)
            .preferencesAuthority(catalog: catalog)
    }

    public static func loadBundledPublicSuffixList(
        bundle: Bundle = .main
    ) -> FilterSettingsStoreComposition.PSL? {
        let candidates: [URL] = ([bundle] + Bundle.allBundles).compactMap { candidateBundle in
            candidateBundle.url(forResource: "public_suffix_list", withExtension: "dat")
        }
        for url in candidates {
            guard let text = try? String(contentsOf: url, encoding: .utf8) else { continue }
            return FilterSettingsStoreComposition.PSL(pslText: text)
        }
        return nil
    }

    public static func loadAIInstructionURLs(bundle: Bundle = .main) -> [String: String] {
        let candidates: [URL] = ([bundle] + Bundle.allBundles).compactMap { candidateBundle in
            candidateBundle.url(forResource: "urls", withExtension: "json")
        }
        for url in candidates {
            guard let data = try? Data(contentsOf: url),
                let object = try? JSONSerialization.jsonObject(with: data, options: []) as? [String: Any],
                let entries = object["entries"] as? [[String: Any]]
            else { continue }
            var urlsById: [String: String] = [:]
            for entry in entries {
                if let entryId = entry["id"] as? String, let entryURL = entry["url"] as? String {
                    urlsById[entryId] = entryURL
                }
            }
            if !urlsById.isEmpty {
                return urlsById
            }
        }
        return ["sites_repo_root": "https://github.com/bajor/unpolar-sites"]
    }

    public static func loadBundledSiteCatalog(bundle: Bundle = .main) -> SiteCatalog {
        let candidates: [URL] = [
            bundle.url(forResource: "catalog", withExtension: "json"),
            bundle.bundleURL
                .deletingLastPathComponent()
                .deletingLastPathComponent()
                .appendingPathComponent("catalog.json"),
            bundle.bundleURL
                .deletingLastPathComponent()
                .deletingLastPathComponent()
                .appendingPathComponent("Resources/catalog.json"),
        ].compactMap(\.self)
        for url in candidates {
            guard let data = try? Data(contentsOf: url),
                let decoded = try? SiteCatalogCodec.decode(utf8Bytes: Array(data))
            else { continue }
            return decoded
        }
        return .empty
    }

    // ponytail: Replace the placeholder document digest when task 041 ships the canonical R1 agreement bundle.
    public static func defaultR1AgreementDocuments() -> ConsentStoreComposition.DocumentSet {
        do {
            return try ConsentStoreComposition.DocumentSet(
                agreementVersion: "r1-2026-12",
                documents: [
                    try ConsentStoreComposition.Document(
                        documentId: "privacy",
                        version: "1.0",
                        sha256: try SHA256Digest(String(repeating: "0", count: 64))
                    )
                ]
            )
        } catch {
            preconditionFailure("Default R1 agreement document placeholder must always construct.")
        }
    }

    public static func makeLiveExtensionEffectSink(
        bundle: Bundle = .main,
        currentDocuments: ConsentStoreComposition.DocumentSet? = nil,
        catalog: SiteCatalog? = nil,
        appGroupOverride: URL? = nil,
        arguments: [String] = ProcessInfo.processInfo.arguments
    ) -> SiteStatusNativeBridgeEffectSink {
        let stores = makeR1Stores(appGroupOverride: appGroupOverride, arguments: arguments)
        let resolvedDocs = currentDocuments ?? defaultR1AgreementDocuments()
        let resolvedCatalog = catalog ?? loadBundledSiteCatalog(bundle: bundle)
        return SiteStatusNativeBridgeEffectSink(
            consentAuthority: stores.consentAuthority(currentDocuments: resolvedDocs),
            preferencesAuthority: stores.preferencesAuthority(catalog: resolvedCatalog),
            modelReadinessProvider: { .needsPreparation },
            modelGenerationProvider: { 0 }
        )
    }

    public static func makeLiveExtensionBridgeHandler(
        bundle: Bundle = .main,
        currentDocuments: ConsentStoreComposition.DocumentSet? = nil,
        catalog: SiteCatalog? = nil,
        appGroupOverride: URL? = nil,
        arguments: [String] = ProcessInfo.processInfo.arguments
    ) -> NativeBridgeHandler {
        let sink = makeLiveExtensionEffectSink(
            bundle: bundle,
            currentDocuments: currentDocuments,
            catalog: catalog,
            appGroupOverride: appGroupOverride,
            arguments: arguments
        )
        return NativeBridgeHandler(effectSink: sink, originPolicy: .safariNativeExtensionBoundary)
    }

    public static func makeSiteStatusBridgeHandler(
        currentDocuments: ConsentStoreComposition.DocumentSet,
        catalog: SiteCatalog,
        modelReadinessProvider: @escaping @Sendable () -> ModelReadiness = { .needsPreparation },
        modelGenerationProvider: @escaping @Sendable () -> Int64 = { 0 },
        appGroupOverride: URL? = nil,
        arguments: [String] = ProcessInfo.processInfo.arguments
    ) -> NativeBridgeHandler {
        let stores = makeR1Stores(appGroupOverride: appGroupOverride, arguments: arguments)
        let sink = SiteStatusNativeBridgeEffectSink(
            consentAuthority: stores.consentAuthority(currentDocuments: currentDocuments),
            preferencesAuthority: stores.preferencesAuthority(catalog: catalog),
            modelReadinessProvider: modelReadinessProvider,
            modelGenerationProvider: modelGenerationProvider
        )
        return NativeBridgeHandler(effectSink: sink, originPolicy: .safariNativeExtensionBoundary)
    }

    public static func inertExtensionReplyPayload() -> [String: String] {
        [
            "status": "inert",
            "filtering": "off",
            "contractSchemaVersion": ContractSchemaVersion.current.canonicalString,
        ]
    }
}
