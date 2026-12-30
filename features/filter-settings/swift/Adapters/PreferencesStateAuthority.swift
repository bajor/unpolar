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

/// Authoritative native site status paired with the durable 5-component `EffectiveStateRevision` (`038`).
public struct AuthoritativeSiteStatus: Equatable, Sendable {
    public let effectiveRevision: EffectiveStateRevision
    public let waitSettings: DecisionWaitSettingsDTO
    public let statsResetGeneration: Int64?
    public let snapshot: SiteStatusSnapshot

    public init(
        effectiveRevision: EffectiveStateRevision,
        waitSettings: DecisionWaitSettingsDTO,
        statsResetGeneration: Int64? = 0,
        snapshot: SiteStatusSnapshot
    ) {
        self.effectiveRevision = effectiveRevision
        self.waitSettings = waitSettings
        self.statsResetGeneration = statsResetGeneration
        self.snapshot = snapshot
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

    public init(
        preferencesStore: UserPreferencesFileStore,
        filterStore: FilterRevisionFileStore,
        decisionSettingsStore: DecisionSettingsFileStore,
        deviceSiteStateStore: DeviceSiteStateFileStore,
        catalog: SiteCatalog
    ) {
        self.preferencesStore = preferencesStore
        self.filterStore = filterStore
        self.decisionSettingsStore = decisionSettingsStore
        self.deviceSiteStateStore = deviceSiteStateStore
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

        switch PreferencesTransition.apply(command: command, current: current, catalog: catalog) {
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
            let current: DeviceSiteStateRecord?
            switch deviceSiteStateStore.read() {
            case .success(.absent):
                current = nil
            case .success(.present(let record)):
                current = record
            case .failure(let error):
                return .storageFailure(error)
            }
            let currentRevision = current?.deviceSiteStateRevision ?? 0
            switch DeviceSiteStateTransition.markSeen(siteIds: siteIds, current: current, catalog: catalog) {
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

        let storeHealth = SensitiveStoreHealth.combined([
            consentStoreHealth,
            prefsState.health,
            filterState.health,
            decisionState.health,
            siteState.health,
        ])
        let revision = try EffectiveStateRevision(
            preferencesRevision: prefsState.record?.preferencesRevision ?? 0,
            consentRevision: max(0, consentRevision),
            filterRevision: filterState.record?.filterRevision ?? 0,
            decisionSettingsRevision: decisionState.record?.decisionSettingsRevision ?? 0,
            modelGeneration: max(0, modelGeneration)
        )
        let waitSettings = decisionState.record?.waitSettings ?? DecisionWaitSettingsDTO.r1Default
        let accessMap = Dictionary(
            safariAccess.map { ($0.siteId, $0.access) }, uniquingKeysWith: { _, latest in latest }
        )
        let healthMap = Dictionary(
            pluginHealth.map { ($0.siteId, $0.health) }, uniquingKeysWith: { _, latest in latest }
        )

        let snapshot = try SiteStatusEvaluator.evaluate(
            SiteStatusInput(
                storeHealth: storeHealth,
                consentStatus: consentStatus,
                preferences: prefsState.record,
                filterRevision: filterState.record,
                deviceSiteState: siteState.record,
                catalog: catalog,
                modelReadiness: modelReadiness,
                safariAccessBySite: accessMap,
                pluginHealthBySite: healthMap,
                settingsPendingSiteIds: settingsPendingSiteIds
            )
        )
        let statsResetGeneration: Int64? =
            decisionState.health == .healthy ? (decisionState.record?.statsResetGeneration ?? 0) : nil
        return AuthoritativeSiteStatus(
            effectiveRevision: revision,
            waitSettings: waitSettings,
            statsResetGeneration: statsResetGeneration,
            snapshot: snapshot
        )
    }

    /// Reads the live 5-component `EffectiveStateRevision` across all durable stores.
    public func currentEffectiveRevision(
        consentRevision: Int64,
        modelGeneration: Int64 = 0
    ) throws(ContractDecodeError) -> EffectiveStateRevision {
        let prefsState = readState(preferencesStore.read())
        let filterState = readState(filterStore.read())
        let decisionState = readState(decisionSettingsStore.read())
        return try EffectiveStateRevision(
            preferencesRevision: prefsState.record?.preferencesRevision ?? 0,
            consentRevision: max(0, consentRevision),
            filterRevision: filterState.record?.filterRevision ?? 0,
            decisionSettingsRevision: decisionState.record?.decisionSettingsRevision ?? 0,
            modelGeneration: max(0, modelGeneration)
        )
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

    private static func defaultWaitSettings() throws(ContractDecodeError) -> DecisionWaitSettingsDTO {
        DecisionWaitSettingsDTO.r1Default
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
