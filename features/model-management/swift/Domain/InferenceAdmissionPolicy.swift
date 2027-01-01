import SharedContracts

/// Pure probability cache value storing calibrated probabilities only (never cover decisions, `section 9`, `B4`).
public struct ProbabilityCacheEntry: Equatable, Hashable, Sendable {
    public let probabilities: [Probability]
    public let questionDigest: SHA256Digest
    public let modelTupleSha256: SHA256Digest
    public let language: PromptLanguage
    public let estimatedBytes: Int

    public init(
        probabilities: [Probability],
        questionDigest: SHA256Digest,
        modelTupleSha256: SHA256Digest,
        language: PromptLanguage,
        keyEstimatedBytes: Int
    ) {
        self.probabilities = probabilities
        self.questionDigest = questionDigest
        self.modelTupleSha256 = modelTupleSha256
        self.language = language
        self.estimatedBytes = max(64, keyEstimatedBytes + (probabilities.count * 16) + 160)
    }

    public func toFilterObservation() -> FilterObservation? {
        try? FilterObservation.makeAnswered(
            probabilities: probabilities,
            questionDigest: questionDigest,
            modelTupleSha256: modelTupleSha256
        )
    }
}

/// Pure immutable sliding-60-second uncached-post cap tracker (`ADR-0097`, `072a-bdd` B5).
/// Cache hits never consume a slot; only uncached posts admitted into inference consume a slot.
public struct SlidingMinuteCapState: Equatable, Sendable {
    public static let windowMs: Int64 = 60_000

    public let admittedTimestampsMs: [Int64]

    public init(admittedTimestampsMs: [Int64] = []) {
        self.admittedTimestampsMs = admittedTimestampsMs
    }

    public func pruned(nowMs: Int64) -> SlidingMinuteCapState {
        let cutoff = nowMs - Self.windowMs
        return SlidingMinuteCapState(admittedTimestampsMs: admittedTimestampsMs.filter { $0 > cutoff })
    }

    public func evaluateAdmission(
        nowMs: Int64,
        capPerMinute: Int
    ) -> (admitted: Bool, nextState: SlidingMinuteCapState) {
        let active = pruned(nowMs: nowMs)
        let limit = max(1, capPerMinute)
        guard active.admittedTimestampsMs.count < limit else {
            return (false, active)
        }
        return (true, SlidingMinuteCapState(admittedTimestampsMs: active.admittedTimestampsMs + [nowMs]))
    }
}

/// Pure pre-decode admission decision (`ADR-0097`, `072a-bdd` B5).
public enum PreDecodeAdmissionDecision: Equatable, Sendable {
    case admit
    case expiredBeforeStart
    case predictiveDrop
    case capReached
}

/// Pure post-decode completion outcome under `LateDecisionAction` (`ADR-0097`, `072a-bdd` B5).
public enum PostDecodeCompletionDecision: Equatable, Sendable {
    case onTime
    case lateCacheOnly
    case lateDimWhenReady
}

/// Pure admission, deadline, and activation-token ordering rules (`section 30.2`, `ADR-0097`, `072a-bdd` B5).
public enum InferenceAdmissionPolicy: Sendable {
    /// Decides whether an uncached item may start decoding before invoking the engine.
    ///
    /// - `remainingMs <= 0` always drops (`.expiredBeforeStart`).
    /// - `!capAllowed` returns non-retriable `.capReached`.
    /// - Under `.keepVisibleCacheOnly`, predictive drop (`remainingMs < lastDecodeMs`) drops the item.
    /// - Under `.dimWhenReady`, predictive drop is disabled for every `remainingMs > 0`.
    public static func decideBeforeDecode(
        remainingMs: Int,
        lastDecodeMs: Int?,
        lateDecisionAction: LateDecisionAction,
        capAllowed: Bool
    ) -> PreDecodeAdmissionDecision {
        guard remainingMs > 0 else {
            return .expiredBeforeStart
        }
        guard capAllowed else {
            return .capReached
        }
        guard lateDecisionAction == .keepVisibleCacheOnly, let lastDecodeMs else {
            return .admit
        }
        return lastDecodeMs > 0 && remainingMs < lastDecodeMs ? .predictiveDrop : .admit
    }

    /// Decides how a completed decode is returned relative to the item's wait deadline.
    public static func decideAfterDecode(
        remainingMs: Int,
        elapsedMs: Int,
        lateDecisionAction: LateDecisionAction
    ) -> PostDecodeCompletionDecision {
        if elapsedMs <= remainingMs {
            return .onTime
        }
        switch lateDecisionAction {
        case .keepVisibleCacheOnly:
            return .lateCacheOnly
        case .dimWhenReady:
            return .lateDimWhenReady
        }
    }

    /// Handler rule 1 (`section 30.2`): a token from the same background instance with a lower counter
    /// never replaces a newer token; a token from a new background instance always replaces the old one.
    public static func shouldReplaceToken(
        current: ActivationToken?,
        with incoming: ActivationToken
    ) -> Bool {
        guard let current else { return true }
        if current.instanceId == incoming.instanceId {
            return incoming.counter >= current.counter
        }
        return true
    }

    /// Returns true if `incoming` is strictly older than `latest` (and therefore superseded).
    public static func isSuperseded(
        token incoming: ActivationToken,
        latest: ActivationToken?
    ) -> Bool {
        guard let latest else { return false }
        if incoming.instanceId == latest.instanceId {
            return incoming.counter < latest.counter
        }
        return incoming != latest
    }
}
