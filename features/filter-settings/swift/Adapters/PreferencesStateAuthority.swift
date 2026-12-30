import FilterSettingsDomain
import Foundation
import SharedContracts

/// Result of persisting a revisioned `PreferencesCommand` through the protected App Group store (`038`).
public enum PreferencesCommandResult: Equatable, Sendable {
    case committed(revision: Int64, changed: Bool)
    case conflict(PreferencesConflict, currentRevision: Int64)
    case storageFailure(FilterSettingsStoreError)
}

/// Result of persisting a `MarkSeen(SiteId[])` control update to `DeviceSiteState` (`038`, `B8`).
public enum MarkSeenCommandResult: Equatable, Sendable {
    case committed(seenRevision: Int64, changed: Bool)
    case rejected(PreferencesConflict)
    case storageFailure(FilterSettingsStoreError)
}

/// Result of persisting a device-local `DecisionSettingsCommand` from the containing app (`040`, `040a`).
public enum DecisionSettingsCommandResult: Equatable, Sendable {
    case committed(
        revision: Int64,
        statsResetGeneration: Int64,
        waitSettings: DecisionWaitSettingsDTO,
        changed: Bool
    )
    case rejected(DecisionSettingsRejection, currentRevision: Int64)
    case storageFailure(FilterSettingsStoreError)
}

/// Result of persisting an `ImportedSiteCommand` from the containing app (`080a`, `081`, `ADR-0098`).
public enum ImportedSiteCommandResult: Equatable, Sendable {
    case committed(revision: Int64, changed: Bool)
    case rejected(ImportedSiteTransitionError, currentRevision: Int64)
    case forbiddenRole
    case storageFailure(FilterSettingsStoreError)
}

/// Authoritative native site status paired with the durable 6-component `EffectiveStateRevision` (`038`, `080a`).
public struct AuthoritativeSiteStatus: Equatable, Sendable {
    public let effectiveRevision: EffectiveStateRevision
    public let waitSettings: DecisionWaitSettingsDTO
    public let statsResetGeneration: Int64?
    public let snapshot: SiteStatusSnapshot
    public let importedSites: [ImportedSiteRecord]
    public let removedBundledSiteIds: [SiteId]

    public init(
        effectiveRevision: EffectiveStateRevision,
        waitSettings: DecisionWaitSettingsDTO,
        statsResetGeneration: Int64? = 0,
        snapshot: SiteStatusSnapshot,
        importedSites: [ImportedSiteRecord] = [],
        removedBundledSiteIds: [SiteId] = []
    ) {
        self.effectiveRevision = effectiveRevision
        self.waitSettings = waitSettings
        self.statsResetGeneration = statsResetGeneration
        self.snapshot = snapshot
        self.importedSites = importedSites
        self.removedBundledSiteIds = removedBundledSiteIds
    }
}

/// Stateless durable state authority shared by the containing app and Safari extension (`038`).
///
/// Reads directly from the protected App Group `Sensitive/` stores on every call and commits
/// preference mutations via exclusive POSIX compare-and-swap on `expectedRevision` (zero wall-clock
/// conflict resolution, zero cached authorization state).
public struct PreferencesStateAuthority: Sendable {
    private static let markSeenCASRetries = 8

    public let catalog: SiteCatalog
    private let preferencesStore: UserPreferencesFileStore
    private let filterStore: FilterRevisionFileStore
    private let decisionSettingsStore: DecisionSettingsFileStore
    private let deviceSiteStateStore: DeviceSiteStateFileStore
    private let importedSiteStore: ImportedSiteRevisionFileStore?

    public init(
        preferencesStore: UserPreferencesFileStore,
        filterStore: FilterRevisionFileStore,
        decisionSettingsStore: DecisionSettingsFileStore,
        deviceSiteStateStore: DeviceSiteStateFileStore,
        importedSiteStore: ImportedSiteRevisionFileStore? = nil,
        catalog: SiteCatalog
    ) {
        self.preferencesStore = preferencesStore
        self.filterStore = filterStore
        self.decisionSettingsStore = decisionSettingsStore
        self.deviceSiteStateStore = deviceSiteStateStore
        self.importedSiteStore = importedSiteStore
        self.catalog = catalog
    }

    /// Commits one revisioned global/per-site command against the protected App Group store (`B2`, `B6`).
    /// Never retries stale-revision conflicts internally: concurrent writers surface explicit conflicts.
    public func apply(
        _ command: PreferencesCommand,
        role: FilterSettingsWriteRole
    ) -> PreferencesCommandResult {
        let current: UserPreferencesRecord?
        switch preferencesStore.read() {
        case .success(.absent):
            current = nil
        case .success(.present(let record)):
            current = record
        case .failure(let error):
            return .storageFailure(error)
        }
        let currentRevision = current?.preferencesRevision ?? 0

        let importedState = readImportedSitesOptional()
        if case .failure(let error) = importedState {
            return .storageFailure(error)
        }
        let importedSites = (try? importedState.get()) ?? nil

        switch PreferencesTransition.apply(
            command: command,
            current: current,
            catalog: catalog,
            importedSites: importedSites
        ) {
        case .conflict(let conflict):
            return .conflict(conflict, currentRevision: currentRevision)
        case .unchanged(let unchanged):
            return .committed(revision: unchanged?.preferencesRevision ?? 0, changed: false)
        case .updated(let next):
            switch preferencesStore.write(next, expectedRevision: currentRevision, role: role) {
            case .success(let committed):
                return .committed(revision: committed.preferencesRevision, changed: true)
            case .failure(.revisionConflict(_, let actual)):
                let actualRevision = actual >= 0 ? actual : latestPreferencesRevisionFallback()
                return .conflict(
                    .staleRevision(expected: command.expectedRevision, actual: actualRevision),
                    currentRevision: actualRevision
                )
            case .failure(let error):
                return .storageFailure(error)
            }
        }
    }

    /// Records seen catalog sites in `DeviceSiteState` without touching `UserPreferences` (`B8`).
    public func markSeen(
        _ siteIds: [SiteId],
        role: FilterSettingsWriteRole
    ) -> MarkSeenCommandResult {
        var lastError: FilterSettingsStoreError = .revisionConflict(expected: 0, actual: 0)
        for _ in 0..<Self.markSeenCASRetries {
            guard let (current, importedSites) = readStateForMarkSeen(lastError: &lastError) else {
                return .storageFailure(lastError)
            }
            let currentRevision = current?.deviceSiteStateRevision ?? 0
            switch DeviceSiteStateTransition.markSeen(
                siteIds: siteIds,
                current: current,
                catalog: catalog,
                importedSites: importedSites
            ) {
            case .rejected(let conflict):
                return .rejected(conflict)
            case .unchanged(let unchanged):
                return .committed(seenRevision: unchanged?.deviceSiteStateRevision ?? 0, changed: false)
            case .updated(let next):
                switch deviceSiteStateStore.write(next, expectedRevision: currentRevision, role: role) {
                case .success(let committed):
                    return .committed(seenRevision: committed.deviceSiteStateRevision, changed: true)
                case .failure(.revisionConflict(let expected, let actual)):
                    lastError = .revisionConflict(expected: expected, actual: actual)
                    continue
                case .failure(let error):
                    return .storageFailure(error)
                }
            }
        }
        return .storageFailure(lastError)
    }

    private func readStateForMarkSeen(
        lastError: inout FilterSettingsStoreError
    ) -> (DeviceSiteStateRecord?, ImportedSiteRevisionRecord?)? {
        let current: DeviceSiteStateRecord?
        switch deviceSiteStateStore.read() {
        case .success(.absent): current = nil
        case .success(.present(let record)): current = record
        case .failure(let error):
            lastError = error
            return nil
        }
        switch readImportedSitesOptional() {
        case .success(let importedSites): return (current, importedSites)
        case .failure(let error):
            lastError = error
            return nil
        }
    }

    /// Computes live `EffectiveStateRevision`, `DecisionWaitSettingsDTO`, and typed `SiteStatusSnapshot`
    /// directly from the protected App Group `Sensitive/` stores (`B1`, `B3`, `B4`, `B5`, `B7`, `B8`).
    public func evaluateSiteStatus(
        consentStatus: ConsentStatus,
        consentRevision: Int64,
        consentStoreHealth: SensitiveStoreHealth = .healthy,
        modelReadiness: ModelReadiness,
        modelGeneration: Int64 = 0,
        safariAccess: [SiteSafariAccess] = [],
        pluginHealth: [SitePluginHealth] = [],
        settingsPendingSiteIds: Set<SiteId> = []
    ) throws(ContractDecodeError) -> AuthoritativeSiteStatus {
        let prefsState = readState(preferencesStore.read())
        let filterState = readState(filterStore.read())
        let decisionState = readState(decisionSettingsStore.read())
        let siteState = readState(deviceSiteStateStore.read())
        let importedState = importedSiteStore.map { readState($0.read()) } ?? (nil, .healthy)
        let storeHealth = SensitiveStoreHealth.combined([
            consentStoreHealth, prefsState.health, filterState.health,
            decisionState.health, siteState.health, importedState.health,
        ])
        let revision = try EffectiveStateRevision(
            preferencesRevision: prefsState.record?.preferencesRevision ?? 0,
            consentRevision: max(0, consentRevision),
            filterRevision: filterState.record?.filterRevision ?? 0,
            decisionSettingsRevision: decisionState.record?.decisionSettingsRevision ?? 0,
            modelGeneration: max(0, modelGeneration),
            importedSiteRevision: importedState.record?.importedSiteRevision ?? 0
        )
        let waitSettings = decisionState.record?.waitSettings ?? DecisionWaitSettingsDTO.r1Default
        let accessMap = Dictionary(
            safariAccess.map { ($0.siteId, $0.access) }, uniquingKeysWith: { _, latest in latest })
        let healthMap = Dictionary(
            pluginHealth.map { ($0.siteId, $0.health) }, uniquingKeysWith: { _, latest in latest })
        let snapshot = try SiteStatusEvaluator.evaluate(
            SiteStatusInput(
                storeHealth: storeHealth, consentStatus: consentStatus, preferences: prefsState.record,
                filterRevision: filterState.record, deviceSiteState: siteState.record,
                importedSites: importedState.record, catalog: catalog, modelReadiness: modelReadiness,
                safariAccessBySite: accessMap, pluginHealthBySite: healthMap,
                settingsPendingSiteIds: settingsPendingSiteIds
            )
        )
        let statsResetGeneration: Int64? =
            decisionState.health == .healthy ? (decisionState.record?.statsResetGeneration ?? 0) : nil
        let isHealthy = storeHealth == .healthy
        return AuthoritativeSiteStatus(
            effectiveRevision: revision,
            waitSettings: waitSettings,
            statsResetGeneration: statsResetGeneration,
            snapshot: snapshot,
            importedSites: isHealthy ? (importedState.record?.documents ?? []) : [],
            removedBundledSiteIds: isHealthy ? (importedState.record?.removedBundledSiteIds ?? []) : []
        )
    }

    /// Reads the live 6-component `EffectiveStateRevision` across all durable stores.
    public func currentEffectiveRevision(
        consentRevision: Int64,
        modelGeneration: Int64 = 0
    ) throws(ContractDecodeError) -> EffectiveStateRevision {
        let prefsState = readState(preferencesStore.read())
        let filterState = readState(filterStore.read())
        let decisionState = readState(decisionSettingsStore.read())
        let importedState: (record: ImportedSiteRevisionRecord?, health: SensitiveStoreHealth) =
            importedSiteStore.map { readState($0.read()) } ?? (nil, .healthy)
        return try EffectiveStateRevision(
            preferencesRevision: prefsState.record?.preferencesRevision ?? 0,
            consentRevision: max(0, consentRevision),
            filterRevision: filterState.record?.filterRevision ?? 0,
            decisionSettingsRevision: decisionState.record?.decisionSettingsRevision ?? 0,
            modelGeneration: max(0, modelGeneration),
            importedSiteRevision: importedState.record?.importedSiteRevision ?? 0
        )
    }
}

extension PreferencesStateAuthority {
    /// Reads the current `ImportedSiteRevisionRecord` from the protected App Group store (`080a`, `081`).
    public func readImportedSites() -> Result<
        FilterSettingsReadResult<ImportedSiteRevisionRecord>, FilterSettingsStoreError
    > {
        guard let importedSiteStore else { return .success(.absent) }
        return importedSiteStore.read()
    }

    /// Computes a confirmation preview for `RestoreDefaultSites` against live durable state (`081` B10).
    public func previewRestoreDefaults() -> RestoreDefaultsPreview {
        let current = (try? readImportedSitesOptional().get()) ?? nil
        return ImportedSiteTransition.previewRestoreDefaults(current: current, catalog: catalog)
    }

    /// Commits one `ImportedSiteCommand` exclusively from the containing app using fail-safe durable
    /// commit ordering: `ImportedSiteRevision` commits FIRST; `UserPreferences` cleanup runs SECOND (`ADR-0098`).
    public func apply(
        _ command: ImportedSiteCommand,
        role: FilterSettingsWriteRole
    ) -> ImportedSiteCommandResult {
        guard role == .containingApp else { return .forbiddenRole }
        guard let importedSiteStore else {
            return .storageFailure(.unavailable(reason: "imported-sites-store-not-configured"))
        }
        let current: ImportedSiteRevisionRecord?
        switch importedSiteStore.read() {
        case .success(.absent): current = nil
        case .success(.present(let record)): current = record
        case .failure(let error): return .storageFailure(error)
        }
        return commitImportedSiteCommand(
            command, current: current, importedSiteStore: importedSiteStore, role: role
        )
    }

    private func commitImportedSiteCommand(
        _ command: ImportedSiteCommand,
        current: ImportedSiteRevisionRecord?,
        importedSiteStore: ImportedSiteRevisionFileStore,
        role: FilterSettingsWriteRole
    ) -> ImportedSiteCommandResult {
        let currentRev = current?.importedSiteRevision ?? 0
        let requirePreferenceCleanup: Bool =
            if case .importConfirmed = command { true } else { false }
        switch ImportedSiteTransition.apply(command: command, current: current, catalog: catalog) {
        case .rejected(let rejection):
            return .rejected(rejection, currentRevision: currentRev)
        case .unchanged(let unchanged, let toClear):
            if let err = clearStoredSiteChoices(toClear, role: role), requirePreferenceCleanup {
                return .storageFailure(err)
            }
            return .committed(revision: unchanged?.importedSiteRevision ?? 0, changed: false)
        case .updated(let next, let toClear):
            switch importedSiteStore.write(next, expectedRevision: currentRev, role: role) {
            case .success(let committed):
                if let err = clearStoredSiteChoices(toClear, role: role), requirePreferenceCleanup {
                    return .storageFailure(err)
                }
                return .committed(revision: committed.importedSiteRevision, changed: true)
            case .failure(.revisionConflict(_, let actual)):
                let actualRev = actual >= 0 ? actual : latestImportedSitesRevisionFallback()
                return .rejected(
                    .staleRevision(expected: command.expectedRevision, actual: actualRev),
                    currentRevision: actualRev
                )
            case .failure(let error):
                return .storageFailure(error)
            }
        }
    }

    private func clearStoredSiteChoices(
        _ siteIds: Set<SiteId>,
        role: FilterSettingsWriteRole
    ) -> FilterSettingsStoreError? {
        guard !siteIds.isEmpty else { return nil }
        var lastError: FilterSettingsStoreError = .revisionConflict(expected: 0, actual: 0)
        for _ in 0..<Self.markSeenCASRetries {
            switch clearStoredSiteChoicesOnce(siteIds, role: role) {
            case .done: return nil
            case .retry(let conflict): lastError = conflict
            case .failed(let error): return error
            }
        }
        return lastError
    }

    private enum ClearChoicesStep {
        case done
        case retry(FilterSettingsStoreError)
        case failed(FilterSettingsStoreError)
    }

    private func clearStoredSiteChoicesOnce(
        _ siteIds: Set<SiteId>,
        role: FilterSettingsWriteRole
    ) -> ClearChoicesStep {
        let current: UserPreferencesRecord?
        switch preferencesStore.read() {
        case .success(.absent): current = nil
        case .success(.present(let record)): current = record
        case .failure(let error): return .failed(error)
        }
        switch PreferencesTransition.clearSiteChoices(siteIds, current: current) {
        case .unchanged: return .done
        case .conflict: return .failed(.corrupt)
        case .updated(let next):
            let writeRes = preferencesStore.write(
                next, expectedRevision: current?.preferencesRevision ?? 0, role: role
            )
            switch writeRes {
            case .success: return .done
            case .failure(.revisionConflict(let expected, let actual)):
                return .retry(.revisionConflict(expected: expected, actual: actual))
            case .failure(let error): return .failed(error)
            }
        }
    }

    private func readImportedSitesOptional() -> Result<
        ImportedSiteRevisionRecord?, FilterSettingsStoreError
    > {
        guard let importedSiteStore else { return .success(nil) }
        switch importedSiteStore.read() {
        case .success(.absent): return .success(nil)
        case .success(.present(let record)): return .success(record)
        case .failure(let error): return .failure(error)
        }
    }

    private func latestImportedSitesRevisionFallback() -> Int64 {
        if let importedSiteStore, case .success(.present(let latest)) = importedSiteStore.read() {
            return latest.importedSiteRevision
        }
        return 0
    }

    private func latestPreferencesRevisionFallback() -> Int64 {
        if case .success(.present(let latest)) = preferencesStore.read() {
            return latest.preferencesRevision
        }
        return 0
    }

    private func latestDecisionSettingsRevisionFallback() -> Int64 {
        if case .success(.present(let latest)) = decisionSettingsStore.read() {
            return latest.decisionSettingsRevision
        }
        return 0
    }

    private func readState<Record: Equatable & Sendable>(
        _ result: Result<FilterSettingsReadResult<Record>, FilterSettingsStoreError>
    ) -> (record: Record?, health: SensitiveStoreHealth) {
        switch result {
        case .success(.absent):
            return (nil, .healthy)
        case .success(.present(let record)):
            return (record, .healthy)
        case .failure(.locked):
            return (nil, .locked)
        case .failure:
            return (nil, .storageError)
        }
    }
}

extension PreferencesStateAuthority {
    /// Commits device-local `DecisionSettings` exclusively from the containing app (`040`, `040a`).
    /// Rejects non-app writers, out-of-range values, and stale `expectedRevision` conflicts without writing.
    public func apply(
        _ command: DecisionSettingsCommand,
        role: FilterSettingsWriteRole
    ) -> DecisionSettingsCommandResult {
        switch decisionSettingsStore.read() {
        case .failure(let error):
            return .storageFailure(error)
        case .success(let readResult):
            let current: DecisionSettingsRecord? =
                if case .present(let record) = readResult { record } else { nil }
            return commitDecisionSettings(command, current: current, role: role)
        }
    }

    private func commitDecisionSettings(
        _ command: DecisionSettingsCommand,
        current: DecisionSettingsRecord?,
        role: FilterSettingsWriteRole
    ) -> DecisionSettingsCommandResult {
        let currentRevision = current?.decisionSettingsRevision ?? 0
        let currentStatsGen = current?.statsResetGeneration ?? 0
        guard role == .containingApp else {
            return .rejected(.forbiddenRole, currentRevision: currentRevision)
        }
        switch DecisionSettingsTransition.apply(command: command, current: current) {
        case .rejected(let rejection):
            return .rejected(rejection, currentRevision: currentRevision)
        case .unchanged(let waitSettings):
            return .committed(
                revision: currentRevision,
                statsResetGeneration: currentStatsGen,
                waitSettings: waitSettings,
                changed: false
            )
        case .updated(let next):
            return persistDecisionSettings(
                next,
                expectedRevision: currentRevision,
                commandRevision: command.expectedRevision,
                role: role
            )
        }
    }

    private func persistDecisionSettings(
        _ next: DecisionSettingsRecord,
        expectedRevision: Int64,
        commandRevision: Int64,
        role: FilterSettingsWriteRole
    ) -> DecisionSettingsCommandResult {
        switch decisionSettingsStore.write(next, expectedRevision: expectedRevision, role: role) {
        case .success(let committed):
            return .committed(
                revision: committed.decisionSettingsRevision,
                statsResetGeneration: committed.statsResetGeneration,
                waitSettings: committed.waitSettings,
                changed: true
            )
        case .failure(.revisionConflict(_, let actual)):
            let actualRevision = actual >= 0 ? actual : latestDecisionSettingsRevisionFallback()
            return .rejected(
                .staleRevision(expected: commandRevision, actual: actualRevision),
                currentRevision: actualRevision
            )
        case .failure(let error):
            return .storageFailure(error)
        }
    }
}
