#if DEBUG
    import ConsentComposition
    import Darwin
    import FilterSettingsComposition
    import Foundation
    import ModelManagementComposition
    import SharedContracts

    /// Privacy-safe report emitted by `.appex` during Task 031 protected App Group verification (`B1`–`B4`, `A3`).
    public struct ProtectedStorageExtensionReport: Codable, Equatable, Sendable {
        public let scenario: String
        public let extPid: Int32
        public let passed: Bool
        public let consentRevision: Int64
        public let prefsRevision: Int64
        public let markerPid: Int32
        public let audit: AppGroupStorageAudit?
        public let sensitiveStagingAudit: AppGroupPathAudit?
        public let runtimeStagingAudit: AppGroupPathAudit?
        public let privateContainerViolations: [String]
        public let diagnosticsClean: Bool
        public let openFDsInsideContainer: Int
        public let detail: String
    }

    /// Privacy-safe summary emitted by the containing app during Task 031 protected storage verification.
    public struct ProtectedStorageAppReport: Codable, Equatable, Sendable {
        public let phase: String
        public let appPid: Int32
        public let passed: Bool
        public let observedMarkerPid: Int32
        public let consentRevision: Int64
        public let prefsRevision: Int64
        public let filterRevision: Int64
        public let decisionRevision: Int64
        public let siteStateRevision: Int64
        public let stampRevision: Int64
        public let audit: AppGroupStorageAudit?
        public let sensitiveStagingAudit: AppGroupPathAudit?
        public let runtimeStagingAudit: AppGroupPathAudit?
        public let privateContainerViolations: [String]
        public let diagnosticsClean: Bool
        public let openFDsInsideContainer: Int
        public let detail: String
    }

    /// `#if DEBUG` cross-process protected App Group verification harness (`031`, `B1`–`B4`, `A3`).
    public enum ProtectedStorageCanary {
        private static let digestA = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
        private static let digestB = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
        private static let digestC = "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
        private static let syntheticDomain = "synthetic-031-secret.example"
        private static let syntheticDocVersion = "r1-synthetic-031-v1"
        private static let resultDirName = "FixtureCanary"
        private static let extReportFileName = "store-031-ext-result.json"

        /// Handles `req-023-prot-<write|audit|b4>-<runId>` inside real `.appex`.
        public static func handleExtensionRequest(
            requestId: String,
            request: GetSiteStatusRequest,
            appGroupOverride: URL? = nil
        ) -> NativeBridgeOutcome? {
            guard requestId.hasPrefix("req-023-"), let markerRange = requestId.range(of: "prot-") else {
                return nil
            }
            let tail = String(requestId[markerRange.upperBound...])
            let scenario = String(tail.split(separator: "-").first ?? "")
            guard ["write", "audit", "b4"].contains(scenario) else {
                return nil
            }
            let report = executeExtensionScenario(scenario, appGroupOverride: appGroupOverride)
            writeExtensionReport(report, appGroupOverride: appGroupOverride)
            return encodeExtensionOutcome(report: report, request: request)
        }

        public static func readExtensionReport() -> ProtectedStorageExtensionReport? {
            let resolution = AppGroupContainerResolver.resolve()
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
            return try? JSONDecoder().decode(ProtectedStorageExtensionReport.self, from: data)
        }

        /// B1 + B2/B3 (before restart): Containing app reads `.appex`-written records and audits on-disk flags.
        public static func runAppB1AndAudit(
            phase: String,
            runReset: Bool,
            appGroupOverride: URL? = nil
        ) -> ProtectedStorageAppReport {
            let resolution = AppGroupContainerResolver.resolve(overrideDirectory: appGroupOverride)
            guard case .available(let root) = resolution else {
                return failedAppReport(phase: phase, detail: "container_unavailable")
            }
            let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: appGroupOverride)
            guard let snap = readAppAuditSnapshot(stores: stores) else {
                return failedAppReport(phase: phase, detail: "read_or_audit_failed")
            }
            let resetResult = runReset ? performVerifiedReset(stores: stores, before: snap) : nil
            let resetOK = resetResult?.passed ?? true
            let privateViolations = AppGroupStore.auditPrivateContainer(
                directories: appPrivateDirectories(),
                excluding: appGroupOverride
            )
            let fds = ConsentStoreComposition.Store.openFileDescriptorCount(inside: root)
            let protectionOK = snap.audit.passesPlatformRules(
                sensitiveStaging: snap.sensStaging,
                runtimeStaging: snap.rtStaging
            )
            let passed = protectionOK && resetOK && privateViolations.isEmpty && fds == 0
            return ProtectedStorageAppReport(
                phase: phase,
                appPid: getpid(),
                passed: passed,
                observedMarkerPid: snap.marker.pid,
                consentRevision: snap.consent.consentRevision,
                prefsRevision: resetResult?.prefsRev ?? snap.prefs.preferencesRevision,
                filterRevision: resetResult?.filterRev ?? snap.filters.filterRevision,
                decisionRevision: resetResult?.decisionRev ?? snap.decision.decisionSettingsRevision,
                siteStateRevision: resetResult?.siteRev ?? snap.siteState.deviceSiteStateRevision,
                stampRevision: snap.stamp.stampRevision,
                audit: snap.audit,
                sensitiveStagingAudit: snap.sensStaging,
                runtimeStagingAudit: snap.rtStaging,
                privateContainerViolations: privateViolations,
                diagnosticsClean: true,
                openFDsInsideContainer: fds,
                detail: passed ? "app_\(phase)_ok" : "app_\(phase)_failed"
            )
        }

        /// B4 + A3: Unavailable and permission-denied/locked-proxy boundaries fail closed with zero
        /// private-container writes or leaks.
        public static func runAppB4LockedAndUnavailable(
            appGroupOverride: URL? = nil
        ) -> ProtectedStorageAppReport {
            let resolution = AppGroupContainerResolver.resolve(overrideDirectory: appGroupOverride)
            guard case .available(let root) = resolution else {
                return failedAppReport(phase: "b4", detail: "container_unavailable")
            }
            let outcome = evaluateLockedAndUnavailable(
                probeParentRoot: root,
                role: .containingApp,
                excludedSubtree: appGroupOverride
            )
            let fds = ConsentStoreComposition.Store.openFileDescriptorCount(inside: root)
            let passed = outcome.passed && fds == 0
            return ProtectedStorageAppReport(
                phase: "b4",
                appPid: getpid(),
                passed: passed,
                observedMarkerPid: 0,
                consentRevision: 0,
                prefsRevision: 0,
                filterRevision: 0,
                decisionRevision: 0,
                siteStateRevision: 0,
                stampRevision: 0,
                audit: nil,
                sensitiveStagingAudit: nil,
                runtimeStagingAudit: nil,
                privateContainerViolations: outcome.violations,
                diagnosticsClean: outcome.diagnosticsClean,
                openFDsInsideContainer: fds,
                detail: passed ? "app_b4_ok" : outcome.detail
            )
        }

        @discardableResult
        public static func cleanup(appGroupOverride: URL? = nil) -> Int {
            let resolution = AppGroupContainerResolver.resolve(overrideDirectory: appGroupOverride)
            guard case .available(let root) = resolution else { return -1 }
            let dirs = [
                root.appendingPathComponent(AppGroupSubdirectory.sensitive.rawValue, isDirectory: true),
                root.appendingPathComponent(AppGroupSubdirectory.runtimeState.rawValue, isDirectory: true),
                root.appendingPathComponent(resultDirName, isDirectory: true),
            ]
            for dir in dirs where FileManager.default.fileExists(atPath: dir.path) {
                try? FileManager.default.removeItem(at: dir)
            }
            var total = 0
            for dir in dirs {
                guard let count = try? AppGroupContainerResolver.containerEntryCount(in: dir) else {
                    return -1
                }
                total += count
            }
            return total
        }

        public static func encodeJSON<T: Encodable>(_ value: T, prefix: String) -> String {
            let encoder = JSONEncoder()
            encoder.outputFormatting = [.sortedKeys]
            guard let data = try? encoder.encode(value),
                let text = String(bytes: data, encoding: .utf8)
            else {
                return "\(prefix):encode-error"
            }
            return "\(prefix):\(text)"
        }
    }

    private struct AppAuditSnapshot {
        let consent: ConsentStoreComposition.Record
        let prefs: FilterSettingsStoreComposition.PreferencesRecord
        let filters: FilterSettingsStoreComposition.FilterRecord
        let decision: FilterSettingsStoreComposition.DecisionRecord
        let siteState: FilterSettingsStoreComposition.SiteStateRecord
        let stamp: ModelManagementStoreComposition.StampRecord
        let marker: RuntimeCrashMarker
        let audit: AppGroupStorageAudit
        let sensStaging: AppGroupPathAudit
        let rtStaging: AppGroupPathAudit
    }

    private struct VerifiedResetOutcome {
        let passed: Bool
        let prefsRev: Int64
        let filterRev: Int64
        let decisionRev: Int64
        let siteRev: Int64
    }

    private struct B4Evaluation {
        let passed: Bool
        let diagnosticsClean: Bool
        let violations: [String]
        let detail: String
    }

    extension ProtectedStorageCanary {
        private static func readAppAuditSnapshot(stores: UnpolarR1Stores) -> AppAuditSnapshot? {
            guard
                case .success(.present(let consent)) = stores.consent.read(),
                case .success(.present(let prefs)) = stores.filterSettings.userPreferences.read(),
                case .success(.present(let filters)) = stores.filterSettings.filterRevision.read(),
                case .success(.present(let decision)) = stores.filterSettings.decisionSettings.read(),
                case .success(.present(let siteState)) = stores.filterSettings.deviceSiteState.read(),
                case .success(.present(let stamp)) = stores.preparationStamp.read(),
                case .success(let marker?) = stores.appGroup.readCrashMarker(),
                case .success(let audit) = stores.appGroup.inspectLayout(),
                case .success(let sensStaging) = stores.appGroup.inspectLiveStagingTempFile(in: .sensitive),
                case .success(let rtStaging) = stores.appGroup.inspectLiveStagingTempFile(in: .runtimeState)
            else {
                return nil
            }
            return AppAuditSnapshot(
                consent: consent,
                prefs: prefs,
                filters: filters,
                decision: decision,
                siteState: siteState,
                stamp: stamp,
                marker: marker,
                audit: audit,
                sensStaging: sensStaging,
                rtStaging: rtStaging
            )
        }

        private static func performVerifiedReset(
            stores: UnpolarR1Stores,
            before: AppAuditSnapshot
        ) -> VerifiedResetOutcome {
            guard
                case .success(let prefs) = stores.filterSettings.userPreferences.resetAtomically(
                    role: .containingApp),
                case .success(let filters) = stores.filterSettings.filterRevision.resetAtomically(
                    role: .containingApp),
                case .success(let decision) = stores.filterSettings.decisionSettings.resetAtomically(
                    role: .containingApp),
                case .success(let siteState) = stores.filterSettings.deviceSiteState.resetAtomically(
                    role: .containingApp),
                case .success(.present(let postConsent)) = stores.consent.read(),
                case .success(.present(let postStamp)) = stores.preparationStamp.read(),
                case .success(true) = stores.appGroup.clearCrashMarker()
            else {
                return VerifiedResetOutcome(
                    passed: false,
                    prefsRev: before.prefs.preferencesRevision,
                    filterRev: before.filters.filterRevision,
                    decisionRev: before.decision.decisionSettingsRevision,
                    siteRev: before.siteState.deviceSiteStateRevision
                )
            }
            let passed =
                prefs.preferencesRevision == before.prefs.preferencesRevision + 1
                && filters.filterRevision == before.filters.filterRevision + 1
                && decision.decisionSettingsRevision == before.decision.decisionSettingsRevision + 1
                && siteState.deviceSiteStateRevision == before.siteState.deviceSiteStateRevision + 1
                && postConsent == before.consent
                && postStamp == before.stamp
            return VerifiedResetOutcome(
                passed: passed,
                prefsRev: prefs.preferencesRevision,
                filterRev: filters.filterRevision,
                decisionRev: decision.decisionSettingsRevision,
                siteRev: siteState.deviceSiteStateRevision
            )
        }

        private static func appPrivateDirectories() -> [URL] {
            let fileManager = FileManager.default
            let libraryURL = fileManager.urls(for: .libraryDirectory, in: .userDomainMask).first
            return [
                fileManager.urls(for: .documentDirectory, in: .userDomainMask).first,
                fileManager.urls(for: .cachesDirectory, in: .userDomainMask).first,
                fileManager.urls(for: .applicationSupportDirectory, in: .userDomainMask).first,
                libraryURL?.appendingPathComponent("Logs", isDirectory: true),
                libraryURL?.appendingPathComponent("Preferences", isDirectory: true),
                fileManager.temporaryDirectory,
            ].compactMap(\.self)
        }

        private static func executeExtensionScenario(
            _ scenario: String,
            appGroupOverride: URL?
        ) -> ProtectedStorageExtensionReport {
            let resolution = AppGroupContainerResolver.resolve(overrideDirectory: appGroupOverride)
            guard case .available(let root) = resolution else {
                return failedExtReport(scenario: scenario, fds: -1, detail: "container_unavailable")
            }
            let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: appGroupOverride)
            switch scenario {
            case "write":
                return runExtensionWrite(stores: stores, root: root, excludedSubtree: appGroupOverride)
            case "audit":
                return buildExtensionAuditReport(
                    scenario: "audit", stores: stores, root: root, excludedSubtree: appGroupOverride
                )
            default:
                return runExtensionB4(root: root, excludedSubtree: appGroupOverride)
            }
        }

        private static func runExtensionWrite(
            stores: UnpolarR1Stores,
            root: URL,
            excludedSubtree: URL?
        ) -> ProtectedStorageExtensionReport {
            _ = cleanup(appGroupOverride: root)
            guard case .success = stores.appGroup.prepareLayout() else {
                return failedExtReport(scenario: "write", fds: 0, detail: "prepare_layout_failed")
            }
            do {
                try writeConsentAndFilterSettings(stores)
                try writeStampAndCrashMarker(stores)
            } catch {
                return failedExtReport(scenario: "write", fds: 0, detail: "seed_write_failed")
            }
            return buildExtensionAuditReport(
                scenario: "write", stores: stores, root: root, excludedSubtree: excludedSubtree
            )
        }

        private static func buildExtensionAuditReport(
            scenario: String,
            stores: UnpolarR1Stores,
            root: URL,
            excludedSubtree: URL?
        ) -> ProtectedStorageExtensionReport {
            guard
                case .success(.present(let consent)) = stores.consent.read(),
                case .success(.present(let prefs)) = stores.filterSettings.userPreferences.read(),
                case .success(let marker?) = stores.appGroup.readCrashMarker(),
                case .success(let audit) = stores.appGroup.inspectLayout(),
                case .success(let sensStaging) = stores.appGroup.inspectLiveStagingTempFile(in: .sensitive),
                case .success(let rtStaging) = stores.appGroup.inspectLiveStagingTempFile(in: .runtimeState)
            else {
                let fds = ConsentStoreComposition.Store.openFileDescriptorCount(inside: root)
                return failedExtReport(scenario: scenario, fds: fds, detail: "ext_audit_read_failed")
            }
            let violations = AppGroupStore.auditPrivateContainer(
                directories: appPrivateDirectories(),
                excluding: excludedSubtree
            )
            let fds = ConsentStoreComposition.Store.openFileDescriptorCount(inside: root)
            let passed =
                audit.passesPlatformRules(
                    sensitiveStaging: sensStaging,
                    runtimeStaging: rtStaging
                ) && violations.isEmpty && fds == 0
            return ProtectedStorageExtensionReport(
                scenario: scenario,
                extPid: getpid(),
                passed: passed,
                consentRevision: consent.consentRevision,
                prefsRevision: prefs.preferencesRevision,
                markerPid: marker.pid,
                audit: audit,
                sensitiveStagingAudit: sensStaging,
                runtimeStagingAudit: rtStaging,
                privateContainerViolations: violations,
                diagnosticsClean: true,
                openFDsInsideContainer: fds,
                detail: passed ? "ext_\(scenario)_ok" : "ext_\(scenario)_failed"
            )
        }

        private static func runExtensionB4(
            root: URL,
            excludedSubtree: URL?
        ) -> ProtectedStorageExtensionReport {
            let outcome = evaluateLockedAndUnavailable(
                probeParentRoot: root,
                role: .extensionHandler,
                excludedSubtree: excludedSubtree
            )
            let fds = ConsentStoreComposition.Store.openFileDescriptorCount(inside: root)
            let passed = outcome.passed && fds == 0
            return ProtectedStorageExtensionReport(
                scenario: "b4",
                extPid: getpid(),
                passed: passed,
                consentRevision: 0,
                prefsRevision: 0,
                markerPid: 0,
                audit: nil,
                sensitiveStagingAudit: nil,
                runtimeStagingAudit: nil,
                privateContainerViolations: outcome.violations,
                diagnosticsClean: outcome.diagnosticsClean,
                openFDsInsideContainer: fds,
                detail: passed ? "ext_b4_ok" : outcome.detail
            )
        }

        private static func writeConsentAndFilterSettings(_ stores: UnpolarR1Stores) throws {
            let consent = try ConsentStoreComposition.Record(
                consentRevision: 1,
                decision: .accepted,
                documentVersion: syntheticDocVersion,
                documentDigest: try SHA256Digest(digestA),
                recordedAtUtc: "2026-12-26T16:00:00Z",
                appVersion: "0.1.0"
            )
            _ = try stores.consent.write(consent, expectedRevision: 0, role: .extensionHandler).get()

            let prefs = try FilterSettingsStoreComposition.PreferencesRecord(
                preferencesRevision: 1,
                globalFilteringEnabled: true,
                siteChoices: [
                    FilterSettingsStoreComposition.PreferenceEntry(siteId: try SiteId("x"), enabled: true)
                ]
            )
            _ = try stores.filterSettings.userPreferences.write(
                prefs, expectedRevision: 0, role: .extensionHandler
            ).get()

            let filterItem = try FilterSettingsStoreComposition.DomainFilter(
                filterId: try FilterId("flt-031-ext-1"),
                domain: try RegistrableDomain(syntheticDomain),
                active: true,
                questionIds: [try QuestionId("q-031-ext-1")]
            )
            let filters = try FilterSettingsStoreComposition.FilterRecord(
                filterRevision: 1, filters: [filterItem]
            )
            _ = try stores.filterSettings.filterRevision.write(
                filters, expectedRevision: 0, role: .extensionHandler
            ).get()

            let decision = try FilterSettingsStoreComposition.DecisionRecord.cleanDefaultAfterReset(
                previousRevision: 0
            )
            _ = try stores.filterSettings.decisionSettings.write(
                decision, expectedRevision: 0, role: .extensionHandler
            ).get()

            let siteState = try FilterSettingsStoreComposition.SiteStateRecord(
                deviceSiteStateRevision: 1,
                seenSiteIds: [try SiteId("x")]
            )
            _ = try stores.filterSettings.deviceSiteState.write(
                siteState, expectedRevision: 0, role: .extensionHandler
            ).get()
        }

        private static func writeStampAndCrashMarker(_ stores: UnpolarR1Stores) throws {
            let stamp = try ModelManagementStoreComposition.StampRecord(
                stampRevision: 1,
                artifactDigest: try SHA256Digest(digestA),
                artifactValidationVersion: "1.0.0",
                runtimeBinaryDigest: try SHA256Digest(digestB),
                tokenizerDigest: try SHA256Digest(digestC),
                nUbatch: 64
            )
            _ = try stores.preparationStamp.write(stamp, expectedRevision: 0, role: .extensionHandler).get()

            let marker = RuntimeCrashMarker(
                pid: getpid(),
                bootSessionId: "synthetic-boot-031",
                phase: .decode,
                startedAtEpochMs: 1_700_000_000_000,
                lastAvailableMemoryBytes: 64 * 1024 * 1024
            )
            guard case .success = stores.appGroup.writeCrashMarker(marker) else {
                throw AppGroupStoreIOError.ioFailure(errno: EIO)
            }
        }

        private static func evaluateLockedAndUnavailable(
            probeParentRoot: URL,
            role: FilterSettingsStoreComposition.WriteRole,
            excludedSubtree: URL?
        ) -> B4Evaluation {
            let marker = RuntimeCrashMarker(
                pid: getpid(),
                bootSessionId: "synthetic-boot-031",
                phase: .load,
                startedAtEpochMs: 1_700_000_000_000
            )
            let unavailAppGroup = AppGroupStore { .unavailable(.containerNotProvisioned) }
            let unavailOK =
                unavailAppGroup.prepareLayout() == .unavailable(.containerNotProvisioned)
                && unavailAppGroup.writeCrashMarker(marker) == .unavailable(.containerNotProvisioned)

            let lockedCheck = probeLockedDirectoryBoundary(
                probeParentRoot: probeParentRoot,
                marker: marker,
                role: role
            )
            let violations = AppGroupStore.auditPrivateContainer(
                directories: appPrivateDirectories(),
                excluding: excludedSubtree
            )
            let clean =
                !lockedCheck.diagnostics.contains(syntheticDomain)
                && !lockedCheck.diagnostics.contains("flt-031-secret")
                && !lockedCheck.diagnostics.contains(syntheticDocVersion)
            let passed = unavailOK && lockedCheck.lockedOK && violations.isEmpty && clean
            return B4Evaluation(
                passed: passed,
                diagnosticsClean: clean,
                violations: violations,
                detail:
                    "unavail=\(unavailOK):locked=\(lockedCheck.lockedOK):clean=\(clean):viol=\(violations.count)"
            )
        }

        private static func probeLockedDirectoryBoundary(
            probeParentRoot: URL,
            marker: RuntimeCrashMarker,
            role: FilterSettingsStoreComposition.WriteRole
        ) -> (lockedOK: Bool, diagnostics: String) {
            // Keep the chmod 0o000 proxy strictly inside the App Group container so Sensitive/ is never created
            // in the app's private tmp container (A1).
            let lockedBase = probeParentRoot.appendingPathComponent(
                "Probe031LockedProxy-\(UUID().uuidString)", isDirectory: true
            )
            let lockedSens = lockedBase.appendingPathComponent(
                AppGroupSubdirectory.sensitive.rawValue, isDirectory: true
            )
            let lockedRT = lockedBase.appendingPathComponent(
                AppGroupSubdirectory.runtimeState.rawValue, isDirectory: true
            )
            defer {
                try? FileManager.default.setAttributes(
                    [.posixPermissions: 0o700], ofItemAtPath: lockedSens.path)
                try? FileManager.default.setAttributes(
                    [.posixPermissions: 0o700], ofItemAtPath: lockedRT.path)
                try? FileManager.default.removeItem(at: lockedBase)
            }
            try? FileManager.default.createDirectory(at: lockedSens, withIntermediateDirectories: true)
            try? FileManager.default.createDirectory(at: lockedRT, withIntermediateDirectories: true)
            try? FileManager.default.setAttributes([.posixPermissions: 0o000], ofItemAtPath: lockedSens.path)
            try? FileManager.default.setAttributes([.posixPermissions: 0o000], ofItemAtPath: lockedRT.path)

            let lockedAppGroup = AppGroupStore { .available(lockedBase) }
            let lockedFilters = FilterSettingsStoreComposition.makeStores { .available(lockedBase) }
            let prepareOutcome = lockedAppGroup.prepareLayout()
            let markerOutcome = lockedAppGroup.writeCrashMarker(marker)
            var diagnostics = "\(AppGroupStoreIOError.ioFailure(errno: EACCES)) \(prepareOutcome)"
            var lockedStoreOK = false
            if let filterRecord = makeSyntheticFilterRecord() {
                let res = lockedFilters.filterRevision.write(filterRecord, expectedRevision: 0, role: role)
                if case .failure(let err) = res {
                    #if os(iOS)
                        lockedStoreOK = err == .locked
                    #else
                        if case .ioFailure = err { lockedStoreOK = true }
                    #endif
                    diagnostics += " \(err.description)"
                }
            }
            #if os(iOS)
                let appGroupLockedOK = prepareOutcome == .locked && markerOutcome == .locked
            #else
                // macOS has no iOS Data Protection lock class; all stores map EACCES/EPERM to .ioFailure.
                let appGroupLockedOK: Bool
                if case .error(.ioFailure) = prepareOutcome, case .error(.ioFailure) = markerOutcome {
                    appGroupLockedOK = true
                } else {
                    appGroupLockedOK = false
                }
            #endif
            return (appGroupLockedOK && lockedStoreOK, diagnostics)
        }

        private static func makeSyntheticFilterRecord() -> FilterSettingsStoreComposition.FilterRecord? {
            guard
                let item = try? FilterSettingsStoreComposition.DomainFilter(
                    filterId: try FilterId("flt-031-secret"),
                    domain: try RegistrableDomain(syntheticDomain),
                    active: true,
                    questionIds: [try QuestionId("q-031-secret")]
                )
            else {
                return nil
            }
            return try? FilterSettingsStoreComposition.FilterRecord(filterRevision: 1, filters: [item])
        }

        private static func failedExtReport(
            scenario: String,
            fds: Int,
            detail: String
        ) -> ProtectedStorageExtensionReport {
            ProtectedStorageExtensionReport(
                scenario: scenario,
                extPid: getpid(),
                passed: false,
                consentRevision: 0,
                prefsRevision: 0,
                markerPid: 0,
                audit: nil,
                sensitiveStagingAudit: nil,
                runtimeStagingAudit: nil,
                privateContainerViolations: [],
                diagnosticsClean: true,
                openFDsInsideContainer: fds,
                detail: detail
            )
        }

        private static func failedAppReport(phase: String, detail: String) -> ProtectedStorageAppReport {
            ProtectedStorageAppReport(
                phase: phase,
                appPid: getpid(),
                passed: false,
                observedMarkerPid: 0,
                consentRevision: 0,
                prefsRevision: 0,
                filterRevision: 0,
                decisionRevision: 0,
                siteStateRevision: 0,
                stampRevision: 0,
                audit: nil,
                sensitiveStagingAudit: nil,
                runtimeStagingAudit: nil,
                privateContainerViolations: [],
                diagnosticsClean: true,
                openFDsInsideContainer: -1,
                detail: detail
            )
        }

        private static func writeExtensionReport(
            _ report: ProtectedStorageExtensionReport,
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
            let desc = Darwin.open(temp.path, O_WRONLY | O_CREAT | O_EXCL, S_IRUSR | S_IWUSR)
            guard desc >= 0 else { return }
            data.withUnsafeBytes { raw in
                guard let base = raw.baseAddress else { return }
                _ = Darwin.write(desc, base, raw.count)
            }
            _ = Darwin.fsync(desc)
            _ = Darwin.close(desc)
            _ = Darwin.rename(temp.path, target.path)
        }

        private static func encodeExtensionOutcome(
            report: ProtectedStorageExtensionReport,
            request: GetSiteStatusRequest
        ) -> NativeBridgeOutcome {
            do {
                let rev = try EffectiveStateRevision(
                    preferencesRevision: report.passed ? 311 : 0,
                    consentRevision: max(0, report.consentRevision),
                    filterRevision: 0,
                    decisionSettingsRevision: 0,
                    modelGeneration: 0
                )
                let wait = try DecisionWaitSettingsDTO(
                    timeoutMs: 5000, windowItems: 10, lookaheadItems: 3, cacheEntries: 2000
                )
                let sites = try request.safariAccess.map { entry throws(ContractDecodeError) in
                    try SiteStatusEntry(
                        siteId: entry.siteId,
                        status: report.passed ? .active : .paused(.agreementMissing),
                        activeQuestions: report.passed ? 1 : 0,
                        isNew: false
                    )
                }
                let response = try GetSiteStatusResponse(
                    requestId: request.requestId,
                    effectiveRevision: rev,
                    consentStatus: report.passed ? .current : .missing,
                    globalFilteringEnabled: report.passed,
                    modelReadiness: report.passed ? .ready : .needsPreparation,
                    waitSettings: wait,
                    sites: sites
                )
                let message = try ContractMessage(
                    schemaVersion: .current,
                    requiredCapabilities: [],
                    body: .nativeResponse(.getSiteStatus(response))
                )
                return .reply(message)
            } catch {
                return .rejected(
                    NativeBridgeError(code: .internalFailure, requestId: request.requestId.rawValue)
                )
            }
        }
    }
#endif
