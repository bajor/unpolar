import SharedContracts

/// Aggregated read health across all protected `Sensitive/` App Group stores (`038`, `058`).
public enum SensitiveStoreHealth: Equatable, Hashable, Sendable, CaseIterable {
    case healthy
    case locked
    case storageError

    /// Combines store health observations with `.locked` preceding `.storageError`.
    public static func combined(_ states: [SensitiveStoreHealth]) -> SensitiveStoreHealth {
        if states.contains(.locked) {
            return .locked
        }
        if states.contains(.storageError) {
            return .storageError
        }
        return .healthy
    }
}

/// Pure single-site input bundle for `SiteStatusEvaluator.evaluateSiteStatus(_:)` (`038`).
public struct SiteEvaluationContext: Equatable, Hashable, Sendable {
    public let storeHealth: SensitiveStoreHealth
    public let consentStatus: ConsentStatus
    public let globalFilteringEnabled: Bool
    public let isSiteEnabled: Bool
    public let settingsPending: Bool
    public let modelReadiness: ModelReadiness
    public let safariAccess: SafariAccessState
    public let pluginHealth: PluginHealth

    public init(
        storeHealth: SensitiveStoreHealth = .healthy,
        consentStatus: ConsentStatus,
        globalFilteringEnabled: Bool,
        isSiteEnabled: Bool,
        settingsPending: Bool = false,
        modelReadiness: ModelReadiness,
        safariAccess: SafariAccessState,
        pluginHealth: PluginHealth
    ) {
        self.storeHealth = storeHealth
        self.consentStatus = consentStatus
        self.globalFilteringEnabled = globalFilteringEnabled
        self.isSiteEnabled = isSiteEnabled
        self.settingsPending = settingsPending
        self.modelReadiness = modelReadiness
        self.safariAccess = safariAccess
        self.pluginHealth = pluginHealth
    }
}

/// Complete pure input snapshot for computing R1 `SiteStatus` across all `effectivelyActive` adapters
/// (non-removed, non-suppressed bundled catalog defaults + saved imported documents; `038`, `080a`, `ADR-0098`).
public struct SiteStatusInput: Equatable, Hashable, Sendable {
    public let storeHealth: SensitiveStoreHealth
    public let consentStatus: ConsentStatus
    public let preferences: UserPreferencesRecord?
    public let filterRevision: FilterRevisionRecord?
    public let deviceSiteState: DeviceSiteStateRecord?
    public let importedSites: ImportedSiteRevisionRecord?
    public let catalog: SiteCatalog
    public let modelReadiness: ModelReadiness
    public let safariAccessBySite: [SiteId: SafariAccessState]
    public let pluginHealthBySite: [SiteId: PluginHealth]
    public let settingsPendingSiteIds: Set<SiteId>
    public let maxQuestionsPerDomain: Int

    public init(
        storeHealth: SensitiveStoreHealth = .healthy,
        consentStatus: ConsentStatus,
        preferences: UserPreferencesRecord?,
        filterRevision: FilterRevisionRecord?,
        deviceSiteState: DeviceSiteStateRecord?,
        importedSites: ImportedSiteRevisionRecord? = nil,
        catalog: SiteCatalog,
        modelReadiness: ModelReadiness,
        safariAccessBySite: [SiteId: SafariAccessState] = [:],
        pluginHealthBySite: [SiteId: PluginHealth] = [:],
        settingsPendingSiteIds: Set<SiteId> = [],
        maxQuestionsPerDomain: Int = ContractLimits.fixtureDefaults.questionsMaxMacOS
    ) {
        self.storeHealth = storeHealth
        self.consentStatus = consentStatus
        self.preferences = preferences
        self.filterRevision = filterRevision
        self.deviceSiteState = deviceSiteState
        self.importedSites = importedSites
        self.catalog = catalog
        self.modelReadiness = modelReadiness
        self.safariAccessBySite = safariAccessBySite
        self.pluginHealthBySite = pluginHealthBySite
        self.settingsPendingSiteIds = settingsPendingSiteIds
        self.maxQuestionsPerDomain = maxQuestionsPerDomain
    }
}

/// Pure evaluated site status snapshot shared by the containing app and extension popup (`038`).
public struct SiteStatusSnapshot: Equatable, Hashable, Sendable {
    public let globalFilteringEnabled: Bool
    public let consentStatus: ConsentStatus
    public let modelReadiness: ModelReadiness
    public let sites: [SiteStatusEntry]
    public let inactiveUnknownSiteIds: [SiteId]

    public init(
        globalFilteringEnabled: Bool,
        consentStatus: ConsentStatus,
        modelReadiness: ModelReadiness,
        sites: [SiteStatusEntry],
        inactiveUnknownSiteIds: [SiteId]
    ) {
        self.globalFilteringEnabled = globalFilteringEnabled
        self.consentStatus = consentStatus
        self.modelReadiness = modelReadiness
        self.sites = sites
        self.inactiveUnknownSiteIds = inactiveUnknownSiteIds
    }
}

/// Pure, deterministic R1 `SiteStatus` evaluator (`PURE-01`, `038`, section 6 item 5, section 7).
///
/// Precedence order:
/// 1. `Paused(locked | storageError | agreementMissing | filteringOff | settingsPending`
///    `| needsPreparation | warmingUp)`
/// 2. `Off` (user-disabled sites stay `Off` ahead of `ModelUnavailable`)
/// 3. `ModelUnavailable(ModelUnavailableReason)`
/// 4. `NeedsSafariAccess` (`notGranted` only; `unknown` never yields `NeedsSafariAccess` by itself)
/// 5. `Degraded(DegradedReason)`
/// 6. `On` (`.active`)
public enum SiteStatusEvaluator: Sendable {
    public static func evaluateSiteStatus(_ context: SiteEvaluationContext) -> SiteStatus {
        if let paused = pausedReason(context) {
            return .paused(paused)
        }
        guard context.isSiteEnabled else {
            return .off
        }
        if case .unavailable(let reason) = context.modelReadiness {
            return .modelUnavailable(reason)
        }
        if context.safariAccess == .notGranted {
            return .needsSafariAccess
        }
        if case .degraded(let reason) = context.pluginHealth {
            return .degraded(reason)
        }
        return .active
    }

    /// Counts active filter questions covering any domain in `domains`.
    public static func activeQuestionCount(
        forDomains domains: Set<RegistrableDomain>,
        in filterRevision: FilterRevisionRecord?,
        maxQuestions: Int = ContractLimits.fixtureDefaults.questionsMaxMacOS
    ) -> Int {
        guard let filterRevision else { return 0 }
        let total = filterRevision.filters.reduce(into: 0) { sum, filter in
            if filter.active && domains.contains(filter.domain) {
                sum += filter.questionIds.count
            }
        }
        return min(total, maxQuestions)
    }

    /// Counts active filter questions covering any canonical domain declared by `entry`.
    public static func activeQuestionCount(
        for entry: SiteCatalogEntry,
        in filterRevision: FilterRevisionRecord?,
        maxQuestions: Int = ContractLimits.fixtureDefaults.questionsMaxMacOS
    ) -> Int {
        activeQuestionCount(
            forDomains: Set(entry.matches.map(\.canonicalDomain)),
            in: filterRevision,
            maxQuestions: maxQuestions
        )
    }

    public static func evaluate(_ input: SiteStatusInput) throws(ContractDecodeError) -> SiteStatusSnapshot {
        let isHealthy = input.storeHealth == .healthy
        let globalEnabled = isHealthy ? (input.preferences?.globalFilteringEnabled ?? true) : false
        let seenIds = Set(input.deviceSiteState?.seenSiteIds ?? [])
        let activeBundled = ImportedSiteRevisionRecord.activeBundledSites(
            catalog: input.catalog,
            importedSites: isHealthy ? input.importedSites : nil
        )
        let savedImported = isHealthy ? (input.importedSites?.documents ?? []) : []

        var entries: [SiteStatusEntry] = []
        entries.reserveCapacity(activeBundled.count + savedImported.count)
        for site in activeBundled {
            entries.append(
                try evaluateBundledEntry(
                    site,
                    input: input,
                    isHealthy: isHealthy,
                    globalEnabled: globalEnabled,
                    seenIds: seenIds
                )
            )
        }
        for doc in savedImported {
            entries.append(
                try evaluateImportedEntry(
                    doc,
                    input: input,
                    isHealthy: isHealthy,
                    globalEnabled: globalEnabled,
                    seenIds: seenIds
                )
            )
        }

        let unknownIds =
            isHealthy
            ? PreferencesTransition.inactiveUnknownSiteChoices(
                in: input.preferences, catalog: input.catalog, importedSites: input.importedSites
            ).map(\.siteId)
            : []

        return SiteStatusSnapshot(
            globalFilteringEnabled: globalEnabled,
            consentStatus: input.consentStatus,
            modelReadiness: input.modelReadiness,
            sites: entries,
            inactiveUnknownSiteIds: unknownIds
        )
    }

    private static func evaluateBundledEntry(
        _ site: SiteCatalogEntry,
        input: SiteStatusInput,
        isHealthy: Bool,
        globalEnabled: Bool,
        seenIds: Set<SiteId>
    ) throws(ContractDecodeError) -> SiteStatusEntry {
        let isSiteEnabled = isHealthy ? (input.preferences?.isSiteEnabled(site.siteId) ?? true) : false
        let context = SiteEvaluationContext(
            storeHealth: input.storeHealth,
            consentStatus: input.consentStatus,
            globalFilteringEnabled: globalEnabled,
            isSiteEnabled: isSiteEnabled,
            settingsPending: input.settingsPendingSiteIds.contains(site.siteId),
            modelReadiness: input.modelReadiness,
            safariAccess: input.safariAccessBySite[site.siteId] ?? .unknown,
            pluginHealth: input.pluginHealthBySite[site.siteId] ?? .healthy
        )
        let activeQuestions =
            isHealthy
            ? activeQuestionCount(
                for: site, in: input.filterRevision, maxQuestions: input.maxQuestionsPerDomain)
            : 0
        return try SiteStatusEntry(
            siteId: site.siteId,
            status: evaluateSiteStatus(context),
            activeQuestions: activeQuestions,
            isNew: isHealthy ? !seenIds.contains(site.siteId) : false
        )
    }

    private static func evaluateImportedEntry(
        _ doc: ImportedSiteRecord,
        input: SiteStatusInput,
        isHealthy: Bool,
        globalEnabled: Bool,
        seenIds: Set<SiteId>
    ) throws(ContractDecodeError) -> SiteStatusEntry {
        if !doc.isSupportedFormat {
            return try SiteStatusEntry(
                siteId: doc.siteId,
                status: .unsupported(format: doc.format),
                activeQuestions: 0,
                isNew: isHealthy ? !seenIds.contains(doc.siteId) : false
            )
        }
        let isSiteEnabled = isHealthy ? (input.preferences?.isSiteEnabled(doc.siteId) ?? true) : false
        let context = SiteEvaluationContext(
            storeHealth: input.storeHealth,
            consentStatus: input.consentStatus,
            globalFilteringEnabled: globalEnabled,
            isSiteEnabled: isSiteEnabled,
            settingsPending: input.settingsPendingSiteIds.contains(doc.siteId),
            modelReadiness: input.modelReadiness,
            safariAccess: input.safariAccessBySite[doc.siteId] ?? .unknown,
            pluginHealth: input.pluginHealthBySite[doc.siteId] ?? .healthy
        )
        let activeQuestions =
            isHealthy
            ? activeQuestionCount(
                forDomains: Set(doc.registrableDomains),
                in: input.filterRevision,
                maxQuestions: input.maxQuestionsPerDomain
            )
            : 0
        return try SiteStatusEntry(
            siteId: doc.siteId,
            status: evaluateSiteStatus(context),
            activeQuestions: activeQuestions,
            isNew: isHealthy ? !seenIds.contains(doc.siteId) : false
        )
    }

    private static func pausedReason(_ context: SiteEvaluationContext) -> PausedReason? {
        switch context.storeHealth {
        case .locked:
            return .locked
        case .storageError:
            return .storageError
        case .healthy:
            break
        }
        if context.consentStatus != .current {
            return .agreementMissing
        }
        if !context.globalFilteringEnabled {
            return .filteringOff
        }
        if context.settingsPending {
            return .settingsPending
        }
        switch context.modelReadiness {
        case .needsPreparation:
            return .needsPreparation
        case .warmingUp:
            return .warmingUp
        case .ready, .unavailable:
            return nil
        }
    }
}
