#if DEBUG
    import Darwin
    import FilterSettingsComposition
    import Foundation
    import SharedContracts
    import UnpolarBundledModel

    /// Privacy-safe cross-process report proving `.app` and `.appex` `mmap` the exact same
    /// read-only GGUF from `UnpolarBundledModel.framework` with zero bytes copied to App Group (Task 071a, B3).
    public struct BundledModelMmapReport: Codable, Equatable, Sendable {
        public let processRole: String
        public let pid: Int32
        public let passed: Bool
        public let filename: String
        public let byteCount: Int64
        public let deviceId: UInt64
        public let inode: UInt64
        public let magicHeaderASCII: String
        public let isInsideBundledFramework: Bool
        public let manifestProfile: String
        public let manifestModelId: String
        public let appGroupGgufCount: Int
        public let appGroupGgufBytes: Int64
        public let detail: String
    }

    /// `#if DEBUG` cross-process read-only `mmap` verification harness for Task 071a (`B3`, `@device`).
    public enum BundledModelMmapCanary {
        private static let resultDirName = "FixtureCanary"
        private static let extReportFileName = "model-071a-ext-result.json"

        /// Handles `req-023-mmap071a-<runId>` inside real sandboxed `SafariWebExtensionHandler` (`.appex`).
        public static func handleExtensionRequest(
            requestId: String,
            request: GetSiteStatusRequest,
            appGroupOverride: URL? = nil
        ) -> NativeBridgeOutcome? {
            guard requestId.hasPrefix("req-023-"), requestId.contains("mmap071a") else {
                return nil
            }
            let report = runProcessAudit(
                processRole: "extension",
                runTag: requestId,
                appGroupOverride: appGroupOverride
            )
            writeExtensionReport(report, appGroupOverride: appGroupOverride)
            return encodeExtensionOutcome(report: report, request: request)
        }

        private struct AppGroupWeightAudit {
            let ggufCount: Int
            let ggufBytes: Int64
            let groupAvailable: Bool
            let enumerationSucceeded: Bool
        }

        public static func runProcessAudit(
            processRole: String,
            runTag: String? = nil,
            appGroupOverride: URL? = nil
        ) -> BundledModelMmapReport {
            let manifest = BundledModelBundle.loadManifest()
            let audit = auditAppGroupForWeights(appGroupOverride: appGroupOverride)
            do {
                let mapped = try BundledModelBundle.probeReadOnlyMappedWeight()
                let passed =
                    mapped.magicHeaderASCII == "GGUF"
                    && mapped.isInsideBundledFramework
                    && audit.groupAvailable
                    && audit.enumerationSucceeded
                    && audit.ggufCount == 0
                    && audit.ggufBytes == 0
                let baseDetail =
                    passed
                    ? "mmap_ok"
                    : (!audit.enumerationSucceeded ? "app_group_enumeration_failed" : "mmap_audit_failed")
                let detail = runTag.map { "\(baseDetail):\($0)" } ?? baseDetail
                return BundledModelMmapReport(
                    processRole: processRole,
                    pid: getpid(),
                    passed: passed,
                    filename: mapped.filename,
                    byteCount: mapped.byteCount,
                    deviceId: mapped.deviceId,
                    inode: mapped.inode,
                    magicHeaderASCII: mapped.magicHeaderASCII,
                    isInsideBundledFramework: mapped.isInsideBundledFramework,
                    manifestProfile: manifest?.profile ?? "missing",
                    manifestModelId: manifest?.modelId ?? "missing",
                    appGroupGgufCount: audit.ggufCount,
                    appGroupGgufBytes: audit.ggufBytes,
                    detail: detail
                )
            } catch {
                return BundledModelMmapReport(
                    processRole: processRole,
                    pid: getpid(),
                    passed: false,
                    filename: "",
                    byteCount: 0,
                    deviceId: 0,
                    inode: 0,
                    magicHeaderASCII: "",
                    isInsideBundledFramework: false,
                    manifestProfile: manifest?.profile ?? "missing",
                    manifestModelId: manifest?.modelId ?? "missing",
                    appGroupGgufCount: audit.ggufCount,
                    appGroupGgufBytes: audit.ggufBytes,
                    detail: "mmap_error:\(error)"
                )
            }
        }

        public static func readExtensionReport(appGroupOverride: URL? = nil) -> BundledModelMmapReport? {
            let resolution = AppGroupContainerResolver.resolve(overrideDirectory: appGroupOverride)
            guard case .available(let root) = resolution else { return nil }
            let url = root.appendingPathComponent(resultDirName, isDirectory: true)
                .appendingPathComponent(extReportFileName, isDirectory: false)
            let descriptor = Darwin.open(url.path, O_RDONLY)
            guard descriptor >= 0 else { return nil }
            defer { _ = Darwin.close(descriptor) }
            var data = Data()
            var buffer = [UInt8](repeating: 0, count: 4096)
            while true {
                let count = Darwin.read(descriptor, &buffer, buffer.count)
                if count <= 0 { break }
                data.append(contentsOf: buffer[0..<count])
            }
            return try? JSONDecoder().decode(BundledModelMmapReport.self, from: data)
        }

        public static func encodeJSON(_ report: BundledModelMmapReport, prefix: String) -> String {
            let encoder = JSONEncoder()
            encoder.outputFormatting = [.sortedKeys]
            guard
                let data = try? encoder.encode(report),
                let text = String(bytes: data, encoding: .utf8)
            else {
                return "\(prefix):encode-error"
            }
            return "\(prefix):\(text)"
        }

        private static func auditAppGroupForWeights(appGroupOverride: URL?) -> AppGroupWeightAudit {
            let resolution = AppGroupContainerResolver.resolve(overrideDirectory: appGroupOverride)
            guard case .available(let root) = resolution else {
                return AppGroupWeightAudit(
                    ggufCount: -1,
                    ggufBytes: -1,
                    groupAvailable: false,
                    enumerationSucceeded: false
                )
            }
            var hadEnumerationError = false
            guard
                let enumerator = FileManager.default.enumerator(
                    at: root,
                    includingPropertiesForKeys: [.isRegularFileKey, .fileSizeKey],
                    options: [],
                    errorHandler: { _, _ in
                        hadEnumerationError = true
                        return false
                    }
                )
            else {
                return AppGroupWeightAudit(
                    ggufCount: -1,
                    ggufBytes: -1,
                    groupAvailable: true,
                    enumerationSucceeded: false
                )
            }
            var ggufCount = 0
            var ggufBytes: Int64 = 0
            for case let fileURL as URL in enumerator where fileURL.pathExtension.lowercased() == "gguf" {
                ggufCount += 1
                let values = try? fileURL.resourceValues(forKeys: [.fileSizeKey])
                ggufBytes += Int64(values?.fileSize ?? 0)
            }
            if hadEnumerationError {
                return AppGroupWeightAudit(
                    ggufCount: -1,
                    ggufBytes: -1,
                    groupAvailable: true,
                    enumerationSucceeded: false
                )
            }
            return AppGroupWeightAudit(
                ggufCount: ggufCount,
                ggufBytes: ggufBytes,
                groupAvailable: true,
                enumerationSucceeded: true
            )
        }

        private static func writeExtensionReport(
            _ report: BundledModelMmapReport,
            appGroupOverride: URL?
        ) {
            let resolution = AppGroupContainerResolver.resolve(overrideDirectory: appGroupOverride)
            guard case .available(let root) = resolution else { return }
            let dir = root.appendingPathComponent(resultDirName, isDirectory: true)
            try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
            let target = dir.appendingPathComponent(extReportFileName, isDirectory: false)
            let temp = dir.appendingPathComponent(".\(extReportFileName).tmp.\(UUID().uuidString)")
            let encoder = JSONEncoder()
            encoder.outputFormatting = [.sortedKeys]
            guard let data = try? encoder.encode(report) else { return }
            let descriptor = Darwin.open(temp.path, O_WRONLY | O_CREAT | O_EXCL, S_IRUSR | S_IWUSR)
            guard descriptor >= 0 else { return }
            data.withUnsafeBytes { raw in
                guard let base = raw.baseAddress else { return }
                _ = Darwin.write(descriptor, base, raw.count)
            }
            _ = Darwin.fsync(descriptor)
            _ = Darwin.close(descriptor)
            _ = Darwin.rename(temp.path, target.path)
        }

        private static func encodeExtensionOutcome(
            report: BundledModelMmapReport,
            request: GetSiteStatusRequest
        ) -> NativeBridgeOutcome {
            do {
                let rev = try EffectiveStateRevision(
                    preferencesRevision: report.passed ? 711 : 710,
                    consentRevision: report.passed ? 1 : 0,
                    filterRevision: report.passed ? 1 : 0,
                    decisionSettingsRevision: report.passed ? 1 : 0,
                    modelGeneration: 0
                )
                let wait = try FilterSettingsStoreComposition.DecisionRecord.cleanDefaultAfterReset(
                    previousRevision: 0
                ).waitSettings
                let status: SiteStatus = report.passed ? .active : .paused(.storageError)
                let sites = try request.safariAccess.map { entry throws(ContractDecodeError) in
                    try SiteStatusEntry(
                        siteId: entry.siteId,
                        status: status,
                        activeQuestions: report.passed ? 1 : 0,
                        isNew: false
                    )
                }
                let body = NativeResponse.getSiteStatus(
                    try GetSiteStatusResponse(
                        requestId: request.requestId,
                        effectiveRevision: rev,
                        consentStatus: report.passed ? .current : .missing,
                        globalFilteringEnabled: report.passed,
                        modelReadiness: .ready,
                        waitSettings: wait,
                        sites: sites
                    )
                )
                return .reply(
                    try ContractMessage(
                        schemaVersion: .current,
                        requiredCapabilities: [],
                        body: .nativeResponse(body)
                    )
                )
            } catch {
                return .rejected(
                    NativeBridgeError(code: .internalFailure, requestId: request.requestId.rawValue))
            }
        }
    }
#endif
