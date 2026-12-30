import SharedContracts

/// Pure localized hint identifiers returned by `TuningAdviceEngine` (`ADR-0097`, `040a`, `B5`).
public enum TuningAdviceHint: String, Equatable, Hashable, Sendable, CaseIterable {
    case raiseTimeoutOrDimLate
    case lowerOffScreenWindow
    case increaseLookahead
    case increaseCacheSize
    case raisePerMinuteCap
    case reduceLoadForThrottles
}

/// Pure UI-ready projection of `InferenceRuntimeStats` (`PURE-01`, `040a`).
public struct TuningStatsSummary: Equatable, Hashable, Sendable {
    public let isEmpty: Bool
    public let decodedCount: Int64
    public let estimatedP50Ms: Int?
    public let estimatedP95Ms: Int?
    public let meanDecodeMs: Int?
    public let onTimeCount: Int64
    public let lateDimmedCount: Int64
    public let lateCacheOnlyCount: Int64
    public let expiredBeforeStartCount: Int64
    public let cacheHitRatePercent: Int?
    public let cacheCurrentEntries: Int
    public let cacheCapacityEntries: Int
    public let cacheEvictions: Int64
    public let prefetchedOffScreenCount: Int64
    public let scrolledIntoViewPercent: Int?
    public let visibleWaitedForDecodeCount: Int64
    public let governorStepDownCount: Int64
    public let capPerMinuteDeferCount: Int64
    public let memoryCacheDropCount: Int64
    public let thermalOrLowPowerPauseCount: Int64
    public let hints: [TuningAdviceHint]
}

/// Pure percentile estimator and bounded tuning advice engine (`ADR-0097`, `040a`, `B5`).
public enum TuningAdviceEngine: Sendable {
    public static let minimumDecodedForHints: Int64 = 20
    public static let maximumHints = 2

    /// Estimates a latency percentile in milliseconds from the fixed 8-bucket histogram using
    /// linear interpolation within the matching bucket.
    public static func estimatePercentileMs(
        buckets: [Int64],
        percentile: Double
    ) -> Int? {
        guard buckets.count == InferenceRuntimeStats.latencyBucketCount,
            percentile > 0.0,
            percentile <= 1.0
        else {
            return nil
        }
        guard buckets.allSatisfy({ $0 >= 0 }) else {
            return nil
        }
        let total = buckets.reduce(0.0) { $0 + Double($1) }
        guard total > 0 else {
            return nil
        }
        let targetRank = total * percentile
        var cumulative = 0.0
        for index in 0..<buckets.count {
            let bucketCount = Double(buckets[index])
            let nextCumulative = cumulative + bucketCount
            if nextCumulative >= targetRank && bucketCount > 0 {
                let lower = Double(InferenceRuntimeStats.latencyBucketLowerBoundsMs[index])
                let upper = Double(InferenceRuntimeStats.latencyBucketUpperBoundsMs[index])
                let fraction = min(1.0, max(0.0, (targetRank - cumulative) / bucketCount))
                return Int((lower + fraction * (upper - lower)).rounded())
            }
            cumulative = nextCumulative
        }
        return InferenceRuntimeStats.latencyBucketUpperBoundsMs.last
    }

    /// Evaluates deterministic tuning hints once `stats.decodedCount >= 20`, returning at most 2 hints.
    public static func evaluate(
        stats: InferenceRuntimeStats,
        settings: DecisionWaitSettingsDTO
    ) -> [TuningAdviceHint] {
        guard stats.decodedCount >= minimumDecodedForHints else {
            return []
        }
        var hints: [TuningAdviceHint] = []
        let p95 = estimatePercentileMs(buckets: stats.latencyBuckets, percentile: 0.95)
        if shouldSuggestTimeoutOrDimLate(stats: stats, settings: settings, p95: p95) {
            hints.append(.raiseTimeoutOrDimLate)
        }
        if shouldSuggestLowerWindow(stats: stats, settings: settings) {
            hints.append(.lowerOffScreenWindow)
        }
        if shouldSuggestReduceLoad(stats: stats, settings: settings) {
            hints.append(.reduceLoadForThrottles)
        }
        if shouldSuggestIncreaseCache(stats: stats, settings: settings) {
            hints.append(.increaseCacheSize)
        }
        if shouldSuggestRaiseCap(stats: stats, settings: settings) {
            hints.append(.raisePerMinuteCap)
        }
        if shouldSuggestIncreaseLookahead(stats: stats, settings: settings, p95: p95) {
            hints.append(.increaseLookahead)
        }
        return Array(hints.prefix(maximumHints))
    }

    /// Produces a pure display summary from `stats` and active `settings`.
    public static func summarize(
        stats: InferenceRuntimeStats,
        settings: DecisionWaitSettingsDTO
    ) -> TuningStatsSummary {
        let isEmpty = stats.decodedCount == 0
        let meanMs: Int? =
            stats.decodedCount > 0 ? Int(clamping: stats.totalDecodeMs / stats.decodedCount) : nil
        let cacheLookups = Double(stats.cacheHits) + Double(stats.cacheMisses)
        let cacheHitPct: Int? =
            cacheLookups > 0
            ? min(100, max(0, Int((Double(stats.cacheHits) * 100.0 / cacheLookups).rounded())))
            : nil
        let prefetchPct: Int? =
            stats.prefetchedOffScreenCount > 0
            ? min(
                100,
                max(
                    0,
                    Int(
                        min(
                            100.0,
                            (Double(stats.prefetchedEnteredViewportCount) * 100.0
                                / Double(stats.prefetchedOffScreenCount)).rounded()
                        )
                    )
                )
            )
            : nil
        return TuningStatsSummary(
            isEmpty: isEmpty,
            decodedCount: stats.decodedCount,
            estimatedP50Ms: isEmpty
                ? nil : estimatePercentileMs(buckets: stats.latencyBuckets, percentile: 0.50),
            estimatedP95Ms: isEmpty
                ? nil : estimatePercentileMs(buckets: stats.latencyBuckets, percentile: 0.95),
            meanDecodeMs: meanMs,
            onTimeCount: stats.onTimeCount,
            lateDimmedCount: stats.lateDimmedCount,
            lateCacheOnlyCount: stats.lateCacheOnlyCount,
            expiredBeforeStartCount: stats.expiredBeforeStartCount,
            cacheHitRatePercent: cacheHitPct,
            cacheCurrentEntries: stats.cacheCurrentEntries,
            cacheCapacityEntries: stats.cacheCapacityEntries,
            cacheEvictions: stats.cacheEvictions,
            prefetchedOffScreenCount: stats.prefetchedOffScreenCount,
            scrolledIntoViewPercent: prefetchPct,
            visibleWaitedForDecodeCount: stats.visibleWaitedForDecodeCount,
            governorStepDownCount: stats.governorStepDownCount,
            capPerMinuteDeferCount: stats.capPerMinuteDeferCount,
            memoryCacheDropCount: stats.memoryCacheDropCount,
            thermalOrLowPowerPauseCount: stats.thermalOrLowPowerPauseCount,
            hints: evaluate(stats: stats, settings: settings)
        )
    }

    private static func shouldSuggestTimeoutOrDimLate(
        stats: InferenceRuntimeStats,
        settings: DecisionWaitSettingsDTO,
        p95: Int?
    ) -> Bool {
        if let p95, p95 > settings.timeoutMs {
            return true
        }
        let outcomes =
            Double(stats.onTimeCount) + Double(stats.lateDimmedCount)
            + Double(stats.lateCacheOnlyCount) + Double(stats.expiredBeforeStartCount)
        guard outcomes > 0 else { return false }
        let missed =
            Double(stats.lateDimmedCount) + Double(stats.lateCacheOnlyCount)
            + Double(stats.expiredBeforeStartCount)
        return missed / outcomes >= 0.20
    }

    private static func shouldSuggestLowerWindow(
        stats: InferenceRuntimeStats,
        settings: DecisionWaitSettingsDTO
    ) -> Bool {
        guard settings.windowItems > 0, stats.prefetchedOffScreenCount >= 10 else {
            return false
        }
        let usedRatio =
            Double(stats.prefetchedEnteredViewportCount) / Double(stats.prefetchedOffScreenCount)
        return usedRatio < 0.25
    }

    private static func shouldSuggestReduceLoad(
        stats: InferenceRuntimeStats,
        settings: DecisionWaitSettingsDTO
    ) -> Bool {
        let throttles =
            Double(stats.governorStepDownCount) + Double(stats.memoryCacheDropCount)
            + Double(stats.thermalOrLowPowerPauseCount)
        return throttles >= 3.0 && (settings.windowItems > 0 || settings.maxVisibleItems > 4)
    }

    private static func shouldSuggestIncreaseCache(
        stats: InferenceRuntimeStats,
        settings: DecisionWaitSettingsDTO
    ) -> Bool {
        let lookups = Double(stats.cacheHits) + Double(stats.cacheMisses)
        guard settings.cacheEntries > 0,
            settings.cacheEntries < DecisionWaitBounds.r1Default.cacheEntriesMax,
            stats.cacheEvictions >= 20,
            lookups > 0
        else {
            return false
        }
        return Double(stats.cacheHits) / lookups < 0.50
    }

    private static func shouldSuggestRaiseCap(
        stats: InferenceRuntimeStats,
        settings: DecisionWaitSettingsDTO
    ) -> Bool {
        let maxCap = DecisionWaitBounds.r1Default.classificationCapPerMinuteMax
        return stats.capPerMinuteDeferCount >= 5 && settings.classificationCapPerMinute < maxCap
    }

    private static func shouldSuggestIncreaseLookahead(
        stats: InferenceRuntimeStats,
        settings: DecisionWaitSettingsDTO,
        p95: Int?
    ) -> Bool {
        let cap = min(DecisionWaitBounds.r1Default.lookaheadItemsMax, settings.windowItems)
        guard settings.lookaheadItems < cap, stats.visibleWaitedForDecodeCount >= 10 else {
            return false
        }
        if let p95, p95 > settings.timeoutMs {
            return false
        }
        return true
    }
}
