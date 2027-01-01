import FilterSettingsAdapters
import FilterSettingsDomain
import Foundation
import Testing
import os

@Suite("InferenceRuntimeStatsAccumulator @task-072a @entry-filter-settings-20270101-01")
struct InferenceStatsAccumulatorTests {
    private func makeTempDir(_ label: String) throws -> URL {
        let dir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-072a-stats-\(label)-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir
    }

    @Test("B5 coalesced flush and single-load per PID survive recycling @task-072a")
    func coalescedFlushAndSingleLoadSurviveRecycling() throws {
        let dir = try makeTempDir("b5-recycle")
        defer { try? FileManager.default.removeItem(at: dir) }

        let store = InferenceStatsFileStore(containerURL: dir)
        let policy = InferenceStatsFlushPolicy(minIntervalSeconds: 30.0, minEvents: 3)
        let clockSec = OSAllocatedUnfairLock<Double>(initialState: 1.0)

        let pid1 = InferenceRuntimeStatsAccumulator(
            store: store,
            initialGeneration: 0,
            policy: policy,
            monotonicSecondsProvider: { clockSec.withLock { $0 } }
        )
        pid1.recordDecode(durationMs: 250, timeliness: .onTime, isVisible: true)
        pid1.recordCacheActivity(hits: 1)
        #expect(!pid1.flushIfDue())
        #expect(store.read(generation: 0) == .success(.absent))
        #expect(pid1.diagnostics.persistedReads == 0)

        pid1.recordDecode(durationMs: 600, timeliness: .lateCacheOnly, isVisible: true)
        #expect(pid1.flushIfDue())
        #expect(pid1.diagnostics.persistedReads == 1)
        #expect(pid1.diagnostics.writes == 1)

        clockSec.withLock { $0 = 40.0 }
        let pid2 = InferenceRuntimeStatsAccumulator(
            store: store,
            initialGeneration: 0,
            policy: policy,
            monotonicSecondsProvider: { clockSec.withLock { $0 } }
        )
        pid2.recordDecode(durationMs: 800, timeliness: .lateDimmed, isVisible: true)
        pid2.recordPrefetchedEnteredViewport(delta: 4, isCurrentRevision: true)
        pid2.recordPrefetchedEnteredViewport(delta: 99, isCurrentRevision: false)
        #expect(pid2.flushNowIfDirty())
        #expect(pid2.diagnostics.persistedReads == 1)

        guard case .success(.present(let gen0AfterPid2)) = store.read(generation: 0) else {
            Issue.record("Expected merged g0 stats after PID 2 flush")
            return
        }
        #expect(gen0AfterPid2.decodedCount == 3)
        #expect(gen0AfterPid2.onTimeCount == 1)
        #expect(gen0AfterPid2.lateCacheOnlyCount == 1)
        #expect(gen0AfterPid2.lateDimmedCount == 1)
        #expect(gen0AfterPid2.prefetchedEnteredViewportCount == 4)
        #expect(gen0AfterPid2.cacheHits == 1)
    }

    @Test("B5 generation adoption does zero FS ops, prunes on flush, and tolerates lock errors @task-072a")
    func generationAdoptionPrunesOnFlushAndToleratesLockErrors() throws {
        let dir = try makeTempDir("b5-gen")
        defer { try? FileManager.default.removeItem(at: dir) }

        let store = InferenceStatsFileStore(containerURL: dir)
        let sensitiveDir = dir.appendingPathComponent(
            FilterSettingsStoreSchema.subdirectoryName, isDirectory: true
        )
        let policy = InferenceStatsFlushPolicy(minIntervalSeconds: 30.0, minEvents: 1)
        let acc = InferenceRuntimeStatsAccumulator(store: store, initialGeneration: 0, policy: policy)
        acc.recordDecode(durationMs: 250, timeliness: .onTime, isVisible: true)
        #expect(acc.flushNowIfDirty())

        let g0File = sensitiveDir.appendingPathComponent(
            FilterSettingsStoreSchema.inferenceStatsFileName(generation: 0)
        )
        #expect(FileManager.default.fileExists(atPath: g0File.path))
        let diagBeforeAdopt = acc.diagnostics

        acc.syncGeneration(1)
        #expect(acc.currentSnapshot().resetGeneration == 1)
        #expect(acc.diagnostics == diagBeforeAdopt)
        #expect(FileManager.default.fileExists(atPath: g0File.path))
        #expect(store.read(generation: 1) == .success(.absent))

        acc.recordDecode(durationMs: 180, timeliness: .onTime, isVisible: true)
        acc.recordExpiredBeforeStart()
        #expect(acc.flushNowIfDirty())
        #expect(acc.diagnostics.persistedReads == diagBeforeAdopt.persistedReads)

        guard case .success(.present(let gen1)) = store.read(generation: 1) else {
            Issue.record("Expected g1 stats after flush")
            return
        }
        #expect(gen1.decodedCount == 1)
        #expect(gen1.onTimeCount == 1)
        #expect(gen1.expiredBeforeStartCount == 1)
        #expect(gen1.cacheHits == 0)
        #expect(!FileManager.default.fileExists(atPath: g0File.path))

        let lockedStore = InferenceStatsFileStore { .unavailable(reason: "locked_257") }
        let lockedAcc = InferenceRuntimeStatsAccumulator(
            store: lockedStore, initialGeneration: 0, policy: policy)
        lockedAcc.recordDecode(durationMs: 200, timeliness: .onTime, isVisible: true)
        #expect(!lockedAcc.flushNowIfDirty())
        #expect(lockedAcc.currentSnapshot().decodedCount == 1)
    }

    @Test(
        "B5 restarted PID skips pre-discovery flushes, preserves non-zero gen, and flushes after 30s @task-072a"
    )
    func restartedPidPreservesNonZeroGenerationAndFlushesAfterInterval() throws {
        let dir = try makeTempDir("b5-restart-g2")
        defer { try? FileManager.default.removeItem(at: dir) }

        let store = InferenceStatsFileStore(containerURL: dir)
        let policy = InferenceStatsFlushPolicy(minIntervalSeconds: 30.0, minEvents: 50)
        let clockSec = OSAllocatedUnfairLock<Double>(initialState: 100.0)

        let pid1 = InferenceRuntimeStatsAccumulator(
            store: store,
            initialGeneration: 2,
            policy: policy,
            monotonicSecondsProvider: { clockSec.withLock { $0 } }
        )
        pid1.recordDecode(durationMs: 200, timeliness: .onTime, isVisible: true)
        #expect(!pid1.flushIfDue())
        clockSec.withLock { $0 = 131.0 }
        #expect(pid1.flushIfDue())

        // Fresh PID with unknown initialGeneration refuses to persist to g0 before syncGeneration!
        let pid2 = InferenceRuntimeStatsAccumulator(
            store: store,
            policy: policy,
            monotonicSecondsProvider: { clockSec.withLock { $0 } }
        )
        pid2.recordMemoryCacheDrop()
        #expect(!pid2.flushNowIfDirty())
        #expect(store.read(generation: 0) == .success(.absent))

        pid2.syncGeneration(2)
        // Stale snapshot generation (1 != 2) must be dropped atomically even when isCurrentRevision == true.
        pid2.recordPrefetchedEnteredViewport(delta: 11, isCurrentRevision: true, expectedGeneration: 1)
        pid2.recordPrefetchedEnteredViewport(delta: 3, isCurrentRevision: true, expectedGeneration: 2)
        pid2.recordDecode(durationMs: 220, timeliness: .onTime, isVisible: true)
        #expect(pid2.flushNowIfDirty())

        guard case .success(.present(let merged)) = store.read(generation: 2) else {
            Issue.record("Expected preserved g2 totals across PID restart")
            return
        }
        #expect(merged.decodedCount == 2)
        #expect(merged.memoryCacheDropCount == 1)
        #expect(merged.prefetchedEnteredViewportCount == 3)
    }
}
