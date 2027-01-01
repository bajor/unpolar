#if DEBUG
    import Darwin
    import Foundation
    import SharedContracts
    import os

    /// Synthetic-only Debug canary state shared between containing app and `.appex` via App Group (Task 023).
    /// Compiled out completely in Release builds; cleaned up at canary teardown (A3).
    public struct LifecycleCanaryState: Codable, Equatable, Sendable {
        public let preferencesRevision: Int
        public let siteOn: Bool
        public let runId: String

        public init(preferencesRevision: Int, siteOn: Bool, runId: String) {
            self.preferencesRevision = preferencesRevision
            self.siteOn = siteOn
            self.runId = runId
        }
    }

    /// Privacy-safe native `beginRequest` trace entry for Task 023 concurrency and restart qualification (B2, B6).
    public struct LifecycleCanaryNativeTraceEntry: Codable, Equatable, Sendable {
        public let pid: Int32
        public let seq: Int
        public let requestId: String
        public let operation: String
        public let enterMs: Int64
        public let exitMs: Int64

        public init(
            pid: Int32,
            seq: Int,
            requestId: String,
            operation: String,
            enterMs: Int64,
            exitMs: Int64
        ) {
            self.pid = pid
            self.seq = seq
            self.requestId = requestId
            self.operation = operation
            self.enterMs = enterMs
            self.exitMs = exitMs
        }
    }

    /// Minimal `#if DEBUG` atomic-rename synthetic App Group store for Task 023 qualification only.
    /// Uses lock-free `open`/`read`/`close` and temp-file + POSIX `rename(2)` with zero held descriptors.
    public enum LifecycleCanaryStore {
        private static let directoryName = "FixtureCanary"
        private static let stateFileName = "lifecycle-state.json"
        private static let traceFileName = "native-trace.jsonl"

        public static func directoryURL(appGroupOverride: URL? = nil) -> URL? {
            let resolution = AppGroupContainerResolver.resolve(overrideDirectory: appGroupOverride)
            guard case .available(let root) = resolution else {
                return nil
            }
            return root.appendingPathComponent(directoryName, isDirectory: true)
        }

        public static func writeState(_ state: LifecycleCanaryState, appGroupOverride: URL? = nil) throws {
            guard let dir = directoryURL(appGroupOverride: appGroupOverride) else {
                throw AppGroupResolutionFailure.containerNotProvisioned
            }
            try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
            let target = dir.appendingPathComponent(stateFileName)
            let temp = dir.appendingPathComponent(".\(stateFileName).tmp.\(UUID().uuidString)")
            let encoder = JSONEncoder()
            encoder.outputFormatting = [.sortedKeys]
            let payload = try encoder.encode(state)
            try writeFilePosix(data: payload, to: temp)
            guard Darwin.rename(temp.path, target.path) == 0 else {
                let code = errno
                _ = Darwin.unlink(temp.path)
                throw POSIXError(POSIXErrorCode(rawValue: code) ?? .EIO)
            }
        }

        public static func readState(appGroupOverride: URL? = nil) -> LifecycleCanaryState? {
            guard let dir = directoryURL(appGroupOverride: appGroupOverride) else {
                return nil
            }
            let target = dir.appendingPathComponent(stateFileName)
            guard let data = readFilePosix(at: target) else {
                return nil
            }
            return try? JSONDecoder().decode(LifecycleCanaryState.self, from: data)
        }

        public static func appendNativeTrace(
            _ entry: LifecycleCanaryNativeTraceEntry,
            appGroupOverride: URL? = nil
        ) {
            guard let dir = directoryURL(appGroupOverride: appGroupOverride) else {
                return
            }
            try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
            let traceURL = dir.appendingPathComponent(traceFileName)
            let encoder = JSONEncoder()
            encoder.outputFormatting = [.sortedKeys]
            guard var line = try? encoder.encode(entry) else {
                return
            }
            line.append(0x0A)
            let fileDescriptor = Darwin.open(traceURL.path, O_WRONLY | O_CREAT | O_APPEND, S_IRUSR | S_IWUSR)
            guard fileDescriptor >= 0 else {
                return
            }
            defer { _ = Darwin.close(fileDescriptor) }
            line.withUnsafeBytes { raw in
                guard let base = raw.baseAddress else { return }
                _ = Darwin.write(fileDescriptor, base, raw.count)
            }
        }

        public static func readNativeTrace(
            appGroupOverride: URL? = nil
        ) -> [LifecycleCanaryNativeTraceEntry] {
            guard let dir = directoryURL(appGroupOverride: appGroupOverride) else {
                return []
            }
            let traceURL = dir.appendingPathComponent(traceFileName)
            guard let data = readFilePosix(at: traceURL),
                let text = String(bytes: data, encoding: .utf8)
            else {
                return []
            }
            let decoder = JSONDecoder()
            return text.split(separator: "\n").compactMap { line in
                try? decoder.decode(LifecycleCanaryNativeTraceEntry.self, from: Data(line.utf8))
            }
        }

        @discardableResult
        public static func cleanup(appGroupOverride: URL? = nil) -> Int {
            guard let dir = directoryURL(appGroupOverride: appGroupOverride) else {
                return -1
            }
            if FileManager.default.fileExists(atPath: dir.path) {
                try? FileManager.default.removeItem(at: dir)
            }
            return (try? AppGroupContainerResolver.containerEntryCount(in: dir)) ?? -1
        }

        private static func writeFilePosix(data: Data, to url: URL) throws {
            let fileDescriptor = Darwin.open(url.path, O_WRONLY | O_CREAT | O_TRUNC, S_IRUSR | S_IWUSR)
            guard fileDescriptor >= 0 else {
                throw POSIXError(POSIXErrorCode(rawValue: errno) ?? .EIO)
            }
            defer { _ = Darwin.close(fileDescriptor) }
            try data.withUnsafeBytes { raw in
                guard let base = raw.baseAddress else { return }
                var written = 0
                while written < raw.count {
                    let count = Darwin.write(fileDescriptor, base.advanced(by: written), raw.count - written)
                    if count < 0 {
                        throw POSIXError(POSIXErrorCode(rawValue: errno) ?? .EIO)
                    }
                    written += count
                }
            }
            _ = Darwin.fsync(fileDescriptor)
        }

        private static func readFilePosix(at url: URL) -> Data? {
            let fileDescriptor = Darwin.open(url.path, O_RDONLY)
            guard fileDescriptor >= 0 else {
                return nil
            }
            defer { _ = Darwin.close(fileDescriptor) }
            var output = Data()
            var buffer = [UInt8](repeating: 0, count: 4096)
            while true {
                let count = Darwin.read(fileDescriptor, &buffer, buffer.count)
                if count < 0 {
                    return nil
                }
                if count == 0 {
                    break
                }
                output.append(contentsOf: buffer[0..<count])
            }
            return output
        }
    }

    /// Debug-only `NativeBridgeEffectSink` wrapper driving Task 023 Safari lifecycle qualification
    /// and Task 045a pre-inference fixture routing while delegating ordinary requests to the real
    /// consent/preferences authority (`UnpolarAppComposition.makeLiveExtensionEffectSink`).
    public final class LifecycleCanaryNativeBridgeEffectSink: NativeBridgeEffectSink, Sendable {
        private let liveSink: SiteStatusNativeBridgeEffectSink
        private let catalog: SiteCatalog
        private let seqLock = OSAllocatedUnfairLock(initialState: 0)
        private let appGroupOverride: URL?

        public init(bundle: Bundle = .main, appGroupOverride: URL? = nil) {
            let resolvedCatalog = UnpolarAppComposition.loadBundledSiteCatalog(bundle: bundle)
            self.catalog = resolvedCatalog
            self.liveSink = UnpolarAppComposition.makeLiveExtensionEffectSink(
                bundle: bundle,
                catalog: resolvedCatalog,
                appGroupOverride: appGroupOverride
            )
            self.appGroupOverride = appGroupOverride
        }

        private func dispatchCanaryStatusRequest(
            requestId: String,
            statusReq: GetSiteStatusRequest
        ) -> NativeBridgeOutcome? {
            if let peakOutcome = ExtensionFootprintCanary.handleExtensionRequest(
                requestId: requestId, request: statusReq, appGroupOverride: appGroupOverride
            ) {
                return peakOutcome
            }
            if let mmapOutcome = BundledModelMmapCanary.handleExtensionRequest(
                requestId: requestId, request: statusReq, appGroupOverride: appGroupOverride
            ) {
                return mmapOutcome
            }
            if let protOutcome = ProtectedStorageCanary.handleExtensionRequest(
                requestId: requestId, request: statusReq, appGroupOverride: appGroupOverride
            ) {
                return protOutcome
            }
            return StoreQualificationCanary.handleExtensionRequest(
                requestId: requestId, request: statusReq, appGroupOverride: appGroupOverride
            )
        }

        public func execute(
            _ request: NativeRequest,
            profileIdentifier: UUID?
        ) -> NativeBridgeOutcome {
            let reqId = SyntheticNativeBridgeEffectSink.requestId(of: request).rawValue
            if case .getSiteStatus(let statusReq) = request {
                if let outcome = dispatchCanaryStatusRequest(requestId: reqId, statusReq: statusReq) {
                    return outcome
                }
            }
            let state = LifecycleCanaryStore.readState(appGroupOverride: appGroupOverride)
            let isCanaryRequest = reqId.hasPrefix("req-023-")
            guard isCanaryRequest || state != nil else {
                return PreInferenceFixtureBridgeStub.routeNonCanaryRequest(
                    request, catalog: catalog, appGroupOverride: appGroupOverride,
                    profileIdentifier: profileIdentifier, liveSink: liveSink
                )
            }

            let enterMs = Int64(DispatchTime.now().uptimeNanoseconds / 1_000_000)
            let seq = seqLock.withLock { value -> Int in
                value += 1
                return value
            }
            let outcome = executeCanaryRequest(request, state: state)
            let exitMs = Int64(DispatchTime.now().uptimeNanoseconds / 1_000_000)
            if isCanaryRequest {
                LifecycleCanaryStore.appendNativeTrace(
                    LifecycleCanaryNativeTraceEntry(
                        pid: getpid(),
                        seq: seq,
                        requestId: reqId,
                        operation: operationName(of: request),
                        enterMs: enterMs,
                        exitMs: exitMs
                    ),
                    appGroupOverride: appGroupOverride
                )
            }
            return outcome
        }

        private func executeCanaryRequest(
            _ request: NativeRequest,
            state: LifecycleCanaryState?
        ) -> NativeBridgeOutcome {
            do {
                let prefRev = Int64(max(0, state?.preferencesRevision ?? 0))
                let revision = try EffectiveStateRevision(
                    preferencesRevision: prefRev,
                    consentRevision: state == nil ? 0 : 1,
                    filterRevision: state == nil ? 0 : 1,
                    decisionSettingsRevision: 0,
                    modelGeneration: 0
                )
                let waitSettings = try DecisionWaitSettingsDTO(
                    timeoutMs: 5000,
                    windowItems: 10,
                    lookaheadItems: 3,
                    cacheEntries: 2000
                )
                let response = try buildCanaryResponse(
                    for: request,
                    state: state,
                    revision: revision,
                    waitSettings: waitSettings
                )
                let message = try ContractMessage(
                    schemaVersion: .current,
                    requiredCapabilities: [],
                    body: .nativeResponse(response)
                )
                return .reply(message)
            } catch {
                return .rejected(
                    NativeBridgeError(
                        code: .internalFailure,
                        requestId: SyntheticNativeBridgeEffectSink.requestId(of: request).rawValue
                    )
                )
            }
        }

        private func buildCanaryResponse(
            for request: NativeRequest,
            state: LifecycleCanaryState?,
            revision: EffectiveStateRevision,
            waitSettings: DecisionWaitSettingsDTO
        ) throws(ContractDecodeError) -> NativeResponse {
            switch request {
            case .warmup(let req):
                if let holdMs = parseBoundedHoldMs(tokenInstanceId: req.token.instanceId) {
                    Thread.sleep(forTimeInterval: Double(holdMs) / 1000.0)
                }
                return .warmup(
                    WarmupResponse(
                        requestId: req.requestId,
                        token: req.token,
                        readiness: state == nil ? .needsPreparation : .ready,
                        effectiveRevision: revision
                    )
                )
            case .getSiteStatus(let req):
                return try buildSiteStatusResponse(
                    req: req, state: state, revision: revision, waitSettings: waitSettings
                )
            case .itemBatch(let req):
                return try buildItemBatchResponse(req: req, state: state, revision: revision)
            case .supersede(let req):
                return .supersede(SupersedeAckResponse(requestId: req.requestId, token: req.token))
            case .window(let req):
                return .window(
                    try WindowAckResponse(
                        requestId: req.requestId,
                        token: req.window.token,
                        acceptedSequence: req.window.sequence
                    )
                )
            case .setSiteFiltering, .setFiltering:
                return .setFiltering(
                    try SetFilteringResponse(
                        requestId: SyntheticNativeBridgeEffectSink.requestId(of: request),
                        committed: false,
                        effectiveRevision: revision,
                        conflictReason: .agreementMissing
                    )
                )
            case .markSeen(let req):
                return .markSeen(
                    try MarkSeenAckResponse(requestId: req.requestId, markedSiteIds: req.siteIds)
                )
            }
        }

        private func buildSiteStatusResponse(
            req: GetSiteStatusRequest,
            state: LifecycleCanaryState?,
            revision: EffectiveStateRevision,
            waitSettings: DecisionWaitSettingsDTO
        ) throws(ContractDecodeError) -> NativeResponse {
            let siteStatus: SiteStatus =
                if let state {
                    state.siteOn ? .active : .off
                } else {
                    .paused(.agreementMissing)
                }
            let activeQuestions = (state?.siteOn == true) ? 1 : 0
            let sites = try req.safariAccess.map { entry throws(ContractDecodeError) in
                try SiteStatusEntry(
                    siteId: entry.siteId,
                    status: siteStatus,
                    activeQuestions: activeQuestions,
                    isNew: false
                )
            }
            return .getSiteStatus(
                try GetSiteStatusResponse(
                    requestId: req.requestId,
                    effectiveRevision: revision,
                    consentStatus: state == nil ? .missing : .current,
                    globalFilteringEnabled: state?.siteOn ?? false,
                    modelReadiness: state == nil ? .needsPreparation : .ready,
                    waitSettings: waitSettings,
                    sites: sites
                )
            )
        }

        private func buildItemBatchResponse(
            req: ItemBatchRequest,
            state: LifecycleCanaryState?,
            revision: EffectiveStateRevision
        ) throws(ContractDecodeError) -> NativeResponse {
            let isCurrent =
                state?.siteOn == true
                && req.expectedEffectiveRevision.preferencesRevision == revision.preferencesRevision
            let results = try req.items.map { item throws(ContractDecodeError) in
                try BatchItemResult(
                    itemId: item.itemId,
                    sightingId: item.sightingId,
                    contentRevision: item.contentRevision,
                    decision: isCurrent ? .visible(observations: []) : .undecided(.staleRevision)
                )
            }
            return .itemBatch(
                try ItemBatchResponse(
                    requestId: req.requestId,
                    token: req.token,
                    effectiveRevision: revision,
                    results: results,
                    stateTransition: isCurrent ? nil : .stopAndReveal
                )
            )
        }

        private func parseBoundedHoldMs(tokenInstanceId: String) -> Int? {
            let prefix = "tok-023-hold-"
            guard tokenInstanceId.hasPrefix(prefix) else { return nil }
            let rest = tokenInstanceId.dropFirst(prefix.count)
            let digits = rest.prefix { $0.isNumber }
            guard let milliseconds = Int(digits), milliseconds >= 50, milliseconds <= 1500 else {
                return nil
            }
            return milliseconds
        }

        private func operationName(of request: NativeRequest) -> String {
            switch request {
            case .warmup: return "Warmup"
            case .itemBatch: return "ItemBatch"
            case .window: return "Window"
            case .supersede: return "Supersede"
            case .getSiteStatus: return "GetSiteStatus"
            case .setSiteFiltering: return "SetSiteFiltering"
            case .setFiltering: return "SetFiltering"
            case .markSeen: return "MarkSeen"
            }
        }
    }
#endif
