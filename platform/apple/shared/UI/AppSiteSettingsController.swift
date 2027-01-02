import Combine
import ConsentComposition
import FilterSettingsComposition
import Foundation
import ModelManagementComposition
import SharedContracts

/// Per-site presentation snapshot produced by `AppSiteSettingsController` from authoritative
/// `Sensitive/` stores (`040`, `081`). Holds zero app-private preference copy (`A1`).
public struct AppSiteRowViewState: Identifiable, Equatable, Sendable {
    public let siteId: SiteId
    public let name: String
    public let reads: [String]
    public let isImported: Bool
    public let digestPrefix: String?
    public let matches: [String]
    public let isNew: Bool
    public let status: SiteStatus
    public let activeQuestions: Int
    public let safariAccess: SafariAccessState
    public let switchPresentation: FilterSettingsStoreComposition.SwitchPresentation

    public var id: String { siteId.rawValue }
}

/// Authoritative Settings screen snapshot read directly from `ConsentAuthority` and
/// `PreferencesStateAuthority` (`040`, `040a`, `081`, `A1`, `B1`–`B10`).
public struct AppSiteSettingsSnapshot: Equatable, Sendable {
    public let catalogEmpty: Bool
    public let effectiveRevision: EffectiveStateRevision
    public let consentStatus: ConsentStatus
    public let globalFilteringEnabled: Bool
    public let isGlobalFilteringDisabled: Bool
    public let modelReadiness: ModelReadiness
    public let waitSettings: DecisionWaitSettingsDTO
    public let statsResetGeneration: Int64?
    public let isWaitSettingsDefault: Bool
    public let sites: [AppSiteRowViewState]
    public let hasUnknownSafariAccess: Bool
    public let canRestoreDefaults: Bool
    public let importedSitesCount: Int
    public let maxImportedSites: Int
}

/// User-facing rejection surfaced when a pasted site document is refused or cannot commit (`081`, B2, B10).
public enum AppSiteImportErrorKind: Equatable, Sendable {
    case validation(
        field: String,
        limit: String,
        message: String,
        collidingDomain: String?,
        collidingSiteName: String?
    )
    case maxDocumentsReached(limit: Int)
    case domainCollision(domain: String, existingSiteName: String)
    case staleRevision(committedRevision: Int64)
    case agreementMissing
    case storageError
}

/// User-facing conflict or failure surfaced when a preference mutation does not commit (`B3`).
public enum AppSettingsConflictKind: Equatable, Sendable {
    case staleRevision(committedRevision: Int64)
    case agreementMissing
    case unknownSite
    case storageError
}

/// User-facing rejection surfaced when a device-local `DecisionSettings` edit is refused (`040`, `040a`).
public enum AppDecisionSettingsErrorKind: Equatable, Sendable {
    case invalidNumber
    case timeoutOutOfRange(minSeconds: Int, maxSeconds: Int, stepSeconds: Int)
    case windowOutOfRange(min: Int, max: Int)
    case lookaheadOutOfRange(min: Int, max: Int)
    case lookaheadExceedsWindow(lookahead: Int, window: Int)
    case maxVisibleOutOfRange(min: Int, max: Int)
    case classificationCapOutOfRange(min: Int, max: Int, step: Int)
    case cacheEntriesOutOfRange(min: Int, max: Int)
    case staleRevision(committedRevision: Int64)
    case storageError
}

struct AppSiteSettingsSnapshotSource: Sendable {
    let consentAuthority: ConsentStoreComposition.Authority
    let preferencesAuthority: FilterSettingsStoreComposition.StateAuthority
    let localDataResetAuthority: FilterSettingsStoreComposition.ResetAuthority
    let inferenceStatsStore: FilterSettingsStoreComposition.StatsStore
    let modelReadinessProvider: @Sendable () -> ModelReadiness
    let safariAccessProvider: @Sendable (SiteCatalog) -> [SiteSafariAccess]
    let importedSafariAccessProvider:
        @Sendable ([FilterSettingsStoreComposition.ImportedSiteEntry]) -> [SiteSafariAccess]
    let psl: FilterSettingsStoreComposition.PSL?
}

/// Containing-app Settings controller wired via `FilterSettingsStoreComposition` (`040`, `040a`, `081`).
/// Compiled only into app targets (`platform/apple/shared/UI`), never `.appex` targets (`M5`).
/// Holds zero app-private preference copies and never displays requested state before the store commits (`B3`).
@MainActor
public final class AppSiteSettingsController: ObservableObject {
    let bounds: FilterSettingsStoreComposition.DecisionBounds = .r1Default
    @Published public private(set) var snapshot: AppSiteSettingsSnapshot
    @Published public private(set) var tuningSummary: FilterSettingsStoreComposition.TuningSummary
    @Published public internal(set) var preferencesAlert: AppSettingsConflictKind?
    @Published public internal(set) var decisionSettingsError: AppDecisionSettingsErrorKind?
    @Published public internal(set) var localResetStatus: AppLocalResetStatus?

    @Published public var pastedDocumentInput: String = ""
    @Published public internal(set) var pendingImport: FilterSettingsStoreComposition.ImportedSiteDraft?
    @Published public internal(set) var importRefusal: AppSiteImportErrorKind?
    @Published public internal(set) var pendingRemovalSite: AppSiteRowViewState?
    @Published public internal(set) var restoreDefaultsPreview:
        FilterSettingsStoreComposition.RestoreDefaultsPlan?
    @Published public internal(set) var copiedAIInstructionsFeedback: Bool = false
    public let aiInstructionURLs: [String: String]

    @Published public var timeoutSecondsInput: String
    @Published public var lateDecisionActionInput: LateDecisionAction
    @Published public var windowItemsInput: String
    @Published public var lookaheadItemsInput: String
    @Published public var maxVisibleItemsInput: String
    @Published public var classificationCapInput: String
    @Published public var cacheEntriesInput: String

    let source: AppSiteSettingsSnapshotSource
    #if DEBUG
        private let onPreferencesCommittedHook: (@Sendable (Int64) -> Void)?
    #endif

    public init(
        consentAuthority: ConsentStoreComposition.Authority,
        preferencesAuthority: FilterSettingsStoreComposition.StateAuthority,
        localDataResetAuthority: FilterSettingsStoreComposition.ResetAuthority,
        inferenceStatsStore: FilterSettingsStoreComposition.StatsStore,
        modelReadinessProvider: @escaping @Sendable () -> ModelReadiness,
        safariAccessProvider: @escaping @Sendable (SiteCatalog) -> [SiteSafariAccess],
        importedSafariAccessProvider:
            (@Sendable ([FilterSettingsStoreComposition.ImportedSiteEntry]) -> [SiteSafariAccess])? = nil,
        psl: FilterSettingsStoreComposition.PSL? = nil,
        aiInstructionURLs: [String: String]? = nil,
        onPreferencesCommittedHook: (@Sendable (Int64) -> Void)? = nil
    ) {
        let resolvedImportedAccess =
            importedSafariAccessProvider
            ?? { docs in
                docs.map { SiteSafariAccess(siteId: $0.siteId, access: .unknown) }
            }
        let source = AppSiteSettingsSnapshotSource(
            consentAuthority: consentAuthority,
            preferencesAuthority: preferencesAuthority,
            localDataResetAuthority: localDataResetAuthority,
            inferenceStatsStore: inferenceStatsStore,
            modelReadinessProvider: modelReadinessProvider,
            safariAccessProvider: safariAccessProvider,
            importedSafariAccessProvider: resolvedImportedAccess,
            psl: psl ?? UnpolarAppComposition.loadBundledPublicSuffixList()
        )
        self.source = source
        self.aiInstructionURLs = aiInstructionURLs ?? UnpolarAppComposition.loadAIInstructionURLs()
        #if DEBUG
            self.onPreferencesCommittedHook = onPreferencesCommittedHook
        #else
            _ = onPreferencesCommittedHook
        #endif

        let initial = AppSiteSettingsSnapshotBuilder.evaluate(source)
        self.snapshot = initial
        self.tuningSummary = AppSiteSettingsSnapshotBuilder.loadTuningSummary(
            store: inferenceStatsStore,
            generation: initial.statsResetGeneration,
            waitSettings: initial.waitSettings
        )
        self.timeoutSecondsInput = String(initial.waitSettings.timeoutMs / 1000)
        self.lateDecisionActionInput = initial.waitSettings.lateDecisionAction
        self.windowItemsInput = String(initial.waitSettings.windowItems)
        self.lookaheadItemsInput = String(initial.waitSettings.lookaheadItems)
        self.maxVisibleItemsInput = String(initial.waitSettings.maxVisibleItems)
        self.classificationCapInput = String(initial.waitSettings.classificationCapPerMinute)
        self.cacheEntriesInput = String(initial.waitSettings.cacheEntries)
    }

    /// Loads authoritative store state on Settings appearance and marks unseen sites when consent is current.
    public func loadOnAppear() {
        refresh(syncDraftInputs: true)
        markVisibleSitesSeen()
    }

    /// Loads authoritative committed wait settings and local Tuning Stats on Advanced appearance (`040a`).
    public func loadAdvancedOnAppear() {
        refresh(syncDraftInputs: true)
    }

    /// Re-reads the shared App Group `Sensitive/` store and refreshes committed Settings state (`B2`).
    public func refresh(syncDraftInputs: Bool = true) {
        let next = AppSiteSettingsSnapshotBuilder.evaluate(source)
        snapshot = next
        tuningSummary = AppSiteSettingsSnapshotBuilder.loadTuningSummary(
            store: source.inferenceStatsStore,
            generation: next.statsResetGeneration,
            waitSettings: next.waitSettings
        )
        if syncDraftInputs {
            syncInputsFromCommittedWaitSettings()
        }
    }

    /// Reloads generation-scoped `Sensitive/inference-stats-g<N>.json` and re-evaluates pure hints (`040a` B5).
    public func refreshTuningStats() {
        refresh(syncDraftInputs: false)
    }

    /// Atomically advances `statsResetGeneration` in `DecisionSettingsRecord`, best-effort unlinks older
    /// `Sensitive/inference-stats-g<M>.json` files, and refreshes the displayed zeroed counters (`040a` B5).
    public func resetTuningStats() {
        let outcome = source.preferencesAuthority.apply(
            .resetTuningStats(expectedRevision: snapshot.effectiveRevision.decisionSettingsRevision),
            role: FilterSettingsStoreComposition.containingAppRole
        )
        switch outcome {
        case .committed(_, let nextGen, _, _):
            source.inferenceStatsStore.pruneOlderGenerations(below: nextGen)
            decisionSettingsError = nil
            refresh(syncDraftInputs: false)
        case .rejected(let rejection, let currentRevision):
            decisionSettingsError = AppSiteSettingsSnapshotBuilder.mapDecisionRejection(
                rejection,
                currentRevision: currentRevision
            )
            refresh(syncDraftInputs: false)
        case .storageFailure:
            decisionSettingsError = .storageError
            refresh(syncDraftInputs: false)
        }
    }

    /// Marks newly listed catalog sites as seen only when consent is current and catalog is non-empty.
    public func markVisibleSitesSeen() {
        guard snapshot.consentStatus == .current, !snapshot.catalogEmpty else { return }
        let unseenIds = snapshot.sites.filter(\.isNew).map(\.siteId)
        guard !unseenIds.isEmpty else { return }
        _ = source.preferencesAuthority.markSeen(
            unseenIds,
            role: FilterSettingsStoreComposition.containingAppRole
        )
        refresh(syncDraftInputs: false)
    }

    /// Persists an all-filtering toggle via compare-and-swap against the last committed revision (`B1`, `B3`).
    public func setGlobalFiltering(enabled: Bool) {
        applyPreferencesCommand(
            .setFiltering(enabled: enabled, expectedRevision: snapshot.effectiveRevision.preferencesRevision)
        )
    }

    /// Persists a per-site toggle via compare-and-swap against the last committed revision (`B1`, `B3`).
    public func setSiteFiltering(siteId: SiteId, enabled: Bool) {
        applyPreferencesCommand(
            .setSiteFiltering(
                siteId: siteId,
                enabled: enabled,
                expectedRevision: snapshot.effectiveRevision.preferencesRevision
            )
        )
    }

    /// Validates and persists all 7 draft `DecisionSettings` inputs via `DecisionSettingsTransition` (`040a` B2).
    public func saveDraftDecisionSettings() {
        guard let timeoutSeconds = parseIntInput(timeoutSecondsInput),
            let windowItems = parseIntInput(windowItemsInput),
            let lookaheadItems = parseIntInput(lookaheadItemsInput),
            let maxVisibleItems = parseIntInput(maxVisibleItemsInput),
            let classificationCap = parseIntInput(classificationCapInput),
            let cacheEntries = parseIntInput(cacheEntriesInput)
        else {
            decisionSettingsError = .invalidNumber
            refresh(syncDraftInputs: false)
            return
        }
        applyDecisionSettings(
            timeoutSeconds: timeoutSeconds,
            lateDecisionAction: lateDecisionActionInput,
            windowItems: windowItems,
            lookaheadItems: lookaheadItems,
            maxVisibleItems: maxVisibleItems,
            classificationCapPerMinute: classificationCap,
            cacheEntries: cacheEntries
        )
    }

    /// Persists explicit `DecisionSettings` v2 values via `DecisionSettingsTransition` (`040`, `040a` B2).
    /// Uses overflow-safe multiplication so arbitrary user input never traps (`H1`).
    public func applyDecisionSettings(
        timeoutSeconds: Int,
        lateDecisionAction: LateDecisionAction = .keepVisibleCacheOnly,
        windowItems: Int,
        lookaheadItems: Int? = nil,
        maxVisibleItems: Int? = nil,
        classificationCapPerMinute: Int? = nil,
        cacheEntries: Int
    ) {
        let (timeoutMs, overflow) = timeoutSeconds.multipliedReportingOverflow(by: 1000)
        if overflow {
            decisionSettingsError = .timeoutOutOfRange(
                minSeconds: bounds.timeoutSecondsMin,
                maxSeconds: bounds.timeoutSecondsMax,
                stepSeconds: bounds.timeoutSecondsStep
            )
            refresh(syncDraftInputs: false)
            return
        }
        let resolvedLookahead = lookaheadItems ?? min(snapshot.waitSettings.lookaheadItems, windowItems)
        let resolvedMaxVisible = maxVisibleItems ?? snapshot.waitSettings.maxVisibleItems
        let resolvedCap = classificationCapPerMinute ?? snapshot.waitSettings.classificationCapPerMinute
        commitDecisionCommand(
            .updateDecisionSettings(
                timeoutMs: timeoutMs,
                lateDecisionAction: lateDecisionAction,
                windowItems: windowItems,
                lookaheadItems: resolvedLookahead,
                maxVisibleItems: resolvedMaxVisible,
                classificationCapPerMinute: resolvedCap,
                cacheEntries: cacheEntries,
                expectedRevision: snapshot.effectiveRevision.decisionSettingsRevision
            )
        )
    }

    /// Restores all 7 `DecisionSettings` values to R1 defaults after explicit user confirmation (`040a` B3).
    public func confirmResetDecisionSettingsToDefaults() {
        commitDecisionCommand(
            .resetToDefaults(expectedRevision: snapshot.effectiveRevision.decisionSettingsRevision)
        )
    }
}

extension AppSiteSettingsController {
    public func stepTimeoutSeconds(by delta: Int) {
        let current = parseIntInput(timeoutSecondsInput) ?? (snapshot.waitSettings.timeoutMs / 1000)
        let next = Self.clampedStep(
            current: current, delta: delta, min: bounds.timeoutSecondsMin, max: bounds.timeoutSecondsMax
        )
        timeoutSecondsInput = String(next)
    }

    public func stepWindowItems(by delta: Int) {
        let current = parseIntInput(windowItemsInput) ?? snapshot.waitSettings.windowItems
        let nextWindow = Self.clampedStep(
            current: current, delta: delta, min: bounds.windowItemsMin, max: bounds.windowItemsMax
        )
        windowItemsInput = String(nextWindow)
        let currentLookahead = parseIntInput(lookaheadItemsInput) ?? snapshot.waitSettings.lookaheadItems
        if currentLookahead > nextWindow {
            lookaheadItemsInput = String(nextWindow)
        }
    }

    public func stepLookaheadItems(by delta: Int) {
        let rawWindow = parseIntInput(windowItemsInput) ?? snapshot.waitSettings.windowItems
        let clampedWindow = min(bounds.windowItemsMax, max(bounds.windowItemsMin, rawWindow))
        let maxAllowed = min(bounds.lookaheadItemsMax, clampedWindow)
        let current = parseIntInput(lookaheadItemsInput) ?? snapshot.waitSettings.lookaheadItems
        let next = Self.clampedStep(
            current: current, delta: delta, min: bounds.lookaheadItemsMin, max: maxAllowed
        )
        lookaheadItemsInput = String(next)
    }

    public func stepMaxVisibleItems(by delta: Int) {
        let current = parseIntInput(maxVisibleItemsInput) ?? snapshot.waitSettings.maxVisibleItems
        let next = Self.clampedStep(
            current: current, delta: delta, min: bounds.maxVisibleItemsMin, max: bounds.maxVisibleItemsMax
        )
        maxVisibleItemsInput = String(next)
    }

    public func stepClassificationCap(by delta: Int) {
        let current =
            parseIntInput(classificationCapInput) ?? snapshot.waitSettings.classificationCapPerMinute
        let next = Self.clampedStep(
            current: current,
            delta: delta,
            min: bounds.classificationCapPerMinuteMin,
            max: bounds.classificationCapPerMinuteMax
        )
        classificationCapInput = String(next)
    }

    public func stepCacheEntries(by delta: Int) {
        let current = parseIntInput(cacheEntriesInput) ?? snapshot.waitSettings.cacheEntries
        let next = Self.clampedStep(
            current: current, delta: delta, min: bounds.cacheEntriesMin, max: bounds.cacheEntriesMax
        )
        cacheEntriesInput = String(next)
    }

    private static func clampedStep(current: Int, delta: Int, min minVal: Int, max maxVal: Int) -> Int {
        let (sum, overflow) = current.addingReportingOverflow(delta)
        if overflow {
            return delta >= 0 ? maxVal : minVal
        }
        return min(maxVal, max(minVal, sum))
    }

    private func commitDecisionCommand(_ command: FilterSettingsStoreComposition.DecisionCommand) {
        let outcome = source.preferencesAuthority.apply(
            command,
            role: FilterSettingsStoreComposition.containingAppRole
        )
        switch outcome {
        case .committed:
            decisionSettingsError = nil
            refresh(syncDraftInputs: true)
        case .rejected(let rejection, let currentRevision):
            decisionSettingsError = AppSiteSettingsSnapshotBuilder.mapDecisionRejection(
                rejection,
                currentRevision: currentRevision
            )
            refresh(syncDraftInputs: false)
        case .storageFailure:
            decisionSettingsError = .storageError
            refresh(syncDraftInputs: false)
        }
    }

    private func applyPreferencesCommand(_ command: FilterSettingsStoreComposition.Command) {
        let auth = source.consentAuthority.currentAuthorization()
        guard case .authorized = auth else {
            refresh(syncDraftInputs: false)
            preferencesAlert =
                auth.filteringConflictReason == .storageError ? .storageError : .agreementMissing
            return
        }
        let result = source.preferencesAuthority.apply(
            command,
            role: FilterSettingsStoreComposition.containingAppRole
        )
        refresh(syncDraftInputs: false)
        preferencesAlert = AppSiteSettingsSnapshotBuilder.mapCommandAlert(result)
        #if DEBUG
            if case .committed(let revision, _) = result {
                onPreferencesCommittedHook?(revision)
            }
        #endif
    }

    private func parseIntInput(_ raw: String) -> Int? {
        Int(raw.trimmingCharacters(in: .whitespacesAndNewlines))
    }

    private func syncInputsFromCommittedWaitSettings() {
        timeoutSecondsInput = String(snapshot.waitSettings.timeoutMs / 1000)
        lateDecisionActionInput = snapshot.waitSettings.lateDecisionAction
        windowItemsInput = String(snapshot.waitSettings.windowItems)
        lookaheadItemsInput = String(snapshot.waitSettings.lookaheadItems)
        maxVisibleItemsInput = String(snapshot.waitSettings.maxVisibleItems)
        classificationCapInput = String(snapshot.waitSettings.classificationCapPerMinute)
        cacheEntriesInput = String(snapshot.waitSettings.cacheEntries)
    }
}

extension UnpolarAppComposition {
    /// Creates the containing app's authoritative Settings controller (`040`, `040a`, `081`, `DEP-01`).
    /// Lives in `platform/apple/shared/UI` so app-only Settings & DEBUG hooks never link into `.appex` (`M5`).
    @MainActor
    public static func makeSiteSettingsController(
        currentDocuments: ConsentStoreComposition.DocumentSet? = nil,
        catalog: SiteCatalog? = nil,
        modelReadinessProvider: (@Sendable () -> ModelReadiness)? = nil,
        safariAccessProvider: (@Sendable (SiteCatalog) -> [SiteSafariAccess])? = nil,
        importedSafariAccessProvider:
            (@Sendable ([FilterSettingsStoreComposition.ImportedSiteEntry]) -> [SiteSafariAccess])? = nil,
        psl: FilterSettingsStoreComposition.PSL? = nil,
        aiInstructionURLs: [String: String]? = nil,
        appGroupOverride: URL? = nil,
        arguments: [String] = ProcessInfo.processInfo.arguments
    ) -> AppSiteSettingsController {
        let effectiveOverride: URL?
        #if DEBUG
            effectiveOverride =
                appGroupOverride
                ?? UnpolarFixtureSettingsSupport.resolveSandboxAppGroupOverride(arguments: arguments)
        #else
            effectiveOverride = appGroupOverride
        #endif
        let resolvedPSL = psl ?? UnpolarAppComposition.loadBundledPublicSuffixList()
        let stores = makeR1Stores(
            appGroupOverride: effectiveOverride, arguments: arguments, psl: resolvedPSL
        )
        let resolvedDocs = currentDocuments ?? defaultAgreementDocuments()
        let resolvedCatalog = catalog ?? resolveSiteCatalog(arguments: arguments)
        let resolvedReadiness =
            modelReadinessProvider
            ?? resolveModelReadinessProvider(arguments: arguments, stores: stores)
        let resolvedAccess = safariAccessProvider ?? resolveSafariAccessProvider(arguments: arguments)
        let resolvedImportedAccess =
            importedSafariAccessProvider ?? resolveImportedSafariAccessProvider(arguments: arguments)
        let consentAuthority = stores.consentAuthority(currentDocuments: resolvedDocs)
        let preferencesAuthority = stores.preferencesAuthority(catalog: resolvedCatalog)
        #if DEBUG
            UnpolarFixtureSettingsSupport.applyFixtureSeeds(
                appGroupOverride: effectiveOverride,
                arguments: arguments,
                consentAuthority: consentAuthority,
                filterStores: stores.filterSettings
            )
            let commitHook = UnpolarFixtureSettingsSupport.makeExtensionCommitHook(
                preferencesAuthority: preferencesAuthority,
                arguments: arguments
            )
        #else
            let commitHook: (@Sendable (Int64) -> Void)? = nil
        #endif
        return AppSiteSettingsController(
            consentAuthority: consentAuthority,
            preferencesAuthority: preferencesAuthority,
            localDataResetAuthority: stores.filterSettings.localDataResetAuthority(),
            inferenceStatsStore: stores.filterSettings.inferenceStats,
            modelReadinessProvider: resolvedReadiness,
            safariAccessProvider: resolvedAccess,
            importedSafariAccessProvider: resolvedImportedAccess,
            psl: resolvedPSL,
            aiInstructionURLs: aiInstructionURLs,
            onPreferencesCommittedHook: commitHook
        )
    }

    public static func cleanupFixtureSandboxIfRequested(
        arguments: [String] = ProcessInfo.processInfo.arguments
    ) {
        #if DEBUG
            UnpolarFixtureSettingsSupport.cleanupSandboxSubdirIfRequested(arguments: arguments)
        #else
            _ = arguments
        #endif
    }

    private static func resolveSiteCatalog(arguments: [String]) -> SiteCatalog {
        #if DEBUG
            if let fixtureCatalog = UnpolarFixtureSettingsSupport.decodeFixtureCatalog(arguments: arguments) {
                return fixtureCatalog
            }
        #else
            _ = arguments
        #endif
        return UnpolarAppComposition.loadBundledSiteCatalog()
    }

    private static func defaultAgreementDocuments() -> ConsentStoreComposition.DocumentSet {
        UnpolarAppComposition.defaultR1AgreementDocuments()
    }

    private static func resolveModelReadinessProvider(
        arguments: [String],
        stores: UnpolarR1Stores
    ) -> @Sendable () -> ModelReadiness {
        #if DEBUG
            let prefix = "--unpolar-fixture-model-readiness="
            if let raw = UnpolarFixtureSettingsSupport.argumentValue(prefix: prefix, in: arguments) {
                let parsed = UnpolarFixtureSettingsSupport.parseModelReadiness(raw)
                return { parsed }
            }
        #else
            _ = arguments
        #endif
        let engine = ModelManagementStoreComposition.makeExtensionEngineController(
            descriptorProvider: { UnpolarAppComposition.loadBundledModelDescriptor() },
            stampStore: stores.preparationStamp
        )
        return { engine.evaluateStampStatus().modelReadiness }
    }

    private static func resolveSafariAccessProvider(
        arguments: [String]
    ) -> @Sendable (SiteCatalog) -> [SiteSafariAccess] {
        #if DEBUG
            let prefix = "--unpolar-fixture-safari-access="
            if let raw = UnpolarFixtureSettingsSupport.argumentValue(prefix: prefix, in: arguments) {
                let overrides = UnpolarFixtureSettingsSupport.parseSafariAccess(raw)
                return { catalog in
                    catalog.sites.map { entry in
                        SiteSafariAccess(
                            siteId: entry.siteId,
                            access: overrides[entry.siteId.rawValue] ?? .unknown
                        )
                    }
                }
            }
        #else
            _ = arguments
        #endif
        return { catalog in
            catalog.sites.map { SiteSafariAccess(siteId: $0.siteId, access: .unknown) }
        }
    }

    private static func resolveImportedSafariAccessProvider(
        arguments: [String]
    ) -> @Sendable ([FilterSettingsStoreComposition.ImportedSiteEntry]) -> [SiteSafariAccess] {
        #if DEBUG
            let prefix = "--unpolar-fixture-safari-access="
            if let raw = UnpolarFixtureSettingsSupport.argumentValue(prefix: prefix, in: arguments) {
                let overrides = UnpolarFixtureSettingsSupport.parseSafariAccess(raw)
                return { docs in
                    docs.map { doc in
                        SiteSafariAccess(
                            siteId: doc.siteId,
                            access: overrides[doc.siteId.rawValue] ?? .unknown
                        )
                    }
                }
            }
        #else
            _ = arguments
        #endif
        return { docs in
            docs.map { SiteSafariAccess(siteId: $0.siteId, access: .unknown) }
        }
    }
}

enum AppSiteSettingsSnapshotBuilder {
    static func evaluate(_ source: AppSiteSettingsSnapshotSource) -> AppSiteSettingsSnapshot {
        let auth = source.consentAuthority.currentAuthorization()
        let catalog = source.preferencesAuthority.catalog
        let importedDocs: [FilterSettingsStoreComposition.ImportedSiteEntry] =
            if case .success(.present(let record)) = source.preferencesAuthority.readImportedSites() {
                record.documents
            } else {
                []
            }
        let safariAccess =
            source.safariAccessProvider(catalog) + source.importedSafariAccessProvider(importedDocs)
        let pluginHealth =
            catalog.sites.map { SitePluginHealth(siteId: $0.siteId, health: .healthy) }
            + importedDocs.map { SitePluginHealth(siteId: $0.siteId, health: .healthy) }
        let accessMap = Dictionary(
            safariAccess.map { ($0.siteId, $0.access) }, uniquingKeysWith: { _, latest in latest }
        )
        do {
            let evaluated = try source.preferencesAuthority.evaluateSiteStatus(
                consentStatus: auth.wireConsentStatus,
                consentRevision: auth.consentRevision,
                consentStoreHealth: consentStoreHealth(from: auth),
                modelReadiness: source.modelReadinessProvider(),
                modelGeneration: 0,
                safariAccess: safariAccess,
                pluginHealth: pluginHealth
            )
            let restorePreview = source.preferencesAuthority.previewRestoreDefaults()
            return buildSnapshot(
                catalog: catalog,
                evaluated: evaluated,
                accessMap: accessMap,
                canRestoreDefaults: restorePreview.hasChanges
            )
        } catch {
            return fallbackStorageErrorSnapshot(catalog: catalog)
        }
    }

    static func loadTuningSummary(
        store: FilterSettingsStoreComposition.StatsStore,
        generation: Int64?,
        waitSettings: DecisionWaitSettingsDTO
    ) -> FilterSettingsStoreComposition.TuningSummary {
        guard let generation else {
            return FilterSettingsStoreComposition.AdviceEngine.summarize(
                stats: FilterSettingsStoreComposition.RuntimeStats.empty(
                    resetGeneration: 0,
                    cacheCapacityEntries: waitSettings.cacheEntries
                ),
                settings: waitSettings
            )
        }
        let stats: FilterSettingsStoreComposition.RuntimeStats
        switch store.read(generation: generation) {
        case .success(.present(let loaded)):
            stats = loaded
        case .success(.absent), .failure:
            stats = FilterSettingsStoreComposition.RuntimeStats.empty(
                resetGeneration: generation,
                cacheCapacityEntries: waitSettings.cacheEntries
            )
        }
        return FilterSettingsStoreComposition.AdviceEngine.summarize(
            stats: stats,
            settings: waitSettings
        )
    }

    static func mapCommandAlert(
        _ result: FilterSettingsStoreComposition.CommandResult
    ) -> AppSettingsConflictKind? {
        switch result {
        case .committed:
            return nil
        case .conflict(let conflict, let currentRevision):
            switch conflict {
            case .staleRevision:
                return .staleRevision(committedRevision: currentRevision)
            case .unknownSite:
                return .unknownSite
            case .boundExceeded, .revisionOverflow:
                return .storageError
            }
        case .storageFailure:
            return .storageError
        }
    }

    static func mapDecisionRejection(
        _ rejection: FilterSettingsStoreComposition.DecisionRejection,
        currentRevision: Int64
    ) -> AppDecisionSettingsErrorKind {
        switch rejection {
        case .timeoutOutOfRange(_, let minMs, let maxMs, let stepMs):
            return .timeoutOutOfRange(
                minSeconds: minMs / 1000,
                maxSeconds: maxMs / 1000,
                stepSeconds: max(1, stepMs / 1000)
            )
        case .windowOutOfRange(_, let minVal, let maxVal):
            return .windowOutOfRange(min: minVal, max: maxVal)
        case .lookaheadOutOfRange(_, let minVal, let maxVal):
            return .lookaheadOutOfRange(min: minVal, max: maxVal)
        case .lookaheadExceedsWindow(let lookahead, let window):
            return .lookaheadExceedsWindow(lookahead: lookahead, window: window)
        case .maxVisibleOutOfRange(_, let minVal, let maxVal):
            return .maxVisibleOutOfRange(min: minVal, max: maxVal)
        case .classificationCapOutOfRange(_, let minVal, let maxVal, let stepVal):
            return .classificationCapOutOfRange(min: minVal, max: maxVal, step: stepVal)
        case .cacheEntriesOutOfRange(_, let minVal, let maxVal):
            return .cacheEntriesOutOfRange(min: minVal, max: maxVal)
        case .staleRevision:
            return .staleRevision(committedRevision: currentRevision)
        case .invalidValue:
            return .invalidNumber
        case .revisionOverflow, .forbiddenRole:
            return .storageError
        }
    }
}

extension AppSiteSettingsSnapshotBuilder {
    private static func buildSnapshot(
        catalog: SiteCatalog,
        evaluated: FilterSettingsStoreComposition.AuthoritativeStatus,
        accessMap: [SiteId: SafariAccessState],
        canRestoreDefaults: Bool
    ) -> AppSiteSettingsSnapshot {
        let catalogById = Dictionary(
            catalog.sites.map { ($0.siteId, $0) }, uniquingKeysWith: { _, latest in latest }
        )
        let importedById = Dictionary(
            evaluated.importedSites.map { ($0.siteId, $0) }, uniquingKeysWith: { _, latest in latest }
        )
        let rows = evaluated.snapshot.sites.compactMap { statusEntry in
            buildSiteRow(
                statusEntry: statusEntry,
                catalogById: catalogById,
                importedById: importedById,
                accessMap: accessMap
            )
        }
        let globalDisabled = FilterSettingsStoreComposition.SitePresentation.isGlobalFilteringDisabled(
            consentStatus: evaluated.snapshot.consentStatus,
            sites: evaluated.snapshot.sites
        )
        return AppSiteSettingsSnapshot(
            catalogEmpty: catalog.sites.isEmpty && evaluated.importedSites.isEmpty,
            effectiveRevision: evaluated.effectiveRevision,
            consentStatus: evaluated.snapshot.consentStatus,
            globalFilteringEnabled: evaluated.snapshot.globalFilteringEnabled,
            isGlobalFilteringDisabled: globalDisabled,
            modelReadiness: evaluated.snapshot.modelReadiness,
            waitSettings: evaluated.waitSettings,
            statsResetGeneration: evaluated.statsResetGeneration,
            isWaitSettingsDefault: FilterSettingsStoreComposition.DecisionBounds.r1Default.isDefault(
                evaluated.waitSettings
            ),
            sites: rows,
            hasUnknownSafariAccess: rows.contains { $0.safariAccess == .unknown },
            canRestoreDefaults: canRestoreDefaults,
            importedSitesCount: evaluated.importedSites.count,
            maxImportedSites: FilterSettingsStoreComposition.Schema.maxImportedSites
        )
    }

    private static func buildSiteRow(
        statusEntry: SiteStatusEntry,
        catalogById: [SiteId: SiteCatalogEntry],
        importedById: [SiteId: FilterSettingsStoreComposition.ImportedSiteEntry],
        accessMap: [SiteId: SafariAccessState]
    ) -> AppSiteRowViewState? {
        let access = accessMap[statusEntry.siteId] ?? .unknown
        let presentation = FilterSettingsStoreComposition.SitePresentation.siteSwitch(
            status: statusEntry.status,
            activeQuestions: statusEntry.activeQuestions,
            safariAccess: access
        )
        if let bundled = catalogById[statusEntry.siteId] {
            return AppSiteRowViewState(
                siteId: bundled.siteId,
                name: bundled.name,
                reads: bundled.reads,
                isImported: false,
                digestPrefix: nil,
                matches: bundled.matches.map(\.pattern),
                isNew: statusEntry.isNew,
                status: statusEntry.status,
                activeQuestions: statusEntry.activeQuestions,
                safariAccess: access,
                switchPresentation: presentation
            )
        }
        guard let imported = importedById[statusEntry.siteId] else { return nil }
        return AppSiteRowViewState(
            siteId: imported.siteId,
            name: imported.name,
            reads: imported.matches,
            isImported: true,
            digestPrefix: imported.digestPrefix,
            matches: imported.matches,
            isNew: statusEntry.isNew,
            status: statusEntry.status,
            activeQuestions: statusEntry.activeQuestions,
            safariAccess: access,
            switchPresentation: presentation
        )
    }

    private static func consentStoreHealth(
        from auth: ConsentStoreComposition.AuthorizationOutcome
    ) -> FilterSettingsStoreComposition.StoreHealth {
        guard case .denied(let denial) = auth else { return .healthy }
        switch denial.sitePausedReason {
        case .locked: return .locked
        case .storageError: return .storageError
        default: return .healthy
        }
    }

    private static func fallbackStorageErrorSnapshot(catalog: SiteCatalog) -> AppSiteSettingsSnapshot {
        let zeroRevision: EffectiveStateRevision
        do {
            zeroRevision = try EffectiveStateRevision(
                preferencesRevision: 0,
                consentRevision: 0,
                filterRevision: 0,
                decisionSettingsRevision: 0,
                modelGeneration: 0
            )
        } catch {
            preconditionFailure("Default zero EffectiveStateRevision must construct.")
        }
        let defaultWait = DecisionWaitSettingsDTO.r1Default
        let rows = catalog.sites.map { site in
            AppSiteRowViewState(
                siteId: site.siteId,
                name: site.name,
                reads: site.reads,
                isImported: false,
                digestPrefix: nil,
                matches: site.matches.map(\.pattern),
                isNew: false,
                status: .paused(.storageError),
                activeQuestions: 0,
                safariAccess: .unknown,
                switchPresentation: FilterSettingsStoreComposition.SitePresentation.siteSwitch(
                    status: .paused(.storageError),
                    activeQuestions: 0,
                    safariAccess: .unknown
                )
            )
        }
        return AppSiteSettingsSnapshot(
            catalogEmpty: catalog.sites.isEmpty,
            effectiveRevision: zeroRevision,
            consentStatus: .missing,
            globalFilteringEnabled: false,
            isGlobalFilteringDisabled: true,
            modelReadiness: .needsPreparation,
            waitSettings: defaultWait,
            statsResetGeneration: nil,
            isWaitSettingsDefault: true,
            sites: rows,
            hasUnknownSafariAccess: !rows.isEmpty,
            canRestoreDefaults: false,
            importedSitesCount: 0,
            maxImportedSites: FilterSettingsStoreComposition.Schema.maxImportedSites
        )
    }
}
