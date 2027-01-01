import FilterSettingsComposition
import Foundation

/// User-facing status reported after confirming "Delete all local filters and reset settings" (`041a`).
public enum AppLocalResetStatus: Equatable, Sendable {
    case succeeded(FilterSettingsStoreComposition.ResetSummary)
    case completedWithNoSpaceFallback(FilterSettingsStoreComposition.ResetNoSpaceSummary)
    case failed(FilterSettingsStoreComposition.StoreError)
}

extension AppSiteSettingsController {
    /// Canonical domains of currently enabled built-in sites derived from the generated `SiteCatalog` (`SITE-01`).
    public var enabledBuiltInDomains: [String] {
        let domainBySiteId = Dictionary(
            uniqueKeysWithValues: source.preferencesAuthority.catalog.sites.compactMap { entry in
                entry.matches.first.map { (entry.siteId, $0.canonicalDomain.rawValue) }
            }
        )
        return snapshot.sites
            .filter { !$0.isImported && $0.switchPresentation.isChecked }
            .map { domainBySiteId[$0.siteId] ?? $0.name }
    }

    /// Executes the confirmed local reset of all device-local `filter-settings` entities
    /// (`FilterRevision`, `DecisionSettings` with incremented `statsResetGeneration`, `UserPreferences`,
    /// `ImportedSiteRevision`, `DeviceSiteState`) plus `Sensitive/inference-stats-g*.json` pruning
    /// without touching `ConsentRecord` (`041a` Deliver #4, `B2`, `B3`, `REQ-SENSITIVE-BY-DEFAULT`).
    ///
    /// Deliberately remains callable when consent is withdrawn or outdated (`B2`), while keeping
    /// Safari extension reading and filtering refused until a new acceptance is recorded.
    @discardableResult
    public func confirmDeleteAllLocalData(
        floorTimestampMs: Int64? = nil
    ) -> AppLocalResetStatus {
        let cached = FilterSettingsStoreComposition.ResetCachedRevisions(
            preferencesRevision: snapshot.effectiveRevision.preferencesRevision,
            filterRevision: snapshot.effectiveRevision.filterRevision,
            decisionSettingsRevision: snapshot.effectiveRevision.decisionSettingsRevision,
            statsResetGeneration: snapshot.statsResetGeneration ?? 0,
            importedSiteRevision: snapshot.effectiveRevision.importedSiteRevision,
            deviceSiteStateRevision: 0
        )
        let resolvedFloorMs = floorTimestampMs ?? max(1, Int64(Date().timeIntervalSince1970 * 1000))
        let outcome = source.localDataResetAuthority.resetAllLocalData(
            role: FilterSettingsStoreComposition.containingAppRole,
            cachedRevisions: cached,
            floorTimestampMs: resolvedFloorMs
        )
        let status: AppLocalResetStatus
        switch outcome {
        case .completed(let summary):
            clearTransientEditingStateAfterReset()
            status = .succeeded(summary)
        case .completedWithNoSpaceFallback(let summary):
            clearTransientEditingStateAfterReset()
            status = .completedWithNoSpaceFallback(summary)
        case .forbiddenRole:
            status = .failed(.unavailable(reason: "forbidden_role"))
        case .failed(let error):
            status = .failed(error)
        }
        localResetStatus = status
        refresh(syncDraftInputs: true)
        #if DEBUG
            UnpolarFixtureSettingsSupport.cleanupSandboxSubdirIfRequested(
                arguments: ProcessInfo.processInfo.arguments,
                flag: "--unpolar-fixture-cleanup-on-local-reset"
            )
        #endif
        return status
    }

    private func clearTransientEditingStateAfterReset() {
        preferencesAlert = nil
        decisionSettingsError = nil
        pastedDocumentInput = ""
        pendingImport = nil
        importRefusal = nil
        pendingRemovalSite = nil
        restoreDefaultsPreview = nil
    }
}
