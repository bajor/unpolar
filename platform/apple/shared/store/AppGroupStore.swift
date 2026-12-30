import Darwin
import Foundation

/// Protected subdirectories inside the shared App Group container (`031`, `PRIV-03`, ADR-0064 decision 10).
public enum AppGroupSubdirectory: String, Equatable, Hashable, Sendable, CaseIterable {
    /// Special-category user data (`NSFileProtectionComplete` on iOS/iPadOS; backup-excluded everywhere).
    case sensitive = "Sensitive"
    /// Non-sensitive atomic in-flight crash marker (`NSFileProtectionCompleteUntilFirstUserAuthentication`
    /// on iOS/iPadOS so screen lock never blocks marker cleanup; backup-excluded everywhere).
    case runtimeState = "RuntimeState"
}

/// Resolved directory pair inside an available protected App Group container (`031`).
public struct AppGroupProtectedDirectories: Equatable, Hashable, Sendable {
    public let sensitiveDirectory: URL
    public let runtimeStateDirectory: URL

    public init(containerRoot: URL) {
        self.sensitiveDirectory = containerRoot.appendingPathComponent(
            AppGroupSubdirectory.sensitive.rawValue,
            isDirectory: true
        )
        self.runtimeStateDirectory = containerRoot.appendingPathComponent(
            AppGroupSubdirectory.runtimeState.rawValue,
            isDirectory: true
        )
    }

    public func url(for subdirectory: AppGroupSubdirectory) -> URL {
        switch subdirectory {
        case .sensitive: return sensitiveDirectory
        case .runtimeState: return runtimeStateDirectory
        }
    }
}

/// Closed, privacy-safe I/O failure taxonomy for `AppGroupStoreOutcome.error` (`031`, `PRIV-03`).
/// Excludes `.unavailable` and `.locked` so impossible states like `.error(.locked)` are
/// unconstructable at compile time.
public enum AppGroupStoreIOError: Error, Equatable, Hashable, Sendable {
    case corrupt
    case noSpace
    case ioFailure(errno: Int32)
}

extension AppGroupStoreIOError: CustomStringConvertible, CustomDebugStringConvertible {
    public var description: String {
        switch self {
        case .corrupt:
            return "AppGroupStoreIOError.corrupt"
        case .noSpace:
            return "AppGroupStoreIOError.noSpace"
        case .ioFailure(let code):
            return "AppGroupStoreIOError.ioFailure(errno=\(code))"
        }
    }

    public var debugDescription: String { description }
}

/// Internal closed error taxonomy used across POSIX/Foundation helpers before lifting into
/// `AppGroupStoreOutcome`.
private enum AppGroupStoreError: Error, Equatable, Hashable, Sendable {
    case unavailable(AppGroupResolutionFailure)
    case locked
    case corrupt
    case noSpace
    case ioFailure(errno: Int32)
}

/// Typed production outcome for `AppGroupStore` separating unavailable, locked, and I/O errors (`031`).
public enum AppGroupStoreOutcome<Value: Equatable & Sendable>: Equatable, Sendable {
    case success(Value)
    case unavailable(AppGroupResolutionFailure)
    case locked
    case error(AppGroupStoreIOError)
}

/// Non-sensitive inference execution phase recorded in the `RuntimeState/` crash marker (`031`, `076`).
public enum RuntimeCrashMarkerPhase: String, Codable, Equatable, Hashable, Sendable, CaseIterable {
    case load
    case decode
}

/// Non-sensitive atomic in-flight crash marker stored solely in `RuntimeState/` (`031`, `076`).
public struct RuntimeCrashMarker: Codable, Equatable, Hashable, Sendable {
    public static let currentSchemaVersion = 1
    public static let fileName = "in-flight-marker.v1.json"

    public let schemaVersion: Int
    public let pid: Int32
    public let bootSessionId: String
    public let phase: RuntimeCrashMarkerPhase
    public let startedAtEpochMs: Int64
    public let lastAvailableMemoryBytes: UInt64?

    public init(
        schemaVersion: Int = RuntimeCrashMarker.currentSchemaVersion,
        pid: Int32,
        bootSessionId: String,
        phase: RuntimeCrashMarkerPhase,
        startedAtEpochMs: Int64,
        lastAvailableMemoryBytes: UInt64? = nil
    ) {
        self.schemaVersion = schemaVersion
        self.pid = pid
        self.bootSessionId = bootSessionId
        self.phase = phase
        self.startedAtEpochMs = startedAtEpochMs
        self.lastAvailableMemoryBytes = lastAvailableMemoryBytes
    }
}

/// Real filesystem inspection entry for one directory or file under the App Group container (`031`, `B2`, `B3`).
public struct AppGroupPathAudit: Codable, Equatable, Hashable, Sendable {
    public let relativePath: String
    public let subdirectory: String
    public let isDirectory: Bool
    public let isExcludedFromBackup: Bool
    /// iOS/iPadOS `FileProtectionType.rawValue`, or `nil` on macOS (never claims iOS protection on Mac).
    public let fileProtectionClass: String?
}

/// Complete real-filesystem audit snapshot of `Sensitive/` and `RuntimeState/` (`031`, `B2`, `B3`).
public struct AppGroupStorageAudit: Codable, Equatable, Sendable {
    public let platform: String
    public let sensitiveEntries: [AppGroupPathAudit]
    public let runtimeStateEntries: [AppGroupPathAudit]
    public let sqliteSidecarFiles: [String]
    public let allSensitiveCompleteOnIOS: Bool
    public let allRuntimeStateAfterFirstUnlockOnIOS: Bool
    public let allExcludedFromBackup: Bool
    public let zeroSQLiteSidecars: Bool
    public let claimsIOSProtectionOnMacOS: Bool

    /// Evaluates whether this layout audit plus live staging temp audits satisfy platform `PRIV-03` rules (`031`).
    public func passesPlatformRules(
        sensitiveStaging: AppGroupPathAudit,
        runtimeStaging: AppGroupPathAudit
    ) -> Bool {
        let stagingBackupOK =
            sensitiveStaging.isExcludedFromBackup && runtimeStaging.isExcludedFromBackup
        guard allExcludedFromBackup && zeroSQLiteSidecars && stagingBackupOK else {
            return false
        }
        #if os(iOS) && !targetEnvironment(simulator)
            let sensClassOK =
                sensitiveStaging.fileProtectionClass == FileProtectionType.complete.rawValue
            let rtClassOK =
                runtimeStaging.fileProtectionClass
                == FileProtectionType.completeUntilFirstUserAuthentication.rawValue
            return allSensitiveCompleteOnIOS
                && allRuntimeStateAfterFirstUnlockOnIOS
                && sensClassOK
                && rtClassOK
        #elseif os(iOS)
            // iOS Simulator runs on host macOS APFS without a hardware Data Protection keybag;
            // real NSFileProtectionComplete / CompleteUntilFirstUserAuthentication enforcement is
            // verified on physical iPad Air M3 (`UnpolarIOSProtectedStorageTests`, `B2`).
            return true
        #else
            return !claimsIOSProtectionOnMacOS
                && sensitiveStaging.fileProtectionClass == nil
                && runtimeStaging.fileProtectionClass == nil
        #endif
    }
}

/// Production protected App Group storage adapter owning the `Sensitive/` and `RuntimeState/`
/// boundary, backup exclusion, platform file protection, and non-sensitive crash marker (`031`).
/// Never falls back to app-private, caches, temp, or log locations when group access fails.
public struct AppGroupStore: Sendable {
    public static let sensitiveStoreFileStems: [String] = [
        "consent-record.v1",
        "user-preferences.v1",
        "filter-revision.v1",
        "imported-sites.v1",
        "decision-settings.v1",
        "device-site-state.v1",
        "inference-stats-g",
        "preparation-stamp.v1",
    ]

    private let resolutionProvider: @Sendable () -> AppGroupResolution

    public init(resolutionProvider: @escaping @Sendable () -> AppGroupResolution) {
        self.resolutionProvider = resolutionProvider
    }

    /// Resolves and hardens both `Sensitive/` and `RuntimeState/` subdirectories in the App Group.
    public func prepareLayout() -> AppGroupStoreOutcome<AppGroupProtectedDirectories> {
        switch resolutionProvider() {
        case .unavailable(let failure):
            return .unavailable(failure)
        case .available(let root):
            let layout = AppGroupProtectedDirectories(containerRoot: root)
            if let err = ensureProtectedDirectory(layout.sensitiveDirectory, kind: .sensitive) {
                return outcomeFromError(err)
            }
            if let err = ensureProtectedDirectory(layout.runtimeStateDirectory, kind: .runtimeState) {
                return outcomeFromError(err)
            }
            return .success(layout)
        }
    }

    /// Atomically stages, protects, fsyncs, and renames the non-sensitive in-flight crash marker
    /// inside `RuntimeState/` (`NSFileProtectionCompleteUntilFirstUserAuthentication` on iOS/iPadOS).
    public func writeCrashMarker(_ marker: RuntimeCrashMarker) -> AppGroupStoreOutcome<RuntimeCrashMarker> {
        switch resolutionProvider() {
        case .unavailable(let failure):
            return .unavailable(failure)
        case .available(let root):
            let layout = AppGroupProtectedDirectories(containerRoot: root)
            if let err = ensureProtectedDirectory(layout.runtimeStateDirectory, kind: .runtimeState) {
                return outcomeFromError(err)
            }
            let payload: [UInt8]
            do {
                let encoder = JSONEncoder()
                encoder.outputFormatting = [.sortedKeys]
                payload = Array(try encoder.encode(marker))
            } catch {
                return .error(.corrupt)
            }
            let targetURL = layout.runtimeStateDirectory.appendingPathComponent(
                RuntimeCrashMarker.fileName,
                isDirectory: false
            )
            let tempURL = layout.runtimeStateDirectory.appendingPathComponent(
                ".\(RuntimeCrashMarker.fileName).tmp.\(UUID().uuidString)",
                isDirectory: false
            )
            if let writeErr = writeProtectedTempFile(bytes: payload, to: tempURL, kind: .runtimeState) {
                _ = Darwin.unlink(tempURL.path)
                return outcomeFromError(writeErr)
            }
            guard Darwin.rename(tempURL.path, targetURL.path) == 0 else {
                let code = errno
                _ = Darwin.unlink(tempURL.path)
                return outcomeFromError(mapPosixErrno(code))
            }
            if let syncErr = syncDirectory(layout.runtimeStateDirectory) {
                return outcomeFromError(syncErr)
            }
            return .success(marker)
        }
    }

    /// Lock-free POSIX read of the non-sensitive `RuntimeState/` crash marker (zero held FDs).
    public func readCrashMarker() -> AppGroupStoreOutcome<RuntimeCrashMarker?> {
        switch resolutionProvider() {
        case .unavailable(let failure):
            return .unavailable(failure)
        case .available(let root):
            let layout = AppGroupProtectedDirectories(containerRoot: root)
            let targetURL = layout.runtimeStateDirectory.appendingPathComponent(
                RuntimeCrashMarker.fileName,
                isDirectory: false
            )
            switch readFilePosix(at: targetURL) {
            case .success(nil):
                return .success(nil)
            case .success(let bytes?):
                do {
                    let marker = try JSONDecoder().decode(RuntimeCrashMarker.self, from: Data(bytes))
                    guard marker.schemaVersion == RuntimeCrashMarker.currentSchemaVersion else {
                        return .error(.corrupt)
                    }
                    return .success(marker)
                } catch {
                    return .error(.corrupt)
                }
            case .failure(let err):
                return outcomeFromError(err)
            }
        }
    }

    /// Removes the `RuntimeState/` crash marker and syncs its parent directory (`076` cleanup).
    public func clearCrashMarker() -> AppGroupStoreOutcome<Bool> {
        switch resolutionProvider() {
        case .unavailable(let failure):
            return .unavailable(failure)
        case .available(let root):
            let layout = AppGroupProtectedDirectories(containerRoot: root)
            let targetURL = layout.runtimeStateDirectory.appendingPathComponent(
                RuntimeCrashMarker.fileName,
                isDirectory: false
            )
            if Darwin.unlink(targetURL.path) != 0 {
                let code = errno
                if code == ENOENT {
                    return .success(false)
                }
                return outcomeFromError(mapPosixErrno(code))
            }
            if let syncErr = syncDirectory(layout.runtimeStateDirectory) {
                return outcomeFromError(syncErr)
            }
            return .success(true)
        }
    }

    /// Inspects real on-disk protection classes, backup exclusion flags, and absence of SQLite sidecars
    /// across `Sensitive/` and `RuntimeState/` (including hidden files and staging paths).
    public func inspectLayout() -> AppGroupStoreOutcome<AppGroupStorageAudit> {
        switch resolutionProvider() {
        case .unavailable(let failure):
            return .unavailable(failure)
        case .available(let root):
            let layout = AppGroupProtectedDirectories(containerRoot: root)
            do {
                let sensitiveEntries = try collectPathAudits(in: layout.sensitiveDirectory, kind: .sensitive)
                    .get()
                let runtimeEntries = try collectPathAudits(
                    in: layout.runtimeStateDirectory, kind: .runtimeState
                ).get()
                return .success(
                    buildAuditSummary(
                        sensitiveEntries: sensitiveEntries,
                        runtimeEntries: runtimeEntries,
                        sidecars: collectSQLiteSidecars(in: root)
                    )
                )
            } catch {
                return outcomeFromError(error)
            }
        }
    }

    #if DEBUG
        /// Creates a real staging temp file in `subdirectory` via the production staging path,
        /// inspects its live on-disk protection class and `isExcludedFromBackup` flag, and unlinks it.
        public func inspectLiveStagingTempFile(
            in subdirectory: AppGroupSubdirectory
        ) -> AppGroupStoreOutcome<AppGroupPathAudit> {
            switch resolutionProvider() {
            case .unavailable(let failure):
                return .unavailable(failure)
            case .available(let root):
                let layout = AppGroupProtectedDirectories(containerRoot: root)
                let dir = layout.url(for: subdirectory)
                if let err = ensureProtectedDirectory(dir, kind: subdirectory) {
                    return outcomeFromError(err)
                }
                let tempURL = dir.appendingPathComponent(
                    ".staging-audit.v1.json.tmp.\(UUID().uuidString)",
                    isDirectory: false
                )
                defer { _ = Darwin.unlink(tempURL.path) }
                let payload = Array("{}".utf8)
                if let err = writeProtectedTempFile(bytes: payload, to: tempURL, kind: subdirectory) {
                    return outcomeFromError(err)
                }
                let inspected = inspectSinglePath(
                    tempURL, relativePath: tempURL.lastPathComponent, kind: subdirectory
                )
                switch inspected {
                case .success(let audit): return .success(audit)
                case .failure(let err): return outcomeFromError(err)
                }
            }
        }

        /// Scans app-private directories (`Documents`, `Caches`, `Application Support`, `Logs`, `Preferences`, `tmp`)
        /// and reports every sensitive store file or `Sensitive/` directory illegally placed outside the App Group
        /// (`A1`, `B4`). Fails closed if an existing directory cannot be enumerated.
        public static func auditPrivateContainer(
            directories: [URL],
            excluding excludedSubtree: URL? = nil
        ) -> [String] {
            var violations: [String] = []
            let fileManager = FileManager.default
            let excludedPath = excludedSubtree?.standardizedFileURL.resolvingSymlinksInPath().path
            for directory in directories where fileManager.fileExists(atPath: directory.path) {
                var enumerationErrors: [String] = []
                let enumerator = fileManager.enumerator(
                    at: directory,
                    includingPropertiesForKeys: nil,
                    options: [],
                    errorHandler: { url, _ in
                        enumerationErrors.append(
                            "PRIV-03: failed to enumerate private container entry '\(url.lastPathComponent)'"
                        )
                        return true
                    }
                )
                guard let enumerator else {
                    violations.append(
                        "PRIV-03: failed to enumerate private container directory '\(directory.lastPathComponent)'"
                    )
                    continue
                }
                for case let fileURL as URL in enumerator {
                    if let excludedPath {
                        let resolved = fileURL.standardizedFileURL.resolvingSymlinksInPath().path
                        if resolved == excludedPath || resolved.hasPrefix(excludedPath + "/") {
                            enumerator.skipDescendants()
                            continue
                        }
                    }
                    let name = fileURL.lastPathComponent
                    if name == AppGroupSubdirectory.sensitive.rawValue {
                        violations.append(
                            "PRIV-03: forbidden 'Sensitive' store directory in private container")
                    } else if let stem = sensitiveStoreFileStems.first(where: { name.contains($0) }) {
                        violations.append(
                            "PRIV-03: sensitive store '\(name)' (\(stem)) found in private container"
                        )
                    }
                }
                violations.append(contentsOf: enumerationErrors)
            }
            return violations.sorted()
        }
    #endif
}

extension AppGroupStore {
    private func outcomeFromError<Value: Equatable & Sendable>(
        _ error: AppGroupStoreError
    ) -> AppGroupStoreOutcome<Value> {
        switch error {
        case .unavailable(let reason): return .unavailable(reason)
        case .locked: return .locked
        case .corrupt: return .error(.corrupt)
        case .noSpace: return .error(.noSpace)
        case .ioFailure(let code): return .error(.ioFailure(errno: code))
        }
    }

    private func buildAuditSummary(
        sensitiveEntries: [AppGroupPathAudit],
        runtimeEntries: [AppGroupPathAudit],
        sidecars: [String]
    ) -> AppGroupStorageAudit {
        let allEntries = sensitiveEntries + runtimeEntries
        let allBackupExcluded = !allEntries.isEmpty && allEntries.allSatisfy(\.isExcludedFromBackup)
        #if os(iOS)
            #if targetEnvironment(simulator)
                let platform = "ios-simulator"
            #else
                let platform = "ios"
            #endif
            let completeRaw = FileProtectionType.complete.rawValue
            let afterFirstUnlockRaw = FileProtectionType.completeUntilFirstUserAuthentication.rawValue
            let allSensitiveComplete =
                !sensitiveEntries.isEmpty
                && sensitiveEntries.allSatisfy { $0.fileProtectionClass == completeRaw }
            let allRuntimeAfterFirstUnlock =
                !runtimeEntries.isEmpty
                && runtimeEntries.allSatisfy { $0.fileProtectionClass == afterFirstUnlockRaw }
            let claimsIOSOnMac = false
        #else
            let platform = "macos"
            let allSensitiveComplete = false
            let allRuntimeAfterFirstUnlock = false
            let claimsIOSOnMac = allEntries.contains { $0.fileProtectionClass != nil }
        #endif
        return AppGroupStorageAudit(
            platform: platform,
            sensitiveEntries: sensitiveEntries,
            runtimeStateEntries: runtimeEntries,
            sqliteSidecarFiles: sidecars,
            allSensitiveCompleteOnIOS: allSensitiveComplete,
            allRuntimeStateAfterFirstUnlockOnIOS: allRuntimeAfterFirstUnlock,
            allExcludedFromBackup: allBackupExcluded,
            zeroSQLiteSidecars: sidecars.isEmpty,
            claimsIOSProtectionOnMacOS: claimsIOSOnMac
        )
    }

    private func ensureProtectedDirectory(
        _ directory: URL,
        kind: AppGroupSubdirectory
    ) -> AppGroupStoreError? {
        do {
            try FileManager.default.createDirectory(
                at: directory,
                withIntermediateDirectories: true,
                attributes: protectionAttributes(for: kind)
            )
            if Darwin.access(directory.path, R_OK | W_OK | X_OK) != 0 {
                return mapPosixErrno(errno)
            }
            return applyProtectionAndBackupAttributes(at: directory, kind: kind)
        } catch let error as NSError {
            return mapFoundationError(error)
        }
    }

    private func protectionAttributes(for kind: AppGroupSubdirectory) -> [FileAttributeKey: Any]? {
        #if os(iOS)
            switch kind {
            case .sensitive:
                return [.protectionKey: FileProtectionType.complete]
            case .runtimeState:
                return [.protectionKey: FileProtectionType.completeUntilFirstUserAuthentication]
            }
        #else
            _ = kind
            return nil
        #endif
    }

    private func applyProtectionAndBackupAttributes(
        at url: URL,
        kind: AppGroupSubdirectory
    ) -> AppGroupStoreError? {
        do {
            #if os(iOS)
                if let attrs = protectionAttributes(for: kind) {
                    try FileManager.default.setAttributes(attrs, ofItemAtPath: url.path)
                }
            #else
                _ = kind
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

    private func writeProtectedTempFile(
        bytes: [UInt8],
        to tempURL: URL,
        kind: AppGroupSubdirectory
    ) -> AppGroupStoreError? {
        let descriptor = Darwin.open(tempURL.path, O_WRONLY | O_CREAT | O_EXCL, S_IRUSR | S_IWUSR)
        guard descriptor >= 0 else {
            return mapPosixErrno(errno)
        }
        // Apply protection class + backup exclusion before writing payload bytes so staging files
        // are protected for their entire on-disk lifetime (`031`, `B2`).
        if let attrErr = applyProtectionAndBackupAttributes(at: tempURL, kind: kind) {
            _ = Darwin.close(descriptor)
            return attrErr
        }
        var writeErr: AppGroupStoreError?
        bytes.withUnsafeBytes { raw in
            guard let base = raw.baseAddress else { return }
            var written = 0
            while written < raw.count {
                let count = Darwin.write(descriptor, base.advanced(by: written), raw.count - written)
                if count < 0 {
                    let code = errno
                    if code == EINTR { continue }
                    writeErr = mapPosixErrno(code)
                    return
                }
                written += count
            }
        }
        if writeErr == nil && Darwin.fcntl(descriptor, F_FULLFSYNC) != 0 {
            if Darwin.fsync(descriptor) != 0 {
                writeErr = mapPosixErrno(errno)
            }
        }
        _ = Darwin.close(descriptor)
        return writeErr
    }

    private func readFilePosix(at url: URL) -> Result<[UInt8]?, AppGroupStoreError> {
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

    private func syncDirectory(_ directory: URL) -> AppGroupStoreError? {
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

    private func collectPathAudits(
        in directory: URL,
        kind: AppGroupSubdirectory
    ) -> Result<[AppGroupPathAudit], AppGroupStoreError> {
        guard FileManager.default.fileExists(atPath: directory.path) else {
            return .success([])
        }
        var results: [AppGroupPathAudit] = []
        switch inspectSinglePath(directory, relativePath: kind.rawValue, kind: kind) {
        case .success(let dirAudit): results.append(dirAudit)
        case .failure(let err): return .failure(err)
        }
        var enumError: NSError?
        guard
            let enumerator = FileManager.default.enumerator(
                at: directory,
                includingPropertiesForKeys: [.isDirectoryKey, .isExcludedFromBackupKey],
                options: [],
                errorHandler: { _, err in
                    enumError = err as NSError
                    return false
                }
            )
        else {
            return .failure(.ioFailure(errno: EIO))
        }
        let basePrefix = directory.standardizedFileURL.resolvingSymlinksInPath().path + "/"
        for case let itemURL as URL in enumerator {
            let resolved = itemURL.standardizedFileURL.resolvingSymlinksInPath().path
            let rel =
                resolved.hasPrefix(basePrefix)
                ? "\(kind.rawValue)/\(resolved.dropFirst(basePrefix.count))"
                : "\(kind.rawValue)/\(itemURL.lastPathComponent)"
            switch inspectSinglePath(itemURL, relativePath: rel, kind: kind) {
            case .success(let audit): results.append(audit)
            case .failure(let err): return .failure(err)
            }
        }
        if let enumError {
            return .failure(mapFoundationError(enumError))
        }
        return .success(results.sorted { $0.relativePath < $1.relativePath })
    }

    private func inspectSinglePath(
        _ url: URL,
        relativePath: String,
        kind: AppGroupSubdirectory
    ) -> Result<AppGroupPathAudit, AppGroupStoreError> {
        do {
            let values = try url.resourceValues(forKeys: [.isDirectoryKey, .isExcludedFromBackupKey])
            let isDir = values.isDirectory ?? false
            let excluded = values.isExcludedFromBackup ?? false
            #if os(iOS)
                let attrs = try FileManager.default.attributesOfItem(atPath: url.path)
                let protection = (attrs[.protectionKey] as? FileProtectionType)?.rawValue
            #else
                let protection: String? = nil
            #endif
            return .success(
                AppGroupPathAudit(
                    relativePath: relativePath,
                    subdirectory: kind.rawValue,
                    isDirectory: isDir,
                    isExcludedFromBackup: excluded,
                    fileProtectionClass: protection
                )
            )
        } catch let error as NSError {
            return .failure(mapFoundationError(error))
        }
    }

    private func collectSQLiteSidecars(in containerRoot: URL) -> [String] {
        guard FileManager.default.fileExists(atPath: containerRoot.path),
            let enumerator = FileManager.default.enumerator(
                at: containerRoot, includingPropertiesForKeys: nil)
        else {
            return []
        }
        let forbiddenSuffixes = [".sqlite", ".sqlite3", ".db", "-wal", "-shm", "-journal"]
        var matches: [String] = []
        for case let url as URL in enumerator {
            let lower = url.lastPathComponent.lowercased()
            if forbiddenSuffixes.contains(where: { lower.hasSuffix($0) }) {
                matches.append(url.lastPathComponent)
            }
        }
        return matches.sorted()
    }

    private func mapPosixErrno(_ code: Int32) -> AppGroupStoreError {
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

    private func mapFoundationError(_ error: NSError) -> AppGroupStoreError {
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
