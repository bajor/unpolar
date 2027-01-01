import ConsentComposition
import FilterSettingsComposition
import Foundation
import ModelManagementComposition
import SharedContracts
import UnpolarBundledModel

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
    public typealias LocalResetSummary = FilterSettingsStoreComposition.ResetSummary
    public typealias PreparationStamp = ModelManagementStoreComposition.StampRecord
    public typealias ModelCoordinator = ModelManagementStoreComposition.AppCoordinator
    public typealias BundledDescriptor = ModelManagementStoreComposition.BundledDescriptor
    public typealias ExtensionEngine = ModelManagementStoreComposition.ExtensionEngine
    public typealias StampBridge = ModelManagementStoreComposition.StampBridge
    public typealias StatsAccumulator = FilterSettingsStoreComposition.StatsAccumulator
    public typealias StatsFlushPolicy = FilterSettingsStoreComposition.StatsFlushPolicy

    public static func makeSyntheticBundledDescriptor(
        artifactDigest: SHA256Digest,
        runtimeBinaryDigest: SHA256Digest,
        tokenizerDigest: SHA256Digest,
        nUbatch: Int = 128
    ) throws -> BundledDescriptor {
        try ModelManagementStoreComposition.makeSyntheticDescriptor(
            artifactDigest: artifactDigest,
            runtimeBinaryDigest: runtimeBinaryDigest,
            tokenizerDigest: tokenizerDigest,
            nUbatch: nUbatch
        )
    }

    public static func makeDeterministicExtensionEngine(
        descriptorProvider: @escaping @Sendable () -> BundledDescriptor?,
        stampStore: ModelManagementStoreComposition.Store,
        onLoad: @escaping @Sendable () -> ModelReadiness? = { nil },
        onAsk: @escaping @Sendable (String, PromptQuestion) -> [Double] = { _, question in
            Array(
                repeating: 1.0 / Double(max(1, question.answers.count)),
                count: question.answers.count
            )
        },
        onUnload: @escaping @Sendable () -> Void = {}
    ) -> ExtensionEngine {
        ModelManagementStoreComposition.makeDeterministicExtensionEngineController(
            descriptorProvider: descriptorProvider,
            stampStore: stampStore,
            onLoad: onLoad,
            onAsk: onAsk,
            onUnload: onUnload
        )
    }

    public struct ActiveFilterSpecInput: Sendable {
        public let filterId: String
        public let questionId: String
        public let question: String
        public let answers: [String]
        public let digestHex: String
        public let hidingAnswerIndices: Set<Int>
        public let threshold: Double

        public init(
            filterId: String,
            questionId: String,
            question: String,
            answers: [String],
            digestHex: String,
            hidingAnswerIndices: Set<Int>,
            threshold: Double = 0.5
        ) {
            self.filterId = filterId
            self.questionId = questionId
            self.question = question
            self.answers = answers
            self.digestHex = digestHex
            self.hidingAnswerIndices = hidingAnswerIndices
            self.threshold = threshold
        }
    }

    public static func makeActiveFilterQuestionSpec(
        _ input: ActiveFilterSpecInput
    ) throws -> ActiveFilterQuestionSpec {
        let qid = try QuestionId(input.questionId)
        let prompt = try PromptQuestion(
            questionId: qid,
            question: input.question,
            answers: input.answers,
            questionDigest: try SHA256Digest(input.digestHex)
        )
        return ActiveFilterQuestionSpec(
            filterId: try FilterId(input.filterId),
            questionId: qid,
            promptQuestion: prompt,
            hidingAnswerIndices: input.hidingAnswerIndices,
            threshold: input.threshold
        )
    }

    public struct DecisionSettingsPatch: Sendable {
        public let timeoutMs: Int
        public let dimWhenReady: Bool
        public let classificationCapPerMinute: Int
        public let cacheEntries: Int
        public let expectedRevision: Int64

        public init(
            timeoutMs: Int = 5_000,
            dimWhenReady: Bool,
            classificationCapPerMinute: Int = 30,
            cacheEntries: Int = 500,
            expectedRevision: Int64 = 0
        ) {
            self.timeoutMs = timeoutMs
            self.dimWhenReady = dimWhenReady
            self.classificationCapPerMinute = classificationCapPerMinute
            self.cacheEntries = cacheEntries
            self.expectedRevision = expectedRevision
        }
    }

    public static func updateDecisionSettings(
        stores: UnpolarR1Stores,
        catalog: SiteCatalog,
        patch: DecisionSettingsPatch
    ) -> Int64? {
        let authority = stores.preferencesAuthority(catalog: catalog)
        let action: LateDecisionAction = patch.dimWhenReady ? .dimWhenReady : .keepVisibleCacheOnly
        let result = authority.apply(
            FilterSettingsStoreComposition.DecisionCommand.updateDecisionSettings(
                timeoutMs: patch.timeoutMs,
                lateDecisionAction: action,
                windowItems: 10,
                lookaheadItems: 3,
                maxVisibleItems: 8,
                classificationCapPerMinute: patch.classificationCapPerMinute,
                cacheEntries: patch.cacheEntries,
                expectedRevision: patch.expectedRevision
            ),
            role: FilterSettingsStoreComposition.containingAppRole
        )
        guard case .committed(let rev, _, _, _) = result else {
            return nil
        }
        return rev
    }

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

    public static func defaultR1AgreementDocuments() -> ConsentStoreComposition.DocumentSet {
        R1LegalBundle.currentDocumentSet()
    }

}

extension UnpolarAppComposition {
    public static func writePreparedStamp(
        for descriptor: BundledDescriptor,
        into stores: UnpolarR1Stores,
        revision: Int64 = 1,
        expectedRevision: Int64? = 0
    ) throws {
        let stamp = try ModelManagementStoreComposition.StampBridge.toProductRecord(
            descriptor.expectedConstants.expectedStamp,
            stampRevision: revision
        )
        _ = try stores.preparationStamp.write(
            stamp, expectedRevision: expectedRevision, role: .containingApp
        ).get()
    }

    public static func loadBundledModelDescriptor(
        bundle: Bundle = .main
    ) -> ModelManagementStoreComposition.BundledDescriptor? {
        if let resourceURL = BundledModelBundle.bundle.resourceURL {
            if let descriptor = ModelManagementStoreComposition.loadBundledDescriptor(in: resourceURL) {
                return descriptor
            }
        }
        return ModelManagementStoreComposition.loadDefaultBundledDescriptor(mainBundle: bundle)
    }

    public static func activeModelIdentity(bundle: Bundle = .main) -> ActiveModelIdentity? {
        loadBundledModelDescriptor(bundle: bundle)?.activeModelIdentity
    }

    public static func makePromptFitPort(
        bundle: Bundle = .main
    ) -> ModelManagementStoreComposition.PromptFitAdapter {
        ModelManagementStoreComposition.makePromptFitPort {
            loadBundledModelDescriptor(bundle: bundle)
        }
    }

    public static func makeContainingAppCoordinator(
        bundle: Bundle = .main,
        appGroupOverride: URL? = nil,
        arguments: [String] = ProcessInfo.processInfo.arguments
    ) -> ModelManagementStoreComposition.AppCoordinator {
        let stores = makeR1Stores(appGroupOverride: appGroupOverride, arguments: arguments)
        let promptFit = makePromptFitPort(bundle: bundle)
        return ModelManagementStoreComposition.makeContainingAppCoordinator(
            descriptorProvider: { loadBundledModelDescriptor(bundle: bundle) },
            stampStore: stores.preparationStamp,
            promptFitAdapter: promptFit
        )
    }

    public static func makeLiveExtensionInferenceRuntime(
        bundle: Bundle = .main,
        stores: UnpolarR1Stores,
        config: ExtensionInferenceRuntimeConfig = .platformDefault,
        questionProvider: @escaping ExtensionInferenceRuntime.QuestionProvider = { _, _, _ in [] }
    ) -> ExtensionInferenceRuntime {
        let engine = ModelManagementStoreComposition.makeExtensionEngineController(
            descriptorProvider: { loadBundledModelDescriptor(bundle: bundle) },
            stampStore: stores.preparationStamp
        )
        let accumulator = FilterSettingsStoreComposition.StatsAccumulator(
            store: stores.filterSettings.inferenceStats
        )
        return ExtensionInferenceRuntime(
            engine: engine,
            statsAccumulator: accumulator,
            config: config,
            questionProvider: questionProvider,
            crashMarkerRecorder: ExtensionCrashMarkerRecorder(appGroup: stores.appGroup)
        )
    }

    public static func makeLiveExtensionEffectSink(
        bundle: Bundle = .main,
        currentDocuments: ConsentStoreComposition.DocumentSet? = nil,
        catalog: SiteCatalog? = nil,
        appGroupOverride: URL? = nil,
        arguments: [String] = ProcessInfo.processInfo.arguments,
        extensionRuntime: ExtensionInferenceRuntime? = nil
    ) -> SiteStatusNativeBridgeEffectSink {
        let stores = makeR1Stores(appGroupOverride: appGroupOverride, arguments: arguments)
        let resolvedDocs: ConsentStoreComposition.DocumentSet
        if let explicitDocs = currentDocuments {
            resolvedDocs = explicitDocs
        } else if let verified = try? R1LegalBundle.loadVerifiedBundle(bundle: bundle) {
            resolvedDocs = verified.documentSet
        } else {
            resolvedDocs = R1LegalBundle.unverifiableSentinelDocumentSet()
        }
        let resolvedCatalog = catalog ?? loadBundledSiteCatalog(bundle: bundle)
        let resolvedRuntime =
            extensionRuntime
            ?? makeLiveExtensionInferenceRuntime(bundle: bundle, stores: stores)
        return SiteStatusNativeBridgeEffectSink(
            consentAuthority: stores.consentAuthority(currentDocuments: resolvedDocs),
            preferencesAuthority: stores.preferencesAuthority(catalog: resolvedCatalog),
            modelReadinessProvider: { resolvedRuntime.currentModelReadiness() },
            modelGenerationProvider: { 0 },
            filterStores: stores.filterSettings,
            extensionRuntime: resolvedRuntime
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
