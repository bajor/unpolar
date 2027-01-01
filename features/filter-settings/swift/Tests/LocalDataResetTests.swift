import FilterSettingsDomain
import Foundation
import SharedContracts
import Testing
import os

@testable import FilterSettingsAdapters

private struct ResetTestEnv {
    let authority: LocalDataResetAuthority
    let filters: FilterRevisionFileStore
    let decisions: DecisionSettingsFileStore
    let prefs: UserPreferencesFileStore
    let imported: ImportedSiteRevisionFileStore
    let siteState: DeviceSiteStateFileStore
    let stats: InferenceStatsFileStore
}

/// Behavioral and fault-injection tests for task `041a` local data reset (`B3`, Deliver #4).
/// @task-041a @REQ-SENSITIVE-BY-DEFAULT @entry-filter-settings-20270101-02
@Suite(
    "Local data reset authority @task-041a @REQ-SENSITIVE-BY-DEFAULT @entry-filter-settings-20270101-02"
)
struct LocalDataResetTests {
    /// @task-041a @REQ-SENSITIVE-BY-DEFAULT @entry-filter-settings-20270101-02
    @Test("B3: Confirmed reset atomically overwrites all 5 stores with +1 revisions and prunes stats")
    func atomicResetOverwritesAllFiveEntitiesAndPrunesStats() throws {
        let dir = try Self.makeTempDir("b3-clean")
        defer { try? FileManager.default.removeItem(at: dir) }

        let env = Self.makeEnv(in: dir)
        try Self.seedAllFiveStoresAndStats(env, in: dir)
        #expect(env.authority.resetAllLocalData(role: .extensionHandler) == .forbiddenRole)

        let outcome = env.authority.resetAllLocalData(
            role: .containingApp, floorTimestampMs: 1_700_000_000_000
        )
        guard case .completed(let summary) = outcome else {
            Issue.record("Expected .completed local reset, got \(outcome)")
            return
        }
        #expect(summary.filterRevision == 2 && summary.decisionSettingsRevision == 2)
        #expect(summary.statsResetGeneration == 3 && summary.preferencesRevision == 2)
        #expect(summary.importedSiteRevision == 2 && summary.deviceSiteStateRevision == 2)

        try Self.assertReopenedDefaultsAndUnlinkedSlots(in: dir, expectedStatsGen: 3)
    }

    /// @task-041a @REQ-SENSITIVE-BY-DEFAULT @entry-filter-settings-20270101-02
    @Test("B3: Corrupt files fall back to monotonic watermark max(cached, floorTimestampMs)")
    func corruptFilesFallBackToMonotonicWatermark() throws {
        let dir = try Self.makeTempDir("b3-corrupt")
        defer { try? FileManager.default.removeItem(at: dir) }

        let sensitiveDir = dir.appendingPathComponent("Sensitive", isDirectory: true)
        try FileManager.default.createDirectory(at: sensitiveDir, withIntermediateDirectories: true)
        try Data("{corrupt".utf8).write(
            to: sensitiveDir.appendingPathComponent(FilterSettingsStoreSchema.userPreferencesFileName)
        )
        try Data("{corrupt".utf8).write(
            to: sensitiveDir.appendingPathComponent("filter-revision.v1.r00000000000000000007.json")
        )
        try Data("{corrupt".utf8).write(
            to: sensitiveDir.appendingPathComponent(FilterSettingsStoreSchema.decisionSettingsFileName)
        )

        let env = Self.makeEnv(in: dir)
        let floorMs: Int64 = 1_700_000_005_000
        let cached = CachedLocalRevisions(
            preferencesRevision: 12, filterRevision: 9, decisionSettingsRevision: 4, statsResetGeneration: 6
        )
        guard
            case .completed(let summary) = env.authority.resetAllLocalData(
                role: .containingApp, cachedRevisions: cached, floorTimestampMs: floorMs
            )
        else {
            Issue.record("Expected .completed after corrupt fallback reset")
            return
        }
        #expect(summary.preferencesRevision == floorMs + 1 && summary.filterRevision == floorMs + 1)
        #expect(summary.decisionSettingsRevision == floorMs + 1 && summary.statsResetGeneration > 6)

        // Seeded deviation: resetting revision counters back to 0 must always be rejected.
        #expect(
            MonotonicResetWatermark.resolveCorruptPreviousRevision(
                highestSlot: 0, cachedOrBootRevision: 0, floorTimestampMs: 0
            ) > 0
        )
        let zeroReset = try UserPreferencesRecord(
            preferencesRevision: 0, globalFilteringEnabled: true, siteChoices: []
        )
        let zeroWrite = env.prefs.write(
            zeroReset, expectedRevision: summary.preferencesRevision, role: .containingApp
        )
        guard case .failure(.revisionConflict) = zeroWrite else {
            Issue.record("Seeded deviation must fail: resetting revision back to 0 succeeded: \(zeroWrite)")
            return
        }
    }

    /// @task-041a @REQ-SENSITIVE-BY-DEFAULT @entry-filter-settings-20270101-02
    @Test("B3: Persistent ENOSPC unlinks all prior sensitive files and preserves monotonic watermarks")
    func persistentNoSpaceUnlinksPriorSensitiveFiles() throws {
        let dir = try Self.makeTempDir("b3-enospc-persistent")
        defer { try? FileManager.default.removeItem(at: dir) }

        let seeded = Self.makeEnv(in: dir)
        try Self.seedAllFiveStoresAndStats(seeded, in: dir)

        let alwaysNoSpace = Self.makeEnv(in: dir, tempFileWriter: { _, _ in .noSpace })
        let outcome = alwaysNoSpace.authority.resetAllLocalData(
            role: .containingApp, floorTimestampMs: 1_700_000_010_000
        )
        guard case .completedWithNoSpaceFallback(let summary) = outcome else {
            Issue.record("Expected .completedWithNoSpaceFallback, got \(outcome)")
            return
        }
        #expect(summary.filterRevision == .unlinkedFallbackOnNoSpace)
        #expect(summary.decisionSettings == .unlinkedFallbackOnNoSpace)
        #expect(summary.userPreferences == .unlinkedFallbackOnNoSpace)
        #expect(summary.importedSites == .unlinkedFallbackOnNoSpace)
        #expect(summary.deviceSiteState == .unlinkedFallbackOnNoSpace)

        let sensitiveDir = dir.appendingPathComponent("Sensitive", isDirectory: true)
        let remaining = try FileManager.default.contentsOfDirectory(atPath: sensitiveDir.path)
        let remainingJSON = remaining.filter { $0.hasSuffix(".json") }
        #expect(remainingJSON == ["consent-record.v1.r00000000000000000001.json"])

        let reopened = Self.makeEnv(in: dir)
        guard case .present(let cleanFilters) = try reopened.filters.read().get(),
            case .present(let cleanDecision) = try reopened.decisions.read().get(),
            case .present(let cleanPrefs) = try reopened.prefs.read().get(),
            case .present(let cleanImported) = try reopened.imported.read().get(),
            case .present(let cleanSiteState) = try reopened.siteState.read().get()
        else {
            Issue.record("Expected monotonic watermark defaults after persistent ENOSPC restart")
            return
        }
        #expect(cleanFilters.filterRevision == 2 && cleanFilters.filters.isEmpty)
        #expect(cleanDecision.decisionSettingsRevision == 3 && cleanDecision.statsResetGeneration == 3)
        #expect(cleanPrefs.preferencesRevision == 2 && cleanPrefs.globalFilteringEnabled)
        #expect(cleanImported.importedSiteRevision == 2 && cleanImported.documents.isEmpty)
        #expect(cleanSiteState.deviceSiteStateRevision == 2 && cleanSiteState.seenSiteIds.isEmpty)
        try Self.assertReadOnlySensitiveFailsClosedOnNoSpace(alwaysNoSpace, sensitiveDir: sensitiveDir)
    }

    /// @task-041a @REQ-SENSITIVE-BY-DEFAULT @entry-filter-settings-20270101-02
    @Test("B3: Transient ENOSPC unlinks prior files and commits monotonic +1 defaults on retry")
    func transientNoSpaceRecoversAfterUnlinkFallback() throws {
        let dir = try Self.makeTempDir("b3-enospc-recover")
        defer { try? FileManager.default.removeItem(at: dir) }

        let seeded = Self.makeEnv(in: dir)
        try Self.seedAllFiveStoresAndStats(seeded, in: dir)

        let attemptsByStem = OSAllocatedUnfairLock(initialState: [String: Int]())
        let recovering = Self.makeEnv(
            in: dir,
            tempFileWriter: { bytes, tempURL in
                let stem = String(tempURL.lastPathComponent.split(separator: ".").first ?? "")
                let count = attemptsByStem.withLock { state -> Int in
                    let next = (state[stem] ?? 0) + 1
                    state[stem] = next
                    return next
                }
                if count == 1 { return .noSpace }
                do {
                    try Data(bytes).write(to: tempURL, options: .atomic)
                    return nil
                } catch {
                    return .ioFailure(errno: EIO)
                }
            }
        )
        guard
            case .completed(let summary) = recovering.authority.resetAllLocalData(
                role: .containingApp, floorTimestampMs: 1_700_000_020_000
            )
        else {
            Issue.record("Expected recovery after ENOSPC unlink")
            return
        }
        #expect(summary.filterRevision == 2 && summary.preferencesRevision == 2)
        #expect(summary.decisionSettingsRevision == 2 && summary.statsResetGeneration == 3)
        #expect(summary.importedSiteRevision == 2 && summary.deviceSiteStateRevision == 2)
    }
}

extension LocalDataResetTests {
    private static func assertReadOnlySensitiveFailsClosedOnNoSpace(
        _ env: ResetTestEnv,
        sensitiveDir: URL
    ) throws {
        try FileManager.default.setAttributes(
            [.posixPermissions: 0o500], ofItemAtPath: sensitiveDir.path
        )
        defer {
            try? FileManager.default.setAttributes(
                [.posixPermissions: 0o700], ofItemAtPath: sensitiveDir.path
            )
        }
        let blockedOutcome = env.authority.resetAllLocalData(
            role: .containingApp, floorTimestampMs: 1_700_000_015_000
        )
        guard case .failed = blockedOutcome else {
            Issue.record("Expected .failed when Sensitive/ prevents unlink/watermark, got \(blockedOutcome)")
            return
        }
    }

    private static func makeTempDir(_ suffix: String) throws -> URL {
        let url = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-041a-reset-\(suffix)-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: url, withIntermediateDirectories: true)
        return url
    }

    private static func makeEnv(
        in dir: URL,
        tempFileWriter: (@Sendable ([UInt8], URL) -> FilterSettingsStoreError?)? = nil
    ) -> ResetTestEnv {
        let filters = FilterRevisionFileStore(containerURL: dir)
        let decisions = DecisionSettingsFileStore(containerURL: dir)
        let prefs = UserPreferencesFileStore(containerURL: dir)
        let imported = ImportedSiteRevisionFileStore(containerURL: dir)
        let siteState = DeviceSiteStateFileStore(containerURL: dir)
        let stats = InferenceStatsFileStore(containerURL: dir)
        let authority = LocalDataResetAuthority(
            filterStore: filters,
            decisionSettingsStore: decisions,
            preferencesStore: prefs,
            importedSitesStore: imported,
            deviceSiteStateStore: siteState,
            inferenceStatsStore: stats,
            tempFileWriter: tempFileWriter
        )
        return ResetTestEnv(
            authority: authority,
            filters: filters,
            decisions: decisions,
            prefs: prefs,
            imported: imported,
            siteState: siteState,
            stats: stats
        )
    }

    private static func assertReopenedDefaultsAndUnlinkedSlots(
        in dir: URL,
        expectedStatsGen: Int64
    ) throws {
        let reopened = makeEnv(in: dir)
        guard case .present(let cleanFilters) = try reopened.filters.read().get(),
            case .present(let cleanDecision) = try reopened.decisions.read().get(),
            case .present(let cleanPrefs) = try reopened.prefs.read().get(),
            case .present(let cleanImported) = try reopened.imported.read().get(),
            case .present(let cleanSiteState) = try reopened.siteState.read().get()
        else {
            Issue.record("Expected all five reset records present after reopen")
            return
        }
        #expect(cleanFilters.filterRevision == 2 && cleanFilters.filters.isEmpty)
        #expect(
            cleanDecision.decisionSettingsRevision == 2
                && cleanDecision.statsResetGeneration == expectedStatsGen
                && cleanDecision.waitSettings == .r1Default
        )
        #expect(
            cleanPrefs.preferencesRevision == 2
                && cleanPrefs.globalFilteringEnabled
                && cleanPrefs.siteChoices.isEmpty
        )
        #expect(
            cleanImported.importedSiteRevision == 2
                && cleanImported.documents.isEmpty
                && cleanImported.removedBundledSiteIds.isEmpty
        )
        #expect(cleanSiteState.deviceSiteStateRevision == 2 && cleanSiteState.seenSiteIds.isEmpty)

        let sensitiveDir = dir.appendingPathComponent("Sensitive", isDirectory: true)
        let files = try FileManager.default.contentsOfDirectory(atPath: sensitiveDir.path)
        let nonConsentSlot1 = files.filter {
            !$0.hasPrefix("consent-record.") && $0.contains(".r00000000000000000001.json")
        }
        #expect(nonConsentSlot1.isEmpty)
        #expect(!files.contains(where: { $0.hasPrefix("inference-stats-g") }))
        #expect(files.contains("consent-record.v1.r00000000000000000001.json"))

        let staleStats = InferenceRuntimeStats.empty(
            resetGeneration: expectedStatsGen - 1, cacheCapacityEntries: 2000
        )
        _ = try reopened.stats.write(staleStats, role: .extensionHandler).get()
        #expect(try reopened.stats.read(generation: expectedStatsGen).get() == .absent)
    }

    private static func seedAllFiveStoresAndStats(_ env: ResetTestEnv, in dir: URL) throws {
        let filterItem = try StoredDomainFilter(
            filterId: try FilterId("flt-041a-1"),
            domain: try RegistrableDomain("x.com"),
            active: true,
            questionIds: [try QuestionId("q-1")]
        )
        _ = try env.filters.write(
            try FilterRevisionRecord(filterRevision: 1, filters: [filterItem]),
            expectedRevision: 0, role: .containingApp
        ).get()
        let customWait = try DecisionWaitSettingsDTO(
            timeoutMs: 9000, windowItems: 6, lookaheadItems: 2, cacheEntries: 1500
        )
        _ = try env.decisions.write(
            try DecisionSettingsRecord(
                decisionSettingsRevision: 1, statsResetGeneration: 2, waitSettings: customWait
            ),
            expectedRevision: 0, role: .containingApp
        ).get()
        _ = try env.prefs.write(
            try UserPreferencesRecord(
                preferencesRevision: 1,
                globalFilteringEnabled: false,
                siteChoices: [SitePreferenceEntry(siteId: try SiteId("x"), enabled: false)]
            ),
            expectedRevision: 0, role: .containingApp
        ).get()
        _ = try env.imported.write(
            try ImportedSiteRevisionRecord(
                importedSiteRevision: 1, documents: [], removedBundledSiteIds: [try SiteId("instagram")]
            ),
            expectedRevision: 0, role: .containingApp
        ).get()
        _ = try env.siteState.write(
            try DeviceSiteStateRecord(deviceSiteStateRevision: 1, seenSiteIds: [try SiteId("x")]),
            expectedRevision: 0, role: .containingApp
        ).get()
        for gen in Int64(0)...Int64(2) {
            _ = try env.stats.write(
                InferenceRuntimeStats.empty(resetGeneration: gen, cacheCapacityEntries: 2000),
                role: .extensionHandler
            ).get()
        }
        let consentSentinel = dir.appendingPathComponent("Sensitive", isDirectory: true)
            .appendingPathComponent("consent-record.v1.r00000000000000000001.json")
        try Data("{\"consentRevision\":1}".utf8).write(to: consentSentinel)
    }
}
