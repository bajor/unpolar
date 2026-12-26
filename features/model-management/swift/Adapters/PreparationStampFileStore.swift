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

/// Feature-owned atomic revisioned file store for `PreparationStampRecord` (`030`, ADR-0064 decisions 10 & 11).
/// Lock-free `open`/`read`/`close` in `.appex` with zero `NSFileCoordinator` XPC calls or held descriptors.
public struct PreparationStampFileStore: Sendable {
    private static let lockStaleThresholdSeconds: TimeInterval = 0.25
    private static let maxLockWaitAttempts = 80
    private static let lockRetrySleepMicroseconds: useconds_t = 5_000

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
        switch readFilePosix(at: targetURL(in: root)) {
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
        let target = targetURL(in: root)
        if role == .containingApp {
            return executeContainingAppWrite(
                record: record,
                expectedRevision: expectedRevision,
                sensitiveDir: sensitiveDir,
                targetURL: target
            )
        }
        return performAtomicCAS(
            record: record,
            expectedRevision: expectedRevision,
            sensitiveDir: sensitiveDir,
            targetURL: target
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

    private func targetURL(in root: URL) -> URL {
        sensitiveDirectoryURL(in: root)
            .appendingPathComponent(PreparationStampStoreSchema.fileName, isDirectory: false)
    }
}

extension PreparationStampFileStore {
    private func executeContainingAppWrite(
        record: PreparationStampRecord,
        expectedRevision: Int64?,
        sensitiveDir: URL,
        targetURL: URL
    ) -> Result<PreparationStampRecord, PreparationStampStoreError> {
        #if os(iOS)
            let outcomeLock = OSAllocatedUnfairLock<
                Result<PreparationStampRecord, PreparationStampStoreError>?
            >(initialState: nil)
            let semaphore = DispatchSemaphore(value: 0)
            let reason = "unpolar.model-management.stamp-write"
            ProcessInfo.processInfo.performExpiringActivity(withReason: reason) { expired in
                defer { semaphore.signal() }
                if expired {
                    outcomeLock.withLock {
                        $0 = .failure(.unavailable(reason: "expiring_activity_expired"))
                    }
                    return
                }
                let res = coordinateWrite(
                    record: record,
                    expectedRevision: expectedRevision,
                    sensitiveDir: sensitiveDir,
                    targetURL: targetURL
                )
                outcomeLock.withLock { $0 = res }
            }
            semaphore.wait()
            return outcomeLock.withLock { $0 }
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
                sensitiveDir: sensitiveDir,
                targetURL: targetURL
            )
        #endif
    }

    private func coordinateWrite(
        record: PreparationStampRecord,
        expectedRevision: Int64?,
        sensitiveDir: URL,
        targetURL: URL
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
            writingItemAt: targetURL,
            options: .forReplacing,
            error: &coordinatorError
        ) { url in
            writeResult = performAtomicCAS(
                record: record,
                expectedRevision: expectedRevision,
                sensitiveDir: sensitiveDir,
                targetURL: url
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
        sensitiveDir: URL,
        targetURL: URL
    ) -> Result<PreparationStampRecord, PreparationStampStoreError> {
        if let dirErr = ensureSensitiveDirectory(sensitiveDir) {
            return .failure(dirErr)
        }
        let lockURL = sensitiveDir.appendingPathComponent(
            ".\(PreparationStampStoreSchema.fileName).lock",
            isDirectory: false
        )
        if let lockErr = acquireCommitLock(at: lockURL) {
            return .failure(lockErr)
        }
        defer { _ = Darwin.unlink(lockURL.path) }

        let currentRevision: Int64
        switch readCurrentRevision(at: targetURL) {
        case .success(let rev):
            currentRevision = rev
        case .failure(let error):
            return .failure(error)
        }

        if let expectedRevision, expectedRevision != currentRevision {
            return .failure(.revisionConflict(expected: expectedRevision, actual: currentRevision))
        }
        if record.stampRevision <= currentRevision {
            return .failure(.revisionConflict(expected: currentRevision + 1, actual: currentRevision))
        }

        let payload = PreparationStampRecordCodec.encode(record)
        let tempURL = sensitiveDir.appendingPathComponent(
            ".\(PreparationStampStoreSchema.fileName).tmp.\(UUID().uuidString)",
            isDirectory: false
        )
        if let writeErr = writeTempFileAndSync(bytes: payload, to: tempURL) {
            _ = Darwin.unlink(tempURL.path)
            return .failure(writeErr)
        }
        guard Darwin.rename(tempURL.path, targetURL.path) == 0 else {
            let code = errno
            _ = Darwin.unlink(tempURL.path)
            return .failure(mapPosixErrno(code))
        }
        syncDirectory(sensitiveDir)
        return .success(record)
    }

    private func readCurrentRevision(at targetURL: URL) -> Result<Int64, PreparationStampStoreError> {
        switch readFilePosix(at: targetURL) {
        case .success(nil):
            return .success(0)
        case .success(let bytes?):
            do {
                return .success(try PreparationStampRecordCodec.decode(bytes).stampRevision)
            } catch {
                return .failure(error)
            }
        case .failure(let error):
            return .failure(error)
        }
    }

    private func ensureSensitiveDirectory(_ directory: URL) -> PreparationStampStoreError? {
        do {
            try FileManager.default.createDirectory(
                at: directory,
                withIntermediateDirectories: true,
                attributes: directoryProtectionAttributes()
            )
            var values = URLResourceValues()
            values.isExcludedFromBackup = true
            var mutableDir = directory
            try? mutableDir.setResourceValues(values)
            return nil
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

    private func acquireCommitLock(at lockURL: URL) -> PreparationStampStoreError? {
        for _ in 0..<Self.maxLockWaitAttempts {
            let descriptor = Darwin.open(lockURL.path, O_WRONLY | O_CREAT | O_EXCL, S_IRUSR | S_IWUSR)
            if descriptor >= 0 {
                let marker = "\(getpid())\n"
                _ = marker.withCString { ptr in
                    Darwin.write(descriptor, ptr, strlen(ptr))
                }
                _ = Darwin.close(descriptor)
                return nil
            }
            let code = errno
            if code != EEXIST {
                return mapPosixErrno(code)
            }
            reclaimLockIfStale(at: lockURL)
            usleep(Self.lockRetrySleepMicroseconds)
        }
        return .ioFailure(errno: EBUSY)
    }

    private func reclaimLockIfStale(at lockURL: URL) {
        var info = stat()
        guard Darwin.lstat(lockURL.path, &info) == 0 else { return }
        let modTime =
            TimeInterval(info.st_mtimespec.tv_sec)
            + TimeInterval(info.st_mtimespec.tv_nsec) / 1_000_000_000.0
        guard Date().timeIntervalSince1970 - modTime >= Self.lockStaleThresholdSeconds else { return }
        let reclaimURL = lockURL.deletingLastPathComponent()
            .appendingPathComponent(".reclaim.\(UUID().uuidString)", isDirectory: false)
        if Darwin.rename(lockURL.path, reclaimURL.path) == 0 {
            _ = Darwin.unlink(reclaimURL.path)
        }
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
            _ = Darwin.fsync(descriptor)
        }
        _ = Darwin.close(descriptor)
        if let writeError { return writeError }
        applyFileAttributes(at: tempURL)
        return nil
    }

    private func applyFileAttributes(at url: URL) {
        #if os(iOS)
            try? FileManager.default.setAttributes(
                [.protectionKey: FileProtectionType.complete],
                ofItemAtPath: url.path
            )
        #endif
        var values = URLResourceValues()
        values.isExcludedFromBackup = true
        var mutableURL = url
        try? mutableURL.setResourceValues(values)
    }

    private func syncDirectory(_ directory: URL) {
        let descriptor = Darwin.open(directory.path, O_RDONLY)
        guard descriptor >= 0 else { return }
        defer { _ = Darwin.close(descriptor) }
        if Darwin.fcntl(descriptor, F_FULLFSYNC) != 0 {
            _ = Darwin.fsync(descriptor)
        }
    }

    private func mapPosixErrno(_ code: Int32) -> PreparationStampStoreError {
        switch code {
        case EACCES, EPERM: return .locked
        case ENOSPC, EDQUOT: return .noSpace
        default: return .ioFailure(errno: code)
        }
    }

    private func mapFoundationError(_ error: NSError) -> PreparationStampStoreError {
        if error.domain == NSCocoaErrorDomain {
            switch error.code {
            case NSFileReadNoPermissionError, NSFileWriteNoPermissionError: return .locked
            case NSFileWriteOutOfSpaceError: return .noSpace
            default: break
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
