import FilterSettingsDomain
import Foundation
import SharedContracts
import os

/// Coalesced flush policy matching `perf/budgets.yaml` `decision_wait.stats_flush` (`ADR-0097`).
public struct InferenceStatsFlushPolicy: Equatable, Sendable {
    public let minIntervalSeconds: Double
    public let minEvents: Int

    public init(minIntervalSeconds: Double = 30.0, minEvents: Int = 50) {
        self.minIntervalSeconds = max(0.0, minIntervalSeconds)
        self.minEvents = max(1, minEvents)
    }

    public static let r1Default = InferenceStatsFlushPolicy(minIntervalSeconds: 30.0, minEvents: 50)
}

/// Timeliness outcome observed directly by `SafariWebExtensionHandler` for one decoded item (`ADR-0097`).
public enum DecodedTimelinessOutcome: Equatable, Sendable {
    case onTime
    case lateDimmed
    case lateCacheOnly
}

/// Single-writer process-wide tuning stats accumulator inside `SafariWebExtensionHandler` (`ADR-0097`, `072a-bdd` B5).
///
/// Guarantees:
/// - Zero timers and zero extra per-request filesystem reads (`statsResetGeneration` comes directly
///   from `DecisionSettingsRecord` already read on each request).
/// - Loads persisted `Sensitive/inference-stats-g<N>.json` at most once per `.appex` PID (lazily
///   before the PID's first flush) so totals survive `.appex` recycling.
/// - Generation adoption (`N -> N+1`) zeroes in-memory counters with zero filesystem ops; older
///   `g<M>` files are pruned only on the next coalesced flush.
/// - Lock-time `257` (`.locked`) and `ENOSPC` (`.noSpace`) errors are silently ignored without
///   failing inference or triggering `Paused(locked)`.
public final class InferenceRuntimeStatsAccumulator: Sendable {
    private struct AccumulatorState: Sendable {
        var resetGeneration: Int64
        var hasObservedGeneration: Bool
        var hasLoadedPersistedForPID: Bool = false
        var persistedBaselineReadCount: Int = 0
        var writeCount: Int = 0
        var pruneCount: Int = 0
        var pendingEventsSinceFlush: Int = 0
        var mutationSequence: UInt64 = 0
        var isDirty: Bool = false
        var firstDirtyMonotonicSeconds: Double?
        var lastFlushMonotonicSeconds: Double?
        var latencyBuckets: [Int64] = Array(repeating: 0, count: InferenceRuntimeStats.latencyBucketCount)
        var decodedCount: Int64 = 0
        var totalDecodeMs: Int64 = 0
        var onTimeCount: Int64 = 0
        var lateDimmedCount: Int64 = 0
        var lateCacheOnlyCount: Int64 = 0
        var expiredBeforeStartCount: Int64 = 0
        var cacheHits: Int64 = 0
        var cacheMisses: Int64 = 0
        var cacheEvictions: Int64 = 0
        var cacheCurrentEntries: Int = 0
        var cacheCapacityEntries: Int = DecisionWaitBounds.r1Default.cacheEntriesDefault
        var prefetchedOffScreenCount: Int64 = 0
        var prefetchedEnteredViewportCount: Int64 = 0
        var visibleWaitedForDecodeCount: Int64 = 0
        var governorStepDownCount: Int64 = 0
        var capPerMinuteDeferCount: Int64 = 0
        var memoryCacheDropCount: Int64 = 0
        var thermalOrLowPowerPauseCount: Int64 = 0

        mutating func markDirty(events: Int, now: Double) {
            pendingEventsSinceFlush += max(0, events)
            mutationSequence &+= 1
            if !isDirty {
                isDirty = true
                if firstDirtyMonotonicSeconds == nil {
                    firstDirtyMonotonicSeconds = now
                }
            }
        }

        mutating func resetCounters(to generation: Int64) {
            resetGeneration = generation
            hasObservedGeneration = true
            latencyBuckets = Array(repeating: 0, count: InferenceRuntimeStats.latencyBucketCount)
            decodedCount = 0
            totalDecodeMs = 0
            onTimeCount = 0
            lateDimmedCount = 0
            lateCacheOnlyCount = 0
            expiredBeforeStartCount = 0
            cacheHits = 0
            cacheMisses = 0
            cacheEvictions = 0
            prefetchedOffScreenCount = 0
            prefetchedEnteredViewportCount = 0
            visibleWaitedForDecodeCount = 0
            governorStepDownCount = 0
            capPerMinuteDeferCount = 0
            memoryCacheDropCount = 0
            thermalOrLowPowerPauseCount = 0
            pendingEventsSinceFlush = 0
            mutationSequence &+= 1
            isDirty = false
            firstDirtyMonotonicSeconds = nil
            // Adopting a brand-new reset generation requires zero filesystem reads (`072a-bdd` B5).
            hasLoadedPersistedForPID = true
        }

        mutating func mergePersisted(_ persisted: InferenceRuntimeStats) {
            guard persisted.resetGeneration == resetGeneration else { return }
            for idx in 0..<InferenceRuntimeStats.latencyBucketCount {
                latencyBuckets[idx] = clampAdd(latencyBuckets[idx], persisted.latencyBuckets[idx])
            }
            decodedCount = clampAdd(decodedCount, persisted.decodedCount)
            totalDecodeMs = clampAdd(totalDecodeMs, persisted.totalDecodeMs)
            onTimeCount = clampAdd(onTimeCount, persisted.onTimeCount)
            lateDimmedCount = clampAdd(lateDimmedCount, persisted.lateDimmedCount)
            lateCacheOnlyCount = clampAdd(lateCacheOnlyCount, persisted.lateCacheOnlyCount)
            expiredBeforeStartCount = clampAdd(expiredBeforeStartCount, persisted.expiredBeforeStartCount)
            cacheHits = clampAdd(cacheHits, persisted.cacheHits)
            cacheMisses = clampAdd(cacheMisses, persisted.cacheMisses)
            cacheEvictions = clampAdd(cacheEvictions, persisted.cacheEvictions)
            prefetchedOffScreenCount = clampAdd(prefetchedOffScreenCount, persisted.prefetchedOffScreenCount)
            prefetchedEnteredViewportCount = clampAdd(
                prefetchedEnteredViewportCount, persisted.prefetchedEnteredViewportCount
            )
            visibleWaitedForDecodeCount = clampAdd(
                visibleWaitedForDecodeCount, persisted.visibleWaitedForDecodeCount
            )
            governorStepDownCount = clampAdd(governorStepDownCount, persisted.governorStepDownCount)
            capPerMinuteDeferCount = clampAdd(capPerMinuteDeferCount, persisted.capPerMinuteDeferCount)
            memoryCacheDropCount = clampAdd(memoryCacheDropCount, persisted.memoryCacheDropCount)
            thermalOrLowPowerPauseCount = clampAdd(
                thermalOrLowPowerPauseCount, persisted.thermalOrLowPowerPauseCount
            )
        }

        func toSnapshot() -> InferenceRuntimeStats {
            let maxCache = DecisionWaitBounds.r1Default.cacheEntriesMax
            let safeCap = min(max(0, cacheCapacityEntries), maxCache)
            let safeCur = min(max(0, cacheCurrentEntries), maxCache)
            if let built = try? InferenceRuntimeStats(
                schemaVersion: FilterSettingsStoreSchema.inferenceStatsSchemaVersion,
                resetGeneration: resetGeneration,
                latencyBuckets: latencyBuckets,
                decodedCount: decodedCount,
                totalDecodeMs: totalDecodeMs,
                onTimeCount: onTimeCount,
                lateDimmedCount: lateDimmedCount,
                lateCacheOnlyCount: lateCacheOnlyCount,
                expiredBeforeStartCount: expiredBeforeStartCount,
                cacheHits: cacheHits,
                cacheMisses: cacheMisses,
                cacheEvictions: cacheEvictions,
                cacheCurrentEntries: safeCur,
                cacheCapacityEntries: safeCap,
                prefetchedOffScreenCount: prefetchedOffScreenCount,
                prefetchedEnteredViewportCount: prefetchedEnteredViewportCount,
                visibleWaitedForDecodeCount: visibleWaitedForDecodeCount,
                governorStepDownCount: governorStepDownCount,
                capPerMinuteDeferCount: capPerMinuteDeferCount,
                memoryCacheDropCount: memoryCacheDropCount,
                thermalOrLowPowerPauseCount: thermalOrLowPowerPauseCount
            ) {
                return built
            }
            return InferenceRuntimeStats.empty(
                resetGeneration: resetGeneration, cacheCapacityEntries: safeCap)
        }

        private func clampAdd(_ lhs: Int64, _ rhs: Int64) -> Int64 {
            let maxSafe = EffectiveStateRevision.maxSafeRevision
            let sum = lhs.addingReportingOverflow(rhs)
            if sum.overflow || sum.partialValue > maxSafe {
                return maxSafe
            }
            return max(0, sum.partialValue)
        }
    }

    private let store: InferenceStatsFileStore
    private let policy: InferenceStatsFlushPolicy
    private let monotonicSecondsProvider: @Sendable () -> Double
    private let stateLock: OSAllocatedUnfairLock<AccumulatorState>
    private let flushLock = OSAllocatedUnfairLock(initialState: Void())

    public init(
        store: InferenceStatsFileStore,
        initialGeneration: Int64? = nil,
        policy: InferenceStatsFlushPolicy = .r1Default,
        monotonicSecondsProvider: @escaping @Sendable () -> Double = {
            Double(DispatchTime.now().uptimeNanoseconds) / 1_000_000_000.0
        }
    ) {
        self.store = store
        self.policy = policy
        self.monotonicSecondsProvider = monotonicSecondsProvider
        self.stateLock = OSAllocatedUnfairLock(
            initialState: AccumulatorState(
                resetGeneration: max(0, initialGeneration ?? 0),
                hasObservedGeneration: initialGeneration != nil
            )
        )
    }

    /// Synchronizes `statsResetGeneration` from `DecisionSettingsRecord` with zero filesystem ops (`B5`).
    /// Initial generation discovery on a fresh PID preserves persisted totals for that generation; only a
    /// subsequent increase resets in-memory counters without re-reading disk.
    public func syncGeneration(_ generation: Int64?) {
        guard let generation, generation >= 0 else { return }
        stateLock.withLock { state in
            if !state.hasObservedGeneration {
                state.resetGeneration = generation
                state.hasObservedGeneration = true
            } else if generation > state.resetGeneration {
                state.resetCounters(to: generation)
            }
        }
    }

    /// Updates cache occupancy and capacity gauges without forcing a flush.
    public func updateCacheGauges(currentEntries: Int, capacityEntries: Int) {
        stateLock.withLock { state in
            state.cacheCurrentEntries = max(0, currentEntries)
            state.cacheCapacityEntries = max(0, capacityEntries)
        }
    }

    /// Records one completed decode with its duration and timeliness outcome (`ADR-0097`).
    public func recordDecode(
        durationMs: Int,
        timeliness: DecodedTimelinessOutcome,
        isVisible: Bool
    ) {
        let now = monotonicSecondsProvider()
        let clampedMs = max(0, durationMs)
        let bucket = InferenceRuntimeStats.latencyBucketIndex(forDurationMs: clampedMs)
        stateLock.withLock { state in
            state.decodedCount += 1
            state.totalDecodeMs += Int64(clampedMs)
            state.latencyBuckets[bucket] += 1
            switch timeliness {
            case .onTime:
                state.onTimeCount += 1
            case .lateDimmed:
                state.lateDimmedCount += 1
            case .lateCacheOnly:
                state.lateCacheOnlyCount += 1
            }
            if isVisible {
                state.visibleWaitedForDecodeCount += 1
            } else {
                state.prefetchedOffScreenCount += 1
            }
            state.markDirty(events: 1, now: now)
        }
    }

    /// Records an expired-before-start or predictive admission drop.
    public func recordExpiredBeforeStart() {
        let now = monotonicSecondsProvider()
        stateLock.withLock { state in
            state.expiredBeforeStartCount += 1
            state.markDirty(events: 1, now: now)
        }
    }

    /// Records a cache hit, miss, or eviction delta.
    public func recordCacheActivity(hits: Int64 = 0, misses: Int64 = 0, evictions: Int64 = 0) {
        guard hits > 0 || misses > 0 || evictions > 0 else { return }
        let now = monotonicSecondsProvider()
        stateLock.withLock { state in
            state.cacheHits += max(0, hits)
            state.cacheMisses += max(0, misses)
            state.cacheEvictions += max(0, evictions)
            state.markDirty(events: Int(max(0, hits) + max(0, misses)), now: now)
        }
    }

    /// Consumes piggybacked `prefetchedEnteredViewportDelta` ONLY when the request revision is current
    /// and (when supplied) the accumulator is still on the exact snapshot `expectedGeneration` (`ADR-0097`).
    public func recordPrefetchedEnteredViewport(
        delta: Int,
        isCurrentRevision: Bool,
        expectedGeneration: Int64? = nil
    ) {
        guard isCurrentRevision, delta > 0 else { return }
        let now = monotonicSecondsProvider()
        stateLock.withLock { state in
            if let expectedGeneration {
                guard state.hasObservedGeneration && state.resetGeneration == expectedGeneration else {
                    return
                }
            }
            state.prefetchedEnteredViewportCount += Int64(delta)
            state.markDirty(events: delta, now: now)
        }
    }

    /// Current in-memory snapshot (for diagnostics and deterministic tests).
    public func currentSnapshot() -> InferenceRuntimeStats {
        stateLock.withLock { $0.toSnapshot() }
    }

    /// Diagnostic counters verifying lazy single-load and zero-FS generation adoption in unit tests.
    public var diagnostics: InferenceStatsAccumulatorDiagnostics {
        stateLock.withLock {
            InferenceStatsAccumulatorDiagnostics(
                persistedReads: $0.persistedBaselineReadCount,
                writes: $0.writeCount,
                prunes: $0.pruneCount
            )
        }
    }
}

/// Diagnostic counters for `InferenceRuntimeStatsAccumulator` unit verification.
public struct InferenceStatsAccumulatorDiagnostics: Equatable, Sendable {
    public let persistedReads: Int
    public let writes: Int
    public let prunes: Int
}

extension InferenceRuntimeStatsAccumulator {
    /// Records a per-minute uncached-post cap deferral (`UndecidedReason.capReached`).
    public func recordCapReached() {
        let now = monotonicSecondsProvider()
        stateLock.withLock { state in
            state.capPerMinuteDeferCount += 1
            state.markDirty(events: 1, now: now)
        }
    }

    /// Records a local `.appex` memory-pressure cache drop or `ModelUnavailable(memory)` event.
    public func recordMemoryCacheDrop() {
        let now = monotonicSecondsProvider()
        stateLock.withLock { state in
            state.memoryCacheDropCount += 1
            state.markDirty(events: 1, now: now)
        }
    }

    /// Records a thermal or Low Power Mode pause event.
    public func recordThermalOrLowPowerPause() {
        let now = monotonicSecondsProvider()
        stateLock.withLock { state in
            state.thermalOrLowPowerPauseCount += 1
            state.markDirty(events: 1, now: now)
        }
    }

    /// Records a runtime governor step-down event.
    public func recordGovernorStepDown() {
        let now = monotonicSecondsProvider()
        stateLock.withLock { state in
            state.governorStepDownCount += 1
            state.markDirty(events: 1, now: now)
        }
    }
    /// Piggybacked request-boundary coalesced flush (`>= 30 s` or `>= 50` events). Never throws or fails inference.
    @discardableResult
    public func flushIfDue() -> Bool {
        let now = monotonicSecondsProvider()
        let due = stateLock.withLock { state -> Bool in
            Self.isFlushEligible(state: state, nowSeconds: now, isCoalesced: true, policy: policy)
        }
        guard due else { return false }
        return performBestEffortFlush(nowSeconds: now, isCoalesced: true)
    }

    /// Boundary flush for memory pressure, iOS/iPadOS model unload, or `.appex` `SIGTERM`.
    @discardableResult
    public func flushNowIfDirty() -> Bool {
        let now = monotonicSecondsProvider()
        let due = stateLock.withLock { state -> Bool in
            Self.isFlushEligible(state: state, nowSeconds: now, isCoalesced: false, policy: policy)
        }
        guard due else { return false }
        return performBestEffortFlush(nowSeconds: now, isCoalesced: false)
    }

    private static func isFlushEligible(
        state: AccumulatorState,
        nowSeconds: Double,
        isCoalesced: Bool,
        policy: InferenceStatsFlushPolicy
    ) -> Bool {
        guard state.hasObservedGeneration, state.isDirty else { return false }
        guard isCoalesced else { return true }
        if state.pendingEventsSinceFlush >= policy.minEvents {
            return true
        }
        if let anchor = state.lastFlushMonotonicSeconds ?? state.firstDirtyMonotonicSeconds {
            return (nowSeconds - anchor) >= policy.minIntervalSeconds
        }
        return false
    }

    private func loadPersistedBaselineIfNeeded(targetGen: Int64) -> Bool {
        let readResult = store.read(generation: targetGen)
        let baselineReady: Bool = stateLock.withLock { state in
            state.persistedBaselineReadCount += 1
            switch readResult {
            case .success(.present(let persisted)):
                if state.resetGeneration == targetGen {
                    state.mergePersisted(persisted)
                    state.hasLoadedPersistedForPID = true
                }
                return true
            case .success(.absent), .failure(.corrupt), .failure(.unsupportedSchemaVersion):
                if state.resetGeneration == targetGen {
                    state.hasLoadedPersistedForPID = true
                }
                return true
            case .failure:
                // Incomplete reads (locked, noSpace, ioFailure, containerUnavailable) must not overwrite
                // persisted totals; keep counters dirty and retry on the next flush boundary (`B5`).
                return false
            }
        }
        return baselineReady
    }

    private struct FlushPrecheck {
        let eligible: Bool
        let targetGen: Int64
        let needsBaselineLoad: Bool
    }

    private func performBestEffortFlush(nowSeconds: Double, isCoalesced: Bool) -> Bool {
        flushLock.withLock {
            let precheck = stateLock.withLock { state -> FlushPrecheck in
                FlushPrecheck(
                    eligible: Self.isFlushEligible(
                        state: state, nowSeconds: nowSeconds, isCoalesced: isCoalesced, policy: policy),
                    targetGen: state.resetGeneration,
                    needsBaselineLoad: !state.hasLoadedPersistedForPID
                )
            }
            guard precheck.eligible else { return false }
            if precheck.needsBaselineLoad && !loadPersistedBaselineIfNeeded(targetGen: precheck.targetGen) {
                return false
            }

            let captured = stateLock.withLock { state in
                (
                    snapshot: state.toSnapshot(),
                    seq: state.mutationSequence,
                    events: state.pendingEventsSinceFlush
                )
            }
            guard case .success = store.write(captured.snapshot, role: .extensionHandler) else {
                return false
            }
            if captured.snapshot.resetGeneration > 0 {
                store.pruneOlderGenerations(below: captured.snapshot.resetGeneration)
            }
            stateLock.withLock { state in
                state.writeCount += 1
                if captured.snapshot.resetGeneration > 0 {
                    state.pruneCount += 1
                }
                state.lastFlushMonotonicSeconds = nowSeconds
                if state.resetGeneration == captured.snapshot.resetGeneration {
                    state.pendingEventsSinceFlush = max(0, state.pendingEventsSinceFlush - captured.events)
                    if state.mutationSequence == captured.seq {
                        state.isDirty = false
                        state.firstDirtyMonotonicSeconds = nil
                    } else {
                        state.firstDirtyMonotonicSeconds = nowSeconds
                    }
                }
            }
            return true
        }
    }
}
