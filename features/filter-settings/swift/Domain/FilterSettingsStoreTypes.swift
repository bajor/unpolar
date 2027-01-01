import SharedContracts

/// Explicit schema version and file-name constants for `filter-settings` stores (`030`, `058`).
public enum FilterSettingsStoreSchema: Sendable {
    public static let currentVersion = 1
    public static let decisionSettingsV1SchemaVersion = 1
    public static let decisionSettingsSchemaVersion = 2
    public static let inferenceStatsSchemaVersion = 1
    public static let subdirectoryName = "Sensitive"
    public static let userPreferencesFileName = "user-preferences.v1.json"
    public static let filterRevisionFileName = "filter-revision.v1.json"
    public static let decisionSettingsFileName = "decision-settings.v1.json"
    public static let deviceSiteStateFileName = "device-site-state.v1.json"
    public static let inferenceStatsFilePrefix = "inference-stats-g"
    public static let importedSitesFileName = "imported-sites.v1.json"
    public static let maxSavedFilters = 1024
    public static let maxSiteChoices = 256
    public static let maxSeenSiteIds = 256
    public static let maxImportedSites = 32
    public static let maxQuestionsPerFilter = 9

    public static func inferenceStatsFileName(generation: Int64) -> String {
        "\(inferenceStatsFilePrefix)\(generation).json"
    }
}

/// Pure monotonic watermark calculator used when a confirmed local reset encounters a corrupt or
/// unreadable persisted file (`041a` Deliver #4, `B3`).
public enum MonotonicResetWatermark: Sendable {
    /// Resolves a strictly positive previous-revision watermark so `previousRevision + 1` is always
    /// strictly greater than `0`, any observed slot number, any cached/boot revision, and any floor
    /// timestamp in milliseconds, while staying within `EffectiveStateRevision.maxSafeRevision - 1`.
    public static func resolveCorruptPreviousRevision(
        highestSlot: Int64,
        cachedOrBootRevision: Int64,
        floorTimestampMs: Int64?
    ) -> Int64 {
        let ceiling = EffectiveStateRevision.maxSafeRevision - 1
        let clampedSlot = max(0, min(highestSlot, ceiling))
        let clampedCached = max(0, min(cachedOrBootRevision, ceiling))
        if let floorTimestampMs {
            let clampedFloor = max(1, min(floorTimestampMs, ceiling))
            return max(clampedSlot, max(clampedCached, clampedFloor))
        }
        return max(clampedSlot, clampedCached)
    }
}

/// Process role selecting write coordination behavior (`ADR-0064` decision 10).
public enum FilterSettingsWriteRole: Equatable, Sendable {
    case containingApp
    case extensionHandler
}

/// Closed, privacy-safe error taxonomy for `filter-settings` entity stores (`030`, `031`, `038`, `041a`, `058`).
public enum FilterSettingsStoreError: Error, Equatable, Hashable, Sendable {
    case unavailable(reason: String)
    case locked
    case corrupt
    case unsupportedSchemaVersion(Int)
    case revisionConflict(expected: Int64, actual: Int64)
    case boundExceeded
    case noSpace
    case ioFailure(errno: Int32)
}

extension FilterSettingsStoreError: CustomStringConvertible, CustomDebugStringConvertible {
    public var description: String {
        switch self {
        case .unavailable(let reason):
            return "FilterSettingsStoreError.unavailable(\(reason))"
        case .locked:
            return "FilterSettingsStoreError.locked"
        case .corrupt:
            return "FilterSettingsStoreError.corrupt"
        case .unsupportedSchemaVersion(let version):
            return "FilterSettingsStoreError.unsupportedSchemaVersion(\(version))"
        case .revisionConflict(let expected, let actual):
            return "FilterSettingsStoreError.revisionConflict(expected=\(expected), actual=\(actual))"
        case .boundExceeded:
            return "FilterSettingsStoreError.boundExceeded"
        case .noSpace:
            return "FilterSettingsStoreError.noSpace"
        case .ioFailure(let code):
            return "FilterSettingsStoreError.ioFailure(errno=\(code))"
        }
    }

    public var debugDescription: String { description }
}

/// Typed read result for a single revisioned `filter-settings` entity file.
public enum FilterSettingsReadResult<Record: Equatable & Sendable>: Equatable, Sendable {
    case absent
    case present(Record)
}

/// Bounded read slice enforcing `items.count <= limit` (`030-bdd` B5).
public struct BoundedReadSlice<Element: Equatable & Sendable>: Equatable, Sendable {
    public let schemaVersion: Int
    public let revision: Int64
    public let items: [Element]
    public let totalCount: Int
    public let truncated: Bool
}

/// Explicit per-site on/off choice entry stored inside `UserPreferencesRecord` (`ADR-0041`).
public struct SitePreferenceEntry: Equatable, Hashable, Sendable {
    public let siteId: SiteId
    public let enabled: Bool

    public init(siteId: SiteId, enabled: Bool) {
        self.siteId = siteId
        self.enabled = enabled
    }
}

/// Safari host-access state gating whether the extension may read a site (`SITE-01`, task 037).
public enum SafariHostAccess: Equatable, Hashable, Sendable {
    case granted
    case denied
}

/// Device-local `UserPreferences` entity (`filter-settings` owner, `PRIV-03`).
public struct UserPreferencesRecord: Equatable, Hashable, Sendable {
    public let schemaVersion: Int
    public let preferencesRevision: Int64
    public let globalFilteringEnabled: Bool
    public let siteChoices: [SitePreferenceEntry]

    public init(
        schemaVersion: Int = FilterSettingsStoreSchema.currentVersion,
        preferencesRevision: Int64,
        globalFilteringEnabled: Bool,
        siteChoices: [SitePreferenceEntry]
    ) throws(FilterSettingsStoreError) {
        guard schemaVersion == FilterSettingsStoreSchema.currentVersion else {
            throw .unsupportedSchemaVersion(schemaVersion)
        }
        guard preferencesRevision >= 0, preferencesRevision <= EffectiveStateRevision.maxSafeRevision else {
            throw .corrupt
        }
        guard siteChoices.count <= FilterSettingsStoreSchema.maxSiteChoices else {
            throw .boundExceeded
        }
        var seen: Set<SiteId> = []
        for entry in siteChoices {
            guard seen.insert(entry.siteId).inserted else {
                throw .corrupt
            }
        }
        self.schemaVersion = schemaVersion
        self.preferencesRevision = preferencesRevision
        self.globalFilteringEnabled = globalFilteringEnabled
        self.siteChoices = siteChoices.sorted { $0.siteId < $1.siteId }
    }

    public static func cleanDefaultAfterReset(
        previousRevision: Int64
    ) throws(FilterSettingsStoreError) -> UserPreferencesRecord {
        guard previousRevision >= 0, previousRevision < EffectiveStateRevision.maxSafeRevision else {
            throw .corrupt
        }
        return try UserPreferencesRecord(
            schemaVersion: FilterSettingsStoreSchema.currentVersion,
            preferencesRevision: previousRevision + 1,
            globalFilteringEnabled: true,
            siteChoices: []
        )
    }

    public func isSiteEnabled(_ siteId: SiteId) -> Bool {
        siteChoices.first(where: { $0.siteId == siteId })?.enabled ?? true
    }

    public func canReadSite(_ siteId: SiteId, safariHostAccess: SafariHostAccess) -> Bool {
        safariHostAccess == .granted && globalFilteringEnabled && isSiteEnabled(siteId)
    }

    public func boundedSiteChoices(
        limit: Int
    ) throws(FilterSettingsStoreError) -> BoundedReadSlice<SitePreferenceEntry> {
        guard limit >= 0 else {
            throw .boundExceeded
        }
        let capped = Array(siteChoices.prefix(limit))
        return BoundedReadSlice(
            schemaVersion: schemaVersion,
            revision: preferencesRevision,
            items: capped,
            totalCount: siteChoices.count,
            truncated: siteChoices.count > capped.count
        )
    }
}

/// Persisted domain-filter summary owned by `filter-settings` (`PRIV-03`, `ADR-0045`).
public struct StoredDomainFilter: Equatable, Hashable, Sendable {
    public let filterId: FilterId
    public let domain: RegistrableDomain
    public let active: Bool
    public let questionIds: [QuestionId]

    public init(
        filterId: FilterId,
        domain: RegistrableDomain,
        active: Bool,
        questionIds: [QuestionId]
    ) throws(FilterSettingsStoreError) {
        guard !questionIds.isEmpty, questionIds.count <= FilterSettingsStoreSchema.maxQuestionsPerFilter
        else {
            throw .boundExceeded
        }
        var seen: Set<QuestionId> = []
        for qid in questionIds {
            guard seen.insert(qid).inserted else {
                throw .corrupt
            }
        }
        self.filterId = filterId
        self.domain = domain
        self.active = active
        self.questionIds = questionIds
    }
}

/// Device-local `FilterRevision` entity (`filter-settings` owner, max 1 filter per domain, `PRIV-03`).
public struct FilterRevisionRecord: Equatable, Hashable, Sendable {
    public let schemaVersion: Int
    public let filterRevision: Int64
    public let filters: [StoredDomainFilter]

    public init(
        schemaVersion: Int = FilterSettingsStoreSchema.currentVersion,
        filterRevision: Int64,
        filters: [StoredDomainFilter]
    ) throws(FilterSettingsStoreError) {
        guard schemaVersion == FilterSettingsStoreSchema.currentVersion else {
            throw .unsupportedSchemaVersion(schemaVersion)
        }
        guard filterRevision >= 0, filterRevision <= EffectiveStateRevision.maxSafeRevision else {
            throw .corrupt
        }
        guard filters.count <= FilterSettingsStoreSchema.maxSavedFilters else {
            throw .boundExceeded
        }
        var seenDomains: Set<RegistrableDomain> = []
        var seenIds: Set<FilterId> = []
        for item in filters {
            guard seenDomains.insert(item.domain).inserted, seenIds.insert(item.filterId).inserted else {
                throw .corrupt
            }
        }
        self.schemaVersion = schemaVersion
        self.filterRevision = filterRevision
        self.filters = filters
    }

    public static func cleanDefaultAfterReset(
        previousRevision: Int64
    ) throws(FilterSettingsStoreError) -> FilterRevisionRecord {
        guard previousRevision >= 0, previousRevision < EffectiveStateRevision.maxSafeRevision else {
            throw .corrupt
        }
        return try FilterRevisionRecord(
            schemaVersion: FilterSettingsStoreSchema.currentVersion,
            filterRevision: previousRevision + 1,
            filters: []
        )
    }

    public func boundedFilters(
        limit: Int
    ) throws(FilterSettingsStoreError) -> BoundedReadSlice<StoredDomainFilter> {
        guard limit >= 0 else {
            throw .boundExceeded
        }
        let capped = Array(filters.prefix(limit))
        return BoundedReadSlice(
            schemaVersion: schemaVersion,
            revision: filterRevision,
            items: capped,
            totalCount: filters.count,
            truncated: filters.count > capped.count
        )
    }
}

/// Device-local `DecisionSettings` entity (`filter-settings` owner, `ADR-0057`, `ADR-0097`).
public struct DecisionSettingsRecord: Equatable, Hashable, Sendable {
    public let schemaVersion: Int
    public let decisionSettingsRevision: Int64
    public let statsResetGeneration: Int64
    public let waitSettings: DecisionWaitSettingsDTO

    public init(
        schemaVersion: Int = FilterSettingsStoreSchema.decisionSettingsSchemaVersion,
        decisionSettingsRevision: Int64,
        statsResetGeneration: Int64 = 0,
        waitSettings: DecisionWaitSettingsDTO
    ) throws(FilterSettingsStoreError) {
        guard schemaVersion == FilterSettingsStoreSchema.decisionSettingsSchemaVersion else {
            throw .unsupportedSchemaVersion(schemaVersion)
        }
        guard decisionSettingsRevision >= 0,
            decisionSettingsRevision <= EffectiveStateRevision.maxSafeRevision,
            statsResetGeneration >= 0,
            statsResetGeneration <= EffectiveStateRevision.maxSafeRevision
        else {
            throw .corrupt
        }
        self.schemaVersion = schemaVersion
        self.decisionSettingsRevision = decisionSettingsRevision
        self.statsResetGeneration = statsResetGeneration
        self.waitSettings = waitSettings
    }

    public static func cleanDefaultAfterReset(
        previousRevision: Int64,
        previousStatsResetGeneration: Int64 = 0
    ) throws(FilterSettingsStoreError) -> DecisionSettingsRecord {
        guard previousRevision >= 0,
            previousRevision < EffectiveStateRevision.maxSafeRevision,
            previousStatsResetGeneration >= 0,
            previousStatsResetGeneration < EffectiveStateRevision.maxSafeRevision
        else {
            throw .corrupt
        }
        return try DecisionSettingsRecord(
            schemaVersion: FilterSettingsStoreSchema.decisionSettingsSchemaVersion,
            decisionSettingsRevision: previousRevision + 1,
            statsResetGeneration: previousStatsResetGeneration + 1,
            waitSettings: DecisionWaitSettingsDTO.r1Default
        )
    }
}

/// Device-local `DeviceSiteState` entity (`filter-settings` owner, `PRIV-03`).
public struct DeviceSiteStateRecord: Equatable, Hashable, Sendable {
    public let schemaVersion: Int
    public let deviceSiteStateRevision: Int64
    public let seenSiteIds: [SiteId]

    public init(
        schemaVersion: Int = FilterSettingsStoreSchema.currentVersion,
        deviceSiteStateRevision: Int64,
        seenSiteIds: [SiteId]
    ) throws(FilterSettingsStoreError) {
        guard schemaVersion == FilterSettingsStoreSchema.currentVersion else {
            throw .unsupportedSchemaVersion(schemaVersion)
        }
        guard deviceSiteStateRevision >= 0,
            deviceSiteStateRevision <= EffectiveStateRevision.maxSafeRevision
        else {
            throw .corrupt
        }
        guard seenSiteIds.count <= FilterSettingsStoreSchema.maxSeenSiteIds else {
            throw .boundExceeded
        }
        var seen: Set<SiteId> = []
        for siteId in seenSiteIds {
            guard seen.insert(siteId).inserted else {
                throw .corrupt
            }
        }
        self.schemaVersion = schemaVersion
        self.deviceSiteStateRevision = deviceSiteStateRevision
        self.seenSiteIds = seenSiteIds.sorted()
    }

    public static func cleanDefaultAfterReset(
        previousRevision: Int64
    ) throws(FilterSettingsStoreError) -> DeviceSiteStateRecord {
        guard previousRevision >= 0, previousRevision < EffectiveStateRevision.maxSafeRevision else {
            throw .corrupt
        }
        return try DeviceSiteStateRecord(
            schemaVersion: FilterSettingsStoreSchema.currentVersion,
            deviceSiteStateRevision: previousRevision + 1,
            seenSiteIds: []
        )
    }

    public func boundedSeenSites(limit: Int) throws(FilterSettingsStoreError) -> BoundedReadSlice<SiteId> {
        guard limit >= 0 else {
            throw .boundExceeded
        }
        let capped = Array(seenSiteIds.prefix(limit))
        return BoundedReadSlice(
            schemaVersion: schemaVersion,
            revision: deviceSiteStateRevision,
            items: capped,
            totalCount: seenSiteIds.count,
            truncated: seenSiteIds.count > capped.count
        )
    }
}

/// Compile-time PRIV-03 (B5) guard declared alongside the sensitive records in `FilterSettingsDomain`:
/// paired non-mutating concrete overloads intentionally create compile-time overload ambiguity on
/// `"\(record)"` for every consumer importing Domain, Adapters, or Composition (direct, typealias,
/// and pattern-bound bindings).
extension DefaultStringInterpolation {
    public func appendInterpolation(
        _ value: UserPreferencesRecord, priv03ForbiddenInterpolationA: Bool = false
    ) {}
    public func appendInterpolation(
        _ value: UserPreferencesRecord, priv03ForbiddenInterpolationB: UInt8 = 0
    ) {}

    public func appendInterpolation(
        _ value: StoredDomainFilter, priv03ForbiddenInterpolationA: Bool = false
    ) {}
    public func appendInterpolation(
        _ value: StoredDomainFilter, priv03ForbiddenInterpolationB: UInt8 = 0
    ) {}

    public func appendInterpolation(
        _ value: FilterRevisionRecord, priv03ForbiddenInterpolationA: Bool = false
    ) {}
    public func appendInterpolation(
        _ value: FilterRevisionRecord, priv03ForbiddenInterpolationB: UInt8 = 0
    ) {}

    public func appendInterpolation(
        _ value: DecisionSettingsRecord, priv03ForbiddenInterpolationA: Bool = false
    ) {}
    public func appendInterpolation(
        _ value: DecisionSettingsRecord, priv03ForbiddenInterpolationB: UInt8 = 0
    ) {}

    public func appendInterpolation(
        _ value: DeviceSiteStateRecord, priv03ForbiddenInterpolationA: Bool = false
    ) {}
    public func appendInterpolation(
        _ value: DeviceSiteStateRecord, priv03ForbiddenInterpolationB: UInt8 = 0
    ) {}
}
