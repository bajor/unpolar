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
    let allowCorruptOverwrite: Bool
    let revisionOf: @Sendable (Record) -> Int64
    let encode: @Sendable (Record) -> [UInt8]
    let decodeRevision: @Sendable ([UInt8]) throws(FilterSettingsStoreError) -> Int64

    init(
        record: Record,
        expectedRevision: Int64?,
        role: FilterSettingsWriteRole,
        allowCorruptOverwrite: Bool = false,
        revisionOf: @escaping @Sendable (Record) -> Int64,
        encode: @escaping @Sendable (Record) -> [UInt8],
        decodeRevision: @escaping @Sendable ([UInt8]) throws(FilterSettingsStoreError) -> Int64
    ) {
        self.record = record
        self.expectedRevision = expectedRevision
        self.role = role
        self.allowCorruptOverwrite = allowCorruptOverwrite
        self.revisionOf = revisionOf
        self.encode = encode
        self.decodeRevision = decodeRevision
    }
}

/// Narrow internal POSIX atomic-rename file engine scoped strictly to `FilterSettingsAdapters` (`030`).
/// Lock-free `open`/`read`/`close` on `.appex`, temp-file + `F_FULLFSYNC` + `rename(2)` + `O_CREAT|O_EXCL` CAS.
struct FilterSettingsAtomicFileIO: Sendable {
    private static let lockStaleThresholdSeconds: TimeInterval = 0.25
    private static let maxLockWaitAttempts = 80
    private static let lockRetrySleepMicroseconds: useconds_t = 5_000

    let fileName: String
    let locationProvider: @Sendable () -> FilterSettingsContainerLocation

    func readBytes() -> Result<[UInt8]?, FilterSettingsStoreError> {
        guard case .available(let root) = locationProvider() else {
            return .failure(unavailableError())
        }
        return readFilePosix(at: targetURL(in: root))
    }

    func writeAtomically<Record: Equatable & Sendable>(
        _ spec: AtomicWriteSpec<Record>
    ) -> Result<Record, FilterSettingsStoreError> {
        guard case .available(let root) = locationProvider() else {
            return .failure(unavailableError())
        }
        let sensitiveDir = sensitiveDirectoryURL(in: root)
        let target = targetURL(in: root)
        if spec.role == .containingApp {
            return executeContainingAppWrite(sensitiveDir: sensitiveDir, target: target) { coordinatedURL in
                performAtomicCAS(spec, sensitiveDir: sensitiveDir, targetURL: coordinatedURL)
            }
        }
        return performAtomicCAS(spec, sensitiveDir: sensitiveDir, targetURL: target)
    }

    func unlinkLastResortOnNoSpace() -> Result<Void, FilterSettingsStoreError> {
        guard case .available(let root) = locationProvider() else {
            return .failure(unavailableError())
        }
        let target = targetURL(in: root)
        if Darwin.unlink(target.path) == 0 || errno == ENOENT {
            return .success(Void())
        }
        return .failure(mapPosixErrno(errno))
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

    private func targetURL(in root: URL) -> URL {
        sensitiveDirectoryURL(in: root).appendingPathComponent(fileName, isDirectory: false)
    }
}

extension FilterSettingsAtomicFileIO {
    private func executeContainingAppWrite<Record: Sendable>(
        sensitiveDir: URL,
        target: URL,
        body: @escaping @Sendable (URL) -> Result<Record, FilterSettingsStoreError>
    ) -> Result<Record, FilterSettingsStoreError> {
        #if os(iOS)
            let outcomeLock = OSAllocatedUnfairLock<Result<Record, FilterSettingsStoreError>?>(
                initialState: nil
            )
            let semaphore = DispatchSemaphore(value: 0)
            let reason = "unpolar.filter-settings.atomic-write"
            ProcessInfo.processInfo.performExpiringActivity(withReason: reason) { expired in
                defer { semaphore.signal() }
                if expired {
                    outcomeLock.withLock {
                        $0 = .failure(.unavailable(reason: "expiring_activity_expired"))
                    }
                    return
                }
                let res = coordinateWrite(sensitiveDir: sensitiveDir, target: target, body: body)
                outcomeLock.withLock { $0 = res }
            }
            semaphore.wait()
            return outcomeLock.withLock { $0 }
                ?? .failure(.unavailable(reason: "expiring_activity_incomplete"))
        #else
            let activity = ProcessInfo.processInfo.beginActivity(
                options: [.suddenTerminationDisabled, .automaticTerminationDisabled],
                reason: "unpolar.filter-settings.atomic-write"
            )
            defer { ProcessInfo.processInfo.endActivity(activity) }
            return coordinateWrite(sensitiveDir: sensitiveDir, target: target, body: body)
        #endif
    }

    private func coordinateWrite<Record>(
        sensitiveDir: URL,
        target: URL,
        body: (URL) -> Result<Record, FilterSettingsStoreError>
    ) -> Result<Record, FilterSettingsStoreError> {
        if let dirErr = ensureSensitiveDirectory(sensitiveDir) {
            return .failure(dirErr)
        }
        var coordinatorError: NSError?
        var writeResult: Result<Record, FilterSettingsStoreError> = .failure(.ioFailure(errno: EIO))
        let coordinator = NSFileCoordinator(filePresenter: nil)
        coordinator.coordinate(
            writingItemAt: target,
            options: .forReplacing,
            error: &coordinatorError
        ) { url in
            writeResult = body(url)
        }
        if let coordinatorError {
            return .failure(mapFoundationError(coordinatorError))
        }
        return writeResult
    }

    private func performAtomicCAS<Record: Equatable & Sendable>(
        _ spec: AtomicWriteSpec<Record>,
        sensitiveDir: URL,
        targetURL: URL
    ) -> Result<Record, FilterSettingsStoreError> {
        if let dirErr = ensureSensitiveDirectory(sensitiveDir) {
            return .failure(dirErr)
        }
        let lockURL = sensitiveDir.appendingPathComponent(".\(fileName).lock", isDirectory: false)
        if let lockErr = acquireCommitLock(at: lockURL) {
            return .failure(lockErr)
        }
        defer { _ = Darwin.unlink(lockURL.path) }

        let currentRevision: Int64
        switch readCurrentRevision(at: targetURL, spec: spec) {
        case .success(let rev):
            currentRevision = rev
        case .failure(let error):
            return .failure(error)
        }

        if let expected = spec.expectedRevision, expected != currentRevision {
            return .failure(.revisionConflict(expected: expected, actual: currentRevision))
        }
        if spec.revisionOf(spec.record) <= currentRevision {
            return .failure(.revisionConflict(expected: currentRevision + 1, actual: currentRevision))
        }

        return stageAndRename(
            bytes: spec.encode(spec.record),
            record: spec.record,
            sensitiveDir: sensitiveDir,
            targetURL: targetURL
        )
    }

    private func readCurrentRevision<Record: Equatable & Sendable>(
        at targetURL: URL,
        spec: AtomicWriteSpec<Record>
    ) -> Result<Int64, FilterSettingsStoreError> {
        switch readFilePosix(at: targetURL) {
        case .success(nil):
            return .success(0)
        case .success(let bytes?):
            do {
                return .success(try spec.decodeRevision(bytes))
            } catch {
                return spec.allowCorruptOverwrite ? .success(0) : .failure(error)
            }
        case .failure(let error):
            return .failure(error)
        }
    }

    private func stageAndRename<Record>(
        bytes: [UInt8],
        record: Record,
        sensitiveDir: URL,
        targetURL: URL
    ) -> Result<Record, FilterSettingsStoreError> {
        let tempURL = sensitiveDir.appendingPathComponent(
            ".\(fileName).tmp.\(UUID().uuidString)",
            isDirectory: false
        )
        if let writeErr = writeTempFileAndSync(bytes: bytes, to: tempURL) {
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

    private func ensureSensitiveDirectory(_ directory: URL) -> FilterSettingsStoreError? {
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

    private func acquireCommitLock(at lockURL: URL) -> FilterSettingsStoreError? {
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

    private func mapPosixErrno(_ code: Int32) -> FilterSettingsStoreError {
        switch code {
        case EACCES, EPERM: return .locked
        case ENOSPC, EDQUOT: return .noSpace
        default: return .ioFailure(errno: code)
        }
    }

    private func mapFoundationError(_ error: NSError) -> FilterSettingsStoreError {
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
