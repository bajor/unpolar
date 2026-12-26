import Darwin
import Foundation
import ModelManagementDomain
import SharedContracts
import os

/// Container resolution state injected into `PreparationStampFileStore` (`030`, `B4`).
public enum PreparationStampContainerLocation: Equatable, Sendable {
    case available(URL)
    case unavailable(reason: String)
}

/// Feature-owned lock-free atomic revisioned file store for `PreparationStampRecord`
/// (`030`, ADR-0064 decisions 10 & 11).
///
/// - `.appex` reads scan immutable revisioned files and read via lock-free `open`/`read`/`close`
///   with zero `NSFileCoordinator` XPC calls or held descriptors.
/// - Writes stage to a unique hidden temp file, `F_FULLFSYNC` (or fail closed if `fsync` fails),
///   and commit atomically via `renamex_np(..., RENAME_EXCL)` onto the exclusive successor slot.
public struct PreparationStampFileStore: Sendable {
    private static let maxReadRetries = 8
    private static let staleSlotRetentionSeconds: TimeInterval = 120.0
    private static let orphanTempAgeSeconds: TimeInterval = 60.0

    private let locationProvider: @Sendable () -> PreparationStampContainerLocation

    public init(locationProvider: @escaping @Sendable () -> PreparationStampContainerLocation) {
        self.locationProvider = locationProvider
    }

    public init(containerURL: URL) {
        self.locationProvider = { .available(containerURL) }
    }

    public func read() -> Result<PreparationStampReadResult, PreparationStampStoreError> {
        guard case .available(let root) = locationProvider() else {
            return .failure(unavailableError())
        }
        switch readLatestBytes(in: sensitiveDirectoryURL(in: root)) {
        case .success(nil):
            return .success(.absent)
        case .success(let bytes?):
            do {
                return .success(.present(try PreparationStampRecordCodec.decode(bytes)))
            } catch {
                return .failure(error)
            }
        case .failure(let error):
            return .failure(error)
        }
    }

    public func write(
        _ record: PreparationStampRecord,
        expectedRevision: Int64?,
        role: PreparationStampWriteRole
    ) -> Result<PreparationStampRecord, PreparationStampStoreError> {
        guard case .available(let root) = locationProvider() else {
            return .failure(unavailableError())
        }
        let sensitiveDir = sensitiveDirectoryURL(in: root)
        if role == .containingApp {
            return executeContainingAppWrite(
                record: record,
                expectedRevision: expectedRevision,
                sensitiveDir: sensitiveDir
            )
        }
        return performAtomicCAS(
            record: record,
            expectedRevision: expectedRevision,
            sensitiveDir: sensitiveDir
        )
    }

    public static func openFileDescriptorCount(inside directory: URL) -> Int {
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

    private func unavailableError() -> PreparationStampStoreError {
        if case .unavailable(let reason) = locationProvider() {
            return .unavailable(reason: reason)
        }
        return .unavailable(reason: "container_unavailable")
    }

    private func sensitiveDirectoryURL(in root: URL) -> URL {
        root.appendingPathComponent(PreparationStampStoreSchema.subdirectoryName, isDirectory: true)
    }

    private var fileStem: String {
        let name = PreparationStampStoreSchema.fileName
        return name.hasSuffix(".json") ? String(name.dropLast(5)) : name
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

private struct StampSlotEntry {
    let slot: Int64
    let fileName: String
}

private struct StampSlotScan {
    var highestSlot: StampSlotEntry?
    var highestFloor: Int64 = 0
    var floorFiles: [StampSlotEntry] = []
    var allSlots: [StampSlotEntry] = []
    var orphanTemps: [String] = []
    var hasLegacyFile = false
}

extension PreparationStampFileStore {
    #if os(iOS)
        private struct ExpiringActivityState: Sendable {
            var started = false
            var signaled = false
            var result: Result<PreparationStampRecord, PreparationStampStoreError>?
        }
    #endif

    private func executeContainingAppWrite(
        record: PreparationStampRecord,
        expectedRevision: Int64?,
        sensitiveDir: URL
    ) -> Result<PreparationStampRecord, PreparationStampStoreError> {
        #if os(iOS)
            let stateLock = OSAllocatedUnfairLock(initialState: ExpiringActivityState())
            let semaphore = DispatchSemaphore(value: 0)
            ProcessInfo.processInfo.performExpiringActivity(
                withReason: "unpolar.model-management.stamp-write"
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
                let outcome = coordinateWrite(
                    record: record,
                    expectedRevision: expectedRevision,
                    sensitiveDir: sensitiveDir
                )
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
                reason: "unpolar.model-management.stamp-write"
            )
            defer { ProcessInfo.processInfo.endActivity(activity) }
            return coordinateWrite(
                record: record,
                expectedRevision: expectedRevision,
                sensitiveDir: sensitiveDir
            )
        #endif
    }

    private func coordinateWrite(
        record: PreparationStampRecord,
        expectedRevision: Int64?,
        sensitiveDir: URL
    ) -> Result<PreparationStampRecord, PreparationStampStoreError> {
        if let dirErr = ensureSensitiveDirectory(sensitiveDir) {
            return .failure(dirErr)
        }
        var coordinatorError: NSError?
        var writeResult: Result<PreparationStampRecord, PreparationStampStoreError> = .failure(
            .ioFailure(errno: EIO)
        )
        let coordinator = NSFileCoordinator(filePresenter: nil)
        coordinator.coordinate(
            writingItemAt: sensitiveDir,
            options: .forMerging,
            error: &coordinatorError
        ) { coordinatedURL in
            writeResult = performAtomicCAS(
                record: record,
                expectedRevision: expectedRevision,
                sensitiveDir: coordinatedURL
            )
        }
        if let coordinatorError {
            return .failure(mapFoundationError(coordinatorError))
        }
        return writeResult
    }

    private func performAtomicCAS(
        record: PreparationStampRecord,
        expectedRevision: Int64?,
        sensitiveDir: URL
    ) -> Result<PreparationStampRecord, PreparationStampStoreError> {
        if let dirErr = ensureSensitiveDirectory(sensitiveDir) {
            return .failure(dirErr)
        }
        let state: (slot: Int64, revision: Int64)
        switch readCurrentSlotAndRevision(in: sensitiveDir) {
        case .success(let observed):
            state = observed
        case .failure(let error):
            return .failure(error)
        }

        if let expectedRevision, expectedRevision != state.revision {
            return .failure(.revisionConflict(expected: expectedRevision, actual: state.revision))
        }
        if record.stampRevision != state.revision + 1 {
            return .failure(.revisionConflict(expected: state.revision + 1, actual: state.revision))
        }
        let targetSlot = state.slot + 1
        return stageAndCommitExclusive(
            record: record,
            sensitiveDir: sensitiveDir,
            targetSlot: targetSlot,
            expectedOrObserved: expectedRevision ?? state.revision
        )
    }

    private func stageAndCommitExclusive(
        record: PreparationStampRecord,
        sensitiveDir: URL,
        targetSlot: Int64,
        expectedOrObserved: Int64
    ) -> Result<PreparationStampRecord, PreparationStampStoreError> {
        let tempURL = sensitiveDir.appendingPathComponent(
            ".\(PreparationStampStoreSchema.fileName).tmp.\(UUID().uuidString)",
            isDirectory: false
        )
        let encoded = PreparationStampRecordCodec.encode(record)
        if let writeErr = writeTempFileAndSync(bytes: encoded, to: tempURL) {
            _ = Darwin.unlink(tempURL.path)
            return .failure(writeErr)
        }
        let tempInode = fileInode(at: tempURL)
        let dstURL = sensitiveDir.appendingPathComponent(slotFileName(for: targetSlot), isDirectory: false)
        guard Darwin.renamex_np(tempURL.path, dstURL.path, UInt32(RENAME_EXCL)) == 0 else {
            let code = errno
            _ = Darwin.unlink(tempURL.path)
            if code == EEXIST {
                let latest = latestKnownRevision(in: sensitiveDir, fallback: expectedOrObserved)
                return .failure(.revisionConflict(expected: expectedOrObserved, actual: latest))
            }
            return .failure(mapPosixErrno(code))
        }
        if case .success(let postScan) = scanSlots(in: sensitiveDir), postScan.highestFloor >= targetSlot {
            if let tempInode, fileInode(at: dstURL) == tempInode {
                _ = Darwin.unlink(dstURL.path)
            }
            let latest = max(
                latestKnownRevision(in: sensitiveDir, fallback: postScan.highestFloor),
                postScan.highestFloor
            )
            return .failure(.revisionConflict(expected: expectedOrObserved, actual: latest))
        }
        if let syncErr = syncDirectory(sensitiveDir) {
            return .failure(syncErr)
        }
        cleanupOldFilesBestEffort(in: sensitiveDir, keepingSlot: targetSlot)
        return .success(record)
    }

    private func latestKnownRevision(in sensitiveDir: URL, fallback: Int64) -> Int64 {
        if case .success(let bytes?) = readLatestBytes(in: sensitiveDir) {
            if let rev = try? PreparationStampRecordCodec.decode(bytes).stampRevision { return rev }
        }
        if case .success(let scan) = scanSlots(in: sensitiveDir), let slot = scan.highestSlot?.slot {
            return slot
        }
        return fallback
    }

    private func readCurrentSlotAndRevision(
        in sensitiveDir: URL
    ) -> Result<(slot: Int64, revision: Int64), PreparationStampStoreError> {
        for _ in 0..<Self.maxReadRetries {
            let scan: StampSlotScan
            switch scanSlots(in: sensitiveDir) {
            case .success(let result):
                scan = result
            case .failure(let error):
                return .failure(error)
            }
            let currentSlot = scan.highestSlot?.slot ?? 0
            guard
                let targetName = scan.highestSlot?.fileName
                    ?? (scan.hasLegacyFile ? PreparationStampStoreSchema.fileName : nil)
            else {
                return .success((slot: 0, revision: 0))
            }
            let targetURL = sensitiveDir.appendingPathComponent(targetName, isDirectory: false)
            switch readFilePosix(at: targetURL) {
            case .success(nil):
                continue
            case .success(let bytes?):
                do {
                    let rev = try PreparationStampRecordCodec.decode(bytes).stampRevision
                    return .success((slot: currentSlot, revision: rev))
                } catch {
                    return .failure(error)
                }
            case .failure(let error):
                return .failure(error)
            }
        }
        return .failure(.ioFailure(errno: EAGAIN))
    }

    private func readLatestBytes(in sensitiveDir: URL) -> Result<[UInt8]?, PreparationStampStoreError> {
        for _ in 0..<Self.maxReadRetries {
            let scan: StampSlotScan
            switch scanSlots(in: sensitiveDir) {
            case .success(let result):
                scan = result
            case .failure(let error):
                return .failure(error)
            }
            guard
                let name = scan.highestSlot?.fileName
                    ?? (scan.hasLegacyFile ? PreparationStampStoreSchema.fileName : nil)
            else {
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

    private func scanSlots(in sensitiveDir: URL) -> Result<StampSlotScan, PreparationStampStoreError> {
        guard let dir = Darwin.opendir(sensitiveDir.path) else {
            let code = errno
            return code == ENOENT ? .success(StampSlotScan()) : .failure(mapPosixErrno(code))
        }
        defer { _ = Darwin.closedir(dir) }
        var scan = StampSlotScan()
        while let entry = Darwin.readdir(dir) {
            let name = withUnsafePointer(to: &entry.pointee.d_name) { ptr in
                ptr.withMemoryRebound(to: CChar.self, capacity: Int(MAXNAMLEN) + 1) { String(cString: $0) }
            }
            classifyDirectoryEntry(name, into: &scan)
        }
        return .success(scan)
    }

    private func classifyDirectoryEntry(_ name: String, into scan: inout StampSlotScan) {
        let slotPrefix = "\(fileStem).r"
        let floorPrefix = ".\(fileStem).f"
        let tempPrefix = ".\(PreparationStampStoreSchema.fileName).tmp."
        if name == PreparationStampStoreSchema.fileName {
            scan.hasLegacyFile = true
        } else if name.hasPrefix(tempPrefix) {
            scan.orphanTemps.append(name)
        } else if name.hasPrefix(slotPrefix), name.hasSuffix(".json") {
            let middle = name.dropFirst(slotPrefix.count).dropLast(5)
            if let slot = Int64(middle), slot > 0 {
                let item = StampSlotEntry(slot: slot, fileName: name)
                scan.allSlots.append(item)
                if scan.highestSlot == nil || slot > scan.highestSlot!.slot { scan.highestSlot = item }
            }
        } else if name.hasPrefix(floorPrefix), name.hasSuffix(".floor") {
            let middle = name.dropFirst(floorPrefix.count).dropLast(6)
            if let floor = Int64(middle), floor > 0 {
                scan.floorFiles.append(StampSlotEntry(slot: floor, fileName: name))
                scan.highestFloor = max(scan.highestFloor, floor)
            }
        }
    }

    private func cleanupOldFilesBestEffort(in sensitiveDir: URL, keepingSlot: Int64) {
        guard case .success(let scan) = scanSlots(in: sensitiveDir) else { return }
        let now = Date().timeIntervalSince1970
        if scan.hasLegacyFile {
            let legacyURL = sensitiveDir.appendingPathComponent(
                PreparationStampStoreSchema.fileName,
                isDirectory: false
            )
            _ = Darwin.unlink(legacyURL.path)
        }
        let expiredSlots = scan.allSlots.filter { item in
            item.slot < keepingSlot
                && fileAgeSeconds(
                    at: sensitiveDir.appendingPathComponent(item.fileName, isDirectory: false), now: now
                ) >= Self.staleSlotRetentionSeconds
        }
        if let maxExpired = expiredSlots.map(\.slot).max() {
            let effectiveFloor = max(scan.highestFloor, maxExpired)
            if effectiveFloor > scan.highestFloor {
                guard publishFloorWatermark(effectiveFloor, in: sensitiveDir, oldFloors: scan.floorFiles)
                else {
                    return
                }
            }
            for item in expiredSlots where item.slot <= effectiveFloor {
                _ = Darwin.unlink(sensitiveDir.appendingPathComponent(item.fileName, isDirectory: false).path)
            }
        }
        for tempName in scan.orphanTemps {
            let url = sensitiveDir.appendingPathComponent(tempName, isDirectory: false)
            if fileAgeSeconds(at: url, now: now) >= Self.orphanTempAgeSeconds {
                _ = Darwin.unlink(url.path)
            }
        }
    }

    private func publishFloorWatermark(
        _ newFloor: Int64,
        in sensitiveDir: URL,
        oldFloors: [StampSlotEntry]
    ) -> Bool {
        let floorURL = sensitiveDir.appendingPathComponent(floorFileName(for: newFloor), isDirectory: false)
        let desc = Darwin.open(floorURL.path, O_WRONLY | O_CREAT | O_EXCL, S_IRUSR | S_IWUSR)
        if desc >= 0 {
            _ = Darwin.close(desc)
            if applyFileAttributes(at: floorURL) != nil {
                _ = Darwin.unlink(floorURL.path)
                return false
            }
        } else if errno != EEXIST {
            return false
        }
        guard syncDirectory(sensitiveDir) == nil else { return false }
        for old in oldFloors where old.slot < newFloor {
            _ = Darwin.unlink(sensitiveDir.appendingPathComponent(old.fileName, isDirectory: false).path)
        }
        return true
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

    private func ensureSensitiveDirectory(_ directory: URL) -> PreparationStampStoreError? {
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

    private func readFilePosix(at url: URL) -> Result<[UInt8]?, PreparationStampStoreError> {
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

    private func writeTempFileAndSync(bytes: [UInt8], to tempURL: URL) -> PreparationStampStoreError? {
        let descriptor = Darwin.open(tempURL.path, O_WRONLY | O_CREAT | O_EXCL, S_IRUSR | S_IWUSR)
        guard descriptor >= 0 else {
            return mapPosixErrno(errno)
        }
        // Apply protection class + backup exclusion before writing sensitive bytes (`031`, `B2`).
        if let attrErr = applyFileAttributes(at: tempURL) {
            _ = Darwin.close(descriptor)
            return attrErr
        }
        var writeError: PreparationStampStoreError?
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

    private func applyFileAttributes(at url: URL) -> PreparationStampStoreError? {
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

    private func syncDirectory(_ directory: URL) -> PreparationStampStoreError? {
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

    private func mapPosixErrno(_ code: Int32) -> PreparationStampStoreError {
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

    private func mapFoundationError(_ error: NSError) -> PreparationStampStoreError {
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

/// Compile-time PRIV-03 (B5) guard: paired concrete overloads intentionally create compile-time
/// overload ambiguity on `"\(record)"` (Swift ignores `@available(*, unavailable)` when stdlib's
/// generic `appendInterpolation<T>` is available), rejecting direct, Composition-typealias, and
/// pattern-bound string interpolation at compile time.
extension DefaultStringInterpolation {
    public mutating func appendInterpolation(
        _ value: PreparationStampRecord, priv03ForbiddenInterpolationA: Bool = false
    ) {}
    public mutating func appendInterpolation(
        _ value: PreparationStampRecord, priv03ForbiddenInterpolationB: UInt8 = 0
    ) {}
}
