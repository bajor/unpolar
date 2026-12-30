import SharedContracts

/// Device-local `decision_wait` defaults and bounds sourced from `perf/budgets.yaml`
/// (`ADR-0057`, `ADR-0097`, `040`, `040a`).
public struct DecisionWaitBounds: Equatable, Hashable, Sendable {
    public let timeoutMsDefault: Int
    public let timeoutMsMin: Int
    public let timeoutMsMax: Int
    public let timeoutMsStep: Int
    public let lateDecisionActionDefault: LateDecisionAction
    public let windowItemsDefault: Int
    public let windowItemsMin: Int
    public let windowItemsMax: Int
    public let lookaheadItemsDefault: Int
    public let lookaheadItemsMin: Int
    public let lookaheadItemsMax: Int
    public let maxVisibleItemsDefault: Int
    public let maxVisibleItemsMin: Int
    public let maxVisibleItemsMax: Int
    public let classificationCapPerMinuteDefault: Int
    public let classificationCapPerMinuteMin: Int
    public let classificationCapPerMinuteMax: Int
    public let classificationCapPerMinuteStep: Int
    public let cacheEntriesDefault: Int
    public let cacheEntriesMin: Int
    public let cacheEntriesMax: Int
    public let cacheEntriesStepperStep: Int

    public init(limits: ResolvedContractLimits = ContractLimits.fixtureDefaults) {
        self.timeoutMsDefault = limits.timeoutMsDefault
        self.timeoutMsMin = limits.timeoutMsMin
        self.timeoutMsMax = limits.timeoutMsMax
        self.timeoutMsStep = limits.timeoutMsStep
        self.lateDecisionActionDefault = .keepVisibleCacheOnly
        self.windowItemsDefault = limits.windowItemsDefault
        self.windowItemsMin = 0
        self.windowItemsMax = limits.windowMaxBelowItems
        self.lookaheadItemsDefault = limits.lookaheadItemsDefault
        self.lookaheadItemsMin = 0
        self.lookaheadItemsMax = limits.lookaheadItemsMax
        self.maxVisibleItemsDefault = limits.windowMaxVisibleItems
        self.maxVisibleItemsMin = 1
        self.maxVisibleItemsMax = limits.windowMaxVisibleItems
        self.classificationCapPerMinuteDefault = limits.classificationCapPerMinuteDefault
        self.classificationCapPerMinuteMin = limits.classificationCapPerMinuteMin
        self.classificationCapPerMinuteMax = limits.classificationCapPerMinuteMax
        self.classificationCapPerMinuteStep = limits.classificationCapPerMinuteStep
        self.cacheEntriesDefault = limits.cacheEntriesDefault
        self.cacheEntriesMin = limits.cacheEntriesMin
        self.cacheEntriesMax = limits.cacheEntriesMax
        self.cacheEntriesStepperStep = limits.cacheEntriesStep
    }

    public static let r1Default = DecisionWaitBounds()

    public var timeoutSecondsMin: Int { timeoutMsMin / 1000 }
    public var timeoutSecondsMax: Int { timeoutMsMax / 1000 }
    public var timeoutSecondsStep: Int { max(1, timeoutMsStep / 1000) }

    public func defaultWaitSettings() throws(ContractDecodeError) -> DecisionWaitSettingsDTO {
        try DecisionWaitSettingsDTO(
            timeoutMs: timeoutMsDefault,
            lateDecisionAction: lateDecisionActionDefault,
            windowItems: windowItemsDefault,
            lookaheadItems: min(lookaheadItemsDefault, windowItemsDefault),
            maxVisibleItems: maxVisibleItemsDefault,
            classificationCapPerMinute: classificationCapPerMinuteDefault,
            cacheEntries: cacheEntriesDefault
        )
    }

    public func isDefault(_ settings: DecisionWaitSettingsDTO) -> Bool {
        guard let defaults = try? defaultWaitSettings() else {
            return false
        }
        return settings == defaults
    }
}

/// App-only mutation command for device-local `DecisionSettings` (`040`, `040a`, `ADR-0097`).
public enum DecisionSettingsCommand: Equatable, Hashable, Sendable {
    case updateDecisionSettings(
        timeoutMs: Int,
        lateDecisionAction: LateDecisionAction,
        windowItems: Int,
        lookaheadItems: Int,
        maxVisibleItems: Int,
        classificationCapPerMinute: Int,
        cacheEntries: Int,
        expectedRevision: Int64
    )
    case resetToDefaults(expectedRevision: Int64)
    case resetTuningStats(expectedRevision: Int64)

    public var expectedRevision: Int64 {
        switch self {
        case .updateDecisionSettings(_, _, _, _, _, _, _, let expectedRevision):
            return expectedRevision
        case .resetToDefaults(let expectedRevision):
            return expectedRevision
        case .resetTuningStats(let expectedRevision):
            return expectedRevision
        }
    }
}

/// Typed rejection for out-of-range, stale-revision, or unauthorized `DecisionSettings` edits (`040`, `040a`).
public enum DecisionSettingsRejection: Equatable, Hashable, Sendable {
    case timeoutOutOfRange(timeoutMs: Int, min: Int, max: Int, step: Int)
    case windowOutOfRange(windowItems: Int, min: Int, max: Int)
    case lookaheadOutOfRange(lookaheadItems: Int, min: Int, max: Int)
    case lookaheadExceedsWindow(lookaheadItems: Int, windowItems: Int)
    case maxVisibleOutOfRange(maxVisibleItems: Int, min: Int, max: Int)
    case classificationCapOutOfRange(capPerMinute: Int, min: Int, max: Int, step: Int)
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

private struct DecisionSettingsDraft {
    let timeoutMs: Int
    let lateDecisionAction: LateDecisionAction
    let windowItems: Int
    let lookaheadItems: Int
    let maxVisibleItems: Int
    let classificationCapPerMinute: Int
    let cacheEntries: Int
}

/// Pure transition enforcing `perf/budgets.yaml` `decision_wait` defaults, 7-setting bounds,
/// `lookaheadItems <= windowItems`, reset-to-defaults, stats reset generation, and CAS (`ADR-0057`, `ADR-0097`).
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
        case .updateDecisionSettings(
            let timeoutMs,
            let lateDecisionAction,
            let windowItems,
            let lookaheadItems,
            let maxVisibleItems,
            let classificationCapPerMinute,
            let cacheEntries,
            _
        ):
            let draft = DecisionSettingsDraft(
                timeoutMs: timeoutMs,
                lateDecisionAction: lateDecisionAction,
                windowItems: windowItems,
                lookaheadItems: lookaheadItems,
                maxVisibleItems: maxVisibleItems,
                classificationCapPerMinute: classificationCapPerMinute,
                cacheEntries: cacheEntries
            )
            if let rejection = validateRanges(draft, bounds: bounds) {
                return .rejected(rejection)
            }
            return buildUpdateOutcome(draft, current: current, bounds: bounds)
        case .resetToDefaults:
            return buildResetDefaultsOutcome(current: current, bounds: bounds)
        case .resetTuningStats:
            return buildResetStatsOutcome(current: current, bounds: bounds)
        }
    }

    private static func validateRanges(
        _ draft: DecisionSettingsDraft,
        bounds: DecisionWaitBounds
    ) -> DecisionSettingsRejection? {
        if let first = validateTimingAndWindow(
            timeoutMs: draft.timeoutMs,
            windowItems: draft.windowItems,
            lookaheadItems: draft.lookaheadItems,
            bounds: bounds
        ) {
            return first
        }
        return validateVisibleCapAndCache(
            maxVisibleItems: draft.maxVisibleItems,
            classificationCapPerMinute: draft.classificationCapPerMinute,
            cacheEntries: draft.cacheEntries,
            bounds: bounds
        )
    }

    private static func validateTimingAndWindow(
        timeoutMs: Int,
        windowItems: Int,
        lookaheadItems: Int,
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
        guard lookaheadItems >= bounds.lookaheadItemsMin, lookaheadItems <= bounds.lookaheadItemsMax else {
            return .lookaheadOutOfRange(
                lookaheadItems: lookaheadItems,
                min: bounds.lookaheadItemsMin,
                max: bounds.lookaheadItemsMax
            )
        }
        guard lookaheadItems <= windowItems else {
            return .lookaheadExceedsWindow(lookaheadItems: lookaheadItems, windowItems: windowItems)
        }
        return nil
    }

    private static func validateVisibleCapAndCache(
        maxVisibleItems: Int,
        classificationCapPerMinute: Int,
        cacheEntries: Int,
        bounds: DecisionWaitBounds
    ) -> DecisionSettingsRejection? {
        guard maxVisibleItems >= bounds.maxVisibleItemsMin,
            maxVisibleItems <= bounds.maxVisibleItemsMax
        else {
            return .maxVisibleOutOfRange(
                maxVisibleItems: maxVisibleItems,
                min: bounds.maxVisibleItemsMin,
                max: bounds.maxVisibleItemsMax
            )
        }
        guard classificationCapPerMinute >= bounds.classificationCapPerMinuteMin,
            classificationCapPerMinute <= bounds.classificationCapPerMinuteMax,
            (classificationCapPerMinute - bounds.classificationCapPerMinuteMin)
                % bounds.classificationCapPerMinuteStep == 0
        else {
            return .classificationCapOutOfRange(
                capPerMinute: classificationCapPerMinute,
                min: bounds.classificationCapPerMinuteMin,
                max: bounds.classificationCapPerMinuteMax,
                step: bounds.classificationCapPerMinuteStep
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

    private static func buildUpdateOutcome(
        _ draft: DecisionSettingsDraft,
        current: DecisionSettingsRecord?,
        bounds: DecisionWaitBounds
    ) -> DecisionSettingsTransitionOutcome {
        let currentRevision = current?.decisionSettingsRevision ?? 0
        let currentStatsGen = current?.statsResetGeneration ?? 0
        do {
            let nextDTO = try DecisionWaitSettingsDTO(
                timeoutMs: draft.timeoutMs,
                lateDecisionAction: draft.lateDecisionAction,
                windowItems: draft.windowItems,
                lookaheadItems: draft.lookaheadItems,
                maxVisibleItems: draft.maxVisibleItems,
                classificationCapPerMinute: draft.classificationCapPerMinute,
                cacheEntries: draft.cacheEntries
            )
            let effectiveCurrent = try current?.waitSettings ?? bounds.defaultWaitSettings()
            if nextDTO == effectiveCurrent {
                return .unchanged(nextDTO)
            }
            let updated = try DecisionSettingsRecord(
                schemaVersion: FilterSettingsStoreSchema.decisionSettingsSchemaVersion,
                decisionSettingsRevision: currentRevision + 1,
                statsResetGeneration: currentStatsGen,
                waitSettings: nextDTO
            )
            return .updated(updated)
        } catch {
            return .rejected(.invalidValue)
        }
    }

    private static func buildResetDefaultsOutcome(
        current: DecisionSettingsRecord?,
        bounds: DecisionWaitBounds
    ) -> DecisionSettingsTransitionOutcome {
        let currentRevision = current?.decisionSettingsRevision ?? 0
        let currentStatsGen = current?.statsResetGeneration ?? 0
        do {
            let defaults = try bounds.defaultWaitSettings()
            let effectiveCurrent = current?.waitSettings ?? defaults
            if effectiveCurrent == defaults {
                return .unchanged(defaults)
            }
            let updated = try DecisionSettingsRecord(
                schemaVersion: FilterSettingsStoreSchema.decisionSettingsSchemaVersion,
                decisionSettingsRevision: currentRevision + 1,
                statsResetGeneration: currentStatsGen,
                waitSettings: defaults
            )
            return .updated(updated)
        } catch {
            return .rejected(.invalidValue)
        }
    }

    private static func buildResetStatsOutcome(
        current: DecisionSettingsRecord?,
        bounds: DecisionWaitBounds
    ) -> DecisionSettingsTransitionOutcome {
        let currentRevision = current?.decisionSettingsRevision ?? 0
        let currentStatsGen = current?.statsResetGeneration ?? 0
        guard currentStatsGen < EffectiveStateRevision.maxSafeRevision else {
            return .rejected(.revisionOverflow)
        }
        do {
            let effectiveCurrent = try current?.waitSettings ?? bounds.defaultWaitSettings()
            let updated = try DecisionSettingsRecord(
                schemaVersion: FilterSettingsStoreSchema.decisionSettingsSchemaVersion,
                decisionSettingsRevision: currentRevision + 1,
                statsResetGeneration: currentStatsGen + 1,
                waitSettings: effectiveCurrent
            )
            return .updated(updated)
        } catch {
            return .rejected(.invalidValue)
        }
    }
}
