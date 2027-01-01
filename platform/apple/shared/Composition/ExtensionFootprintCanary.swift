#if DEBUG
    import Darwin
    import FilterSettingsComposition
    import Foundation
    import ModelManagementComposition
    import SharedContracts

    /// Privacy-safe physical-device `.appex` memory peak report across fresh PIDs with a filled
    /// `2.0 MiB` probability cache (`072a`, `ADR-0072`, `PERF-03`). Compiled out in Release builds.
    public struct ExtensionFootprintCanaryReport: Codable, Equatable, Sendable {
        public let pid: Int32
        public let runTag: String
        public let passed: Bool
        public let idleBytes: UInt64
        public let cacheEntries: Int
        public let cacheBytes: Int
        public let loadedBytes: UInt64
        public let peakBytes: UInt64
        public let postUnloadBytes: UInt64
        public let headroomUnder124MiBBytes: Int64
        public let answeredQuestions: Int
        public let detail: String
    }

    /// `#if DEBUG` physical-device 3-PID `SafariWebExtensionHandler` peak harness for Task `072a`.
    public enum ExtensionFootprintCanary {
        private static let resultDirName = "FixtureCanary"
        private static let extReportFileName = "peak-072a-ext-result.json"
        private static let iosCapBytes: Int64 = 124 * 1024 * 1024
        private static let minHeadroomBytes: Int64 = 6 * 1024 * 1024

        /// Handles `req-023-peak072a-<runId>` inside real sandboxed `SafariWebExtensionHandler` (`.appex`).
        public static func handleExtensionRequest(
            requestId: String,
            request: GetSiteStatusRequest,
            bundle: Bundle = .main,
            appGroupOverride: URL? = nil
        ) -> NativeBridgeOutcome? {
            guard
                requestId.hasPrefix("req-023-"),
                requestId.contains("peak072a"),
                let siteId = request.safariAccess.first?.siteId ?? (try? SiteId("canary"))
            else {
                return nil
            }
            let report = runExtensionPeakProbe(
                runTag: requestId,
                siteId: siteId,
                bundle: bundle,
                appGroupOverride: appGroupOverride
            )
            writeExtensionReport(report, appGroupOverride: appGroupOverride)
            return encodeExtensionOutcome(report: report, request: request)
        }

        public static func runExtensionPeakProbe(
            runTag: String,
            siteId: SiteId,
            bundle: Bundle = .main,
            appGroupOverride: URL? = nil
        ) -> ExtensionFootprintCanaryReport {
            let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: appGroupOverride)
            let config = ExtensionInferenceRuntimeConfig(
                isMobilePlatform: true,
                warmupTimeoutMs: 15_000,
                maxQuestionsPerItem: 3,
                maxStateTokens: 600,
                installProcessHooks: false
            )
            let runtime = UnpolarAppComposition.makeLiveExtensionInferenceRuntime(
                bundle: bundle, stores: stores, config: config
            )
            let idleBytes = runtime.engineFootprint().physicalFootprintBytes
            fillCacheToTwoMiB(runtime.probabilityLRU, siteId: siteId)
            let readiness = runtime.engine.warmup(timeoutMs: 15_000)
            guard readiness == .ready, let tuple = runtime.engine.loadedModelTuple else {
                return makeWarmupFailureReport(
                    runTag: runTag, idleBytes: idleBytes, runtime: runtime, readiness: readiness
                )
            }
            let answered = runSyntheticThreeQuestionSession(
                engine: runtime.engine, siteId: siteId, tuple: tuple)
            let loadedSnap = runtime.engineFootprint()
            runtime.engine.unload()
            let postUnloadBytes = runtime.engineFootprint().physicalFootprintBytes
            let headroom = iosCapBytes - Int64(loadedSnap.physicalFootprintPeakBytes)
            let cacheBytes = runtime.cachedProbabilityBytes
            let passed =
                answered == 3
                && cacheBytes >= 1_900_000
                && cacheBytes <= ModelManagementStoreComposition.ProbabilityCache.defaultMaxBytes
                && headroom >= minHeadroomBytes
            return ExtensionFootprintCanaryReport(
                pid: getpid(),
                runTag: runTag,
                passed: passed,
                idleBytes: idleBytes,
                cacheEntries: runtime.cachedProbabilityCount,
                cacheBytes: cacheBytes,
                loadedBytes: loadedSnap.physicalFootprintBytes,
                peakBytes: loadedSnap.physicalFootprintPeakBytes,
                postUnloadBytes: postUnloadBytes,
                headroomUnder124MiBBytes: headroom,
                answeredQuestions: answered,
                detail: passed
                    ? "peak_ok:\(runTag)" : "peak_failed:\(runTag):ans=\(answered):headroom=\(headroom)"
            )
        }

        public static func readExtensionReport(
            appGroupOverride: URL? = nil
        ) -> ExtensionFootprintCanaryReport? {
            let resolution = AppGroupContainerResolver.resolve(overrideDirectory: appGroupOverride)
            guard case .available(let root) = resolution else { return nil }
            let url = root.appendingPathComponent(resultDirName, isDirectory: true)
                .appendingPathComponent(extReportFileName, isDirectory: false)
            let fileDescriptor = Darwin.open(url.path, O_RDONLY)
            guard fileDescriptor >= 0 else { return nil }
            defer { _ = Darwin.close(fileDescriptor) }
            var data = Data()
            var buffer = [UInt8](repeating: 0, count: 4096)
            while true {
                let count = Darwin.read(fileDescriptor, &buffer, buffer.count)
                if count <= 0 { break }
                data.append(contentsOf: buffer[0..<count])
            }
            return try? JSONDecoder().decode(ExtensionFootprintCanaryReport.self, from: data)
        }

        public static func encodeJSON(
            _ report: ExtensionFootprintCanaryReport,
            prefix: String
        ) -> String {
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
    }

    extension ExtensionFootprintCanary {
        private static func makeWarmupFailureReport(
            runTag: String,
            idleBytes: UInt64,
            runtime: ExtensionInferenceRuntime,
            readiness: ModelReadiness
        ) -> ExtensionFootprintCanaryReport {
            let footprint = runtime.engineFootprint()
            return ExtensionFootprintCanaryReport(
                pid: getpid(),
                runTag: runTag,
                passed: false,
                idleBytes: idleBytes,
                cacheEntries: runtime.cachedProbabilityCount,
                cacheBytes: runtime.cachedProbabilityBytes,
                loadedBytes: footprint.physicalFootprintBytes,
                peakBytes: footprint.physicalFootprintPeakBytes,
                postUnloadBytes: footprint.physicalFootprintBytes,
                headroomUnder124MiBBytes: iosCapBytes - Int64(footprint.physicalFootprintPeakBytes),
                answeredQuestions: 0,
                detail: "warmup_failed:\(readiness)"
            )
        }

        private static func fillCacheToTwoMiB(
            _ cache: ModelManagementStoreComposition.ProbabilityCache,
            siteId: SiteId
        ) {
            cache.updateMaxEntries(10_000)
            guard
                let qSha = try? SHA256Digest(String(repeating: "b", count: 64)),
                let mSha = try? SHA256Digest(String(repeating: "c", count: 64)),
                let pYes = try? Probability(0.85),
                let pNo = try? Probability(0.15)
            else { return }
            for idx in 1...6_000 {
                if cache.estimatedBytes >= 2_090_000 { break }
                let hex = String(format: "%064x", idx)
                guard let itemSha = try? SHA256Digest(hex) else { continue }
                let key = ProbabilityCacheKey(
                    siteId: siteId,
                    itemDigest: itemSha,
                    contextRevision: 1,
                    normalizationRevision: 1,
                    questionDigest: qSha,
                    language: .english,
                    modelTupleHash: mSha
                )
                let entry = ModelManagementStoreComposition.CacheEntry(
                    probabilities: [pYes, pNo],
                    questionDigest: qSha,
                    modelTupleSha256: mSha,
                    language: .english,
                    keyEstimatedBytes: key.estimatedBytes
                )
                cache.put(key, entry: entry)
            }
        }

        private static func runSyntheticThreeQuestionSession(
            engine: ModelManagementStoreComposition.ExtensionEngine,
            siteId: SiteId,
            tuple: ModelTuple
        ) -> Int {
            guard
                let item = try? BoundedItem(
                    stateText: "City transit announced extended evening bus service starting Monday.",
                    itemDigest: try SHA256Digest(String(repeating: "a", count: 64)),
                    contextRevision: 1,
                    normalizationRevision: 1
                ),
                let questionOne = try? PromptQuestion(
                    questionId: try QuestionId("q1"),
                    question: "Is this post promotional advertising?",
                    answers: ["Yes", "No"],
                    questionDigest: try SHA256Digest(String(repeating: "1", count: 64))
                ),
                let questionTwo = try? PromptQuestion(
                    questionId: try QuestionId("q2"),
                    question: "Is this post about local public transit?",
                    answers: ["Yes", "No"],
                    questionDigest: try SHA256Digest(String(repeating: "2", count: 64))
                ),
                let questionThree = try? PromptQuestion(
                    questionId: try QuestionId("q3"),
                    question: "Czy ten wpis dotyczy polityki?",
                    answers: ["Tak", "Nie"],
                    questionDigest: try SHA256Digest(String(repeating: "3", count: 64))
                )
            else { return 0 }

            let result = try? engine.withPrefilledState(
                item: item,
                siteId: siteId,
                maxStateTokens: 600,
                modelTuple: tuple
            ) { session -> Int in
                var answeredCount = 0
                for question in [questionOne, questionTwo, questionThree] {
                    if case .answered = session.ask(question: question) {
                        answeredCount += 1
                    }
                }
                return answeredCount
            }
            return result ?? 0
        }

        private static func writeExtensionReport(
            _ report: ExtensionFootprintCanaryReport,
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
            let fileDescriptor = Darwin.open(temp.path, O_WRONLY | O_CREAT | O_EXCL, S_IRUSR | S_IWUSR)
            guard fileDescriptor >= 0 else { return }
            data.withUnsafeBytes { raw in
                guard let base = raw.baseAddress else { return }
                _ = Darwin.write(fileDescriptor, base, raw.count)
            }
            _ = Darwin.fsync(fileDescriptor)
            _ = Darwin.close(fileDescriptor)
            _ = Darwin.rename(temp.path, target.path)
        }

        private static func encodeExtensionOutcome(
            report: ExtensionFootprintCanaryReport,
            request: GetSiteStatusRequest
        ) -> NativeBridgeOutcome {
            do {
                let rev = try EffectiveStateRevision(
                    preferencesRevision: report.passed ? 721 : 720,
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
                    NativeBridgeError(code: .internalFailure, requestId: request.requestId.rawValue)
                )
            }
        }
    }
#endif
