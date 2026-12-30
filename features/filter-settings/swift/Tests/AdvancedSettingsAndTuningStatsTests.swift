import FilterSettingsAdapters
import FilterSettingsComposition
import FilterSettingsDomain
import Foundation
import SharedContracts
import Testing

/// Behavioral and architecture tests for task 040a: v2 DecisionSettings bounds, Reset to defaults,
/// lossless v1->v2 migration, generation-scoped local Tuning Stats store, and pure advice engine
/// (`040a-bdd` B2, B3, B4, B5, A1).
/// @task-040a @REQ-AGENCY @REQ-EFFICIENCY @REQ-SENSITIVE-BY-DEFAULT @entry-filter-settings-20261230-01
@Suite("040a Advanced settings v2 migration and local Tuning Stats @task-040a")
struct AdvancedSettingsAndTuningStatsTests {
    /// @task-040a @REQ-AGENCY @REQ-EFFICIENCY @entry-filter-settings-20261230-01
    @Test("B2 & B3: All 7 bounds persist and ResetToDefaults restores R1 defaults @task-040a")
    func b2AndB3CustomValuesAndResetToDefaults() throws {
        let dir = try Self.makeTempDir("b2-b3")
        defer { try? FileManager.default.removeItem(at: dir) }

        let stores = FilterSettingsStoreComposition.makeStores { .available(dir) }
        let authority = stores.preferencesAuthority(catalog: .empty)

        let minCommit = authority.apply(
            .updateDecisionSettings(
                timeoutMs: 1000, lateDecisionAction: .dimWhenReady, windowItems: 0,
                lookaheadItems: 0, maxVisibleItems: 1, classificationCapPerMinute: 10,
                cacheEntries: 0, expectedRevision: 0
            ),
            role: .containingApp
        )
        guard case .committed(let rev1, let gen1, let wait1, let changed1) = minCommit else {
            Issue.record("Expected min-bounds commit, got \(minCommit)")
            return
        }
        #expect(rev1 == 1 && gen1 == 0 && changed1 && !DecisionWaitBounds.r1Default.isDefault(wait1))

        let maxCommit = authority.apply(
            .updateDecisionSettings(
                timeoutMs: 60000, lateDecisionAction: .dimWhenReady, windowItems: 20,
                lookaheadItems: 10, maxVisibleItems: 16, classificationCapPerMinute: 120,
                cacheEntries: 150, expectedRevision: 1
            ),
            role: .containingApp
        )
        guard case .committed(let rev2, _, let wait2, let changed2) = maxCommit else {
            Issue.record("Expected max-bounds commit, got \(maxCommit)")
            return
        }
        #expect(rev2 == 2 && changed2 && wait2.cacheEntries == 150)

        let reset = authority.apply(.resetToDefaults(expectedRevision: 2), role: .containingApp)
        guard case .committed(let rev3, let gen3, let wait3, let changed3) = reset else {
            Issue.record("Expected ResetToDefaults commit, got \(reset)")
            return
        }
        #expect(rev3 == 3 && gen3 == 0 && changed3 && wait3 == DecisionWaitSettingsDTO.r1Default)
        #expect(DecisionWaitBounds.r1Default.isDefault(wait3))

        let noop = authority.apply(.resetToDefaults(expectedRevision: 3), role: .containingApp)
        guard case .committed(let rev4, _, _, let changed4) = noop else {
            Issue.record("Expected unchanged ResetToDefaults, got \(noop)")
            return
        }
        #expect(rev4 == 3 && !changed4)
    }

    /// @task-040a @REQ-EFFICIENCY @entry-filter-settings-20261230-01
    @Test("B4: Lossless v1->v2 migration preserves cacheEntries=150 and clamps lookahead @task-040a")
    func b4LosslessV1MigrationPreservesCacheAndClampsLookahead() throws {
        let dir = try Self.makeTempDir("b4-migration")
        defer { try? FileManager.default.removeItem(at: dir) }

        let sensitiveDir = dir.appendingPathComponent("Sensitive", isDirectory: true)
        try FileManager.default.createDirectory(at: sensitiveDir, withIntermediateDirectories: true)

        let v1JSON =
            #"{"cacheEntries":150,"decisionSettingsRevision":4,"lookaheadItems":3,"#
            + #""schemaVersion":1,"timeoutMs":8000,"windowItems":2}"#
        let v1URL = sensitiveDir.appendingPathComponent("decision-settings.v1.r00000000000000000004.json")
        try Data(v1JSON.utf8).write(to: v1URL)

        let stores = FilterSettingsStoreComposition.makeStores { .available(dir) }
        let readResult = try stores.decisionSettings.read().get()
        guard case .present(let migrated) = readResult else {
            Issue.record("Expected present migrated record")
            return
        }
        #expect(migrated.schemaVersion == 2 && migrated.decisionSettingsRevision == 4)
        #expect(migrated.statsResetGeneration == 0)
        #expect(migrated.waitSettings.timeoutMs == 8000 && migrated.waitSettings.windowItems == 2)
        #expect(migrated.waitSettings.lookaheadItems == 2 && migrated.waitSettings.cacheEntries == 150)
        #expect(migrated.waitSettings.lateDecisionAction == .keepVisibleCacheOnly)
        #expect(migrated.waitSettings.maxVisibleItems == 16)
        #expect(migrated.waitSettings.classificationCapPerMinute == 60)

        // v1 without lookaheadItems applies v1LookaheadOr3 fallback clamped to windowItems
        let noLook2 =
            #"{"cacheEntries":2000,"decisionSettingsRevision":2,"schemaVersion":1,"#
            + #""timeoutMs":5000,"windowItems":2}"#
        let dec2 = try FilterSettingsRecordCodecs.decodeDecisionSettings(Array(noLook2.utf8))
        #expect(dec2.waitSettings.lookaheadItems == 2)
        let noLook10 =
            #"{"cacheEntries":2000,"decisionSettingsRevision":2,"schemaVersion":1,"#
            + #""timeoutMs":5000,"windowItems":10}"#
        let dec10 = try FilterSettingsRecordCodecs.decodeDecisionSettings(Array(noLook10.utf8))
        #expect(dec10.waitSettings.lookaheadItems == 3)
        let badLook =
            #"{"cacheEntries":2000,"decisionSettingsRevision":2,"lookaheadItems":"bad","#
            + #""schemaVersion":1,"timeoutMs":5000,"windowItems":10}"#
        #expect(throws: FilterSettingsStoreError.corrupt) {
            _ = try FilterSettingsRecordCodecs.decodeDecisionSettings(Array(badLook.utf8))
        }
        // Out-of-v1-bounds record (e.g., timeoutMs=1000) fails closed rather than decoding at g0
        let outOfV1Timeout =
            #"{"cacheEntries":2000,"decisionSettingsRevision":2,"lookaheadItems":3,"#
            + #""schemaVersion":1,"timeoutMs":1000,"windowItems":10}"#
        #expect(throws: FilterSettingsStoreError.corrupt) {
            _ = try FilterSettingsRecordCodecs.decodeDecisionSettings(Array(outOfV1Timeout.utf8))
        }
    }

    /// @task-040a @REQ-EFFICIENCY @entry-filter-settings-20261230-01
    @Test("B4: Unknown schemaVersion 3 fails closed to Paused(storageError) without wiping @task-040a")
    func b4UnknownSchemaV3FailsClosedWithoutWiping() throws {
        let v3Dir = try Self.makeTempDir("b4-v3-fail-closed")
        defer { try? FileManager.default.removeItem(at: v3Dir) }
        let v3Sensitive = v3Dir.appendingPathComponent("Sensitive", isDirectory: true)
        try FileManager.default.createDirectory(at: v3Sensitive, withIntermediateDirectories: true)
        let v3JSON =
            #"{"cacheEntries":2000,"classificationCapPerMinute":60,"decisionSettingsRevision":5,"#
            + #""lateDecisionAction":"keepVisibleCacheOnly","lookaheadItems":3,"maxVisibleItems":16,"#
            + #""schemaVersion":3,"statsResetGeneration":0,"timeoutMs":5000,"windowItems":10}"#
        let v3URL = v3Sensitive.appendingPathComponent("decision-settings.v1.r00000000000000000005.json")
        try Data(v3JSON.utf8).write(to: v3URL)

        let v3Stores = FilterSettingsStoreComposition.makeStores { .available(v3Dir) }
        #expect(v3Stores.decisionSettings.read() == .failure(.unsupportedSchemaVersion(3)))
        let alpha = try SiteId("alpha")
        let domain = try RegistrableDomain("alpha.example")
        let match = try SiteCatalogMatch(
            pattern: "https://alpha.example/*",
            registrableDomain: domain,
            canonicalDomain: domain
        )
        let catalog = try SiteCatalog(sites: [
            try SiteCatalogEntry(siteId: alpha, name: "Alpha", matches: [match], reads: ["Posts"])
        ])
        let authority = v3Stores.preferencesAuthority(catalog: catalog)
        let status = try authority.evaluateSiteStatus(
            consentStatus: .current,
            consentRevision: 1,
            modelReadiness: .ready
        )
        #expect(status.snapshot.sites.first?.status == .paused(.storageError))
        #expect(status.statsResetGeneration == nil)
        #expect(FileManager.default.fileExists(atPath: v3URL.path))
        #expect(try String(contentsOf: v3URL, encoding: .utf8) == v3JSON)
    }

    /// @task-040a @REQ-EFFICIENCY @entry-filter-settings-20261230-01
    @Test("B5: Empty stats, <=2 hints at >=20 decoded, and race-free generation reset @task-040a")
    func b5StatsSummaryHintsAndRaceFreeGenerationReset() throws {
        let dir = try Self.makeTempDir("b5-stats")
        defer { try? FileManager.default.removeItem(at: dir) }

        let stores = FilterSettingsStoreComposition.makeStores { .available(dir) }
        let authority = stores.preferencesAuthority(catalog: .empty)

        #expect(stores.inferenceStats.read(generation: 0) == .success(.absent))
        let emptySummary = TuningAdviceEngine.summarize(
            stats: .empty(resetGeneration: 0), settings: .r1Default
        )
        #expect(emptySummary.isEmpty && emptySummary.hints.isEmpty)
        #expect(emptySummary.estimatedP50Ms == nil && emptySummary.estimatedP95Ms == nil)

        let belowThreshold = try Self.makeSampleStats(decoded: 19)
        #expect(TuningAdviceEngine.evaluate(stats: belowThreshold, settings: .r1Default).isEmpty)

        let highPressure = try Self.makeSampleStats(decoded: 25)
        #expect(stores.inferenceStats.write(highPressure, role: .extensionHandler) == .success(highPressure))
        #expect(try stores.inferenceStats.read(generation: 0).get() == .present(highPressure))

        let summary = TuningAdviceEngine.summarize(stats: highPressure, settings: .r1Default)
        #expect(!summary.isEmpty && summary.decodedCount == 25 && summary.meanDecodeMs == 5400)
        #expect((summary.estimatedP95Ms ?? 0) > 5000 && summary.scrolledIntoViewPercent == 10)
        #expect(summary.hints == [.raiseTimeoutOrDimLate, .lowerOffScreenWindow])

        let sensitiveDir = dir.appendingPathComponent("Sensitive", isDirectory: true)
        let staleStage = sensitiveDir.appendingPathComponent(".inference-stats-g0.json.tmp.old")
        let curStage = sensitiveDir.appendingPathComponent(".inference-stats-g1.json.tmp.cur")
        try Data("{}".utf8).write(to: staleStage)
        try Data("{}".utf8).write(to: curStage)

        let resetOutcome = authority.apply(.resetTuningStats(expectedRevision: 0), role: .containingApp)
        guard case .committed(let nextRev, let nextGen, _, let changed) = resetOutcome else {
            Issue.record("Expected resetTuningStats commit, got \(resetOutcome)")
            return
        }
        #expect(nextRev == 1 && nextGen == 1 && changed)
        stores.inferenceStats.pruneOlderGenerations(below: nextGen)

        let g0URL = sensitiveDir.appendingPathComponent("inference-stats-g0.json")
        #expect(!FileManager.default.fileExists(atPath: g0URL.path))
        #expect(!FileManager.default.fileExists(atPath: staleStage.path))
        #expect(FileManager.default.fileExists(atPath: curStage.path))
        #expect(stores.inferenceStats.read(generation: nextGen) == .success(.absent))

        // Interleaved stale .appex flush writing g0 after reset to g1 never resurrects stats
        #expect(stores.inferenceStats.write(highPressure, role: .extensionHandler) == .success(highPressure))
        #expect(FileManager.default.fileExists(atPath: g0URL.path))
        #expect(stores.inferenceStats.read(generation: nextGen) == .success(.absent))
    }

    /// @task-040a @REQ-EFFICIENCY @entry-filter-settings-20261230-01
    @Test("B5: Max-safe counters never overflow advice engine; invalid counts rejected @task-040a")
    func b5MaxSafeCountersNeverOverflow() throws {
        let maxed = try Self.makeUniformStats(counter: EffectiveStateRevision.maxSafeRevision)
        let summary = TuningAdviceEngine.summarize(stats: maxed, settings: .r1Default)
        #expect(!summary.isEmpty && summary.cacheHitRatePercent == 50 && summary.hints.count <= 2)

        #expect(throws: FilterSettingsStoreError.corrupt) {
            _ = try Self.makeUniformStats(counter: Int64.max)
        }
        #expect(throws: FilterSettingsStoreError.corrupt) {
            _ = try Self.makeUniformStats(counter: 0, cacheCurrent: 10_001)
        }
        #expect(throws: FilterSettingsStoreError.corrupt) {
            _ = try Self.makeUniformStats(counter: 0, cacheCapacity: 2_147_483_648)
        }
    }

    /// @task-040a @REQ-SENSITIVE-BY-DEFAULT @entry-filter-settings-20261230-01
    @Test("A1: Stats stay in Sensitive/, exclude backup, no timestamps, non-printable @task-040a")
    func a1StatsPrivacyAndNonPrintableGuard() throws {
        let dir = try Self.makeTempDir("a1-privacy")
        defer { try? FileManager.default.removeItem(at: dir) }

        let store = InferenceStatsFileStore(containerURL: dir)
        let stats = InferenceRuntimeStats.empty(resetGeneration: 0, cacheCapacityEntries: 2000)
        #expect(store.write(stats, role: .extensionHandler) == .success(stats))

        #expect(!(stats is any CustomStringConvertible))
        #expect(!(stats is any CustomDebugStringConvertible))
        #expect(try FileManager.default.contentsOfDirectory(atPath: dir.path) == ["Sensitive"])

        let fileURL =
            dir
            .appendingPathComponent("Sensitive", isDirectory: true)
            .appendingPathComponent("inference-stats-g0.json")
        let values = try fileURL.resourceValues(forKeys: [.isExcludedFromBackupKey])
        #expect(values.isExcludedFromBackup == true)

        let encoded = try #require(String(bytes: InferenceStatsCodecs.encode(stats), encoding: .utf8))
        #expect(!encoded.contains("updatedAt"))
        #expect(!encoded.contains("timestamp"))
        #expect(!encoded.contains("Epoch"))

        let withTimestamp = encoded.replacingOccurrences(
            of: "\"schemaVersion\":1",
            with: "\"schemaVersion\":1,\"updatedAtEpochSeconds\":1767081600"
        )
        #expect(throws: FilterSettingsStoreError.corrupt) {
            _ = try InferenceStatsCodecs.decode(Array(withTimestamp.utf8))
        }
    }
}

extension AdvancedSettingsAndTuningStatsTests {
    private static func makeTempDir(_ suffix: String) throws -> URL {
        let dir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-040a-\(suffix)-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir
    }

    private static func makeUniformStats(
        counter: Int64,
        cacheCurrent: Int = 2000,
        cacheCapacity: Int = 2000
    ) throws -> InferenceRuntimeStats {
        try InferenceRuntimeStats(
            resetGeneration: 0,
            latencyBuckets: Array(repeating: counter, count: 8),
            decodedCount: counter, totalDecodeMs: counter, onTimeCount: counter,
            lateDimmedCount: counter, lateCacheOnlyCount: counter, expiredBeforeStartCount: counter,
            cacheHits: counter, cacheMisses: counter, cacheEvictions: counter,
            cacheCurrentEntries: cacheCurrent, cacheCapacityEntries: cacheCapacity,
            prefetchedOffScreenCount: counter, prefetchedEnteredViewportCount: counter,
            visibleWaitedForDecodeCount: counter, governorStepDownCount: counter,
            capPerMinuteDeferCount: counter, memoryCacheDropCount: counter,
            thermalOrLowPowerPauseCount: counter
        )
    }

    private static func makeSampleStats(decoded: Int64) throws -> InferenceRuntimeStats {
        let isHigh = decoded >= 20
        return try InferenceRuntimeStats(
            resetGeneration: 0,
            latencyBuckets: isHigh ? [0, 2, 4, 4, 4, 6, 4, 1] : [0, 0, 0, 0, 0, 10, 9, 0],
            decodedCount: decoded,
            totalDecodeMs: isHigh ? 135_000 : 133_000,
            onTimeCount: isHigh ? 14 : 0,
            lateDimmedCount: isHigh ? 3 : 0,
            lateCacheOnlyCount: isHigh ? 8 : 19,
            expiredBeforeStartCount: isHigh ? 2 : 4,
            cacheHits: isHigh ? 10 : 2,
            cacheMisses: isHigh ? 25 : 19,
            cacheEvictions: 30,
            cacheCurrentEntries: isHigh ? 400 : 100,
            cacheCapacityEntries: 2000,
            prefetchedOffScreenCount: 20,
            prefetchedEnteredViewportCount: isHigh ? 2 : 1,
            visibleWaitedForDecodeCount: isHigh ? 12 : 15,
            governorStepDownCount: isHigh ? 4 : 5,
            capPerMinuteDeferCount: isHigh ? 6 : 10,
            memoryCacheDropCount: isHigh ? 2 : 3,
            thermalOrLowPowerPauseCount: isHigh ? 1 : 2
        )
    }
}
