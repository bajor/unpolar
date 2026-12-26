#if DEBUG
    import ConsentComposition
    import Darwin
    import FilterSettingsComposition
    import Foundation
    import ModelManagementComposition
    import SharedContracts
    import os

    /// Privacy-safe summary written by the real `.appex` process during Task 030 cross-process qualification.
    public struct StoreQualificationExtensionReport: Codable, Equatable, Sendable {
        public let scenario: String
        public let extPid: Int32
        public let passed: Bool
        public let observedRevision: Int64
        public let maxAckedRevision: Int64
        public let committedCount: Int
        public let conflictRetries: Int
        public let foreignObserved: Int
        public let startEpochMs: Int64
        public let endEpochMs: Int64
        public let readCount: Int
        public let tornReads: Int
        public let boundedFiltersCount: Int
        public let boundedSeenCount: Int
        public let openFDsInsideContainer: Int
        public let detail: String
    }

    /// `#if DEBUG` cross-process qualification harness exercising all 6 R1 feature-owned stores
    /// across the real containing app and real Safari `.appex` sharing one App Group container (`030`).
    public enum StoreQualificationCanary {
        private static let digestA = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
        private static let digestB = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
        private static let digestC = "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
        private static let resultDirName = "FixtureCanary"
        private static let resultFileName = "store-030-ext-result.json"
        private static let b1BarrierFileName = "store-030-b1-go.flag"
        private static let b2AckLogFileName = "store-030-b2-acked.log"

        public static func seedAllSixStores(appGroupOverride: URL? = nil) -> String {
            let resolution = AppGroupContainerResolver.resolve(overrideDirectory: appGroupOverride)
            guard case .available(let root) = resolution else {
                return "unpolar-030-app:error:container-unavailable"
            }
            _ = cleanup(appGroupOverride: appGroupOverride)
            let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: appGroupOverride)
            do {
                try seedConsentAndPreferences(stores)
                try seedFiltersDecisionSiteStateAndStamp(stores)
                let fds = ConsentStoreComposition.Store.openFileDescriptorCount(inside: root)
                return "unpolar-030-app:seeded:pid=\(getpid()):rev=1:filters=12:seen=8:fds=\(fds)"
            } catch {
                return "unpolar-030-app:error:seed-failed"
            }
        }

        private static func seedConsentAndPreferences(_ stores: UnpolarR1Stores) throws {
            let consent = try ConsentStoreComposition.Record(
                consentRevision: 1,
                decision: .accepted,
                documentVersion: "r1-v1",
                documentDigest: try SHA256Digest(digestA),
                recordedAtUtc: "2026-12-26T12:00:00Z",
                appVersion: "0.1.0"
            )
            _ = try stores.consent.write(consent, expectedRevision: 0, role: .containingApp).get()

            let prefs = try FilterSettingsStoreComposition.PreferencesRecord(
                preferencesRevision: 1,
                globalFilteringEnabled: true,
                siteChoices: [
                    FilterSettingsStoreComposition.PreferenceEntry(siteId: try SiteId("x"), enabled: true),
                    FilterSettingsStoreComposition.PreferenceEntry(
                        siteId: try SiteId("instagram"), enabled: false),
                ]
            )
            _ = try stores.filterSettings.userPreferences.write(
                prefs,
                expectedRevision: 0,
                role: .containingApp
            ).get()
        }

        private static func seedFiltersDecisionSiteStateAndStamp(_ stores: UnpolarR1Stores) throws {
            let filters: [FilterSettingsStoreComposition.DomainFilter] = try (1...12).map { index in
                try FilterSettingsStoreComposition.DomainFilter(
                    filterId: try FilterId("flt-030-\(index)"),
                    domain: try RegistrableDomain("site\(index).example"),
                    active: true,
                    questionIds: [try QuestionId("q-030-\(index)")]
                )
            }
            let filterRev = try FilterSettingsStoreComposition.FilterRecord(
                filterRevision: 1, filters: filters)
            _ = try stores.filterSettings.filterRevision.write(
                filterRev,
                expectedRevision: 0,
                role: .containingApp
            ).get()

            let decision = try FilterSettingsStoreComposition.DecisionRecord.cleanDefaultAfterReset(
                previousRevision: 0
            )
            _ = try stores.filterSettings.decisionSettings.write(
                decision,
                expectedRevision: 0,
                role: .containingApp
            ).get()

            let seenSites: [SiteId] = try (1...8).map { try SiteId("site-\($0)") }
            let siteState = try FilterSettingsStoreComposition.SiteStateRecord(
                deviceSiteStateRevision: 1,
                seenSiteIds: seenSites
            )
            _ = try stores.filterSettings.deviceSiteState.write(
                siteState,
                expectedRevision: 0,
                role: .containingApp
            ).get()

            let stamp = try ModelManagementStoreComposition.StampRecord(
                stampRevision: 1,
                artifactDigest: try SHA256Digest(digestA),
                artifactValidationVersion: "1.0.0",
                runtimeBinaryDigest: try SHA256Digest(digestB),
                tokenizerDigest: try SHA256Digest(digestC),
                nUbatch: 64
            )
            _ = try stores.preparationStamp.write(stamp, expectedRevision: 0, role: .containingApp).get()
        }

        public static func runAppB1ConcurrentBurst(
            iterations: Int = 25,
            waitForBarrier: Bool = false,
            appGroupOverride: URL? = nil
        ) -> String {
            let resolution = AppGroupContainerResolver.resolve(overrideDirectory: appGroupOverride)
            guard case .available(let root) = resolution else {
                return "unpolar-030-app:error:container-unavailable"
            }
            let executeBurst: @Sendable () -> String = {
                if waitForBarrier, !waitForB1Barrier(in: root, timeoutSeconds: 25.0) {
                    return "unpolar-030-app:error:b1-barrier-timeout"
                }
                let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: appGroupOverride)
                let stats = runCasBurst(
                    store: stores.filterSettings.userPreferences,
                    role: .containingApp,
                    iterations: iterations,
                    ackLogRoot: nil
                )
                let fds = ConsentStoreComposition.Store.openFileDescriptorCount(inside: root)
                return "unpolar-030-app:b1:pid=\(getpid()):committed=\(stats.committed):"
                    + "maxRev=\(stats.maxRev):retries=\(stats.conflictRetries):"
                    + "foreign=\(stats.foreignObserved):startMs=\(stats.startMs):"
                    + "endMs=\(stats.endMs):torn=\(stats.tornReads):fds=\(fds)"
            }
            if waitForBarrier {
                return runInsideBackgroundActivity(reason: "unpolar.030.b1.rendezvous", body: executeBurst)
            }
            return executeBurst()
        }

        public static func runAppB2AckedBurst(
            iterations: Int = 400,
            appGroupOverride: URL? = nil
        ) -> String {
            let resolution = AppGroupContainerResolver.resolve(overrideDirectory: appGroupOverride)
            guard case .available(let root) = resolution else {
                return "unpolar-030-app:error:container-unavailable"
            }
            let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: appGroupOverride)
            let stats = runCasBurst(
                store: stores.filterSettings.userPreferences,
                role: .containingApp,
                iterations: iterations,
                ackLogRoot: root
            )
            let fds = ConsentStoreComposition.Store.openFileDescriptorCount(inside: root)
            return "unpolar-030-app:b2-done:pid=\(getpid()):committed=\(stats.committed):"
                + "maxRev=\(stats.maxRev):fds=\(fds)"
        }

        public static func stageB2PartialTempFile(appGroupOverride: URL? = nil) -> String {
            let resolution = AppGroupContainerResolver.resolve(overrideDirectory: appGroupOverride)
            guard case .available(let root) = resolution else {
                return "unpolar-030-app:error:container-unavailable"
            }
            let sensitiveDir = root.appendingPathComponent(
                FilterSettingsStoreComposition.Schema.subdirectoryName,
                isDirectory: true
            )
            let orphan = sensitiveDir.appendingPathComponent(
                ".\(FilterSettingsStoreComposition.Schema.userPreferencesFileName).tmp.interrupted"
            )
            do {
                try Data("{\"preferencesRevision\":999,\"truncated\":".utf8).write(to: orphan)
                return "unpolar-030-app:b2-staged:pid=\(getpid())"
            } catch {
                return "unpolar-030-app:error:b2-stage-failed"
            }
        }

        public static func verifyB2AfterKill(appGroupOverride: URL? = nil) -> String {
            let resolution = AppGroupContainerResolver.resolve(overrideDirectory: appGroupOverride)
            guard case .available(let root) = resolution else {
                return "unpolar-030-app:error:container-unavailable"
            }
            let maxAcked = readMaxAckedB2Revision(in: root)
            let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: appGroupOverride)
            guard case .success(.present(let prefs)) = stores.filterSettings.userPreferences.read() else {
                return "unpolar-030-app:error:b2-reopen-missing-or-corrupt:maxAcked=\(maxAcked)"
            }
            let fds = ConsentStoreComposition.Store.openFileDescriptorCount(inside: root)
            let intact = maxAcked >= 2 && prefs.preferencesRevision >= maxAcked && fds == 0
            let tag = intact ? "b2-verified" : "error:b2-lost-acked"
            return "unpolar-030-app:\(tag):pid=\(getpid()):rev=\(prefs.preferencesRevision):"
                + "maxAcked=\(maxAcked):fds=\(fds)"
        }

        public static func verifyAllSixStoresAfterRestart(appGroupOverride: URL? = nil) -> String {
            let resolution = AppGroupContainerResolver.resolve(overrideDirectory: appGroupOverride)
            guard case .available(let root) = resolution else {
                return "unpolar-030-app:error:container-unavailable"
            }
            let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: appGroupOverride)
            guard
                case .success(.present(let consent)) = stores.consent.read(),
                case .success(.present(let prefs)) = stores.filterSettings.userPreferences.read(),
                case .success(.present(let filters)) = stores.filterSettings.filterRevision.read(),
                case .success(.present(let decision)) = stores.filterSettings.decisionSettings.read(),
                case .success(.present(let siteState)) = stores.filterSettings.deviceSiteState.read(),
                case .success(.present(let stamp)) = stores.preparationStamp.read()
            else {
                return "unpolar-030-app:error:verify-missing-or-corrupt"
            }
            let fds = ConsentStoreComposition.Store.openFileDescriptorCount(inside: root)
            return "unpolar-030-app:verified:pid=\(getpid()):consent=\(consent.consentRevision):"
                + "prefs=\(prefs.preferencesRevision):filters=\(filters.filters.count):"
                + "decision=\(decision.decisionSettingsRevision):siteState=\(siteState.seenSiteIds.count):"
                + "stamp=\(stamp.stampRevision):fds=\(fds)"
        }

        public static func verifyAppB4AndB5(appGroupOverride: URL? = nil) -> String {
            let resolution = AppGroupContainerResolver.resolve(overrideDirectory: appGroupOverride)
            guard case .available(let root) = resolution else {
                return "unpolar-030-app:error:container-unavailable"
            }
            let unavailOK = verifyUnavailableLeavesZeroFallbackFiles(role: .containingApp)
            let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: appGroupOverride)
            guard
                case .success(let fSlice?) = stores.filterSettings.filterRevision.readBounded(limit: 5),
                case .success(let sSlice?) = stores.filterSettings.deviceSiteState.readBoundedSeenSites(
                    limit: 3)
            else {
                return "unpolar-030-app:error:b5-read-failed"
            }
            let fds = ConsentStoreComposition.Store.openFileDescriptorCount(inside: root)
            return "unpolar-030-app:b4b5:unavail=\(unavailOK ? 1 : 0):"
                + "filters=\(fSlice.items.count)/\(fSlice.totalCount):"
                + "seen=\(sSlice.items.count)/\(sSlice.totalCount):fds=\(fds)"
        }
    }

    private struct CasBurstStats {
        let committed: Int
        let conflictRetries: Int
        let foreignObserved: Int
        let maxRev: Int64
        let readCount: Int
        let tornReads: Int
        let startMs: Int64
        let endMs: Int64
    }

    private struct CasBurstCounters {
        var committed = 0
        var conflictRetries = 0
        var foreignObserved = 0
        var tornReads = 0
        var readCount = 0
        var maxRev: Int64 = 0
        var lastCommittedRev: Int64 = 0
    }

    private struct BackgroundActivityState: Sendable {
        var started = false
        var signaled = false
        var output: String?
    }

    extension StoreQualificationCanary {
        private static func nowEpochMs() -> Int64 {
            Int64(Date().timeIntervalSince1970 * 1000.0)
        }

        private static func runCasBurst(
            store: FilterSettingsStoreComposition.PreferencesStore,
            role: FilterSettingsStoreComposition.WriteRole,
            iterations: Int,
            ackLogRoot: URL?
        ) -> CasBurstStats {
            let startMs = nowEpochMs()
            var counters = CasBurstCounters()
            for _ in 0..<iterations {
                performSingleCasIteration(
                    store: store,
                    role: role,
                    ackLogRoot: ackLogRoot,
                    counters: &counters
                )
            }
            return CasBurstStats(
                committed: counters.committed,
                conflictRetries: counters.conflictRetries,
                foreignObserved: counters.foreignObserved,
                maxRev: counters.maxRev,
                readCount: counters.readCount,
                tornReads: counters.tornReads,
                startMs: startMs,
                endMs: nowEpochMs()
            )
        }

        private static func performSingleCasIteration(
            store: FilterSettingsStoreComposition.PreferencesStore,
            role: FilterSettingsStoreComposition.WriteRole,
            ackLogRoot: URL?,
            counters: inout CasBurstCounters
        ) {
            for _ in 0..<64 {
                counters.readCount += 1
                guard let current = readCurrentForCas(store: store, counters: &counters) else { continue }
                let expectedRev = current?.preferencesRevision ?? 0
                let nextRev = expectedRev + 1
                guard
                    let next = try? FilterSettingsStoreComposition.PreferencesRecord(
                        preferencesRevision: nextRev,
                        globalFilteringEnabled: (nextRev % 2) == 1,
                        siteChoices: current?.siteChoices ?? []
                    )
                else {
                    return
                }
                switch store.write(next, expectedRevision: expectedRev, role: role) {
                case .success(let saved):
                    counters.committed += 1
                    counters.lastCommittedRev = saved.preferencesRevision
                    counters.maxRev = max(counters.maxRev, saved.preferencesRevision)
                    if let ackLogRoot { appendAckedB2Revision(saved.preferencesRevision, in: ackLogRoot) }
                    return
                case .failure(.revisionConflict):
                    counters.conflictRetries += 1
                case .failure:
                    counters.tornReads += 1
                    return
                }
            }
        }

        private static func readCurrentForCas(
            store: FilterSettingsStoreComposition.PreferencesStore,
            counters: inout CasBurstCounters
        ) -> FilterSettingsStoreComposition.PreferencesRecord?? {
            switch store.read() {
            case .success(.absent):
                return .some(nil)
            case .success(.present(let rec)):
                if rec.preferencesRevision < counters.maxRev { counters.tornReads += 1 }
                if counters.lastCommittedRev > 0 && rec.preferencesRevision > counters.lastCommittedRev {
                    counters.foreignObserved += 1
                }
                counters.maxRev = max(counters.maxRev, rec.preferencesRevision)
                return .some(rec)
            case .failure:
                counters.tornReads += 1
                return nil
            }
        }

        private static func verifyUnavailableLeavesZeroFallbackFiles(
            role: FilterSettingsStoreComposition.WriteRole
        ) -> Bool {
            let probeDirs = [
                FileManager.default.temporaryDirectory,
                FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask).first,
                FileManager.default.urls(for: .documentDirectory, in: .userDomainMask).first,
            ].compactMap(\.self)
            let beforeSets = probeDirs.map { dir in
                Set((try? FileManager.default.contentsOfDirectory(atPath: dir.path)) ?? [])
            }
            let unavail = FilterSettingsStoreComposition.makeStores {
                .unavailable(reason: "container_not_provisioned")
            }
            guard
                let sample = try? FilterSettingsStoreComposition.PreferencesRecord(
                    preferencesRevision: 1,
                    globalFilteringEnabled: true,
                    siteChoices: []
                )
            else {
                return false
            }
            let writeRes = unavail.userPreferences.write(sample, expectedRevision: 0, role: role)
            let failedUnavailable = if case .failure(.unavailable) = writeRes { true } else { false }
            let zeroFallbackFiles = zip(probeDirs, beforeSets).allSatisfy { dir, before in
                let after = Set((try? FileManager.default.contentsOfDirectory(atPath: dir.path)) ?? [])
                return after.subtracting(before).isEmpty
            }
            return failedUnavailable && zeroFallbackFiles
        }

        private static func signalB1Barrier(in root: URL) {
            let dir = root.appendingPathComponent(resultDirName, isDirectory: true)
            try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
            let flagURL = dir.appendingPathComponent(b1BarrierFileName, isDirectory: false)
            let descriptor = Darwin.open(flagURL.path, O_WRONLY | O_CREAT | O_TRUNC, S_IRUSR | S_IWUSR)
            guard descriptor >= 0 else { return }
            _ = Darwin.write(descriptor, "go\n", 3)
            _ = Darwin.fsync(descriptor)
            _ = Darwin.close(descriptor)
        }

        private static func waitForB1Barrier(in root: URL, timeoutSeconds: TimeInterval) -> Bool {
            let flagURL = root.appendingPathComponent(resultDirName, isDirectory: true)
                .appendingPathComponent(b1BarrierFileName, isDirectory: false)
            let deadline = ProcessInfo.processInfo.systemUptime + timeoutSeconds
            while ProcessInfo.processInfo.systemUptime < deadline {
                if Darwin.access(flagURL.path, F_OK) == 0 { return true }
                usleep(5_000)
            }
            return false
        }

        private static func appendAckedB2Revision(_ revision: Int64, in root: URL) {
            let dir = root.appendingPathComponent(resultDirName, isDirectory: true)
            try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
            let logURL = dir.appendingPathComponent(b2AckLogFileName, isDirectory: false)
            let descriptor = Darwin.open(logURL.path, O_WRONLY | O_CREAT | O_APPEND, S_IRUSR | S_IWUSR)
            guard descriptor >= 0 else { return }
            let line = "\(revision)\n"
            _ = line.withCString { ptr in Darwin.write(descriptor, ptr, strlen(ptr)) }
            _ = Darwin.fsync(descriptor)
            _ = Darwin.close(descriptor)
        }

        public static func readMaxAckedB2Revision(in root: URL) -> Int64 {
            let logURL = root.appendingPathComponent(resultDirName, isDirectory: true)
                .appendingPathComponent(b2AckLogFileName, isDirectory: false)
            let descriptor = Darwin.open(logURL.path, O_RDONLY)
            guard descriptor >= 0 else { return 0 }
            defer { _ = Darwin.close(descriptor) }
            var data = Data()
            var buffer = [UInt8](repeating: 0, count: 4096)
            while true {
                let count = Darwin.read(descriptor, &buffer, buffer.count)
                if count <= 0 { break }
                data.append(contentsOf: buffer[0..<count])
            }
            let text = String(bytes: data, encoding: .utf8) ?? ""
            var maxRev: Int64 = 0
            for raw in text.split(separator: "\n") {
                if let parsed = Int64(raw.trimmingCharacters(in: .whitespaces)) {
                    maxRev = max(maxRev, parsed)
                }
            }
            return maxRev
        }

        private static func runInsideBackgroundActivity(
            reason: String,
            body: @escaping @Sendable () -> String
        ) -> String {
            #if os(iOS)
                let lock = OSAllocatedUnfairLock(initialState: BackgroundActivityState())
                let semaphore = DispatchSemaphore(value: 0)
                ProcessInfo.processInfo.performExpiringActivity(withReason: reason) { expired in
                    if expired {
                        let sig = lock.withLock { state -> Bool in
                            guard !state.started, !state.signaled else { return false }
                            state.signaled = true
                            state.output = "unpolar-030-app:error:b1-activity-expired"
                            return true
                        }
                        if sig { semaphore.signal() }
                        return
                    }
                    let run = lock.withLock { state -> Bool in
                        guard !state.started, !state.signaled else { return false }
                        state.started = true
                        return true
                    }
                    guard run else { return }
                    let out = body()
                    let sig = lock.withLock { state -> Bool in
                        state.output = out
                        guard !state.signaled else { return false }
                        state.signaled = true
                        return true
                    }
                    if sig { semaphore.signal() }
                }
                semaphore.wait()
                return lock.withLock { $0.output } ?? "unpolar-030-app:error:b1-incomplete"
            #else
                let activity = ProcessInfo.processInfo.beginActivity(
                    options: [.suddenTerminationDisabled, .automaticTerminationDisabled],
                    reason: reason
                )
                defer { ProcessInfo.processInfo.endActivity(activity) }
                return body()
            #endif
        }

        @discardableResult
        public static func cleanup(appGroupOverride: URL? = nil) -> Int {
            let resolution = AppGroupContainerResolver.resolve(overrideDirectory: appGroupOverride)
            guard case .available(let root) = resolution else {
                return -1
            }
            let sensitiveDir = root.appendingPathComponent(
                FilterSettingsStoreComposition.Schema.subdirectoryName,
                isDirectory: true
            )
            let canaryDir = root.appendingPathComponent(resultDirName, isDirectory: true)
            for dir in [sensitiveDir, canaryDir] where FileManager.default.fileExists(atPath: dir.path) {
                try? FileManager.default.removeItem(at: dir)
            }
            let leftSensitive = (try? AppGroupContainerResolver.containerEntryCount(in: sensitiveDir)) ?? -1
            let leftCanary = (try? AppGroupContainerResolver.containerEntryCount(in: canaryDir)) ?? -1
            if leftSensitive < 0 || leftCanary < 0 { return -1 }
            return leftSensitive + leftCanary
        }

        public static func readExtensionReport(
            appGroupOverride: URL? = nil
        ) -> StoreQualificationExtensionReport? {
            let resolution = AppGroupContainerResolver.resolve(overrideDirectory: appGroupOverride)
            guard case .available(let root) = resolution else { return nil }
            let url = root.appendingPathComponent(resultDirName, isDirectory: true)
                .appendingPathComponent(resultFileName, isDirectory: false)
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
            return try? JSONDecoder().decode(StoreQualificationExtensionReport.self, from: data)
        }

        /// Handles `req-023-store-<scenario>-<runId>` inside the real `.appex` process (`SafariWebExtensionHandler`).
        public static func handleExtensionRequest(
            requestId: String,
            request: GetSiteStatusRequest,
            appGroupOverride: URL? = nil
        ) -> NativeBridgeOutcome? {
            guard requestId.hasPrefix("req-023-"), let markerRange = requestId.range(of: "store-") else {
                return nil
            }
            let tail = String(requestId[markerRange.upperBound...])
            let scenario = String(tail.prefix(2))
            guard ["b1", "b2", "b3", "b4", "b5"].contains(scenario) else {
                return nil
            }
            let report = executeExtensionScenario(scenario, appGroupOverride: appGroupOverride)
            writeExtensionReport(report, appGroupOverride: appGroupOverride)
            return encodeExtensionOutcome(report: report, request: request)
        }

        private static func failedReport(
            scenario: String,
            readCount: Int = 0,
            tornReads: Int = 0,
            fds: Int,
            detail: String
        ) -> StoreQualificationExtensionReport {
            StoreQualificationExtensionReport(
                scenario: scenario,
                extPid: getpid(),
                passed: false,
                observedRevision: 0,
                maxAckedRevision: 0,
                committedCount: 0,
                conflictRetries: 0,
                foreignObserved: 0,
                startEpochMs: 0,
                endEpochMs: 0,
                readCount: readCount,
                tornReads: tornReads,
                boundedFiltersCount: 0,
                boundedSeenCount: 0,
                openFDsInsideContainer: fds,
                detail: detail
            )
        }

        private static func executeExtensionScenario(
            _ scenario: String,
            appGroupOverride: URL?
        ) -> StoreQualificationExtensionReport {
            let resolution = AppGroupContainerResolver.resolve(overrideDirectory: appGroupOverride)
            guard case .available(let root) = resolution else {
                return failedReport(scenario: scenario, fds: -1, detail: "container_unavailable")
            }
            let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: appGroupOverride)
            switch scenario {
            case "b1": return runExtensionB1(stores: stores, root: root)
            case "b2": return runExtensionB2(stores: stores, root: root)
            case "b3": return runExtensionB3(stores: stores, root: root)
            case "b4": return runExtensionB4(root: root)
            default: return runExtensionB5(stores: stores, root: root)
            }
        }

        private static func runExtensionB1(
            stores: UnpolarR1Stores,
            root: URL
        ) -> StoreQualificationExtensionReport {
            signalB1Barrier(in: root)
            let stats = runCasBurst(
                store: stores.filterSettings.userPreferences,
                role: .extensionHandler,
                iterations: 25,
                ackLogRoot: nil
            )
            let fds = ConsentStoreComposition.Store.openFileDescriptorCount(inside: root)
            return StoreQualificationExtensionReport(
                scenario: "b1",
                extPid: getpid(),
                passed: stats.committed == 25 && stats.tornReads == 0 && fds == 0,
                observedRevision: stats.maxRev,
                maxAckedRevision: 0,
                committedCount: stats.committed,
                conflictRetries: stats.conflictRetries,
                foreignObserved: stats.foreignObserved,
                startEpochMs: stats.startMs,
                endEpochMs: stats.endMs,
                readCount: stats.readCount,
                tornReads: stats.tornReads,
                boundedFiltersCount: 0,
                boundedSeenCount: 0,
                openFDsInsideContainer: fds,
                detail: "ext_b1_complete"
            )
        }

        private static func runExtensionB2(
            stores: UnpolarR1Stores,
            root: URL
        ) -> StoreQualificationExtensionReport {
            let maxAcked = readMaxAckedB2Revision(in: root)
            let res = stores.filterSettings.userPreferences.read()
            let fds = ConsentStoreComposition.Store.openFileDescriptorCount(inside: root)
            switch res {
            case .success(.present(let rec)):
                let intact = maxAcked >= 2 && rec.preferencesRevision >= maxAcked && fds == 0
                return StoreQualificationExtensionReport(
                    scenario: "b2",
                    extPid: getpid(),
                    passed: intact,
                    observedRevision: rec.preferencesRevision,
                    maxAckedRevision: maxAcked,
                    committedCount: 0,
                    conflictRetries: 0,
                    foreignObserved: 0,
                    startEpochMs: 0,
                    endEpochMs: 0,
                    readCount: 1,
                    tornReads: 0,
                    boundedFiltersCount: 0,
                    boundedSeenCount: 0,
                    openFDsInsideContainer: fds,
                    detail: intact ? "ext_b2_intact" : "ext_b2_missing_acked"
                )
            default:
                return failedReport(
                    scenario: "b2", readCount: 1, tornReads: 1, fds: fds, detail: "ext_b2_corrupt_or_missing")
            }
        }

        private static func runExtensionB3(
            stores: UnpolarR1Stores,
            root: URL
        ) -> StoreQualificationExtensionReport {
            let consent = stores.consent.read()
            let prefs = stores.filterSettings.userPreferences.read()
            let filters = stores.filterSettings.filterRevision.read()
            let decision = stores.filterSettings.decisionSettings.read()
            let siteState = stores.filterSettings.deviceSiteState.read()
            let stamp = stores.preparationStamp.read()
            let fds = ConsentStoreComposition.Store.openFileDescriptorCount(inside: root)
            guard
                case .success(.present(let cRec)) = consent,
                case .success(.present(let pRec)) = prefs,
                case .success(.present(let fRec)) = filters,
                case .success(.present(let dRec)) = decision,
                case .success(.present(let sRec)) = siteState,
                case .success(.present(let stRec)) = stamp
            else {
                return failedReport(
                    scenario: "b3", readCount: 6, tornReads: 1, fds: fds, detail: "ext_b3_missing_or_corrupt")
            }
            let passed =
                cRec.consentRevision >= 1 && pRec.preferencesRevision >= 1 && fRec.filters.count == 12
                && dRec.decisionSettingsRevision >= 1 && sRec.seenSiteIds.count == 8
                && stRec.stampRevision >= 1 && fds == 0
            return StoreQualificationExtensionReport(
                scenario: "b3",
                extPid: getpid(),
                passed: passed,
                observedRevision: pRec.preferencesRevision,
                maxAckedRevision: 0,
                committedCount: 0,
                conflictRetries: 0,
                foreignObserved: 0,
                startEpochMs: 0,
                endEpochMs: 0,
                readCount: 6,
                tornReads: 0,
                boundedFiltersCount: fRec.filters.count,
                boundedSeenCount: sRec.seenSiteIds.count,
                openFDsInsideContainer: fds,
                detail: "ext_b3_all_six_intact"
            )
        }

        private static func runExtensionB4(root: URL) -> StoreQualificationExtensionReport {
            let failedCleanly = verifyUnavailableLeavesZeroFallbackFiles(role: .extensionHandler)
            let fds = ConsentStoreComposition.Store.openFileDescriptorCount(inside: root)
            return StoreQualificationExtensionReport(
                scenario: "b4",
                extPid: getpid(),
                passed: failedCleanly && fds == 0,
                observedRevision: failedCleanly ? 404 : 0,
                maxAckedRevision: 0,
                committedCount: 0,
                conflictRetries: 0,
                foreignObserved: 0,
                startEpochMs: 0,
                endEpochMs: 0,
                readCount: 0,
                tornReads: 0,
                boundedFiltersCount: 0,
                boundedSeenCount: 0,
                openFDsInsideContainer: fds,
                detail: failedCleanly ? "ext_b4_typed_unavailable" : "ext_b4_unexpected_success"
            )
        }

        private static func runExtensionB5(
            stores: UnpolarR1Stores,
            root: URL
        ) -> StoreQualificationExtensionReport {
            let fRes = stores.filterSettings.filterRevision.readBounded(limit: 5)
            let sRes = stores.filterSettings.deviceSiteState.readBoundedSeenSites(limit: 3)
            let fds = ConsentStoreComposition.Store.openFileDescriptorCount(inside: root)
            guard
                case .success(let fSlice?) = fRes,
                case .success(let sSlice?) = sRes
            else {
                return failedReport(scenario: "b5", readCount: 2, fds: fds, detail: "ext_b5_failed")
            }
            let passed =
                fSlice.items.count == 5 && fSlice.totalCount == 12 && fSlice.truncated
                && sSlice.items.count == 3 && sSlice.totalCount == 8 && sSlice.truncated && fds == 0
            return StoreQualificationExtensionReport(
                scenario: "b5",
                extPid: getpid(),
                passed: passed,
                observedRevision: passed ? 505 : 0,
                maxAckedRevision: 0,
                committedCount: 0,
                conflictRetries: 0,
                foreignObserved: 0,
                startEpochMs: 0,
                endEpochMs: 0,
                readCount: 2,
                tornReads: 0,
                boundedFiltersCount: fSlice.items.count,
                boundedSeenCount: sSlice.items.count,
                openFDsInsideContainer: fds,
                detail: "ext_b5_bounded_ok"
            )
        }

        private static func writeExtensionReport(
            _ report: StoreQualificationExtensionReport,
            appGroupOverride: URL?
        ) {
            let resolution = AppGroupContainerResolver.resolve(overrideDirectory: appGroupOverride)
            guard case .available(let root) = resolution else { return }
            let dir = root.appendingPathComponent(resultDirName, isDirectory: true)
            try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
            let target = dir.appendingPathComponent(resultFileName, isDirectory: false)
            let temp = dir.appendingPathComponent(".\(resultFileName).tmp.\(UUID().uuidString)")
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
            report: StoreQualificationExtensionReport,
            request: GetSiteStatusRequest
        ) -> NativeBridgeOutcome {
            do {
                let rev = try EffectiveStateRevision(
                    preferencesRevision: max(0, report.observedRevision),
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
