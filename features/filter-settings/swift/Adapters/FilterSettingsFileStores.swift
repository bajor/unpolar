import FilterSettingsDomain
import Foundation
import SharedContracts

/// Feature-owned atomic file store for `UserPreferencesRecord` (`030`, `038`, `041a`).
public struct UserPreferencesFileStore: Sendable {
    private let fileIO: FilterSettingsAtomicFileIO

    public init(locationProvider: @escaping @Sendable () -> FilterSettingsContainerLocation) {
        self.fileIO = FilterSettingsAtomicFileIO(
            fileName: FilterSettingsStoreSchema.userPreferencesFileName,
            locationProvider: locationProvider
        )
    }

    public init(containerURL: URL) {
        self.init(locationProvider: { .available(containerURL) })
    }

    public func read() -> Result<FilterSettingsReadResult<UserPreferencesRecord>, FilterSettingsStoreError> {
        switch fileIO.readBytes() {
        case .success(nil):
            return .success(.absent)
        case .success(let bytes?):
            do {
                return .success(.present(try FilterSettingsRecordCodecs.decodeUserPreferences(bytes)))
            } catch {
                return .failure(error)
            }
        case .failure(let error):
            return .failure(error)
        }
    }

    public func readBoundedSiteChoices(
        limit: Int
    ) -> Result<BoundedReadSlice<SitePreferenceEntry>?, FilterSettingsStoreError> {
        guard limit >= 0 else { return .failure(.boundExceeded) }
        switch read() {
        case .success(.absent):
            return .success(nil)
        case .success(.present(let record)):
            do {
                return .success(try record.boundedSiteChoices(limit: limit))
            } catch {
                return .failure(error)
            }
        case .failure(let error):
            return .failure(error)
        }
    }

    public func write(
        _ record: UserPreferencesRecord,
        expectedRevision: Int64?,
        role: FilterSettingsWriteRole
    ) -> Result<UserPreferencesRecord, FilterSettingsStoreError> {
        fileIO.writeAtomically(
            AtomicWriteSpec(
                record: record,
                expectedRevision: expectedRevision,
                role: role,
                revisionOf: { $0.preferencesRevision },
                encode: { FilterSettingsRecordCodecs.encode($0) },
                decodeRevision: { bytes throws(FilterSettingsStoreError) in
                    try FilterSettingsRecordCodecs.decodeUserPreferences(bytes).preferencesRevision
                }
            )
        )
    }

    public func update(
        role: FilterSettingsWriteRole,
        maxRetries: Int = 16,
        transform: (UserPreferencesRecord?) throws(FilterSettingsStoreError) -> UserPreferencesRecord
    ) -> Result<UserPreferencesRecord, FilterSettingsStoreError> {
        let attempts = max(1, maxRetries)
        for _ in 0..<attempts {
            let current: UserPreferencesRecord?
            switch read() {
            case .success(.absent): current = nil
            case .success(.present(let record)): current = record
            case .failure(let error): return .failure(error)
            }
            let expectedRev = current?.preferencesRevision ?? 0
            let next: UserPreferencesRecord
            do {
                next = try transform(current)
            } catch {
                return .failure(error)
            }
            switch write(next, expectedRevision: expectedRev, role: role) {
            case .success(let committed): return .success(committed)
            case .failure(.revisionConflict): continue
            case .failure(let error): return .failure(error)
            }
        }
        return .failure(.revisionConflict(expected: -1, actual: -1))
    }

    public func resetAtomically(
        role: FilterSettingsWriteRole,
        fallbackWatermark: Int64 = 1
    ) -> Result<UserPreferencesRecord, FilterSettingsStoreError> {
        let safeWatermark = max(1, fallbackWatermark)
        switch read() {
        case .success(.absent):
            guard let clean = try? UserPreferencesRecord.cleanDefaultAfterReset(previousRevision: 0) else {
                return .failure(.corrupt)
            }
            return write(clean, expectedRevision: 0, role: role)
        case .success(.present(let existing)):
            guard
                let clean = try? UserPreferencesRecord.cleanDefaultAfterReset(
                    previousRevision: existing.preferencesRevision
                )
            else {
                return .failure(.corrupt)
            }
            return write(clean, expectedRevision: existing.preferencesRevision, role: role)
        case .failure(.corrupt), .failure(.unsupportedSchemaVersion):
            guard
                let clean = try? UserPreferencesRecord(
                    preferencesRevision: safeWatermark,
                    globalFilteringEnabled: true,
                    siteChoices: []
                )
            else {
                return .failure(.corrupt)
            }
            return fileIO.writeAtomically(
                AtomicWriteSpec(
                    record: clean,
                    expectedRevision: nil,
                    role: role,
                    allowCorruptOverwrite: true,
                    revisionOf: { $0.preferencesRevision },
                    encode: { FilterSettingsRecordCodecs.encode($0) },
                    decodeRevision: { bytes throws(FilterSettingsStoreError) in
                        try FilterSettingsRecordCodecs.decodeUserPreferences(bytes).preferencesRevision
                    }
                )
            )
        case .failure(let error):
            return .failure(error)
        }
    }

    public static func openFileDescriptorCount(inside directory: URL) -> Int {
        FilterSettingsAtomicFileIO.openFileDescriptorCount(inside: directory)
    }
}

/// Feature-owned atomic file store for `FilterRevisionRecord` (`030`, `041a`, `B5`).
public struct FilterRevisionFileStore: Sendable {
    private let fileIO: FilterSettingsAtomicFileIO

    public init(locationProvider: @escaping @Sendable () -> FilterSettingsContainerLocation) {
        self.fileIO = FilterSettingsAtomicFileIO(
            fileName: FilterSettingsStoreSchema.filterRevisionFileName,
            locationProvider: locationProvider
        )
    }

    public init(containerURL: URL) {
        self.init(locationProvider: { .available(containerURL) })
    }

    public func read() -> Result<FilterSettingsReadResult<FilterRevisionRecord>, FilterSettingsStoreError> {
        switch fileIO.readBytes() {
        case .success(nil):
            return .success(.absent)
        case .success(let bytes?):
            do {
                return .success(.present(try FilterSettingsRecordCodecs.decodeFilterRevision(bytes)))
            } catch {
                return .failure(error)
            }
        case .failure(let error):
            return .failure(error)
        }
    }

    public func readBounded(
        limit: Int
    ) -> Result<BoundedReadSlice<StoredDomainFilter>?, FilterSettingsStoreError> {
        guard limit >= 0 else { return .failure(.boundExceeded) }
        switch read() {
        case .success(.absent):
            return .success(nil)
        case .success(.present(let record)):
            do {
                return .success(try record.boundedFilters(limit: limit))
            } catch {
                return .failure(error)
            }
        case .failure(let error):
            return .failure(error)
        }
    }

    public func write(
        _ record: FilterRevisionRecord,
        expectedRevision: Int64?,
        role: FilterSettingsWriteRole
    ) -> Result<FilterRevisionRecord, FilterSettingsStoreError> {
        fileIO.writeAtomically(
            AtomicWriteSpec(
                record: record,
                expectedRevision: expectedRevision,
                role: role,
                revisionOf: { $0.filterRevision },
                encode: { FilterSettingsRecordCodecs.encode($0) },
                decodeRevision: { bytes throws(FilterSettingsStoreError) in
                    try FilterSettingsRecordCodecs.decodeFilterRevision(bytes).filterRevision
                }
            )
        )
    }

    public func update(
        role: FilterSettingsWriteRole,
        maxRetries: Int = 16,
        transform: (FilterRevisionRecord?) throws(FilterSettingsStoreError) -> FilterRevisionRecord
    ) -> Result<FilterRevisionRecord, FilterSettingsStoreError> {
        let attempts = max(1, maxRetries)
        for _ in 0..<attempts {
            let current: FilterRevisionRecord?
            switch read() {
            case .success(.absent): current = nil
            case .success(.present(let record)): current = record
            case .failure(let error): return .failure(error)
            }
            let expectedRev = current?.filterRevision ?? 0
            let next: FilterRevisionRecord
            do {
                next = try transform(current)
            } catch {
                return .failure(error)
            }
            switch write(next, expectedRevision: expectedRev, role: role) {
            case .success(let committed): return .success(committed)
            case .failure(.revisionConflict): continue
            case .failure(let error): return .failure(error)
            }
        }
        return .failure(.revisionConflict(expected: -1, actual: -1))
    }

    public func resetAtomically(
        role: FilterSettingsWriteRole,
        fallbackWatermark: Int64 = 1
    ) -> Result<FilterRevisionRecord, FilterSettingsStoreError> {
        let safeWatermark = max(1, fallbackWatermark)
        switch read() {
        case .success(.absent):
            guard let clean = try? FilterRevisionRecord.cleanDefaultAfterReset(previousRevision: 0) else {
                return .failure(.corrupt)
            }
            return write(clean, expectedRevision: 0, role: role)
        case .success(.present(let existing)):
            guard
                let clean = try? FilterRevisionRecord.cleanDefaultAfterReset(
                    previousRevision: existing.filterRevision
                )
            else {
                return .failure(.corrupt)
            }
            return write(clean, expectedRevision: existing.filterRevision, role: role)
        case .failure(.corrupt), .failure(.unsupportedSchemaVersion):
            guard let clean = try? FilterRevisionRecord(filterRevision: safeWatermark, filters: []) else {
                return .failure(.corrupt)
            }
            return fileIO.writeAtomically(
                AtomicWriteSpec(
                    record: clean,
                    expectedRevision: nil,
                    role: role,
                    allowCorruptOverwrite: true,
                    revisionOf: { $0.filterRevision },
                    encode: { FilterSettingsRecordCodecs.encode($0) },
                    decodeRevision: { bytes throws(FilterSettingsStoreError) in
                        try FilterSettingsRecordCodecs.decodeFilterRevision(bytes).filterRevision
                    }
                )
            )
        case .failure(let error):
            return .failure(error)
        }
    }
}

/// Feature-owned atomic file store for `DecisionSettingsRecord` (`030`, `041a`).
public struct DecisionSettingsFileStore: Sendable {
    private let fileIO: FilterSettingsAtomicFileIO

    public init(locationProvider: @escaping @Sendable () -> FilterSettingsContainerLocation) {
        self.fileIO = FilterSettingsAtomicFileIO(
            fileName: FilterSettingsStoreSchema.decisionSettingsFileName,
            locationProvider: locationProvider
        )
    }

    public init(containerURL: URL) {
        self.init(locationProvider: { .available(containerURL) })
    }

    public func read() -> Result<FilterSettingsReadResult<DecisionSettingsRecord>, FilterSettingsStoreError> {
        switch fileIO.readBytes() {
        case .success(nil):
            return .success(.absent)
        case .success(let bytes?):
            do {
                return .success(.present(try FilterSettingsRecordCodecs.decodeDecisionSettings(bytes)))
            } catch {
                return .failure(error)
            }
        case .failure(let error):
            return .failure(error)
        }
    }

    public func write(
        _ record: DecisionSettingsRecord,
        expectedRevision: Int64?,
        role: FilterSettingsWriteRole
    ) -> Result<DecisionSettingsRecord, FilterSettingsStoreError> {
        fileIO.writeAtomically(
            AtomicWriteSpec(
                record: record,
                expectedRevision: expectedRevision,
                role: role,
                revisionOf: { $0.decisionSettingsRevision },
                encode: { FilterSettingsRecordCodecs.encode($0) },
                decodeRevision: { bytes throws(FilterSettingsStoreError) in
                    try FilterSettingsRecordCodecs.decodeDecisionSettings(bytes).decisionSettingsRevision
                }
            )
        )
    }

    public func resetAtomically(
        role: FilterSettingsWriteRole,
        fallbackWatermark: Int64 = 1
    ) -> Result<DecisionSettingsRecord, FilterSettingsStoreError> {
        let safeWatermark = max(1, fallbackWatermark)
        switch read() {
        case .success(.absent):
            guard let clean = try? DecisionSettingsRecord.cleanDefaultAfterReset(previousRevision: 0) else {
                return .failure(.corrupt)
            }
            return write(clean, expectedRevision: 0, role: role)
        case .success(.present(let existing)):
            guard
                let clean = try? DecisionSettingsRecord.cleanDefaultAfterReset(
                    previousRevision: existing.decisionSettingsRevision
                )
            else {
                return .failure(.corrupt)
            }
            return write(clean, expectedRevision: existing.decisionSettingsRevision, role: role)
        case .failure(.corrupt), .failure(.unsupportedSchemaVersion):
            guard
                let clean = try? DecisionSettingsRecord.cleanDefaultAfterReset(
                    previousRevision: safeWatermark - 1
                )
            else {
                return .failure(.corrupt)
            }
            return fileIO.writeAtomically(
                AtomicWriteSpec(
                    record: clean,
                    expectedRevision: nil,
                    role: role,
                    allowCorruptOverwrite: true,
                    revisionOf: { $0.decisionSettingsRevision },
                    encode: { FilterSettingsRecordCodecs.encode($0) },
                    decodeRevision: { bytes throws(FilterSettingsStoreError) in
                        try FilterSettingsRecordCodecs.decodeDecisionSettings(bytes).decisionSettingsRevision
                    }
                )
            )
        case .failure(let error):
            return .failure(error)
        }
    }
}

/// Feature-owned atomic file store for `DeviceSiteStateRecord` (`030`, `041a`, `B5`).
public struct DeviceSiteStateFileStore: Sendable {
    private let fileIO: FilterSettingsAtomicFileIO

    public init(locationProvider: @escaping @Sendable () -> FilterSettingsContainerLocation) {
        self.fileIO = FilterSettingsAtomicFileIO(
            fileName: FilterSettingsStoreSchema.deviceSiteStateFileName,
            locationProvider: locationProvider
        )
    }

    public init(containerURL: URL) {
        self.init(locationProvider: { .available(containerURL) })
    }

    public func read() -> Result<FilterSettingsReadResult<DeviceSiteStateRecord>, FilterSettingsStoreError> {
        switch fileIO.readBytes() {
        case .success(nil):
            return .success(.absent)
        case .success(let bytes?):
            do {
                return .success(.present(try FilterSettingsRecordCodecs.decodeDeviceSiteState(bytes)))
            } catch {
                return .failure(error)
            }
        case .failure(let error):
            return .failure(error)
        }
    }

    public func readBoundedSeenSites(limit: Int) -> Result<
        BoundedReadSlice<SiteId>?, FilterSettingsStoreError
    > {
        guard limit >= 0 else { return .failure(.boundExceeded) }
        switch read() {
        case .success(.absent):
            return .success(nil)
        case .success(.present(let record)):
            do {
                return .success(try record.boundedSeenSites(limit: limit))
            } catch {
                return .failure(error)
            }
        case .failure(let error):
            return .failure(error)
        }
    }

    public func write(
        _ record: DeviceSiteStateRecord,
        expectedRevision: Int64?,
        role: FilterSettingsWriteRole
    ) -> Result<DeviceSiteStateRecord, FilterSettingsStoreError> {
        fileIO.writeAtomically(
            AtomicWriteSpec(
                record: record,
                expectedRevision: expectedRevision,
                role: role,
                revisionOf: { $0.deviceSiteStateRevision },
                encode: { FilterSettingsRecordCodecs.encode($0) },
                decodeRevision: { bytes throws(FilterSettingsStoreError) in
                    try FilterSettingsRecordCodecs.decodeDeviceSiteState(bytes).deviceSiteStateRevision
                }
            )
        )
    }

    public func resetAtomically(
        role: FilterSettingsWriteRole,
        fallbackWatermark: Int64 = 1
    ) -> Result<DeviceSiteStateRecord, FilterSettingsStoreError> {
        let safeWatermark = max(1, fallbackWatermark)
        switch read() {
        case .success(.absent):
            guard let clean = try? DeviceSiteStateRecord.cleanDefaultAfterReset(previousRevision: 0) else {
                return .failure(.corrupt)
            }
            return write(clean, expectedRevision: 0, role: role)
        case .success(.present(let existing)):
            guard
                let clean = try? DeviceSiteStateRecord.cleanDefaultAfterReset(
                    previousRevision: existing.deviceSiteStateRevision
                )
            else {
                return .failure(.corrupt)
            }
            return write(clean, expectedRevision: existing.deviceSiteStateRevision, role: role)
        case .failure(.corrupt), .failure(.unsupportedSchemaVersion):
            guard
                let clean = try? DeviceSiteStateRecord(
                    deviceSiteStateRevision: safeWatermark, seenSiteIds: [])
            else {
                return .failure(.corrupt)
            }
            return fileIO.writeAtomically(
                AtomicWriteSpec(
                    record: clean,
                    expectedRevision: nil,
                    role: role,
                    allowCorruptOverwrite: true,
                    revisionOf: { $0.deviceSiteStateRevision },
                    encode: { FilterSettingsRecordCodecs.encode($0) },
                    decodeRevision: { bytes throws(FilterSettingsStoreError) in
                        try FilterSettingsRecordCodecs.decodeDeviceSiteState(bytes).deviceSiteStateRevision
                    }
                )
            )
        case .failure(let error):
            return .failure(error)
        }
    }
}
