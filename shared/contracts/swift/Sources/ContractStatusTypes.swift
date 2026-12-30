/// Closed reason why the on-device model is currently unavailable (section 7).
public enum ModelUnavailableReason: String, Equatable, Hashable, Sendable, CaseIterable {
    case memory
    case thermal
    case lowPowerMode
    case repeatedCrashes
    case slowDevicePause
    case noMetal
    case invalidArtifact
}

/// Pure on-device model readiness state (`shared/contracts`, section 7).
public enum ModelReadiness: Hashable, Sendable {
    case ready
    case warmingUp
    case needsPreparation
    case unavailable(ModelUnavailableReason)
}

/// Closed reason why filtering on a page is degraded (section 7).
public enum DegradedReason: String, Equatable, Hashable, Sendable, CaseIterable {
    case extractionBroken
    case slowDevice
    case memoryPressure
}

/// Closed reason why filtering is paused (section 7).
public enum PausedReason: String, Equatable, Hashable, Sendable, CaseIterable {
    case locked
    case storageError
    case agreementMissing
    case filteringOff
    case settingsPending
    case needsPreparation
    case warmingUp
}

/// Typed R1 `SiteStatus` with `Unsupported(format)` first and `Off` ordered strictly before
/// `ModelUnavailable` (section 6/7, task 020, ADR-0098; no `Superseded` state).
public enum SiteStatus: Hashable, Sendable {
    case unsupported(format: Int)
    case paused(PausedReason)
    case off
    case modelUnavailable(ModelUnavailableReason)
    case needsSafariAccess
    case degraded(DegradedReason)
    case active

    /// Precedence rank matching section 6/7 ordering (`Unsupported < Paused < Off < ... < On`).
    public var precedenceRank: Int {
        switch self {
        case .unsupported:
            return 0
        case .paused:
            return 1
        case .off:
            return 2
        case .modelUnavailable:
            return 3
        case .needsSafariAccess:
            return 4
        case .degraded:
            return 5
        case .active:
            return 6
        }
    }
}

/// Safari per-site host access state reported to `GetSiteStatus`.
public enum SafariAccessState: String, Equatable, Hashable, Sendable, CaseIterable {
    case granted
    case notGranted
    case unknown
}

/// Extraction health reported by a page content script.
public enum PluginHealth: Hashable, Sendable {
    case healthy
    case degraded(DegradedReason)
}

/// Device-local R1 agreement state mirror (`missing | current | outdated`).
public enum ConsentStatus: String, Equatable, Hashable, Sendable, CaseIterable {
    case missing
    case current
    case outdated
}

/// Closed policy for handling an in-flight visible-post decision completing after `timeoutMs` (`ADR-0097`).
public enum LateDecisionAction: String, Equatable, Hashable, Sendable, CaseIterable {
    case keepVisibleCacheOnly
    case dimWhenReady
}

/// Bounded wait/window/queue/cache settings mirrored into extension status responses (`perf/budgets.yaml`, `ADR-0097`).
public struct DecisionWaitSettingsDTO: Hashable, Sendable {
    public let timeoutMs: Int
    public let lateDecisionAction: LateDecisionAction
    public let windowItems: Int
    public let lookaheadItems: Int
    public let maxVisibleItems: Int
    public let classificationCapPerMinute: Int
    public let cacheEntries: Int

    public init(
        timeoutMs: Int,
        lateDecisionAction: LateDecisionAction = .keepVisibleCacheOnly,
        windowItems: Int,
        lookaheadItems: Int,
        maxVisibleItems: Int = 16,
        classificationCapPerMinute: Int = 60,
        cacheEntries: Int,
        limits: ResolvedContractLimits = ContractLimits.fixtureDefaults
    ) throws(ContractDecodeError) {
        try Self.validateTimeoutAndWindow(
            timeoutMs: timeoutMs,
            windowItems: windowItems,
            lookaheadItems: lookaheadItems,
            limits: limits
        )
        try Self.validateQueueAndCache(
            maxVisibleItems: maxVisibleItems,
            classificationCapPerMinute: classificationCapPerMinute,
            cacheEntries: cacheEntries,
            limits: limits
        )
        self.timeoutMs = timeoutMs
        self.lateDecisionAction = lateDecisionAction
        self.windowItems = windowItems
        self.lookaheadItems = lookaheadItems
        self.maxVisibleItems = maxVisibleItems
        self.classificationCapPerMinute = classificationCapPerMinute
        self.cacheEntries = cacheEntries
    }

    public static let r1Default: DecisionWaitSettingsDTO = {
        let lim = ContractLimits.fixtureDefaults
        guard
            let dto = try? DecisionWaitSettingsDTO(
                timeoutMs: lim.timeoutMsDefault,
                lateDecisionAction: .keepVisibleCacheOnly,
                windowItems: lim.windowItemsDefault,
                lookaheadItems: lim.lookaheadItemsDefault,
                maxVisibleItems: lim.windowMaxVisibleItems,
                classificationCapPerMinute: lim.classificationCapPerMinuteDefault,
                cacheEntries: lim.cacheEntriesDefault,
                limits: lim
            )
        else {
            preconditionFailure("Default R1 DecisionWaitSettingsDTO must always construct.")
        }
        return dto
    }()

    private static func validateTimeoutAndWindow(
        timeoutMs: Int,
        windowItems: Int,
        lookaheadItems: Int,
        limits: ResolvedContractLimits
    ) throws(ContractDecodeError) {
        guard timeoutMs >= limits.timeoutMsMin,
            timeoutMs <= limits.timeoutMsMax,
            (timeoutMs - limits.timeoutMsMin) % limits.timeoutMsStep == 0
        else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "timeoutMs",
                detail: "timeoutMs out of range [\(limits.timeoutMsMin), \(limits.timeoutMsMax)]."
            )
        }
        guard windowItems >= 0, windowItems <= limits.windowMaxBelowItems else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "windowItems",
                detail: "windowItems must be in [0, \(limits.windowMaxBelowItems)]."
            )
        }
        let maxLookahead = min(limits.lookaheadItemsMax, windowItems)
        guard lookaheadItems >= 0, lookaheadItems <= maxLookahead else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "lookaheadItems",
                detail: "lookaheadItems must be in [0, \(maxLookahead)]."
            )
        }
    }

    private static func validateQueueAndCache(
        maxVisibleItems: Int,
        classificationCapPerMinute: Int,
        cacheEntries: Int,
        limits: ResolvedContractLimits
    ) throws(ContractDecodeError) {
        guard maxVisibleItems >= 1, maxVisibleItems <= limits.windowMaxVisibleItems else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "maxVisibleItems",
                detail: "maxVisibleItems must be in [1, \(limits.windowMaxVisibleItems)]."
            )
        }
        guard classificationCapPerMinute >= limits.classificationCapPerMinuteMin,
            classificationCapPerMinute <= limits.classificationCapPerMinuteMax,
            (classificationCapPerMinute - limits.classificationCapPerMinuteMin)
                % limits.classificationCapPerMinuteStep == 0
        else {
            let minCap = limits.classificationCapPerMinuteMin
            let maxCap = limits.classificationCapPerMinuteMax
            let stepCap = limits.classificationCapPerMinuteStep
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "classificationCapPerMinute",
                detail: "classificationCapPerMinute must be in [\(minCap), \(maxCap)] step \(stepCap)."
            )
        }
        guard cacheEntries >= limits.cacheEntriesMin,
            cacheEntries <= limits.cacheEntriesMax
        else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "cacheEntries",
                detail:
                    "cacheEntries must be in [\(limits.cacheEntriesMin), \(limits.cacheEntriesMax)]."
            )
        }
    }
}

/// Reason why a single question observation is unavailable.
public enum ObservationUnavailableReason: String, Equatable, Hashable, Sendable, CaseIterable {
    case promptTooLong
    case modelNotReady
    case timeoutExpired
    case superseded
    case inferenceFailed
}

/// Validated answered observation payload guaranteeing bounded probability count at construction.
public struct AnsweredObservation: Hashable, Sendable {
    public let probabilities: [Probability]
    public let questionDigest: SHA256Digest
    public let modelTupleSha256: SHA256Digest

    public init(
        probabilities: [Probability],
        questionDigest: SHA256Digest,
        modelTupleSha256: SHA256Digest,
        limits: ResolvedContractLimits = ContractLimits.fixtureDefaults
    ) throws(ContractDecodeError) {
        guard probabilities.count >= limits.answersMin, probabilities.count <= limits.answersMax else {
            throw ContractDecodeError(
                code: .collectionBoundExceeded,
                field: "probabilities",
                detail: "probabilities must contain \(limits.answersMin)...\(limits.answersMax) items."
            )
        }
        self.probabilities = probabilities
        self.questionDigest = questionDigest
        self.modelTupleSha256 = modelTupleSha256
    }
}

/// Pure observation returned for one asked question.
public enum FilterObservation: Hashable, Sendable {
    case answered(AnsweredObservation)
    case unavailable(ObservationUnavailableReason)

    public static func makeAnswered(
        probabilities: [Probability],
        questionDigest: SHA256Digest,
        modelTupleSha256: SHA256Digest,
        limits: ResolvedContractLimits = ContractLimits.fixtureDefaults
    ) throws(ContractDecodeError) -> FilterObservation {
        .answered(
            try AnsweredObservation(
                probabilities: probabilities,
                questionDigest: questionDigest,
                modelTupleSha256: modelTupleSha256,
                limits: limits
            )
        )
    }
}

/// Reason why an item has no cover/visible decision in an `ItemBatchResponse`.
public enum UndecidedReason: String, Equatable, Hashable, Sendable, CaseIterable {
    case deferred
    case expired
    case superseded
    case staleRevision
    case unavailable
    case capReached
    case lateCacheOnly
}

/// Pure per-item decision returned by native inference.
public enum ItemDecision: Hashable, Sendable {
    case covered(byFilterId: FilterId, questionId: QuestionId, observations: [FilterObservation])
    case visible(observations: [FilterObservation])
    case undecided(UndecidedReason)
}

/// Compact active-tab viewport/lookahead window snapshot piggybacked on `ItemBatch` or sent standalone.
public struct WindowSnapshot: Hashable, Sendable {
    public let token: ActivationToken
    public let sequence: Int64
    public let visible: [SightingId]
    public let below: [SightingId]

    public init(
        token: ActivationToken,
        sequence: Int64,
        visible: [SightingId],
        below: [SightingId],
        limits: ResolvedContractLimits = ContractLimits.fixtureDefaults
    ) throws(ContractDecodeError) {
        guard sequence >= 1 else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "sequence",
                detail: "Window sequence must be >= 1."
            )
        }
        guard visible.count <= limits.windowMaxVisibleItems else {
            throw ContractDecodeError(
                code: .collectionBoundExceeded,
                field: "visible",
                detail: "visible exceeds max \(limits.windowMaxVisibleItems) items."
            )
        }
        guard below.count <= limits.windowMaxBelowItems else {
            throw ContractDecodeError(
                code: .collectionBoundExceeded,
                field: "below",
                detail: "below exceeds max \(limits.windowMaxBelowItems) items."
            )
        }
        self.token = token
        self.sequence = sequence
        self.visible = visible
        self.below = below
    }
}

/// One extracted item queued inside an `ItemBatch` request.
public struct BatchItem: Hashable, Sendable {
    public let itemId: ItemId
    public let sightingId: SightingId
    public let contentRevision: Int64
    public let domBindingId: DomBindingId
    public let remainingMs: RemainingMs
    public let item: BoundedItem
    public let isVisible: Bool

    public init(
        itemId: ItemId,
        sightingId: SightingId,
        contentRevision: Int64,
        domBindingId: DomBindingId,
        remainingMs: RemainingMs,
        item: BoundedItem,
        isVisible: Bool
    ) throws(ContractDecodeError) {
        guard contentRevision >= 1 else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "contentRevision",
                detail: "contentRevision must be >= 1."
            )
        }
        self.itemId = itemId
        self.sightingId = sightingId
        self.contentRevision = contentRevision
        self.domBindingId = domBindingId
        self.remainingMs = remainingMs
        self.item = item
        self.isVisible = isVisible
    }
}

/// Decision result for one item returned in `ItemBatchResponse`.
public struct BatchItemResult: Hashable, Sendable {
    public let itemId: ItemId
    public let sightingId: SightingId
    public let contentRevision: Int64
    public let decision: ItemDecision

    public init(
        itemId: ItemId,
        sightingId: SightingId,
        contentRevision: Int64,
        decision: ItemDecision
    ) throws(ContractDecodeError) {
        guard contentRevision >= 1 else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "contentRevision",
                detail: "contentRevision must be >= 1."
            )
        }
        self.itemId = itemId
        self.sightingId = sightingId
        self.contentRevision = contentRevision
        self.decision = decision
    }
}

/// Per-site Safari host access pair sent in `GetSiteStatus`.
public struct SiteSafariAccess: Hashable, Sendable {
    public let siteId: SiteId
    public let access: SafariAccessState

    public init(siteId: SiteId, access: SafariAccessState) {
        self.siteId = siteId
        self.access = access
    }
}

/// Per-site plugin health pair sent in `GetSiteStatus`.
public struct SitePluginHealth: Hashable, Sendable {
    public let siteId: SiteId
    public let health: PluginHealth

    public init(siteId: SiteId, health: PluginHealth) {
        self.siteId = siteId
        self.health = health
    }
}

/// Per-site status entry returned in `GetSiteStatusResponse`.
public struct SiteStatusEntry: Hashable, Sendable {
    public let siteId: SiteId
    public let status: SiteStatus
    public let activeQuestions: Int
    public let isNew: Bool

    public init(
        siteId: SiteId,
        status: SiteStatus,
        activeQuestions: Int,
        isNew: Bool,
        limits: ResolvedContractLimits = ContractLimits.fixtureDefaults
    ) throws(ContractDecodeError) {
        guard activeQuestions >= 0, activeQuestions <= limits.questionsMaxMacOS else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "activeQuestions",
                detail: "activeQuestions must be in [0, \(limits.questionsMaxMacOS)]."
            )
        }
        self.siteId = siteId
        self.status = status
        self.activeQuestions = activeQuestions
        self.isNew = isNew
    }
}

/// Wire mirror of one saved imported site document returned in `GetSiteStatusResponse` (`080a`, `082a`, `ADR-0098`).
public struct ImportedSiteWireEntry: Hashable, Sendable {
    public static let maxDocumentUtf8Bytes = 8192

    public let siteId: SiteId
    public let name: String
    public let matches: [String]
    public let domains: [RegistrableDomain]
    public let format: Int
    public let documentJson: String?

    public init(
        siteId: SiteId,
        name: String,
        matches: [String],
        domains: [RegistrableDomain],
        format: Int,
        documentJson: String?
    ) throws(ContractDecodeError) {
        guard siteId.isImported else {
            throw ContractDecodeError(
                code: .invalidIdentifier,
                field: "siteId",
                detail: "ImportedSiteWireEntry siteId must belong to the imported- namespace."
            )
        }
        self.name = try ContractValidation.validateBoundedText(
            name, field: "name", minChars: 1, maxChars: 60, maxUtf8Bytes: 240
        )
        try Self.validateCollections(matches: matches, domains: domains)
        guard format >= 1 else {
            throw ContractDecodeError(
                code: .invalidNumber, field: "format", detail: "ImportedSiteWireEntry format must be >= 1."
            )
        }
        if let documentJson, documentJson.utf8.count > Self.maxDocumentUtf8Bytes {
            throw ContractDecodeError(
                code: .utf8ByteBoundExceeded,
                field: "documentJson",
                detail: "ImportedSiteWireEntry documentJson exceeds 8192 UTF-8 bytes."
            )
        }
        self.siteId = siteId
        self.matches = matches
        self.domains = domains
        self.format = format
        self.documentJson = documentJson
    }

    private static func validateCollections(
        matches: [String],
        domains: [RegistrableDomain]
    ) throws(ContractDecodeError) {
        guard !matches.isEmpty, matches.count <= 4 else {
            throw ContractDecodeError(
                code: .collectionBoundExceeded,
                field: "matches",
                detail: "ImportedSiteWireEntry matches must contain 1...4 patterns."
            )
        }
        for pattern in matches where !pattern.hasPrefix("https://") || pattern.utf8.count > 512 {
            throw ContractDecodeError(
                code: .invalidIdentifier,
                field: "matches",
                detail: "ImportedSiteWireEntry match pattern must start with 'https://'."
            )
        }
        guard !domains.isEmpty, domains.count <= 4 else {
            throw ContractDecodeError(
                code: .collectionBoundExceeded,
                field: "domains",
                detail: "ImportedSiteWireEntry domains must contain 1...4 registrable domains."
            )
        }
    }
}

/// Explicit compare-and-swap rejection reason for `SetSiteFiltering` / `SetFiltering`.
public enum RevisionConflictReason: String, Equatable, Hashable, Sendable, CaseIterable {
    case staleRevision
    case unknownSite
    case agreementMissing
    case storageError
}

/// Explicit page transition action delivered by `SiteStateChanged` (section 6).
public enum SiteStateTransition: String, Equatable, Hashable, Sendable, CaseIterable {
    case stopAndReveal
    case reEvaluateCached
    case reClassify
    case updateWaitSettings
}

/// Closed presentation command action applied by the content script adapter.
public enum PresentationAction: String, Equatable, Hashable, Sendable, CaseIterable {
    case dim
    case clearDim
    case revealAll
}

/// Target identity for `dim` and `clearDim` presentation commands.
public struct PresentationTarget: Hashable, Sendable {
    public let itemId: ItemId
    public let sightingId: SightingId
    public let contentRevision: Int64
    public let domBindingId: DomBindingId
    public let coveringFilterId: FilterId?
    public let coveringQuestionId: QuestionId?

    public init(
        itemId: ItemId,
        sightingId: SightingId,
        contentRevision: Int64,
        domBindingId: DomBindingId,
        coveringFilterId: FilterId? = nil,
        coveringQuestionId: QuestionId? = nil
    ) throws(ContractDecodeError) {
        guard contentRevision >= 1 else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "contentRevision",
                detail: "contentRevision must be >= 1."
            )
        }
        if (coveringFilterId == nil) != (coveringQuestionId == nil) {
            throw ContractDecodeError(
                code: .invariantViolation,
                field: "coveringFilterId",
                detail: "coveringFilterId and coveringQuestionId must both be set or both be nil."
            )
        }
        self.itemId = itemId
        self.sightingId = sightingId
        self.contentRevision = contentRevision
        self.domBindingId = domBindingId
        self.coveringFilterId = coveringFilterId
        self.coveringQuestionId = coveringQuestionId
    }
}
