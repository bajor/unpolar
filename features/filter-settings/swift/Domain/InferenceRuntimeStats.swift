import SharedContracts

/// Device-local aggregate tuning statistics stored in App Group `Sensitive/inference-stats-g<N>.json`
/// (`ADR-0097`, `040a`, `PRIV-03`). Holds zero wall-clock timestamps, browsing text, URLs, domains,
/// or filter names, and is intentionally non-printable.
public struct InferenceRuntimeStats: Equatable, Hashable, Sendable {
    public static let latencyBucketCount = 8
    /// Inclusive lower bounds in milliseconds for the 8 latency histogram buckets:
    /// `<0.5 s`, `0.5–1 s`, `1–2 s`, `2–3 s`, `3–5 s`, `5–8 s`, `8–15 s`, `>=15 s`.
    public static let latencyBucketLowerBoundsMs: [Int] = [0, 500, 1000, 2000, 3000, 5000, 8000, 15000]
    /// Upper interpolation bounds in milliseconds for the 8 latency histogram buckets.
    public static let latencyBucketUpperBoundsMs: [Int] = [500, 1000, 2000, 3000, 5000, 8000, 15000, 30000]

    public let schemaVersion: Int
    public let resetGeneration: Int64
    public let latencyBuckets: [Int64]
    public let decodedCount: Int64
    public let totalDecodeMs: Int64
    public let onTimeCount: Int64
    public let lateDimmedCount: Int64
    public let lateCacheOnlyCount: Int64
    public let expiredBeforeStartCount: Int64
    public let cacheHits: Int64
    public let cacheMisses: Int64
    public let cacheEvictions: Int64
    public let cacheCurrentEntries: Int
    public let cacheCapacityEntries: Int
    public let prefetchedOffScreenCount: Int64
    public let prefetchedEnteredViewportCount: Int64
    public let visibleWaitedForDecodeCount: Int64
    public let governorStepDownCount: Int64
    public let capPerMinuteDeferCount: Int64
    public let memoryCacheDropCount: Int64
    public let thermalOrLowPowerPauseCount: Int64

    public init(
        schemaVersion: Int = FilterSettingsStoreSchema.inferenceStatsSchemaVersion,
        resetGeneration: Int64 = 0,
        latencyBuckets: [Int64],
        decodedCount: Int64,
        totalDecodeMs: Int64,
        onTimeCount: Int64,
        lateDimmedCount: Int64,
        lateCacheOnlyCount: Int64,
        expiredBeforeStartCount: Int64,
        cacheHits: Int64,
        cacheMisses: Int64,
        cacheEvictions: Int64,
        cacheCurrentEntries: Int,
        cacheCapacityEntries: Int,
        prefetchedOffScreenCount: Int64,
        prefetchedEnteredViewportCount: Int64,
        visibleWaitedForDecodeCount: Int64,
        governorStepDownCount: Int64,
        capPerMinuteDeferCount: Int64,
        memoryCacheDropCount: Int64,
        thermalOrLowPowerPauseCount: Int64
    ) throws(FilterSettingsStoreError) {
        guard schemaVersion == FilterSettingsStoreSchema.inferenceStatsSchemaVersion else {
            throw .unsupportedSchemaVersion(schemaVersion)
        }
        let maxSafe = EffectiveStateRevision.maxSafeRevision
        let maxCache = DecisionWaitBounds.r1Default.cacheEntriesMax
        guard resetGeneration >= 0,
            resetGeneration <= maxSafe,
            latencyBuckets.count == Self.latencyBucketCount,
            latencyBuckets.allSatisfy({ $0 >= 0 && $0 <= maxSafe }),
            cacheCurrentEntries >= 0,
            cacheCurrentEntries <= maxCache,
            cacheCapacityEntries >= 0,
            cacheCapacityEntries <= maxCache
        else {
            throw .corrupt
        }
        let counters: [Int64] = [
            decodedCount, totalDecodeMs, onTimeCount, lateDimmedCount, lateCacheOnlyCount,
            expiredBeforeStartCount, cacheHits, cacheMisses, cacheEvictions,
            prefetchedOffScreenCount, prefetchedEnteredViewportCount, visibleWaitedForDecodeCount,
            governorStepDownCount, capPerMinuteDeferCount, memoryCacheDropCount,
            thermalOrLowPowerPauseCount,
        ]
        guard counters.allSatisfy({ $0 >= 0 && $0 <= maxSafe }) else {
            throw .corrupt
        }
        self.schemaVersion = schemaVersion
        self.resetGeneration = resetGeneration
        self.latencyBuckets = latencyBuckets
        self.decodedCount = decodedCount
        self.totalDecodeMs = totalDecodeMs
        self.onTimeCount = onTimeCount
        self.lateDimmedCount = lateDimmedCount
        self.lateCacheOnlyCount = lateCacheOnlyCount
        self.expiredBeforeStartCount = expiredBeforeStartCount
        self.cacheHits = cacheHits
        self.cacheMisses = cacheMisses
        self.cacheEvictions = cacheEvictions
        self.cacheCurrentEntries = cacheCurrentEntries
        self.cacheCapacityEntries = cacheCapacityEntries
        self.prefetchedOffScreenCount = prefetchedOffScreenCount
        self.prefetchedEnteredViewportCount = prefetchedEnteredViewportCount
        self.visibleWaitedForDecodeCount = visibleWaitedForDecodeCount
        self.governorStepDownCount = governorStepDownCount
        self.capPerMinuteDeferCount = capPerMinuteDeferCount
        self.memoryCacheDropCount = memoryCacheDropCount
        self.thermalOrLowPowerPauseCount = thermalOrLowPowerPauseCount
    }

    public static func empty(
        resetGeneration: Int64 = 0,
        cacheCapacityEntries: Int = DecisionWaitBounds.r1Default.cacheEntriesDefault
    ) -> InferenceRuntimeStats {
        let clampedGen = min(max(0, resetGeneration), EffectiveStateRevision.maxSafeRevision)
        let clampedCap = min(max(0, cacheCapacityEntries), DecisionWaitBounds.r1Default.cacheEntriesMax)
        guard
            let stats = try? InferenceRuntimeStats(
                schemaVersion: FilterSettingsStoreSchema.inferenceStatsSchemaVersion,
                resetGeneration: clampedGen,
                latencyBuckets: Array(repeating: 0, count: latencyBucketCount),
                decodedCount: 0,
                totalDecodeMs: 0,
                onTimeCount: 0,
                lateDimmedCount: 0,
                lateCacheOnlyCount: 0,
                expiredBeforeStartCount: 0,
                cacheHits: 0,
                cacheMisses: 0,
                cacheEvictions: 0,
                cacheCurrentEntries: 0,
                cacheCapacityEntries: clampedCap,
                prefetchedOffScreenCount: 0,
                prefetchedEnteredViewportCount: 0,
                visibleWaitedForDecodeCount: 0,
                governorStepDownCount: 0,
                capPerMinuteDeferCount: 0,
                memoryCacheDropCount: 0,
                thermalOrLowPowerPauseCount: 0
            )
        else {
            preconditionFailure("Empty InferenceRuntimeStats must always construct.")
        }
        return stats
    }

    /// Maps a non-negative decode duration in milliseconds to its fixed histogram bucket index (`0...7`).
    public static func latencyBucketIndex(forDurationMs durationMs: Int) -> Int {
        let clamped = max(0, durationMs)
        for index in 0..<(latencyBucketCount - 1) where clamped < latencyBucketUpperBoundsMs[index] {
            return index
        }
        return latencyBucketCount - 1
    }
}

/// Pure strict RFC 8259 JSON codec for `InferenceRuntimeStats` (`PURE-01`, `PRIV-03`).
/// Rejects every unknown key (including any wall-clock timestamp field) and unknown schema versions.
public enum InferenceStatsCodecs: Sendable {
    private static let allowedKeys: Set<String> = [
        "schemaVersion",
        "resetGeneration",
        "latencyBuckets",
        "decodedCount",
        "totalDecodeMs",
        "onTimeCount",
        "lateDimmedCount",
        "lateCacheOnlyCount",
        "expiredBeforeStartCount",
        "cacheHits",
        "cacheMisses",
        "cacheEvictions",
        "cacheCurrentEntries",
        "cacheCapacityEntries",
        "prefetchedOffScreenCount",
        "prefetchedEnteredViewportCount",
        "visibleWaitedForDecodeCount",
        "governorStepDownCount",
        "capPerMinuteDeferCount",
        "memoryCacheDropCount",
        "thermalOrLowPowerPauseCount",
    ]

    public static func encode(_ stats: InferenceRuntimeStats) -> [UInt8] {
        PureJSON.encodeCanonicalUTF8(
            .object([
                "schemaVersion": .int(Int64(stats.schemaVersion)),
                "resetGeneration": .int(stats.resetGeneration),
                "latencyBuckets": .array(stats.latencyBuckets.map { .int($0) }),
                "decodedCount": .int(stats.decodedCount),
                "totalDecodeMs": .int(stats.totalDecodeMs),
                "onTimeCount": .int(stats.onTimeCount),
                "lateDimmedCount": .int(stats.lateDimmedCount),
                "lateCacheOnlyCount": .int(stats.lateCacheOnlyCount),
                "expiredBeforeStartCount": .int(stats.expiredBeforeStartCount),
                "cacheHits": .int(stats.cacheHits),
                "cacheMisses": .int(stats.cacheMisses),
                "cacheEvictions": .int(stats.cacheEvictions),
                "cacheCurrentEntries": .int(Int64(stats.cacheCurrentEntries)),
                "cacheCapacityEntries": .int(Int64(stats.cacheCapacityEntries)),
                "prefetchedOffScreenCount": .int(stats.prefetchedOffScreenCount),
                "prefetchedEnteredViewportCount": .int(stats.prefetchedEnteredViewportCount),
                "visibleWaitedForDecodeCount": .int(stats.visibleWaitedForDecodeCount),
                "governorStepDownCount": .int(stats.governorStepDownCount),
                "capPerMinuteDeferCount": .int(stats.capPerMinuteDeferCount),
                "memoryCacheDropCount": .int(stats.memoryCacheDropCount),
                "thermalOrLowPowerPauseCount": .int(stats.thermalOrLowPowerPauseCount),
            ])
        )
    }

    public static func decode(
        _ bytes: [UInt8]
    ) throws(FilterSettingsStoreError) -> InferenceRuntimeStats {
        let parsed: PureJSONValue
        do {
            parsed = try PureJSON.parse(utf8Bytes: bytes)
        } catch {
            throw .corrupt
        }
        guard case .object(let map) = parsed,
            case .int(let rawSchema)? = map["schemaVersion"],
            let schema = Int(exactly: rawSchema)
        else {
            throw .corrupt
        }
        guard schema == FilterSettingsStoreSchema.inferenceStatsSchemaVersion else {
            throw .unsupportedSchemaVersion(schema)
        }
        guard Set(map.keys) == allowedKeys,
            case .array(let rawBuckets)? = map["latencyBuckets"]
        else {
            throw .corrupt
        }
        let buckets = try decodeBuckets(rawBuckets)
        return try InferenceRuntimeStats(
            schemaVersion: schema,
            resetGeneration: try requireInt64(map, "resetGeneration"),
            latencyBuckets: buckets,
            decodedCount: try requireInt64(map, "decodedCount"),
            totalDecodeMs: try requireInt64(map, "totalDecodeMs"),
            onTimeCount: try requireInt64(map, "onTimeCount"),
            lateDimmedCount: try requireInt64(map, "lateDimmedCount"),
            lateCacheOnlyCount: try requireInt64(map, "lateCacheOnlyCount"),
            expiredBeforeStartCount: try requireInt64(map, "expiredBeforeStartCount"),
            cacheHits: try requireInt64(map, "cacheHits"),
            cacheMisses: try requireInt64(map, "cacheMisses"),
            cacheEvictions: try requireInt64(map, "cacheEvictions"),
            cacheCurrentEntries: try requireInt(map, "cacheCurrentEntries"),
            cacheCapacityEntries: try requireInt(map, "cacheCapacityEntries"),
            prefetchedOffScreenCount: try requireInt64(map, "prefetchedOffScreenCount"),
            prefetchedEnteredViewportCount: try requireInt64(map, "prefetchedEnteredViewportCount"),
            visibleWaitedForDecodeCount: try requireInt64(map, "visibleWaitedForDecodeCount"),
            governorStepDownCount: try requireInt64(map, "governorStepDownCount"),
            capPerMinuteDeferCount: try requireInt64(map, "capPerMinuteDeferCount"),
            memoryCacheDropCount: try requireInt64(map, "memoryCacheDropCount"),
            thermalOrLowPowerPauseCount: try requireInt64(map, "thermalOrLowPowerPauseCount")
        )
    }

    private static func decodeBuckets(
        _ raw: [PureJSONValue]
    ) throws(FilterSettingsStoreError) -> [Int64] {
        guard raw.count == InferenceRuntimeStats.latencyBucketCount else {
            throw .corrupt
        }
        var out: [Int64] = []
        out.reserveCapacity(raw.count)
        for item in raw {
            guard case .int(let value) = item, value >= 0 else {
                throw .corrupt
            }
            out.append(value)
        }
        return out
    }

    private static func requireInt64(
        _ map: [String: PureJSONValue],
        _ key: String
    ) throws(FilterSettingsStoreError) -> Int64 {
        guard case .int(let value)? = map[key] else {
            throw .corrupt
        }
        return value
    }

    private static func requireInt(
        _ map: [String: PureJSONValue],
        _ key: String
    ) throws(FilterSettingsStoreError) -> Int {
        guard case .int(let value)? = map[key], let exact = Int(exactly: value) else {
            throw .corrupt
        }
        return exact
    }
}

/// Compile-time PRIV-03 guard preventing string interpolation of `InferenceRuntimeStats`.
extension DefaultStringInterpolation {
    public func appendInterpolation(
        _ value: InferenceRuntimeStats, priv03ForbiddenInterpolationA: Bool = false
    ) {}
    public func appendInterpolation(
        _ value: InferenceRuntimeStats, priv03ForbiddenInterpolationB: UInt8 = 0
    ) {}
}
