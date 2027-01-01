import FilterSettingsDomain
import Foundation

/// Optional caller-known monotonic revision watermarks passed into `LocalDataResetAuthority` so
/// corrupt or unreadable files never fall back below an already-observed revision (`041a`, `B3`).
public struct CachedLocalRevisions: Equatable, Sendable {
    public let preferencesRevision: Int64
    public let filterRevision: Int64
    public let decisionSettingsRevision: Int64
    public let statsResetGeneration: Int64
    public let importedSiteRevision: Int64
    public let deviceSiteStateRevision: Int64

    public init(
        preferencesRevision: Int64 = 0,
        filterRevision: Int64 = 0,
        decisionSettingsRevision: Int64 = 0,
        statsResetGeneration: Int64 = 0,
        importedSiteRevision: Int64 = 0,
        deviceSiteStateRevision: Int64 = 0
    ) {
        self.preferencesRevision = max(0, preferencesRevision)
        self.filterRevision = max(0, filterRevision)
        self.decisionSettingsRevision = max(0, decisionSettingsRevision)
        self.statsResetGeneration = max(0, statsResetGeneration)
        self.importedSiteRevision = max(0, importedSiteRevision)
        self.deviceSiteStateRevision = max(0, deviceSiteStateRevision)
    }

    public static let zero = CachedLocalRevisions()
}

/// Per-entity result recorded during a confirmed local reset (`041a` Deliver #4, `B3`).
public enum LocalDataResetEntityStatus: Equatable, Sendable {
    case overwrittenAtomically(revision: Int64)
    case unlinkedFallbackOnNoSpace
}

/// Completed atomic local reset summary carrying strictly positive post-reset revisions (`041a`, `B3`).
public struct LocalDataResetSummary: Equatable, Sendable {
    public let filterRevision: Int64
    public let decisionSettingsRevision: Int64
    public let statsResetGeneration: Int64
    public let preferencesRevision: Int64
    public let importedSiteRevision: Int64
    public let deviceSiteStateRevision: Int64
}

/// Partial/last-resort `ENOSPC` summary reporting which entities completed atomically vs fell back
/// to last-resort `unlink(2)` cleanup (`041a` Deliver #4).
public struct LocalDataResetNoSpaceSummary: Equatable, Sendable {
    public let filterRevision: LocalDataResetEntityStatus
    public let decisionSettings: LocalDataResetEntityStatus
    public let userPreferences: LocalDataResetEntityStatus
    public let importedSites: LocalDataResetEntityStatus
    public let deviceSiteState: LocalDataResetEntityStatus
}

/// Closed outcome for a user-confirmed "Delete all local filters and reset settings" operation (`041a`).
public enum LocalDataResetOutcome: Equatable, Sendable {
    case completed(LocalDataResetSummary)
    case completedWithNoSpaceFallback(LocalDataResetNoSpaceSummary)
    case forbiddenRole
    case failed(FilterSettingsStoreError)
}

/// Feature-owned coordinator executing task `041a`'s confirmed local reset across all five
/// `filter-settings` `Sensitive/` entity stores plus `inference-stats-g*.json` pruning without
/// ever touching the `consent` record (`REQ-SENSITIVE-BY-DEFAULT`, section `9`, section `31.5`).
public struct LocalDataResetAuthority: Sendable {
    private let filterStore: FilterRevisionFileStore
    private let decisionSettingsStore: DecisionSettingsFileStore
    private let preferencesStore: UserPreferencesFileStore
    private let importedSitesStore: ImportedSiteRevisionFileStore
    private let deviceSiteStateStore: DeviceSiteStateFileStore
    private let inferenceStatsStore: InferenceStatsFileStore
    private let tempFileWriter: (@Sendable ([UInt8], URL) -> FilterSettingsStoreError?)?

    public init(
        filterStore: FilterRevisionFileStore,
        decisionSettingsStore: DecisionSettingsFileStore,
        preferencesStore: UserPreferencesFileStore,
        importedSitesStore: ImportedSiteRevisionFileStore,
        deviceSiteStateStore: DeviceSiteStateFileStore,
        inferenceStatsStore: InferenceStatsFileStore
    ) {
        self.init(
            filterStore: filterStore,
            decisionSettingsStore: decisionSettingsStore,
            preferencesStore: preferencesStore,
            importedSitesStore: importedSitesStore,
            deviceSiteStateStore: deviceSiteStateStore,
            inferenceStatsStore: inferenceStatsStore,
            tempFileWriter: nil
        )
    }

    init(
        filterStore: FilterRevisionFileStore,
        decisionSettingsStore: DecisionSettingsFileStore,
        preferencesStore: UserPreferencesFileStore,
        importedSitesStore: ImportedSiteRevisionFileStore,
        deviceSiteStateStore: DeviceSiteStateFileStore,
        inferenceStatsStore: InferenceStatsFileStore,
        tempFileWriter: (@Sendable ([UInt8], URL) -> FilterSettingsStoreError?)?
    ) {
        self.filterStore = filterStore
        self.decisionSettingsStore = decisionSettingsStore
        self.preferencesStore = preferencesStore
        self.importedSitesStore = importedSitesStore
        self.deviceSiteStateStore = deviceSiteStateStore
        self.inferenceStatsStore = inferenceStatsStore
        self.tempFileWriter = tempFileWriter
    }

    /// Atomically overwrites every device-local filter/settings entity with clean empty defaults at
    /// `previousRevision + 1` (or strictly positive monotonic fallback on corrupt files), prunes
    /// prior `inference-stats-g*.json` files, and maps `ENOSPC` explicitly with `unlink(2)` fallback.
    public func resetAllLocalData(
        role: FilterSettingsWriteRole,
        cachedRevisions: CachedLocalRevisions = .zero,
        floorTimestampMs: Int64 = max(1, Int64(Date().timeIntervalSince1970 * 1000))
    ) -> LocalDataResetOutcome {
        guard role == .containingApp else { return .forbiddenRole }
        let safeFloorMs = max(1, floorTimestampMs)

        let filterRes = filterStore.resetAtomicallyInternal(
            options: makeOptions(
                role: role, cachedRev: cachedRevisions.filterRevision, floorMs: safeFloorMs
            )
        )
        let decisionRes = decisionSettingsStore.resetAtomicallyInternal(
            options: makeOptions(
                role: role,
                cachedRev: cachedRevisions.decisionSettingsRevision,
                cachedStatsGen: cachedRevisions.statsResetGeneration,
                floorMs: safeFloorMs
            )
        )
        let prefsRes = preferencesStore.resetAtomicallyInternal(
            options: makeOptions(
                role: role, cachedRev: cachedRevisions.preferencesRevision, floorMs: safeFloorMs
            )
        )
        let importedRes = importedSitesStore.resetAtomicallyInternal(
            options: makeOptions(
                role: role, cachedRev: cachedRevisions.importedSiteRevision, floorMs: safeFloorMs
            )
        )
        let siteStateRes = deviceSiteStateStore.resetAtomicallyInternal(
            options: makeOptions(
                role: role, cachedRev: cachedRevisions.deviceSiteStateRevision, floorMs: safeFloorMs
            )
        )

        pruneStatsAfterDecisionReset(decisionRes)
        return summarize(
            filterRes: filterRes,
            decisionRes: decisionRes,
            prefsRes: prefsRes,
            importedRes: importedRes,
            siteStateRes: siteStateRes
        )
    }

    private func makeOptions(
        role: FilterSettingsWriteRole,
        cachedRev: Int64,
        cachedStatsGen: Int64 = 0,
        floorMs: Int64
    ) -> EntityResetOptions {
        EntityResetOptions(
            role: role,
            cachedOrBootRevision: cachedRev,
            cachedOrBootStatsResetGeneration: cachedStatsGen,
            floorTimestampMs: floorMs,
            allowNoSpaceUnlinkFallback: true,
            tempFileWriter: tempFileWriter
        )
    }

    private func pruneStatsAfterDecisionReset(
        _ decisionRes: Result<DecisionSettingsRecord, FilterSettingsStoreError>
    ) {
        switch decisionRes {
        case .success(let decision):
            inferenceStatsStore.pruneOlderGenerations(below: decision.statsResetGeneration)
        case .failure(.noSpace):
            inferenceStatsStore.pruneAllGenerations()
        case .failure:
            break
        }
    }

    private func summarize(
        filterRes: Result<FilterRevisionRecord, FilterSettingsStoreError>,
        decisionRes: Result<DecisionSettingsRecord, FilterSettingsStoreError>,
        prefsRes: Result<UserPreferencesRecord, FilterSettingsStoreError>,
        importedRes: Result<ImportedSiteRevisionRecord, FilterSettingsStoreError>,
        siteStateRes: Result<DeviceSiteStateRecord, FilterSettingsStoreError>
    ) -> LocalDataResetOutcome {
        if let completed = buildCompletedSummary(
            filterRes: filterRes,
            decisionRes: decisionRes,
            prefsRes: prefsRes,
            importedRes: importedRes,
            siteStateRes: siteStateRes
        ) {
            return .completed(completed)
        }

        let hardErrors: [FilterSettingsStoreError] = [
            nonNoSpaceError(filterRes),
            nonNoSpaceError(decisionRes),
            nonNoSpaceError(prefsRes),
            nonNoSpaceError(importedRes),
            nonNoSpaceError(siteStateRes),
        ].compactMap(\.self)
        if let firstHard = hardErrors.first {
            return .failed(firstHard)
        }

        return .completedWithNoSpaceFallback(
            LocalDataResetNoSpaceSummary(
                filterRevision: mapStatus(filterRes, revision: \.filterRevision),
                decisionSettings: mapStatus(decisionRes, revision: \.decisionSettingsRevision),
                userPreferences: mapStatus(prefsRes, revision: \.preferencesRevision),
                importedSites: mapStatus(importedRes, revision: \.importedSiteRevision),
                deviceSiteState: mapStatus(siteStateRes, revision: \.deviceSiteStateRevision)
            )
        )
    }

    private func buildCompletedSummary(
        filterRes: Result<FilterRevisionRecord, FilterSettingsStoreError>,
        decisionRes: Result<DecisionSettingsRecord, FilterSettingsStoreError>,
        prefsRes: Result<UserPreferencesRecord, FilterSettingsStoreError>,
        importedRes: Result<ImportedSiteRevisionRecord, FilterSettingsStoreError>,
        siteStateRes: Result<DeviceSiteStateRecord, FilterSettingsStoreError>
    ) -> LocalDataResetSummary? {
        guard case .success(let filters) = filterRes,
            case .success(let decision) = decisionRes,
            case .success(let prefs) = prefsRes,
            case .success(let imported) = importedRes,
            case .success(let siteState) = siteStateRes
        else { return nil }
        return LocalDataResetSummary(
            filterRevision: filters.filterRevision,
            decisionSettingsRevision: decision.decisionSettingsRevision,
            statsResetGeneration: decision.statsResetGeneration,
            preferencesRevision: prefs.preferencesRevision,
            importedSiteRevision: imported.importedSiteRevision,
            deviceSiteStateRevision: siteState.deviceSiteStateRevision
        )
    }

    private func nonNoSpaceError<Record>(
        _ result: Result<Record, FilterSettingsStoreError>
    ) -> FilterSettingsStoreError? {
        if case .failure(let error) = result, error != .noSpace {
            return error
        }
        return nil
    }

    private func mapStatus<Record>(
        _ result: Result<Record, FilterSettingsStoreError>,
        revision: (Record) -> Int64
    ) -> LocalDataResetEntityStatus {
        switch result {
        case .success(let record):
            return .overwrittenAtomically(revision: revision(record))
        case .failure:
            return .unlinkedFallbackOnNoSpace
        }
    }
}
