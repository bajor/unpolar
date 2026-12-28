import SharedContracts

/// Device-local `decision_wait` defaults and bounds sourced from `perf/budgets.yaml` (`ADR-0057`, `040`).
public struct DecisionWaitBounds: Equatable, Hashable, Sendable {
    public let timeoutMsDefault: Int
    public let timeoutMsMin: Int
    public let timeoutMsMax: Int
    public let timeoutMsStep: Int
    public let windowItemsDefault: Int
    public let windowItemsMin: Int
    public let windowItemsMax: Int
    public let lookaheadItemsDefault: Int
    public let cacheEntriesDefault: Int
    public let cacheEntriesMin: Int
    public let cacheEntriesMax: Int

    public init(limits: ResolvedContractLimits = ContractLimits.fixtureDefaults) {
        self.timeoutMsDefault = limits.timeoutMsDefault
        self.timeoutMsMin = limits.timeoutMsMin
        self.timeoutMsMax = limits.timeoutMsMax
        self.timeoutMsStep = limits.timeoutMsStep
        self.windowItemsDefault = limits.windowMaxBelowItems
        self.windowItemsMin = 1
        self.windowItemsMax = limits.windowMaxBelowItems
        self.lookaheadItemsDefault = 3
        self.cacheEntriesDefault = limits.cacheEntriesDefault
        self.cacheEntriesMin = limits.cacheEntriesMin
        self.cacheEntriesMax = limits.cacheEntriesMax
    }

    public static let r1Default = DecisionWaitBounds()

    public var timeoutSecondsMin: Int { timeoutMsMin / 1000 }
    public var timeoutSecondsMax: Int { timeoutMsMax / 1000 }
    public var timeoutSecondsStep: Int { max(1, timeoutMsStep / 1000) }

    public func defaultWaitSettings() throws(ContractDecodeError) -> DecisionWaitSettingsDTO {
        try DecisionWaitSettingsDTO(
            timeoutMs: timeoutMsDefault,
            windowItems: windowItemsDefault,
            lookaheadItems: min(lookaheadItemsDefault, windowItemsDefault),
            cacheEntries: cacheEntriesDefault
        )
    }
}

/// App-only mutation command for device-local `DecisionSettings` (`040`, `B6`).
public enum DecisionSettingsCommand: Equatable, Hashable, Sendable {
    case setDecisionSettings(
        timeoutMs: Int,
        windowItems: Int,
        cacheEntries: Int,
        expectedRevision: Int64
    )

    public var expectedRevision: Int64 {
        switch self {
        case .setDecisionSettings(_, _, _, let expectedRevision):
            return expectedRevision
        }
    }
}

/// Typed rejection for out-of-range, stale-revision, or unauthorized `DecisionSettings` edits (`040`, `B6`).
public enum DecisionSettingsRejection: Equatable, Hashable, Sendable {
    case timeoutOutOfRange(timeoutMs: Int, min: Int, max: Int, step: Int)
    case windowOutOfRange(windowItems: Int, min: Int, max: Int)
    case cacheEntriesOutOfRange(cacheEntries: Int, min: Int, max: Int)
    case staleRevision(expected: Int64, actual: Int64)
    case revisionOverflow
    case invalidValue
    case forbiddenRole
}

/// Pure outcome of `DecisionSettingsTransition.apply` (`PURE-01`).
public enum DecisionSettingsTransitionOutcome: Equatable, Hashable, Sendable {
    case updated(DecisionSettingsRecord)
    case unchanged(DecisionWaitSettingsDTO)
    case rejected(DecisionSettingsRejection)
}

/// Pure transition enforcing `perf/budgets.yaml` `decision_wait` defaults, bounds, lookahead clamp,
/// and expected-revision CAS (`ADR-0057`, `040`, `B6`).
public enum DecisionSettingsTransition: Sendable {
    public static func apply(
        command: DecisionSettingsCommand,
        current: DecisionSettingsRecord?
    ) -> DecisionSettingsTransitionOutcome {
        let bounds = DecisionWaitBounds.r1Default
        let currentRevision = current?.decisionSettingsRevision ?? 0
        guard command.expectedRevision == currentRevision else {
            return .rejected(.staleRevision(expected: command.expectedRevision, actual: currentRevision))
        }
        guard currentRevision < EffectiveStateRevision.maxSafeRevision else {
            return .rejected(.revisionOverflow)
        }
        switch command {
        case .setDecisionSettings(let timeoutMs, let windowItems, let cacheEntries, _):
            if let rejection = validateRanges(
                timeoutMs: timeoutMs,
                windowItems: windowItems,
                cacheEntries: cacheEntries,
                bounds: bounds
            ) {
                return .rejected(rejection)
            }
            return buildOutcome(
                timeoutMs: timeoutMs,
                windowItems: windowItems,
                cacheEntries: cacheEntries,
                current: current,
                bounds: bounds
            )
        }
    }

    private static func validateRanges(
        timeoutMs: Int,
        windowItems: Int,
        cacheEntries: Int,
        bounds: DecisionWaitBounds
    ) -> DecisionSettingsRejection? {
        guard timeoutMs >= bounds.timeoutMsMin,
            timeoutMs <= bounds.timeoutMsMax,
            (timeoutMs - bounds.timeoutMsMin) % bounds.timeoutMsStep == 0
        else {
            return .timeoutOutOfRange(
                timeoutMs: timeoutMs,
                min: bounds.timeoutMsMin,
                max: bounds.timeoutMsMax,
                step: bounds.timeoutMsStep
            )
        }
        guard windowItems >= bounds.windowItemsMin, windowItems <= bounds.windowItemsMax else {
            return .windowOutOfRange(
                windowItems: windowItems,
                min: bounds.windowItemsMin,
                max: bounds.windowItemsMax
            )
        }
        guard cacheEntries >= bounds.cacheEntriesMin, cacheEntries <= bounds.cacheEntriesMax else {
            return .cacheEntriesOutOfRange(
                cacheEntries: cacheEntries,
                min: bounds.cacheEntriesMin,
                max: bounds.cacheEntriesMax
            )
        }
        return nil
    }

    private static func buildOutcome(
        timeoutMs: Int,
        windowItems: Int,
        cacheEntries: Int,
        current: DecisionSettingsRecord?,
        bounds: DecisionWaitBounds
    ) -> DecisionSettingsTransitionOutcome {
        let effectiveLookahead = min(bounds.lookaheadItemsDefault, windowItems)
        let currentRevision = current?.decisionSettingsRevision ?? 0
        do {
            let nextDTO = try DecisionWaitSettingsDTO(
                timeoutMs: timeoutMs,
                windowItems: windowItems,
                lookaheadItems: effectiveLookahead,
                cacheEntries: cacheEntries
            )
            let effectiveCurrent = try current?.waitSettings ?? bounds.defaultWaitSettings()
            if nextDTO == effectiveCurrent {
                return .unchanged(nextDTO)
            }
            let updated = try DecisionSettingsRecord(
                schemaVersion: FilterSettingsStoreSchema.currentVersion,
                decisionSettingsRevision: currentRevision + 1,
                waitSettings: nextDTO
            )
            return .updated(updated)
        } catch {
            return .rejected(.invalidValue)
        }
    }
}
