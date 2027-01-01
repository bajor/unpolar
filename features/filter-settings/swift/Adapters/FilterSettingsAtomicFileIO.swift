import Darwin
import FilterSettingsDomain
import Foundation
import os

/// Container resolution state injected into `filter-settings` stores (`030`, `B4`).
public enum FilterSettingsContainerLocation: Equatable, Sendable {
    case available(URL)
    case unavailable(reason: String)
}

/// Bundled write specification keeping `FilterSettingsAtomicFileIO` parameter counts compact.
struct AtomicWriteSpec<Record: Equatable & Sendable>: Sendable {
    let record: Record
    let expectedRevision: Int64?
    let role: FilterSettingsWriteRole
    var allowCorruptOverwrite: Bool = false
    var allowMonotonicJump: Bool = false
    var purgePriorSlotsImmediately: Bool = false
    var tempFileWriter: (@Sendable ([UInt8], URL) -> FilterSettingsStoreError?)?
    let revisionOf: @Sendable (Record) -> Int64
    let encode: @Sendable (Record) -> [UInt8]
    let decodeRevision: @Sendable ([UInt8]) throws(FilterSettingsStoreError) -> Int64
}

/// Lock-free POSIX atomic-rename revisioned file engine scoped to `FilterSettingsAdapters` (`030`).
///
/// - `.appex` reads scan immutable revision files and read via lock-free `open`/`read`/`close`.
/// - Writes stage to a unique hidden temp file, `F_FULLFSYNC` (or fail closed if `fsync` fails),
///   and commit atomically via `renamex_np(..., RENAME_EXCL)` onto the exclusive successor slot
///   (zero kernel locks, zero lock files, zero stale-lock leases).
/// - Containing-app writes wrap coordination in `ProcessInfo.performExpiringActivity` (iOS) /
///   `ProcessInfo.beginActivity` (macOS) + `NSFileCoordinator`.
struct FilterSettingsAtomicFileIO: Sendable {
    private static let maxReadRetries = 8
    private static let staleSlotRetentionSeconds: TimeInterval = 120.0
    private static let orphanTempAgeSeconds: TimeInterval = 60.0

    let fileName: String
    let locationProvider: @Sendable () -> FilterSettingsContainerLocation

    func readBytes() -> Result<[UInt8]?, FilterSettingsStoreError> {
        guard case .available(let root) = locationProvider() else {
            return .failure(unavailableError())
        }
        return readLatestBytes(in: sensitiveDirectoryURL(in: root))
    }

    func highestRevisionSlot() -> Result<Int64, FilterSettingsStoreError> {
        guard case .available(let root) = locationProvider() else {
            return .failure(unavailableError())
        }
        switch scanSlots(in: sensitiveDirectoryURL(in: root)) {
        case .success(let scan):
            return .success(scan.highestSlot?.slot ?? 0)
        case .failure(let error):
            return .failure(error)
        }
    }

    func writeAtomically<Record: Equatable & Sendable>(
        _ spec: AtomicWriteSpec<Record>
    ) -> Result<Record, FilterSettingsStoreError> {
        guard case .available(let root) = locationProvider() else {
            return .failure(unavailableError())
        }
        let sensitiveDir = sensitiveDirectoryURL(in: root)
        if spec.role == .containingApp {
            return executeContainingAppWrite(sensitiveDir: sensitiveDir) { coordinatedDir in
                performAtomicCAS(spec, sensitiveDir: coordinatedDir)
            }
        }
        return performAtomicCAS(spec, sensitiveDir: sensitiveDir)
    }

    func readExactFile(named exactName: String) -> Result<[UInt8]?, FilterSettingsStoreError> {
        guard case .available(let root) = locationProvider() else {
            return .failure(unavailableError())
        }
        let url = sensitiveDirectoryURL(in: root).appendingPathComponent(exactName, isDirectory: false)
        return readFilePosix(at: url)
    }

    func writeExactFileAtomically(
        named exactName: String,
        bytes: [UInt8],
        role: FilterSettingsWriteRole
    ) -> Result<Void, FilterSettingsStoreError> {
        guard case .available(let root) = locationProvider() else {
            return .failure(unavailableError())
        }
        let sensitiveDir = sensitiveDirectoryURL(in: root)
        let writeOp: @Sendable (URL) -> Result<Bool, FilterSettingsStoreError> = { dir in
            if let dirErr = ensureSensitiveDirectory(dir) {
                return .failure(dirErr)
            }
            let tempURL = dir.appendingPathComponent(
                ".\(exactName).tmp.\(UUID().uuidString)",
                isDirectory: false
            )
            if let writeErr = writeTempFileAndSync(bytes: bytes, to: tempURL) {
                _ = Darwin.unlink(tempURL.path)
                return .failure(writeErr)
            }
            let dstURL = dir.appendingPathComponent(exactName, isDirectory: false)
            guard Darwin.rename(tempURL.path, dstURL.path) == 0 else {
                let code = errno
                _ = Darwin.unlink(tempURL.path)
                return .failure(mapPosixErrno(code))
            }
            if let syncErr = syncDirectory(dir) {
                return .failure(syncErr)
            }
            return .success(true)
        }
        let outcome =
            role == .containingApp
            ? executeContainingAppWrite(sensitiveDir: sensitiveDir, operation: writeOp)
            : writeOp(sensitiveDir)
        switch outcome {
        case .success: return .success(Void())
        case .failure(let error): return .failure(error)
        }
    }

    /// Reads the persisted 0-byte monotonic floor watermark (or `0` when absent) (`041a`).
    func readFloorWatermark() -> Result<Int64, FilterSettingsStoreError> {
        guard case .available(let root) = locationProvider() else {
            return .failure(.unavailable(reason: "container_unavailable"))
        }
        switch scanSlots(in: sensitiveDirectoryURL(in: root)) {
        case .success(let scan):
            return .success(scan.highestFloor)
        case .failure(let error):
            return .failure(error)
        }
    }

    /// Last-resort `unlink(2)` cleanup for a user-confirmed local reset blocked by `ENOSPC` (`041a`).
    /// Fails closed unless every legacy, slot, and orphan temp file is verified removed from disk.
    func unlinkAllEntityFilesForNoSpaceFallback(
        role: FilterSettingsWriteRole
    ) -> Result<Void, FilterSettingsStoreError> {
        guard case .available(let root) = locationProvider() else {
            return .failure(.unavailable(reason: "container_unavailable"))
        }
        let sensitiveDir = sensitiveDirectoryURL(in: root)
        let cleanupOp: @Sendable (URL) -> Result<Void, FilterSettingsStoreError> = { dir in
            unlinkAllScannedFiles(in: dir)
        }
        return role == .containingApp
            ? executeContainingAppWrite(sensitiveDir: sensitiveDir, operation: cleanupOp)
            : cleanupOp(sensitiveDir)
    }

    private func unlinkAllScannedFiles(in dir: URL) -> Result<Void, FilterSettingsStoreError> {
        let scan: FilterSettingsSlotScan
        switch scanSlots(in: dir) {
        case .success(let found): scan = found
        case .failure(let error): return .failure(error)
        }
        let targetNames =
            (scan.hasLegacyFile ? [fileName] : [])
            + scan.allSlots.map(\.fileName)
            + scan.orphanTemps
        for name in targetNames {
            if let err = unlinkStrictly(path: dir.appendingPathComponent(name, isDirectory: false).path) {
                return .failure(err)
            }
        }
        if !targetNames.isEmpty, let syncErr = syncDirectory(dir) {
            return .failure(syncErr)
        }
        switch scanSlots(in: dir) {
        case .success(let postScan):
            return (!postScan.hasLegacyFile && postScan.allSlots.isEmpty)
                ? .success(Void())
                : .failure(.ioFailure(errno: EIO))
        case .failure(let error):
            return .failure(error)
        }
    }

    /// Publishes a 0-byte monotonic floor watermark after `ENOSPC` last-resort unlink (`041a`, `B3`).
    func publishNoSpaceFloorWatermark(
        role: FilterSettingsWriteRole,
        watermarkRevision: Int64
    ) -> Result<Void, FilterSettingsStoreError> {
        guard watermarkRevision > 0 else { return .failure(.corrupt) }
        guard case .available(let root) = locationProvider() else {
            return .failure(.unavailable(reason: "container_unavailable"))
        }
        let sensitiveDir = sensitiveDirectoryURL(in: root)
        let publishOp: @Sendable (URL) -> Result<Void, FilterSettingsStoreError> = { dir in
            let scan: FilterSettingsSlotScan
            switch scanSlots(in: dir) {
            case .success(let found): scan = found
            case .failure(let error): return .failure(error)
            }
            let effectiveFloor = max(watermarkRevision, scan.highestFloor)
            if effectiveFloor > scan.highestFloor {
                if let err = publishFloorWatermark(effectiveFloor, in: dir, oldFloors: scan.floorFiles) {
                    return .failure(err)
                }
            }
            return .success(Void())
        }
        return role == .containingApp
            ? executeContainingAppWrite(sensitiveDir: sensitiveDir, operation: publishOp)
            : publishOp(sensitiveDir)
    }

    private func unlinkStrictly(path: String) -> FilterSettingsStoreError? {
        if Darwin.unlink(path) == 0 { return nil }
        let code = errno
        return code == ENOENT ? nil : mapPosixErrno(code)
    }

    func pruneGenerationFiles(prefix: String, belowGeneration minKept: Int64?) {
        guard case .available(let root) = locationProvider() else { return }
        let sensitiveDir = sensitiveDirectoryURL(in: root)
        guard let dir = Darwin.opendir(sensitiveDir.path) else { return }
        defer { _ = Darwin.closedir(dir) }
        var unlinkedAny = false
        while let entry = Darwin.readdir(dir) {
            let name = withUnsafePointer(to: &entry.pointee.d_name) { ptr in
                ptr.withMemoryRebound(to: CChar.self, capacity: Int(MAXNAMLEN) + 1) { String(cString: $0) }
            }
            guard let gen = Self.parseGenerationNumber(fileName: name, prefix: prefix),
                gen >= 0, minKept.map({ gen < $0 }) ?? true
            else { continue }
            if Darwin.unlink(sensitiveDir.appendingPathComponent(name, isDirectory: false).path) == 0 {
                unlinkedAny = true
            }
        }
        if unlinkedAny {
            _ = syncDirectory(sensitiveDir)
        }
    }

    private static func parseGenerationNumber(fileName: String, prefix: String) -> Int64? {
        if fileName.hasPrefix(prefix), fileName.hasSuffix(".json") {
            return Int64(fileName.dropFirst(prefix.count).dropLast(5))
        }
        let stagedPrefix = "." + prefix
        guard fileName.hasPrefix(stagedPrefix),
            let tmpRange = fileName.range(of: ".json.tmp.")
        else { return nil }
        let genStart = fileName.index(fileName.startIndex, offsetBy: stagedPrefix.count)
        guard genStart < tmpRange.lowerBound else { return nil }
        return Int64(fileName[genStart..<tmpRange.lowerBound])
    }

    static func openFileDescriptorCount(inside directory: URL) -> Int {
        let prefix = directory.standardizedFileURL.resolvingSymlinksInPath().path
        let limit = min(Int(getdtablesize()), 4096)
        guard limit > 0 else { return 0 }
        var openCount = 0
        var pathBuffer = [CChar](repeating: 0, count: Int(MAXPATHLEN))
        for descriptor in 0..<limit where Darwin.fcntl(Int32(descriptor), F_GETPATH, &pathBuffer) == 0 {
            let resolved = pathBuffer.withUnsafeBufferPointer { buf -> String in
                guard let base = buf.baseAddress else { return "" }
                return String(cString: base)
            }
            if resolved == prefix || resolved.hasPrefix(prefix + "/") {
                openCount += 1
            }
        }
        return openCount
    }

    private func unavailableError() -> FilterSettingsStoreError {
        if case .unavailable(let reason) = locationProvider() {
            return .unavailable(reason: reason)
        }
        return .unavailable(reason: "container_unavailable")
    }

    private func sensitiveDirectoryURL(in root: URL) -> URL {
        root.appendingPathComponent(FilterSettingsStoreSchema.subdirectoryName, isDirectory: true)
    }

    private var fileStem: String {
        fileName.hasSuffix(".json") ? String(fileName.dropLast(5)) : fileName
    }

    private func slotFileName(for slot: Int64) -> String {
        let digits = String(slot)
        let padCount = max(0, 20 - digits.count)
        return "\(fileStem).r\(String(repeating: "0", count: padCount))\(digits).json"
    }

    private func floorFileName(for floor: Int64) -> String {
        let digits = String(floor)
        let padCount = max(0, 20 - digits.count)
        return ".\(fileStem).f\(String(repeating: "0", count: padCount))\(digits).floor"
    }
}

private struct FilterSettingsSlotEntry {
    let slot: Int64
    let fileName: String
}

private struct FilterSettingsSlotScan {
    var highestSlot: FilterSettingsSlotEntry?
    var highestFloor: Int64 = 0
    var floorFiles: [FilterSettingsSlotEntry] = []
    var allSlots: [FilterSettingsSlotEntry] = []
    var orphanTemps: [String] = []
    var hasLegacyFile = false
}

private struct ObservedSlotState {
    let slot: Int64
    let revision: Int64
    let wasCorrupt: Bool
}

extension FilterSettingsAtomicFileIO {
    #if os(iOS)
        private struct ExpiringActivityState<Record: Sendable>: Sendable {
            var started = false
            var signaled = false
            var result: Result<Record, FilterSettingsStoreError>?
        }
    #endif

    private func executeContainingAppWrite<Record: Sendable>(
        sensitiveDir: URL,
        operation: @escaping @Sendable (URL) -> Result<Record, FilterSettingsStoreError>
    ) -> Result<Record, FilterSettingsStoreError> {
        #if os(iOS)
            let stateLock = OSAllocatedUnfairLock(initialState: ExpiringActivityState<Record>())
            let semaphore = DispatchSemaphore(value: 0)
            ProcessInfo.processInfo.performExpiringActivity(
                withReason: "unpolar.filter-settings.atomic-write"
            ) { expired in
                if expired {
                    let shouldSignal = stateLock.withLock { state -> Bool in
                        guard !state.started, !state.signaled else { return false }
                        state.signaled = true
                        state.result = .failure(.unavailable(reason: "expiring_activity_expired"))
                        return true
                    }
                    if shouldSignal { semaphore.signal() }
                    return
                }
                let shouldRun = stateLock.withLock { state -> Bool in
                    guard !state.started, !state.signaled else { return false }
                    state.started = true
                    return true
                }
                guard shouldRun else { return }
                let outcome = coordinateWrite(sensitiveDir: sensitiveDir, operation: operation)
                let shouldSignal = stateLock.withLock { state -> Bool in
                    state.result = outcome
                    guard !state.signaled else { return false }
                    state.signaled = true
                    return true
                }
                if shouldSignal { semaphore.signal() }
            }
            semaphore.wait()
            return stateLock.withLock { $0.result }
                ?? .failure(.unavailable(reason: "expiring_activity_incomplete"))
        #else
            let activity = ProcessInfo.processInfo.beginActivity(
                options: [.suddenTerminationDisabled, .automaticTerminationDisabled],
                reason: "unpolar.filter-settings.atomic-write"
            )
            defer { ProcessInfo.processInfo.endActivity(activity) }
            return coordinateWrite(sensitiveDir: sensitiveDir, operation: operation)
        #endif
    }

    private func coordinateWrite<Record: Sendable>(
        sensitiveDir: URL,
        operation: @escaping @Sendable (URL) -> Result<Record, FilterSettingsStoreError>
    ) -> Result<Record, FilterSettingsStoreError> {
        if let dirErr = ensureSensitiveDirectory(sensitiveDir) {
            return .failure(dirErr)
        }
        var coordinatorError: NSError?
        var writeResult: Result<Record, FilterSettingsStoreError> = .failure(.ioFailure(errno: EIO))
        let coordinator = NSFileCoordinator(filePresenter: nil)
        coordinator.coordinate(
            writingItemAt: sensitiveDir,
            options: .forMerging,
            error: &coordinatorError
        ) { coordinatedURL in
            writeResult = operation(coordinatedURL)
        }
        if let coordinatorError {
            return .failure(mapFoundationError(coordinatorError))
        }
        return writeResult
    }

    private func performAtomicCAS<Record: Equatable & Sendable>(
        _ spec: AtomicWriteSpec<Record>,
        sensitiveDir: URL
    ) -> Result<Record, FilterSettingsStoreError> {
        if let dirErr = ensureSensitiveDirectory(sensitiveDir) {
            return .failure(dirErr)
        }
        let state: ObservedSlotState
        switch readCurrentSlotAndRevision(in: sensitiveDir, spec: spec) {
        case .success(let observed):
            state = observed
        case .failure(let error):
            return .failure(error)
        }

        if let expected = spec.expectedRevision, expected != state.revision {
            return .failure(.revisionConflict(expected: expected, actual: state.revision))
        }
        let nextRev = spec.revisionOf(spec.record)
        let allowMonotonicBypass = (spec.allowCorruptOverwrite && state.wasCorrupt) || spec.allowMonotonicJump
        let expectedNextRev = state.revision + 1
        if allowMonotonicBypass {
            if nextRev < expectedNextRev {
                return .failure(.revisionConflict(expected: expectedNextRev, actual: state.revision))
            }
        } else if nextRev != expectedNextRev {
            return .failure(.revisionConflict(expected: expectedNextRev, actual: state.revision))
        }
        let targetSlot = allowMonotonicBypass ? max(state.slot + 1, nextRev) : (state.slot + 1)
        return stageAndCommitExclusive(
            spec: spec,
            sensitiveDir: sensitiveDir,
            targetSlot: targetSlot,
            observedRevision: state.revision
        )
    }

    private func stageAndCommitExclusive<Record: Equatable & Sendable>(
        spec: AtomicWriteSpec<Record>,
        sensitiveDir: URL,
        targetSlot: Int64,
        observedRevision: Int64
    ) -> Result<Record, FilterSettingsStoreError> {
        let tempURL = sensitiveDir.appendingPathComponent(
            ".\(fileName).tmp.\(UUID().uuidString)",
            isDirectory: false
        )
        let encoded = spec.encode(spec.record)
        let writeErr: FilterSettingsStoreError? =
            if let customWriter = spec.tempFileWriter {
                customWriter(encoded, tempURL)
            } else {
                writeTempFileAndSync(bytes: encoded, to: tempURL)
            }
        if let writeErr {
            _ = Darwin.unlink(tempURL.path)
            return .failure(writeErr)
        }
        let tempInode = fileInode(at: tempURL)
        let dstURL = sensitiveDir.appendingPathComponent(slotFileName(for: targetSlot), isDirectory: false)
        guard Darwin.renamex_np(tempURL.path, dstURL.path, UInt32(RENAME_EXCL)) == 0 else {
            let code = errno
            _ = Darwin.unlink(tempURL.path)
            if code == EEXIST {
                let latest = latestKnownRevision(in: sensitiveDir, spec: spec, fallback: observedRevision)
                return .failure(
                    .revisionConflict(expected: spec.expectedRevision ?? observedRevision, actual: latest))
            }
            return .failure(mapPosixErrno(code))
        }
        // Only reject as stale if the monotonic floor watermark already retired `targetSlot` before cleanup.
        // A concurrent successor committing `targetSlot + 1` on top of our file leaves `highestFloor < targetSlot`.
        if case .success(let postScan) = scanSlots(in: sensitiveDir), postScan.highestFloor >= targetSlot {
            if let tempInode, fileInode(at: dstURL) == tempInode {
                _ = Darwin.unlink(dstURL.path)
            }
            let latest = max(
                latestKnownRevision(in: sensitiveDir, spec: spec, fallback: postScan.highestFloor),
                postScan.highestFloor
            )
            let expected = spec.expectedRevision ?? observedRevision
            return .failure(.revisionConflict(expected: expected, actual: latest))
        }
        if let syncErr = syncDirectory(sensitiveDir) {
            return .failure(syncErr)
        }
        if let cleanupErr = cleanupOldFiles(
            in: sensitiveDir,
            keepingSlot: targetSlot,
            purgeImmediately: spec.purgePriorSlotsImmediately
        ) {
            return .failure(cleanupErr)
        }
        return .success(spec.record)
    }

    private func latestKnownRevision<Record: Equatable & Sendable>(
        in sensitiveDir: URL,
        spec: AtomicWriteSpec<Record>,
        fallback: Int64
    ) -> Int64 {
        if case .success(let bytes?) = readLatestBytes(in: sensitiveDir) {
            if let rev = try? spec.decodeRevision(bytes) { return rev }
        }
        if case .success(let scan) = scanSlots(in: sensitiveDir), let slot = scan.highestSlot?.slot {
            return slot
        }
        return fallback
    }

    private func readCurrentSlotAndRevision<Record: Equatable & Sendable>(
        in sensitiveDir: URL,
        spec: AtomicWriteSpec<Record>
    ) -> Result<ObservedSlotState, FilterSettingsStoreError> {
        for _ in 0..<Self.maxReadRetries {
            let scan: FilterSettingsSlotScan
            switch scanSlots(in: sensitiveDir) {
            case .success(let result):
                scan = result
            case .failure(let error):
                return .failure(error)
            }
            let currentSlot = scan.highestSlot?.slot ?? 0
            guard let targetName = scan.highestSlot?.fileName ?? (scan.hasLegacyFile ? fileName : nil) else {
                return .success(
                    ObservedSlotState(slot: scan.highestFloor, revision: scan.highestFloor, wasCorrupt: false)
                )
            }
            let targetURL = sensitiveDir.appendingPathComponent(targetName, isDirectory: false)
            switch readFilePosix(at: targetURL) {
            case .success(nil):
                continue
            case .success(let bytes?):
                do {
                    let rev = try spec.decodeRevision(bytes)
                    return .success(ObservedSlotState(slot: currentSlot, revision: rev, wasCorrupt: false))
                } catch {
                    if spec.allowCorruptOverwrite {
                        return .success(
                            ObservedSlotState(slot: currentSlot, revision: currentSlot, wasCorrupt: true))
                    }
                    return .failure(error)
                }
            case .failure(let error):
                return .failure(error)
            }
        }
        return .failure(.ioFailure(errno: EAGAIN))
    }

    private func readLatestBytes(in sensitiveDir: URL) -> Result<[UInt8]?, FilterSettingsStoreError> {
        for _ in 0..<Self.maxReadRetries {
            let scan: FilterSettingsSlotScan
            switch scanSlots(in: sensitiveDir) {
            case .success(let result):
                scan = result
            case .failure(let error):
                return .failure(error)
            }
            guard let name = scan.highestSlot?.fileName ?? (scan.hasLegacyFile ? fileName : nil) else {
                return .success(nil)
            }
            let url = sensitiveDir.appendingPathComponent(name, isDirectory: false)
            switch readFilePosix(at: url) {
            case .success(nil):
                continue
            case .success(let bytes?):
                return .success(bytes)
            case .failure(let error):
                return .failure(error)
            }
        }
        return .failure(.ioFailure(errno: EAGAIN))
    }

    private func scanSlots(in sensitiveDir: URL) -> Result<FilterSettingsSlotScan, FilterSettingsStoreError> {
        guard let dir = Darwin.opendir(sensitiveDir.path) else {
            let code = errno
            return code == ENOENT ? .success(FilterSettingsSlotScan()) : .failure(mapPosixErrno(code))
        }
        defer { _ = Darwin.closedir(dir) }
        var scan = FilterSettingsSlotScan()
        while let entry = Darwin.readdir(dir) {
            let name = withUnsafePointer(to: &entry.pointee.d_name) { ptr in
                ptr.withMemoryRebound(to: CChar.self, capacity: Int(MAXNAMLEN) + 1) { String(cString: $0) }
            }
            classifyDirectoryEntry(name, into: &scan)
        }
        return .success(scan)
    }

    private func classifyDirectoryEntry(_ name: String, into scan: inout FilterSettingsSlotScan) {
        let slotPrefix = "\(fileStem).r"
        let floorPrefix = ".\(fileStem).f"
        let tempPrefix = ".\(fileName).tmp."
        if name == fileName {
            scan.hasLegacyFile = true
        } else if name.hasPrefix(tempPrefix) {
            scan.orphanTemps.append(name)
        } else if name.hasPrefix(slotPrefix), name.hasSuffix(".json") {
            let middle = name.dropFirst(slotPrefix.count).dropLast(5)
            if let slot = Int64(middle), slot > 0 {
                let item = FilterSettingsSlotEntry(slot: slot, fileName: name)
                scan.allSlots.append(item)
                if scan.highestSlot == nil || slot > scan.highestSlot!.slot { scan.highestSlot = item }
            }
        } else if name.hasPrefix(floorPrefix), name.hasSuffix(".floor") {
            let middle = name.dropFirst(floorPrefix.count).dropLast(6)
            if let floor = Int64(middle), floor > 0 {
                scan.floorFiles.append(FilterSettingsSlotEntry(slot: floor, fileName: name))
                scan.highestFloor = max(scan.highestFloor, floor)
            }
        }
    }

    private func cleanupOldFiles(
        in sensitiveDir: URL,
        keepingSlot: Int64,
        purgeImmediately: Bool = false
    ) -> FilterSettingsStoreError? {
        let scan: FilterSettingsSlotScan
        switch scanSlots(in: sensitiveDir) {
        case .success(let found): scan = found
        case .failure(let error): return purgeImmediately ? error : nil
        }
        let now = Date().timeIntervalSince1970
        if scan.hasLegacyFile {
            let legacyPath = sensitiveDir.appendingPathComponent(fileName, isDirectory: false).path
            if let err = unlinkStrictly(path: legacyPath), purgeImmediately { return err }
        }
        if let slotErr = cleanupExpiredSlots(
            scan: scan, in: sensitiveDir, keepingSlot: keepingSlot,
            purgeImmediately: purgeImmediately, now: now
        ) {
            return slotErr
        }
        cleanupOrphanTemps(scan.orphanTemps, in: sensitiveDir, purgeImmediately: purgeImmediately, now: now)
        return purgeImmediately ? verifyNoPriorSlotsRemain(in: sensitiveDir, keepingSlot: keepingSlot) : nil
    }

    private func cleanupExpiredSlots(
        scan: FilterSettingsSlotScan,
        in sensitiveDir: URL,
        keepingSlot: Int64,
        purgeImmediately: Bool,
        now: TimeInterval
    ) -> FilterSettingsStoreError? {
        let expiredSlots = scan.allSlots.filter { item in
            guard item.slot < keepingSlot else { return false }
            if purgeImmediately { return true }
            return fileAgeSeconds(
                at: sensitiveDir.appendingPathComponent(item.fileName, isDirectory: false), now: now
            ) >= Self.staleSlotRetentionSeconds
        }
        guard let maxExpired = expiredSlots.map(\.slot).max() else { return nil }
        let effectiveFloor = max(scan.highestFloor, maxExpired)
        if effectiveFloor > scan.highestFloor {
            if let floorErr = publishFloorWatermark(
                effectiveFloor, in: sensitiveDir, oldFloors: scan.floorFiles
            ) {
                return purgeImmediately ? floorErr : nil
            }
        }
        for item in expiredSlots where item.slot <= effectiveFloor {
            let path = sensitiveDir.appendingPathComponent(item.fileName, isDirectory: false).path
            if let err = unlinkStrictly(path: path), purgeImmediately { return err }
        }
        return nil
    }

    private func cleanupOrphanTemps(
        _ orphanTemps: [String],
        in sensitiveDir: URL,
        purgeImmediately: Bool,
        now: TimeInterval
    ) {
        for tempName in orphanTemps {
            let url = sensitiveDir.appendingPathComponent(tempName, isDirectory: false)
            if purgeImmediately || fileAgeSeconds(at: url, now: now) >= Self.orphanTempAgeSeconds {
                _ = Darwin.unlink(url.path)
            }
        }
    }

    private func verifyNoPriorSlotsRemain(
        in sensitiveDir: URL,
        keepingSlot: Int64
    ) -> FilterSettingsStoreError? {
        if let syncErr = syncDirectory(sensitiveDir) { return syncErr }
        guard case .success(let postScan) = scanSlots(in: sensitiveDir) else {
            return .ioFailure(errno: EIO)
        }
        let priorRemaining = postScan.allSlots.contains { $0.slot < keepingSlot }
        return (postScan.hasLegacyFile || priorRemaining) ? .ioFailure(errno: EIO) : nil
    }

    private func publishFloorWatermark(
        _ newFloor: Int64,
        in sensitiveDir: URL,
        oldFloors: [FilterSettingsSlotEntry]
    ) -> FilterSettingsStoreError? {
        let floorURL = sensitiveDir.appendingPathComponent(floorFileName(for: newFloor), isDirectory: false)
        let desc = Darwin.open(floorURL.path, O_WRONLY | O_CREAT | O_EXCL, S_IRUSR | S_IWUSR)
        if desc >= 0 {
            _ = Darwin.close(desc)
            if let attrErr = applyFileAttributes(at: floorURL) {
                _ = Darwin.unlink(floorURL.path)
                return attrErr
            }
        } else {
            let code = errno
            if code != EEXIST {
                return mapPosixErrno(code)
            }
        }
        if let syncErr = syncDirectory(sensitiveDir) { return syncErr }
        for old in oldFloors where old.slot < newFloor {
            _ = Darwin.unlink(sensitiveDir.appendingPathComponent(old.fileName, isDirectory: false).path)
        }
        return nil
    }

    private func fileInode(at url: URL) -> ino_t? {
        var info = stat()
        guard Darwin.lstat(url.path, &info) == 0 else { return nil }
        return info.st_ino
    }

    private func fileAgeSeconds(at url: URL, now: TimeInterval) -> TimeInterval {
        var info = stat()
        guard Darwin.lstat(url.path, &info) == 0 else { return 0 }
        let mod =
            TimeInterval(info.st_mtimespec.tv_sec)
            + TimeInterval(info.st_mtimespec.tv_nsec) / 1_000_000_000.0
        return max(0, now - mod)
    }

    private func ensureSensitiveDirectory(_ directory: URL) -> FilterSettingsStoreError? {
        do {
            try FileManager.default.createDirectory(
                at: directory,
                withIntermediateDirectories: true,
                attributes: directoryProtectionAttributes()
            )
            if Darwin.access(directory.path, R_OK | W_OK | X_OK) != 0 {
                return mapPosixErrno(errno)
            }
            return applyFileAttributes(at: directory)
        } catch let error as NSError {
            return mapFoundationError(error)
        }
    }

    private func directoryProtectionAttributes() -> [FileAttributeKey: Any]? {
        #if os(iOS)
            return [.protectionKey: FileProtectionType.complete]
        #else
            return nil
        #endif
    }

    private func readFilePosix(at url: URL) -> Result<[UInt8]?, FilterSettingsStoreError> {
        let descriptor = Darwin.open(url.path, O_RDONLY)
        if descriptor < 0 {
            let code = errno
            return code == ENOENT ? .success(nil) : .failure(mapPosixErrno(code))
        }
        defer { _ = Darwin.close(descriptor) }
        var output: [UInt8] = []
        var buffer = [UInt8](repeating: 0, count: 4096)
        while true {
            let count = Darwin.read(descriptor, &buffer, buffer.count)
            if count < 0 {
                let code = errno
                if code == EINTR { continue }
                return .failure(mapPosixErrno(code))
            }
            if count == 0 { break }
            output.append(contentsOf: buffer[0..<count])
        }
        return .success(output)
    }

    private func writeTempFileAndSync(bytes: [UInt8], to tempURL: URL) -> FilterSettingsStoreError? {
        let descriptor = Darwin.open(tempURL.path, O_WRONLY | O_CREAT | O_EXCL, S_IRUSR | S_IWUSR)
        guard descriptor >= 0 else {
            return mapPosixErrno(errno)
        }
        // Apply protection class + backup exclusion before writing sensitive bytes (`031`, `B2`).
        if let attrErr = applyFileAttributes(at: tempURL) {
            _ = Darwin.close(descriptor)
            return attrErr
        }
        var writeError: FilterSettingsStoreError?
        bytes.withUnsafeBytes { raw in
            guard let base = raw.baseAddress else { return }
            var written = 0
            while written < raw.count {
                let count = Darwin.write(descriptor, base.advanced(by: written), raw.count - written)
                if count < 0 {
                    let code = errno
                    if code == EINTR { continue }
                    writeError = mapPosixErrno(code)
                    return
                }
                written += count
            }
        }
        if writeError == nil && Darwin.fcntl(descriptor, F_FULLFSYNC) != 0 {
            if Darwin.fsync(descriptor) != 0 {
                writeError = mapPosixErrno(errno)
            }
        }
        _ = Darwin.close(descriptor)
        return writeError
    }

    private func applyFileAttributes(at url: URL) -> FilterSettingsStoreError? {
        do {
            #if os(iOS)
                try FileManager.default.setAttributes(
                    [.protectionKey: FileProtectionType.complete],
                    ofItemAtPath: url.path
                )
            #endif
            var values = URLResourceValues()
            values.isExcludedFromBackup = true
            var mutableURL = url
            try mutableURL.setResourceValues(values)
            return nil
        } catch let error as NSError {
            return mapFoundationError(error)
        }
    }

    private func syncDirectory(_ directory: URL) -> FilterSettingsStoreError? {
        let descriptor = Darwin.open(directory.path, O_RDONLY)
        guard descriptor >= 0 else { return mapPosixErrno(errno) }
        defer { _ = Darwin.close(descriptor) }
        if Darwin.fcntl(descriptor, F_FULLFSYNC) != 0 {
            if Darwin.fsync(descriptor) != 0 {
                return mapPosixErrno(errno)
            }
        }
        return nil
    }

    private func mapPosixErrno(_ code: Int32) -> FilterSettingsStoreError {
        #if os(iOS)
            if code == EACCES || code == EPERM {
                return .locked
            }
        #endif
        switch code {
        case ENOSPC, EDQUOT: return .noSpace
        default: return .ioFailure(errno: code)
        }
    }

    private func mapFoundationError(_ error: NSError) -> FilterSettingsStoreError {
        if error.domain == NSCocoaErrorDomain {
            #if os(iOS)
                if error.code == NSFileReadNoPermissionError || error.code == NSFileWriteNoPermissionError {
                    return .locked
                }
            #endif
            if error.code == NSFileWriteOutOfSpaceError {
                return .noSpace
            }
        }
        if error.domain == NSPOSIXErrorDomain {
            return mapPosixErrno(Int32(error.code))
        }
        if let underlying = error.userInfo[NSUnderlyingErrorKey] as? NSError {
            return mapFoundationError(underlying)
        }
        return .ioFailure(errno: EIO)
    }
}
