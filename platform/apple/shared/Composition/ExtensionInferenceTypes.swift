import ConsentComposition
import Darwin
import FilterSettingsComposition
import Foundation
import ModelManagementComposition
import SharedContracts

/// Active question specification evaluated against `InferencePort` calibrated probabilities (`072a`, `B4`).
public struct ActiveFilterQuestionSpec: Equatable, Sendable {
    public let filterId: FilterId
    public let questionId: QuestionId
    public let promptQuestion: PromptQuestion
    public let hidingAnswerIndices: Set<Int>
    public let threshold: Double

    public init(
        filterId: FilterId,
        questionId: QuestionId,
        promptQuestion: PromptQuestion,
        hidingAnswerIndices: Set<Int>,
        threshold: Double = 0.5
    ) {
        self.filterId = filterId
        self.questionId = questionId
        self.promptQuestion = promptQuestion
        self.hidingAnswerIndices = hidingAnswerIndices
        self.threshold = threshold
    }

    public func covers(_ probabilities: [Probability]) -> Bool {
        FilterGate.covers(
            probabilities: probabilities,
            hidingAnswerIndices: hidingAnswerIndices,
            threshold: threshold
        )
    }
}

/// Best-effort in-flight `RuntimeCrashMarker` recorder bracketing native engine load and decode (`031`, `072a`).
public struct ExtensionCrashMarkerRecorder: Sendable {
    private let writePhase: @Sendable (RuntimeCrashMarkerPhase) -> Void
    private let clearMarker: @Sendable () -> Void

    public init(
        writePhase: @escaping @Sendable (RuntimeCrashMarkerPhase) -> Void,
        clearMarker: @escaping @Sendable () -> Void
    ) {
        self.writePhase = writePhase
        self.clearMarker = clearMarker
    }

    public init(appGroup: AppGroupStore) {
        let bootSession = UUID().uuidString
        self.writePhase = { phase in
            let marker = RuntimeCrashMarker(
                pid: getpid(),
                bootSessionId: bootSession,
                phase: phase,
                startedAtEpochMs: Int64(Date().timeIntervalSince1970 * 1_000)
            )
            _ = appGroup.writeCrashMarker(marker)
        }
        self.clearMarker = {
            _ = appGroup.clearCrashMarker()
        }
    }

    public func withPhase<Result>(
        _ phase: RuntimeCrashMarkerPhase,
        _ body: () throws -> Result
    ) rethrows -> Result {
        writePhase(phase)
        defer { clearMarker() }
        return try body()
    }
}

/// Platform scheduling configuration for `ExtensionInferenceRuntime` (`072a`, `ADR-0066`, `ADR-0072`).
public struct ExtensionInferenceRuntimeConfig: Equatable, Sendable {
    public let isMobilePlatform: Bool
    public let warmupTimeoutMs: UInt64
    public let maxQuestionsPerItem: Int
    public let maxStateTokens: Int
    public let installProcessHooks: Bool

    public init(
        isMobilePlatform: Bool,
        warmupTimeoutMs: UInt64,
        maxQuestionsPerItem: Int,
        maxStateTokens: Int,
        installProcessHooks: Bool = false
    ) {
        self.isMobilePlatform = isMobilePlatform
        self.warmupTimeoutMs = warmupTimeoutMs
        self.maxQuestionsPerItem = max(1, maxQuestionsPerItem)
        self.maxStateTokens = max(1, maxStateTokens)
        self.installProcessHooks = installProcessHooks
    }

    public static var platformDefault: ExtensionInferenceRuntimeConfig {
        #if os(iOS)
            return ExtensionInferenceRuntimeConfig(
                isMobilePlatform: true,
                warmupTimeoutMs: 3_000,
                maxQuestionsPerItem: 3,
                maxStateTokens: 600,
                installProcessHooks: true
            )
        #else
            return ExtensionInferenceRuntimeConfig(
                isMobilePlatform: false,
                warmupTimeoutMs: 15_000,
                maxQuestionsPerItem: 9,
                maxStateTokens: 600,
                installProcessHooks: true
            )
        #endif
    }
}

/// Request-scoped authorities and stores passed into `ExtensionInferenceRuntime.handleItemBatch`.
public struct ExtensionBatchContext: Sendable {
    public let auth: ConsentStoreComposition.AuthorizationOutcome
    public let consentAuthority: ConsentStoreComposition.Authority
    public let preferencesAuthority: FilterSettingsStoreComposition.StateAuthority
    public let decisionSettingsStore: FilterSettingsStoreComposition.Stores
    public let modelGeneration: Int64

    public init(
        auth: ConsentStoreComposition.AuthorizationOutcome,
        consentAuthority: ConsentStoreComposition.Authority,
        preferencesAuthority: FilterSettingsStoreComposition.StateAuthority,
        decisionSettingsStore: FilterSettingsStoreComposition.Stores,
        modelGeneration: Int64
    ) {
        self.auth = auth
        self.consentAuthority = consentAuthority
        self.preferencesAuthority = preferencesAuthority
        self.decisionSettingsStore = decisionSettingsStore
        self.modelGeneration = modelGeneration
    }
}

struct DecisionSettingsSnapshot {
    let record: FilterSettingsStoreComposition.DecisionRecord
    let observedGeneration: Int64?
    let wasReadSuccessful: Bool
}

extension ExtensionInferenceRuntime {
    func readDecisionSettings(
        from stores: FilterSettingsStoreComposition.Stores
    ) -> DecisionSettingsSnapshot {
        switch stores.decisionSettings.read() {
        case .success(.present(let record)):
            return DecisionSettingsSnapshot(
                record: record, observedGeneration: record.statsResetGeneration, wasReadSuccessful: true)
        case .success(.absent):
            return DecisionSettingsSnapshot(
                record: makeDefaultDecisionRecord(), observedGeneration: 0, wasReadSuccessful: true)
        case .failure:
            return DecisionSettingsSnapshot(
                record: makeDefaultDecisionRecord(), observedGeneration: nil, wasReadSuccessful: false)
        }
    }

    func makeDefaultDecisionRecord() -> FilterSettingsStoreComposition.DecisionRecord {
        guard
            let defaultWait = try? FilterSettingsStoreComposition.DecisionBounds.r1Default
                .defaultWaitSettings(),
            let fallback = try? FilterSettingsStoreComposition.DecisionRecord(
                decisionSettingsRevision: 0,
                statsResetGeneration: 0,
                waitSettings: defaultWait
            )
        else {
            preconditionFailure("R1 default DecisionSettingsRecord must always construct")
        }
        return fallback
    }

    func readFilterRecord(
        from stores: FilterSettingsStoreComposition.Stores
    ) -> FilterSettingsStoreComposition.FilterRecord? {
        if case .success(.present(let record)) = stores.filterRevision.read() {
            return record
        }
        return nil
    }

    func makeUndecidedResult(
        _ item: BatchItem,
        reason: UndecidedReason
    ) throws(ContractDecodeError) -> BatchItemResult {
        try BatchItemResult(
            itemId: item.itemId,
            sightingId: item.sightingId,
            contentRevision: item.contentRevision,
            decision: .undecided(reason)
        )
    }

    func makeUndecidedResults(
        _ items: [BatchItem],
        reason: UndecidedReason
    ) throws(ContractDecodeError) -> [BatchItemResult] {
        var results: [BatchItemResult] = []
        results.reserveCapacity(items.count)
        for item in items {
            results.append(try makeUndecidedResult(item, reason: reason))
        }
        return results
    }

    func makeUniformBatchResponse(
        req: ItemBatchRequest,
        effectiveRevision: EffectiveStateRevision,
        reason: UndecidedReason,
        stateTransition: SiteStateTransition?
    ) throws(ContractDecodeError) -> ItemBatchResponse {
        let results = try makeUndecidedResults(req.items, reason: reason)
        return try ItemBatchResponse(
            requestId: req.requestId,
            token: req.token,
            effectiveRevision: effectiveRevision,
            results: results,
            stateTransition: stateTransition
        )
    }

    func makeCacheKey(
        siteId: SiteId,
        item: BoundedItem,
        questionDigest: SHA256Digest,
        language: PromptLanguage,
        modelTupleHash: SHA256Digest
    ) -> ProbabilityCacheKey {
        ProbabilityCacheKey(
            siteId: siteId,
            itemDigest: item.itemDigest,
            contextRevision: item.contextRevision,
            normalizationRevision: item.normalizationRevision,
            questionDigest: questionDigest,
            language: language,
            modelTupleHash: modelTupleHash
        )
    }

    func tryEvaluateFromCache(
        item: BatchItem,
        siteId: SiteId,
        modelTuple: ModelTuple,
        activeQuestions: [ActiveFilterQuestionSpec],
        recordHitOnMatch: Bool
    ) -> ItemDecision? {
        var observations: [FilterObservation] = []
        observations.reserveCapacity(activeQuestions.count)
        for spec in activeQuestions {
            let language = engine.detectLanguage(
                stateText: item.item.stateText,
                questionText: spec.promptQuestion.question
            )
            let key = makeCacheKey(
                siteId: siteId,
                item: item.item,
                questionDigest: spec.promptQuestion.questionDigest,
                language: language,
                modelTupleHash: modelTuple.tupleSha256
            )
            guard let cached = probabilityLRU.get(key), let obs = cached.toFilterObservation() else {
                return nil
            }
            observations.append(obs)
            if spec.covers(cached.probabilities) {
                if recordHitOnMatch { statsAccumulator.recordCacheActivity(hits: 1) }
                return .covered(
                    byFilterId: spec.filterId, questionId: spec.questionId, observations: observations)
            }
        }
        if recordHitOnMatch { statsAccumulator.recordCacheActivity(hits: 1) }
        return .visible(observations: observations)
    }

    func decodeUncachedItem(
        item: BatchItem,
        siteId: SiteId,
        modelTuple: ModelTuple,
        activeQuestions: [ActiveFilterQuestionSpec]
    ) -> ItemDecision? {
        let effectiveStateTokens = min(config.maxStateTokens, engine.recommendedMaxStateTokens())
        return try? engine.withPrefilledState(
            item: item.item,
            siteId: siteId,
            maxStateTokens: effectiveStateTokens,
            modelTuple: modelTuple
        ) { session in
            evaluateQuestionsInSession(
                session: session,
                item: item.item,
                siteId: siteId,
                modelTuple: modelTuple,
                activeQuestions: activeQuestions
            )
        }
    }

    private func evaluateQuestionsInSession(
        session: any InferenceStateSession,
        item: BoundedItem,
        siteId: SiteId,
        modelTuple: ModelTuple,
        activeQuestions: [ActiveFilterQuestionSpec]
    ) -> ItemDecision? {
        var observations: [FilterObservation] = []
        observations.reserveCapacity(activeQuestions.count)
        for spec in activeQuestions {
            let language = engine.detectLanguage(
                stateText: item.stateText, questionText: spec.promptQuestion.question)
            let cacheKey = makeCacheKey(
                siteId: siteId,
                item: item,
                questionDigest: spec.promptQuestion.questionDigest,
                language: language,
                modelTupleHash: modelTuple.tupleSha256
            )
            if let cached = probabilityLRU.get(cacheKey), let obs = cached.toFilterObservation() {
                observations.append(obs)
                if spec.covers(cached.probabilities) {
                    return .covered(
                        byFilterId: spec.filterId, questionId: spec.questionId, observations: observations)
                }
                continue
            }
            let outcome = session.askWithMetadata(question: spec.promptQuestion)
            observations.append(outcome.observation)
            guard case .answered(let answered) = outcome.observation else { return nil }
            let resolvedLang = outcome.language ?? language
            let storeKey = makeCacheKey(
                siteId: siteId,
                item: item,
                questionDigest: spec.promptQuestion.questionDigest,
                language: resolvedLang,
                modelTupleHash: modelTuple.tupleSha256
            )
            let evicted = probabilityLRU.put(
                storeKey,
                entry: ModelManagementStoreComposition.CacheEntry(
                    probabilities: answered.probabilities,
                    questionDigest: answered.questionDigest,
                    modelTupleSha256: answered.modelTupleSha256,
                    language: resolvedLang,
                    keyEstimatedBytes: storeKey.estimatedBytes
                )
            )
            if evicted > 0 {
                statsAccumulator.recordCacheActivity(evictions: Int64(evicted))
            }
            if spec.covers(answered.probabilities) {
                return .covered(
                    byFilterId: spec.filterId, questionId: spec.questionId, observations: observations)
            }
        }
        return .visible(observations: observations)
    }
}
