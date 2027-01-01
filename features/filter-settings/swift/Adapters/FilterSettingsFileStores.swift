import FilterSettingsDomain
import Foundation
import SharedContracts

/// Internal options bundle keeping entity reset helpers under strict parameter-count limits (`041a`).
struct EntityResetOptions: Sendable {
    let role: FilterSettingsWriteRole
    let cachedOrBootRevision: Int64
    let cachedOrBootStatsResetGeneration: Int64
    let floorTimestampMs: Int64?
    let allowNoSpaceUnlinkFallback: Bool
    let tempFileWriter: (@Sendable ([UInt8], URL) -> FilterSettingsStoreError?)?

    init(
        role: FilterSettingsWriteRole,
        cachedOrBootRevision: Int64 = 0,
        cachedOrBootStatsResetGeneration: Int64 = 0,
        floorTimestampMs: Int64? = nil,
        allowNoSpaceUnlinkFallback: Bool = false,
        tempFileWriter: (@Sendable ([UInt8], URL) -> FilterSettingsStoreError?)? = nil
    ) {
        self.role = role
        self.cachedOrBootRevision = cachedOrBootRevision
        self.cachedOrBootStatsResetGeneration = cachedOrBootStatsResetGeneration
        self.floorTimestampMs = floorTimestampMs
        self.allowNoSpaceUnlinkFallback = allowNoSpaceUnlinkFallback
        self.tempFileWriter = tempFileWriter
    }
}

/// Closed per-entity outcome separating atomic overwrite, verified `ENOSPC` unlink+watermark fallback,
/// and hard I/O failure so confirmed reset never misreports incomplete cleanup (`041a`, `B3`).
enum EntityResetOutcome<Record: Equatable & Sendable>: Sendable {
    case overwrittenAtomically(Record)
    case unlinkedWithWatermarkOnNoSpace(revision: Int64)
    case failed(FilterSettingsStoreError)

    func asAtomicResult() -> Result<Record, FilterSettingsStoreError> {
        switch self {
        case .overwrittenAtomically(let record): return .success(record)
        case .unlinkedWithWatermarkOnNoSpace: return .failure(.noSpace)
        case .failed(let error): return .failure(error)
        }
    }
}

private struct EntityResetAdapter<Record: Equatable & Sendable>: Sendable {
    let fileIO: FilterSettingsAtomicFileIO
    let readCurrent: @Sendable () -> Result<FilterSettingsReadResult<Record>, FilterSettingsStoreError>
    let makeClean: @Sendable (Int64, Record?) throws(FilterSettingsStoreError) -> Record
    let revisionOf: @Sendable (Record) -> Int64
    let watermarkOf: @Sendable (Record) -> Int64
    let encode: @Sendable (Record) -> [UInt8]
    let decodeRevision: @Sendable ([UInt8]) throws(FilterSettingsStoreError) -> Int64
}

/// Internal helper consolidating monotonic confirmed-reset behavior (corrupt watermark fallback,
/// immediate prior-slot unlinking, and `ENOSPC` last-resort `unlink(2)` cleanup with 0-byte floor
/// watermarks) across all five `filter-settings` stores (`030`, `041a`).
private enum FilterSettingsEntityResetHelper {
    struct Plan<Record: Equatable & Sendable>: Sendable {
        let record: Record
        let expectedRevision: Int64?
        let allowCorruptOverwrite: Bool
    }

    static func readAbsentOrFloorDefault<Record: Equatable & Sendable>(
        fileIO: FilterSettingsAtomicFileIO,
        makeDefaultAtFloor: (Int64) throws(FilterSettingsStoreError) -> Record
    ) -> Result<FilterSettingsReadResult<Record>, FilterSettingsStoreError> {
        switch fileIO.readFloorWatermark() {
        case .success(let floor) where floor > 0:
            do {
                return .success(.present(try makeDefaultAtFloor(floor)))
            } catch {
                return .failure(error)
            }
        case .success:
            return .success(.absent)
        case .failure(let error):
            return .failure(error)
        }
    }

    static func execute<Record: Equatable & Sendable>(
        adapter: EntityResetAdapter<Record>,
        options: EntityResetOptions
    ) -> EntityResetOutcome<Record> {
        let plan: Plan<Record>
        switch buildPlan(adapter: adapter, options: options) {
        case .success(let built): plan = built
        case .failure(let error): return .failed(error)
        }

        let initialSpec = AtomicWriteSpec(
            record: plan.record,
            expectedRevision: plan.expectedRevision,
            role: options.role,
            allowCorruptOverwrite: plan.allowCorruptOverwrite,
            allowMonotonicJump: false,
            purgePriorSlotsImmediately: true,
            tempFileWriter: options.tempFileWriter,
            revisionOf: adapter.revisionOf,
            encode: adapter.encode,
            decodeRevision: adapter.decodeRevision
        )
        let firstAttempt = adapter.fileIO.writeAtomically(initialSpec)
        switch firstAttempt {
        case .success(let record):
            return .overwrittenAtomically(record)
        case .failure(.noSpace) where options.allowNoSpaceUnlinkFallback:
            return executeNoSpaceFallback(adapter: adapter, plan: plan, options: options)
        case .failure(let error):
            return .failed(error)
        }
    }

    private static func executeNoSpaceFallback<Record: Equatable & Sendable>(
        adapter: EntityResetAdapter<Record>,
        plan: Plan<Record>,
        options: EntityResetOptions
    ) -> EntityResetOutcome<Record> {
        if case .failure(let unlinkErr) = adapter.fileIO.unlinkAllEntityFilesForNoSpaceFallback(
            role: options.role
        ) {
            return .failed(unlinkErr)
        }
        let retrySpec = AtomicWriteSpec(
            record: plan.record,
            expectedRevision: nil,
            role: options.role,
            allowCorruptOverwrite: true,
            allowMonotonicJump: true,
            purgePriorSlotsImmediately: true,
            tempFileWriter: options.tempFileWriter,
            revisionOf: adapter.revisionOf,
            encode: adapter.encode,
            decodeRevision: adapter.decodeRevision
        )
        switch adapter.fileIO.writeAtomically(retrySpec) {
        case .success(let record):
            return .overwrittenAtomically(record)
        case .failure(.noSpace):
            let watermark = max(1, adapter.watermarkOf(plan.record))
            if case .failure(let wmErr) = adapter.fileIO.publishNoSpaceFloorWatermark(
                role: options.role, watermarkRevision: watermark
            ) {
                return .failed(wmErr)
            }
            return .unlinkedWithWatermarkOnNoSpace(revision: watermark)
        case .failure(let error):
            return .failed(error)
        }
    }

    private static func buildPlan<Record: Equatable & Sendable>(
        adapter: EntityResetAdapter<Record>,
        options: EntityResetOptions
    ) -> Result<Plan<Record>, FilterSettingsStoreError> {
        switch adapter.readCurrent() {
        case .success(.absent):
            do {
                let clean = try adapter.makeClean(0, nil)
                return .success(Plan(record: clean, expectedRevision: 0, allowCorruptOverwrite: false))
            } catch {
                return .failure(error)
            }
        case .success(.present(let existing)):
            let prev = adapter.revisionOf(existing)
            do {
                let clean = try adapter.makeClean(prev, existing)
                return .success(Plan(record: clean, expectedRevision: prev, allowCorruptOverwrite: false))
            } catch {
                return .failure(error)
            }
        case .failure(.corrupt), .failure(.unsupportedSchemaVersion):
            let previousSlot = (try? adapter.fileIO.highestRevisionSlot().get()) ?? 0
            let effectiveFloor: Int64? =
                if let explicitFloor = options.floorTimestampMs {
                    explicitFloor
                } else if previousSlot <= 0 && options.cachedOrBootRevision <= 0 {
                    max(1, Int64(Date().timeIntervalSince1970 * 1000))
                } else {
                    nil
                }
            let fallbackPrev = MonotonicResetWatermark.resolveCorruptPreviousRevision(
                highestSlot: previousSlot,
                cachedOrBootRevision: options.cachedOrBootRevision,
                floorTimestampMs: effectiveFloor
            )
            do {
                let clean = try adapter.makeClean(fallbackPrev, nil)
                return .success(Plan(record: clean, expectedRevision: nil, allowCorruptOverwrite: true))
            } catch {
                return .failure(error)
            }
        case .failure(let error):
            return .failure(error)
        }
    }
}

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
            return FilterSettingsEntityResetHelper.readAbsentOrFloorDefault(
                fileIO: fileIO,
                makeDefaultAtFloor: { floor throws(FilterSettingsStoreError) in
                    try UserPreferencesRecord.cleanDefaultAfterReset(previousRevision: floor - 1)
                }
            )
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
        role: FilterSettingsWriteRole
    ) -> Result<UserPreferencesRecord, FilterSettingsStoreError> {
        resetAtomicallyInternal(options: EntityResetOptions(role: role)).asAtomicResult()
    }

    func resetAtomicallyInternal(
        options: EntityResetOptions
    ) -> EntityResetOutcome<UserPreferencesRecord> {
        let storeCopy = self
        return FilterSettingsEntityResetHelper.execute(
            adapter: EntityResetAdapter(
                fileIO: fileIO,
                readCurrent: { storeCopy.read() },
                makeClean: { prev, _ throws(FilterSettingsStoreError) in
                    try UserPreferencesRecord.cleanDefaultAfterReset(previousRevision: prev)
                },
                revisionOf: { $0.preferencesRevision },
                watermarkOf: { $0.preferencesRevision },
                encode: { FilterSettingsRecordCodecs.encode($0) },
                decodeRevision: { bytes throws(FilterSettingsStoreError) in
                    try FilterSettingsRecordCodecs.decodeUserPreferences(bytes).preferencesRevision
                }
            ),
            options: options
        )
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
            return FilterSettingsEntityResetHelper.readAbsentOrFloorDefault(
                fileIO: fileIO,
                makeDefaultAtFloor: { floor throws(FilterSettingsStoreError) in
                    try FilterRevisionRecord.cleanDefaultAfterReset(previousRevision: floor - 1)
                }
            )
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

    public func resetAtomically(
        role: FilterSettingsWriteRole
    ) -> Result<FilterRevisionRecord, FilterSettingsStoreError> {
        resetAtomicallyInternal(options: EntityResetOptions(role: role)).asAtomicResult()
    }

    func resetAtomicallyInternal(
        options: EntityResetOptions
    ) -> EntityResetOutcome<FilterRevisionRecord> {
        let storeCopy = self
        return FilterSettingsEntityResetHelper.execute(
            adapter: EntityResetAdapter(
                fileIO: fileIO,
                readCurrent: { storeCopy.read() },
                makeClean: { prev, _ throws(FilterSettingsStoreError) in
                    try FilterRevisionRecord.cleanDefaultAfterReset(previousRevision: prev)
                },
                revisionOf: { $0.filterRevision },
                watermarkOf: { $0.filterRevision },
                encode: { FilterSettingsRecordCodecs.encode($0) },
                decodeRevision: { bytes throws(FilterSettingsStoreError) in
                    try FilterSettingsRecordCodecs.decodeFilterRevision(bytes).filterRevision
                }
            ),
            options: options
        )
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
            return FilterSettingsEntityResetHelper.readAbsentOrFloorDefault(
                fileIO: fileIO,
                makeDefaultAtFloor: { floor throws(FilterSettingsStoreError) in
                    try DecisionSettingsRecord.cleanDefaultAfterReset(
                        previousRevision: floor - 1,
                        previousStatsResetGeneration: floor - 1
                    )
                }
            )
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
        role: FilterSettingsWriteRole
    ) -> Result<DecisionSettingsRecord, FilterSettingsStoreError> {
        resetAtomicallyInternal(options: EntityResetOptions(role: role)).asAtomicResult()
    }

    func resetAtomicallyInternal(
        options: EntityResetOptions
    ) -> EntityResetOutcome<DecisionSettingsRecord> {
        let storeCopy = self
        let cachedStatsGen = options.cachedOrBootStatsResetGeneration
        return FilterSettingsEntityResetHelper.execute(
            adapter: EntityResetAdapter(
                fileIO: fileIO,
                readCurrent: { storeCopy.read() },
                makeClean: { prev, existing throws(FilterSettingsStoreError) in
                    let prevStatsGen: Int64 =
                        if let existing {
                            existing.statsResetGeneration
                        } else if prev > 0 {
                            max(prev, cachedStatsGen)
                        } else {
                            max(0, cachedStatsGen)
                        }
                    return try DecisionSettingsRecord.cleanDefaultAfterReset(
                        previousRevision: prev,
                        previousStatsResetGeneration: prevStatsGen
                    )
                },
                revisionOf: { $0.decisionSettingsRevision },
                watermarkOf: { max($0.decisionSettingsRevision, $0.statsResetGeneration) },
                encode: { FilterSettingsRecordCodecs.encode($0) },
                decodeRevision: { bytes throws(FilterSettingsStoreError) in
                    try FilterSettingsRecordCodecs.decodeDecisionSettings(bytes).decisionSettingsRevision
                }
            ),
            options: options
        )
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
            return FilterSettingsEntityResetHelper.readAbsentOrFloorDefault(
                fileIO: fileIO,
                makeDefaultAtFloor: { floor throws(FilterSettingsStoreError) in
                    try DeviceSiteStateRecord.cleanDefaultAfterReset(previousRevision: floor - 1)
                }
            )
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
        role: FilterSettingsWriteRole
    ) -> Result<DeviceSiteStateRecord, FilterSettingsStoreError> {
        resetAtomicallyInternal(options: EntityResetOptions(role: role)).asAtomicResult()
    }

    func resetAtomicallyInternal(
        options: EntityResetOptions
    ) -> EntityResetOutcome<DeviceSiteStateRecord> {
        let storeCopy = self
        return FilterSettingsEntityResetHelper.execute(
            adapter: EntityResetAdapter(
                fileIO: fileIO,
                readCurrent: { storeCopy.read() },
                makeClean: { prev, _ throws(FilterSettingsStoreError) in
                    try DeviceSiteStateRecord.cleanDefaultAfterReset(previousRevision: prev)
                },
                revisionOf: { $0.deviceSiteStateRevision },
                watermarkOf: { $0.deviceSiteStateRevision },
                encode: { FilterSettingsRecordCodecs.encode($0) },
                decodeRevision: { bytes throws(FilterSettingsStoreError) in
                    try FilterSettingsRecordCodecs.decodeDeviceSiteState(bytes).deviceSiteStateRevision
                }
            ),
            options: options
        )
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
            return FilterSettingsEntityResetHelper.readAbsentOrFloorDefault(
                fileIO: fileIO,
                makeDefaultAtFloor: { floor throws(FilterSettingsStoreError) in
                    try ImportedSiteRevisionRecord.cleanDefaultAfterReset(previousRevision: floor - 1)
                }
            )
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
        let pslCopy = psl
        let nfcCopy = nfcNormalize
        return fileIO.writeAtomically(
            AtomicWriteSpec(
                record: record,
                expectedRevision: expectedRevision,
                role: role,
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
        resetAtomicallyInternal(options: EntityResetOptions(role: role)).asAtomicResult()
    }

    func resetAtomicallyInternal(
        options: EntityResetOptions
    ) -> EntityResetOutcome<ImportedSiteRevisionRecord> {
        let storeCopy = self
        let pslCopy = psl
        let nfcCopy = nfcNormalize
        return FilterSettingsEntityResetHelper.execute(
            adapter: EntityResetAdapter(
                fileIO: fileIO,
                readCurrent: { storeCopy.read() },
                makeClean: { prev, _ throws(FilterSettingsStoreError) in
                    try ImportedSiteRevisionRecord.cleanDefaultAfterReset(previousRevision: prev)
                },
                revisionOf: { $0.importedSiteRevision },
                watermarkOf: { $0.importedSiteRevision },
                encode: { FilterSettingsRecordCodecs.encode($0) },
                decodeRevision: { bytes throws(FilterSettingsStoreError) in
                    try FilterSettingsRecordCodecs.decodeImportedSiteRevision(
                        bytes, psl: pslCopy, nfcNormalize: nfcCopy
                    ).importedSiteRevision
                }
            ),
            options: options
        )
    }
}
