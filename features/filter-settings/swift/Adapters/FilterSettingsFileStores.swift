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

    public func write(
        _ record: UserPreferencesRecord,
        expectedRevision: Int64?,
        role: FilterSettingsWriteRole
    ) -> Result<UserPreferencesRecord, FilterSettingsStoreError> {
        write(record, expectedRevision: expectedRevision, role: role, allowCorruptOverwrite: false)
    }

    private func write(
        _ record: UserPreferencesRecord,
        expectedRevision: Int64?,
        role: FilterSettingsWriteRole,
        allowCorruptOverwrite: Bool
    ) -> Result<UserPreferencesRecord, FilterSettingsStoreError> {
        fileIO.writeAtomically(
            AtomicWriteSpec(
                record: record,
                expectedRevision: expectedRevision,
                role: role,
                allowCorruptOverwrite: allowCorruptOverwrite,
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
        role: FilterSettingsWriteRole
    ) -> Result<UserPreferencesRecord, FilterSettingsStoreError> {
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
            let previousSlot = (try? fileIO.highestRevisionSlot().get()) ?? 0
            guard
                let clean = try? UserPreferencesRecord.cleanDefaultAfterReset(
                    previousRevision: max(previousSlot, 0)
                )
            else {
                return .failure(.corrupt)
            }
            return write(clean, expectedRevision: nil, role: role, allowCorruptOverwrite: true)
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
        write(record, expectedRevision: expectedRevision, role: role, allowCorruptOverwrite: false)
    }

    private func write(
        _ record: FilterRevisionRecord,
        expectedRevision: Int64?,
        role: FilterSettingsWriteRole,
        allowCorruptOverwrite: Bool
    ) -> Result<FilterRevisionRecord, FilterSettingsStoreError> {
        fileIO.writeAtomically(
            AtomicWriteSpec(
                record: record,
                expectedRevision: expectedRevision,
                role: role,
                allowCorruptOverwrite: allowCorruptOverwrite,
                revisionOf: { $0.filterRevision },
                encode: { FilterSettingsRecordCodecs.encode($0) },
                decodeRevision: { bytes throws(FilterSettingsStoreError) in
                    try FilterSettingsRecordCodecs.decodeFilterRevision(bytes).filterRevision
                }
            )
        )
    }

    public func resetAtomically(
        role: FilterSettingsWriteRole
    ) -> Result<FilterRevisionRecord, FilterSettingsStoreError> {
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
            let previousSlot = (try? fileIO.highestRevisionSlot().get()) ?? 0
            guard
                let clean = try? FilterRevisionRecord.cleanDefaultAfterReset(
                    previousRevision: max(previousSlot, 0)
                )
            else {
                return .failure(.corrupt)
            }
            return write(clean, expectedRevision: nil, role: role, allowCorruptOverwrite: true)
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
        write(record, expectedRevision: expectedRevision, role: role, allowCorruptOverwrite: false)
    }

    private func write(
        _ record: DecisionSettingsRecord,
        expectedRevision: Int64?,
        role: FilterSettingsWriteRole,
        allowCorruptOverwrite: Bool
    ) -> Result<DecisionSettingsRecord, FilterSettingsStoreError> {
        fileIO.writeAtomically(
            AtomicWriteSpec(
                record: record,
                expectedRevision: expectedRevision,
                role: role,
                allowCorruptOverwrite: allowCorruptOverwrite,
                revisionOf: { $0.decisionSettingsRevision },
                encode: { FilterSettingsRecordCodecs.encode($0) },
                decodeRevision: { bytes throws(FilterSettingsStoreError) in
                    try FilterSettingsRecordCodecs.decodeDecisionSettings(bytes).decisionSettingsRevision
                }
            )
        )
    }

    public func resetAtomically(
        role: FilterSettingsWriteRole
    ) -> Result<DecisionSettingsRecord, FilterSettingsStoreError> {
        switch read() {
        case .success(.absent):
            guard let clean = try? DecisionSettingsRecord.cleanDefaultAfterReset(previousRevision: 0) else {
                return .failure(.corrupt)
            }
            return write(clean, expectedRevision: 0, role: role)
        case .success(.present(let existing)):
            guard
                let clean = try? DecisionSettingsRecord.cleanDefaultAfterReset(
                    previousRevision: existing.decisionSettingsRevision,
                    previousStatsResetGeneration: existing.statsResetGeneration
                )
            else {
                return .failure(.corrupt)
            }
            return write(clean, expectedRevision: existing.decisionSettingsRevision, role: role)
        case .failure(.corrupt), .failure(.unsupportedSchemaVersion):
            let previousSlot = (try? fileIO.highestRevisionSlot().get()) ?? 0
            guard
                let clean = try? DecisionSettingsRecord.cleanDefaultAfterReset(
                    previousRevision: max(previousSlot, 0)
                )
            else {
                return .failure(.corrupt)
            }
            return write(clean, expectedRevision: nil, role: role, allowCorruptOverwrite: true)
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
        write(record, expectedRevision: expectedRevision, role: role, allowCorruptOverwrite: false)
    }

    private func write(
        _ record: DeviceSiteStateRecord,
        expectedRevision: Int64?,
        role: FilterSettingsWriteRole,
        allowCorruptOverwrite: Bool
    ) -> Result<DeviceSiteStateRecord, FilterSettingsStoreError> {
        fileIO.writeAtomically(
            AtomicWriteSpec(
                record: record,
                expectedRevision: expectedRevision,
                role: role,
                allowCorruptOverwrite: allowCorruptOverwrite,
                revisionOf: { $0.deviceSiteStateRevision },
                encode: { FilterSettingsRecordCodecs.encode($0) },
                decodeRevision: { bytes throws(FilterSettingsStoreError) in
                    try FilterSettingsRecordCodecs.decodeDeviceSiteState(bytes).deviceSiteStateRevision
                }
            )
        )
    }

    public func resetAtomically(
        role: FilterSettingsWriteRole
    ) -> Result<DeviceSiteStateRecord, FilterSettingsStoreError> {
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
            let previousSlot = (try? fileIO.highestRevisionSlot().get()) ?? 0
            guard
                let clean = try? DeviceSiteStateRecord.cleanDefaultAfterReset(
                    previousRevision: max(previousSlot, 0)
                )
            else {
                return .failure(.corrupt)
            }
            return write(clean, expectedRevision: nil, role: role, allowCorruptOverwrite: true)
        case .failure(let error):
            return .failure(error)
        }
    }
}

/// Feature-owned atomic file store for `ImportedSiteRevisionRecord` (`080a`, `081`, `PRIV-03`, `ADR-0098`).
public struct ImportedSiteRevisionFileStore: Sendable {
    private let fileIO: FilterSettingsAtomicFileIO
    private let psl: PublicSuffixList?
    private let nfcNormalize: (@Sendable (String) -> String)?

    public init(
        locationProvider: @escaping @Sendable () -> FilterSettingsContainerLocation,
        psl: PublicSuffixList? = nil,
        nfcNormalize: (@Sendable (String) -> String)? = { $0.precomposedStringWithCanonicalMapping }
    ) {
        self.fileIO = FilterSettingsAtomicFileIO(
            fileName: FilterSettingsStoreSchema.importedSitesFileName,
            locationProvider: locationProvider
        )
        self.psl = psl
        self.nfcNormalize = nfcNormalize
    }

    public init(
        containerURL: URL,
        psl: PublicSuffixList? = nil,
        nfcNormalize: (@Sendable (String) -> String)? = { $0.precomposedStringWithCanonicalMapping }
    ) {
        self.init(locationProvider: { .available(containerURL) }, psl: psl, nfcNormalize: nfcNormalize)
    }

    public func read() -> Result<
        FilterSettingsReadResult<ImportedSiteRevisionRecord>, FilterSettingsStoreError
    > {
        switch fileIO.readBytes() {
        case .success(nil):
            return .success(.absent)
        case .success(let bytes?):
            do {
                return .success(
                    .present(
                        try FilterSettingsRecordCodecs.decodeImportedSiteRevision(
                            bytes, psl: psl, nfcNormalize: nfcNormalize)))
            } catch {
                return .failure(error)
            }
        case .failure(let error):
            return .failure(error)
        }
    }

    public func write(
        _ record: ImportedSiteRevisionRecord,
        expectedRevision: Int64?,
        role: FilterSettingsWriteRole
    ) -> Result<ImportedSiteRevisionRecord, FilterSettingsStoreError> {
        write(record, expectedRevision: expectedRevision, role: role, allowCorruptOverwrite: false)
    }

    private func write(
        _ record: ImportedSiteRevisionRecord,
        expectedRevision: Int64?,
        role: FilterSettingsWriteRole,
        allowCorruptOverwrite: Bool
    ) -> Result<ImportedSiteRevisionRecord, FilterSettingsStoreError> {
        let pslCopy = psl
        let nfcCopy = nfcNormalize
        return fileIO.writeAtomically(
            AtomicWriteSpec(
                record: record,
                expectedRevision: expectedRevision,
                role: role,
                allowCorruptOverwrite: allowCorruptOverwrite,
                revisionOf: { $0.importedSiteRevision },
                encode: { FilterSettingsRecordCodecs.encode($0) },
                decodeRevision: { bytes throws(FilterSettingsStoreError) in
                    try FilterSettingsRecordCodecs.decodeImportedSiteRevision(
                        bytes, psl: pslCopy, nfcNormalize: nfcCopy
                    ).importedSiteRevision
                }
            )
        )
    }

    public func resetAtomically(
        role: FilterSettingsWriteRole
    ) -> Result<ImportedSiteRevisionRecord, FilterSettingsStoreError> {
        switch read() {
        case .success(.absent):
            guard let clean = try? ImportedSiteRevisionRecord.cleanDefaultAfterReset(previousRevision: 0)
            else {
                return .failure(.corrupt)
            }
            return write(clean, expectedRevision: 0, role: role)
        case .success(.present(let existing)):
            guard
                let clean = try? ImportedSiteRevisionRecord.cleanDefaultAfterReset(
                    previousRevision: existing.importedSiteRevision
                )
            else {
                return .failure(.corrupt)
            }
            return write(clean, expectedRevision: existing.importedSiteRevision, role: role)
        case .failure(.corrupt), .failure(.unsupportedSchemaVersion):
            let previousSlot = (try? fileIO.highestRevisionSlot().get()) ?? 0
            guard
                let clean = try? ImportedSiteRevisionRecord.cleanDefaultAfterReset(
                    previousRevision: max(previousSlot, 0)
                )
            else {
                return .failure(.corrupt)
            }
            return write(clean, expectedRevision: nil, role: role, allowCorruptOverwrite: true)
        case .failure(let error):
            return .failure(error)
        }
    }
}
