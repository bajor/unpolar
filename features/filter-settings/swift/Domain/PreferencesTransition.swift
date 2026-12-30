import SharedContracts

/// Pure R1 preference mutation commands with explicit compare-and-swap revisions (`038`, `ADR-0041`).
/// No release includes a `SetCollection` command (`ADR-0081`); imported-site `AdoptCatalog` waits for R5.
public enum PreferencesCommand: Equatable, Hashable, Sendable {
    case setFiltering(enabled: Bool, expectedRevision: Int64)
    case setSiteFiltering(siteId: SiteId, enabled: Bool, expectedRevision: Int64)

    public var expectedRevision: Int64 {
        switch self {
        case .setFiltering(_, let expectedRevision), .setSiteFiltering(_, _, let expectedRevision):
            return expectedRevision
        }
    }
}

/// Explicit typed conflict/rejection reasons returned by pure preference and device-site transitions (`038`).
public enum PreferencesConflict: Error, Equatable, Hashable, Sendable {
    case staleRevision(expected: Int64, actual: Int64)
    case unknownSite(SiteId)
    case boundExceeded
    case revisionOverflow

    /// Exact wire mapping for `SetFilteringResponse.conflictReason` (`CON-01`).
    public var wireConflictReason: RevisionConflictReason {
        switch self {
        case .staleRevision:
            return .staleRevision
        case .unknownSite:
            return .unknownSite
        case .boundExceeded, .revisionOverflow:
            return .storageError
        }
    }
}

/// Pure result of evaluating one `PreferencesCommand` against current preferences and the site catalog.
public enum PreferencesTransitionOutcome: Equatable, Hashable, Sendable {
    case updated(UserPreferencesRecord)
    case unchanged(UserPreferencesRecord?)
    case conflict(PreferencesConflict)
}

/// Pure, deterministic preference state transitions (`PURE-01`, `038`, `ADR-0041`).
///
/// Rules:
/// - Filtering and every site without a stored choice default to `on`.
/// - Stale `expectedRevision` values fail explicitly with `.staleRevision` (never wall-clock LWW).
/// - `SetSiteFiltering` accepts only catalog-derived `SiteId`s while preserving unknown future IDs untouched.
public enum PreferencesTransition: Sendable {
    public static func apply(
        command: PreferencesCommand,
        current: UserPreferencesRecord?,
        catalog: SiteCatalog,
        importedSites: ImportedSiteRevisionRecord? = nil
    ) -> PreferencesTransitionOutcome {
        let currentRevision = current?.preferencesRevision ?? 0
        guard command.expectedRevision == currentRevision else {
            return .conflict(.staleRevision(expected: command.expectedRevision, actual: currentRevision))
        }
        guard currentRevision < EffectiveStateRevision.maxSafeRevision else {
            return .conflict(.revisionOverflow)
        }
        switch command {
        case .setFiltering(let enabled, _):
            return applyGlobalFiltering(enabled: enabled, current: current, currentRevision: currentRevision)
        case .setSiteFiltering(let siteId, let enabled, _):
            let activeIds = ImportedSiteRevisionRecord.activeSiteIds(
                catalog: catalog, importedSites: importedSites)
            return applySiteFiltering(
                siteId: siteId,
                enabled: enabled,
                current: current,
                currentRevision: currentRevision,
                activeIds: activeIds
            )
        }
    }

    /// Removes stored site choices for removed/restored/re-imported `SiteId`s after committing
    /// `ImportedSiteRevision` (`ADR-0098` fail-safe durable commit ordering).
    public static func clearSiteChoices(
        _ siteIds: Set<SiteId>,
        current: UserPreferencesRecord?
    ) -> PreferencesTransitionOutcome {
        guard !siteIds.isEmpty, let current else {
            return .unchanged(current)
        }
        let filtered = current.siteChoices.filter { !siteIds.contains($0.siteId) }
        guard filtered.count != current.siteChoices.count else {
            return .unchanged(current)
        }
        guard current.preferencesRevision < EffectiveStateRevision.maxSafeRevision else {
            return .conflict(.revisionOverflow)
        }
        return buildUpdatedRecord(
            nextRevision: current.preferencesRevision + 1,
            globalFilteringEnabled: current.globalFilteringEnabled,
            siteChoices: filtered
        )
    }

    /// Stored choices whose `SiteId` is absent from all `effectivelyActive` adapters (preserved inactive).
    public static func inactiveUnknownSiteChoices(
        in current: UserPreferencesRecord?,
        catalog: SiteCatalog,
        importedSites: ImportedSiteRevisionRecord? = nil
    ) -> [SitePreferenceEntry] {
        guard let current else { return [] }
        let knownIds = ImportedSiteRevisionRecord.activeSiteIds(
            catalog: catalog, importedSites: importedSites)
        return current.siteChoices.filter { !knownIds.contains($0.siteId) }
    }

    private static func applyGlobalFiltering(
        enabled: Bool,
        current: UserPreferencesRecord?,
        currentRevision: Int64
    ) -> PreferencesTransitionOutcome {
        let currentGlobal = current?.globalFilteringEnabled ?? true
        guard currentGlobal != enabled else {
            return .unchanged(current)
        }
        return buildUpdatedRecord(
            nextRevision: currentRevision + 1,
            globalFilteringEnabled: enabled,
            siteChoices: current?.siteChoices ?? []
        )
    }

    private static func applySiteFiltering(
        siteId: SiteId,
        enabled: Bool,
        current: UserPreferencesRecord?,
        currentRevision: Int64,
        activeIds: Set<SiteId>
    ) -> PreferencesTransitionOutcome {
        guard activeIds.contains(siteId) else {
            return .conflict(.unknownSite(siteId))
        }
        let existingChoices = current?.siteChoices ?? []
        if let existing = existingChoices.first(where: { $0.siteId == siteId }), existing.enabled == enabled {
            return .unchanged(current)
        }
        let retainedChoices = existingChoices.filter { $0.siteId != siteId }
        let nextChoices = retainedChoices + [SitePreferenceEntry(siteId: siteId, enabled: enabled)]
        return buildUpdatedRecord(
            nextRevision: currentRevision + 1,
            globalFilteringEnabled: current?.globalFilteringEnabled ?? true,
            siteChoices: nextChoices
        )
    }

    private static func buildUpdatedRecord(
        nextRevision: Int64,
        globalFilteringEnabled: Bool,
        siteChoices: [SitePreferenceEntry]
    ) -> PreferencesTransitionOutcome {
        do {
            let record = try UserPreferencesRecord(
                schemaVersion: FilterSettingsStoreSchema.currentVersion,
                preferencesRevision: nextRevision,
                globalFilteringEnabled: globalFilteringEnabled,
                siteChoices: siteChoices
            )
            return .updated(record)
        } catch .boundExceeded {
            return .conflict(.boundExceeded)
        } catch {
            return .conflict(.revisionOverflow)
        }
    }
}

/// Pure result of applying `MarkSeen(SiteId[])` to device-local `DeviceSiteStateRecord` (`038-bdd` B8).
public enum DeviceSiteStateTransitionOutcome: Equatable, Hashable, Sendable {
    case updated(DeviceSiteStateRecord)
    case unchanged(DeviceSiteStateRecord?)
    case rejected(PreferencesConflict)
}

/// Pure, deterministic device-local `MarkSeen` transition outside `EffectiveStateRevision` (`038`, `B8`).
public enum DeviceSiteStateTransition: Sendable {
    public static func markSeen(
        siteIds: [SiteId],
        current: DeviceSiteStateRecord?,
        catalog: SiteCatalog,
        importedSites: ImportedSiteRevisionRecord? = nil
    ) -> DeviceSiteStateTransitionOutcome {
        let activeIds = ImportedSiteRevisionRecord.activeSiteIds(
            catalog: catalog, importedSites: importedSites)
        for siteId in siteIds where !activeIds.contains(siteId) {
            return .rejected(.unknownSite(siteId))
        }
        let existing = Set(current?.seenSiteIds ?? [])
        let merged = existing.union(siteIds)
        guard merged.count > existing.count else {
            return .unchanged(current)
        }
        let currentRevision = current?.deviceSiteStateRevision ?? 0
        guard currentRevision < EffectiveStateRevision.maxSafeRevision else {
            return .rejected(.revisionOverflow)
        }
        do {
            let next = try DeviceSiteStateRecord(
                schemaVersion: FilterSettingsStoreSchema.currentVersion,
                deviceSiteStateRevision: currentRevision + 1,
                seenSiteIds: Array(merged)
            )
            return .updated(next)
        } catch .boundExceeded {
            return .rejected(.boundExceeded)
        } catch {
            return .rejected(.revisionOverflow)
        }
    }
}
