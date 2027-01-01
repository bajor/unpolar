import ConsentComposition
import Darwin
import FilterSettingsComposition
import Foundation
import ModelManagementComposition
import SharedContracts
import UnpolarBundledModel
import os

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
        var total = 0.0
        for index in hidingAnswerIndices where index >= 0 && index < probabilities.count {
            total += probabilities[index].value
        }
        return total >= threshold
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
                maxStateTokens: 1_500,
                installProcessHooks: true
            )
        #endif
    }
}

/// Process-wide `.appex` inference runtime holding the resident `DecisionEngine` behind
/// `ModelManagementStoreComposition.ExtensionEngine`, bounded `2.0 MiB` LRU probability cache,
/// single serial inference executor, `latestActivationToken`, sliding-minute uncached-post cap,
/// and zero-timer `InferenceRuntimeStatsAccumulator` (`072a`, `ADR-0064`, `ADR-0072`, `ADR-0097`).
public final class ExtensionInferenceRuntime: Sendable {
    public typealias QuestionProvider =
        @Sendable (SiteId, RegistrableDomain, FilterSettingsStoreComposition.FilterRecord?)
        -> [ActiveFilterQuestionSpec]

    private struct SerialAdmissionState: Sendable {
        var slidingCap = ModelManagementStoreComposition.SlidingCapState()
        var lastDecodeMs: Int?
    }

    private struct HooksState: Sendable {
        var memoryPressureSource: (any DispatchSourceMemoryPressure)?
        var sigtermSource: (any DispatchSourceSignal)?
    }

    public let config: ExtensionInferenceRuntimeConfig
    public let engine: ModelManagementStoreComposition.ExtensionEngine
    public let probabilityLRU: ModelManagementStoreComposition.ProbabilityCache
    public let statsAccumulator: FilterSettingsStoreComposition.StatsAccumulator

    private let inferenceQueue: DispatchQueue
    private let hookQueue: DispatchQueue
    private let latestTokenLock = OSAllocatedUnfairLock<ActivationToken?>(initialState: nil)
    private let admissionLock = OSAllocatedUnfairLock(initialState: SerialAdmissionState())
    private let hooksLock = OSAllocatedUnfairLock(initialState: HooksState())
    private let questionProvider: QuestionProvider
    private let clockMs: @Sendable () -> Int64

    public init(
        engine: ModelManagementStoreComposition.ExtensionEngine,
        probabilityLRU: ModelManagementStoreComposition.ProbabilityCache? = nil,
        statsAccumulator: FilterSettingsStoreComposition.StatsAccumulator,
        config: ExtensionInferenceRuntimeConfig = .platformDefault,
        questionProvider: @escaping QuestionProvider = { _, _, _ in [] },
        clockMs: @escaping @Sendable () -> Int64 = {
            Int64(DispatchTime.now().uptimeNanoseconds / 1_000_000)
        }
    ) {
        self.config = config
        self.engine = engine
        self.probabilityLRU =
            probabilityLRU
            ?? ModelManagementStoreComposition.ProbabilityCache(
                maxEntries: 500,
                maxBytes: ModelManagementStoreComposition.ProbabilityCache.defaultMaxBytes
            )
        self.statsAccumulator = statsAccumulator
        self.inferenceQueue = DispatchQueue(
            label: "app.unpolar.extension.inference",
            qos: .userInitiated
        )
        self.hookQueue = DispatchQueue(
            label: "app.unpolar.extension.lifecycle-hooks",
            qos: .utility
        )
        self.questionProvider = questionProvider
        self.clockMs = clockMs
        if config.installProcessHooks {
            installLifecycleHooks()
        }
    }

    deinit {
        hooksLock.withLock { state in
            state.memoryPressureSource?.cancel()
            state.memoryPressureSource = nil
            state.sigtermSource?.cancel()
            state.sigtermSource = nil
        }
    }

    public var isEngineLoaded: Bool {
        engine.isLoaded
    }

    public var cachedProbabilityCount: Int {
        probabilityLRU.count
    }

    public var cachedProbabilityBytes: Int {
        probabilityLRU.estimatedBytes
    }

    public func engineFootprint() -> ModelManagementStoreComposition.EngineFootprint {
        engine.footprintSnapshot()
    }

    /// Lock-free `PreparationStamp` check outside the serial inference executor (`B3`).
    public func stampStatus() -> ModelManagementStoreComposition.StampStatus {
        engine.evaluateStampStatus()
    }

    public func currentModelReadiness() -> ModelReadiness {
        stampStatus().modelReadiness
    }

    /// Records the latest activation token outside the serial inference executor (`section 30.2`).
    public func recordActivationToken(_ incoming: ActivationToken) {
        latestTokenLock.withLock { current in
            if ModelManagementStoreComposition.AdmissionPolicy.shouldReplaceToken(
                current: current, with: incoming
            ) {
                current = incoming
            }
        }
    }

    public func isSuperseded(_ token: ActivationToken) -> Bool {
        let latest = latestTokenLock.withLock { $0 }
        return ModelManagementStoreComposition.AdmissionPolicy.isSuperseded(
            token: token, latest: latest
        )
    }

    /// Handles `WindowUpdateRequest` outside the serial inference executor (`ADR-0064` #5, `B5`).
    public func recordWindowUpdate(
        _ req: WindowUpdateRequest,
        currentGeneration: Int64,
        authorizedAndCurrent: Bool
    ) {
        recordActivationToken(req.window.token)
        statsAccumulator.syncGeneration(currentGeneration)
        if req.prefetchedEnteredViewportDelta > 0 {
            statsAccumulator.recordPrefetchedEnteredViewport(
                delta: req.prefetchedEnteredViewportDelta,
                isCurrentRevision: authorizedAndCurrent
            )
            _ = statsAccumulator.flushIfDue()
        }
    }

    /// Executes synchronous `Warmup` on the single serial inference executor, keeping
    /// `NSExtensionContext` open (`ADR-0072`, `072a`).
    public func handleWarmup(
        _ req: WarmupRequest,
        effectiveRevision: EffectiveStateRevision
    ) -> WarmupResponse {
        recordActivationToken(req.token)
        let effectiveTimeoutMs = min(config.warmupTimeoutMs, UInt64(max(1, req.warmupTimeoutMs)))
        let readiness: ModelReadiness = inferenceQueue.sync {
            if isSuperseded(req.token) {
                return currentModelReadiness()
            }
            return engine.warmup(timeoutMs: effectiveTimeoutMs)
        }
        return WarmupResponse(
            requestId: req.requestId,
            token: req.token,
            readiness: readiness,
            effectiveRevision: effectiveRevision
        )
    }

    /// Handles OS memory-pressure notification inside `.appex`: drops LRU cache immediately,
    /// unloads in-process engine when requested, records event, and flushes dirty stats (`ADR-0072`, `ADR-0097`).
    public func handleMemoryPressure(unloadEngine: Bool) {
        probabilityLRU.dropAllForMemoryPressure()
        statsAccumulator.recordMemoryCacheDrop()
        statsAccumulator.updateCacheGauges(
            currentEntries: 0,
            capacityEntries: probabilityLRU.maxEntries
        )
        if unloadEngine && engine.isLoaded {
            inferenceQueue.sync {
                engine.unload()
            }
        }
        _ = statsAccumulator.flushNowIfDirty()
    }

    /// Flushes dirty stats synchronously on `.appex` termination (`SIGTERM`, `ADR-0097`).
    public func handleProcessTermination() {
        _ = statsAccumulator.flushNowIfDirty()
    }

    @discardableResult
    public func flushStatsNow() -> Bool {
        statsAccumulator.flushNowIfDirty()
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

extension ExtensionInferenceRuntime {
    private struct SerialBatchInput {
        let req: ItemBatchRequest
        let decisionRecord: FilterSettingsStoreComposition.DecisionRecord
        let activeQuestions: [ActiveFilterQuestionSpec]
        let context: ExtensionBatchContext
        let initialRevision: EffectiveStateRevision
    }

    private struct SerialBatchOutcome {
        let effectiveRevision: EffectiveStateRevision
        let results: [BatchItemResult]
        let stateTransition: SiteStateTransition?
    }

    private struct BatchLoopState {
        var uncachedDecodesCompleted: Int = 0
        var latestRevision: EffectiveStateRevision
        var batchTransition: SiteStateTransition?
    }

    /// Executes `ItemBatch` through `InferencePort` with probability LRU caching, `DecisionSettings` v2
    /// cap/deadline/late-action enforcement, mobile 1-uncached-decode yield, post-decode durable
    /// revision & consent revalidation, and coalesced stats flushing (`072a`, `B3`–`B5`).
    public func handleItemBatch(
        _ req: ItemBatchRequest,
        context: ExtensionBatchContext
    ) throws(ContractDecodeError) -> ItemBatchResponse {
        let initialRev = try context.preferencesAuthority.currentEffectiveRevision(
            consentRevision: context.auth.consentRevision,
            modelGeneration: context.modelGeneration
        )
        if let early = try preflightBatch(req: req, context: context, initialRev: initialRev) {
            return early
        }
        let decisionRecord = readDecisionSettings(from: context.decisionSettingsStore)
        syncRuntimeSettings(req: req, decisionRecord: decisionRecord)

        guard case .ready = engine.evaluateStampStatus() else {
            return try makeUniformBatchResponse(
                req: req,
                effectiveRevision: initialRev,
                reason: .unavailable,
                stateTransition: .stopAndReveal
            )
        }

        let filterRecord = readFilterRecord(from: context.decisionSettingsStore)
        let activeQuestions = Array(
            questionProvider(req.siteId, req.domain, filterRecord).prefix(config.maxQuestionsPerItem)
        )
        let serialInput = SerialBatchInput(
            req: req,
            decisionRecord: decisionRecord,
            activeQuestions: activeQuestions,
            context: context,
            initialRevision: initialRev
        )
        let serialOutcome = try runSerialBatch(serialInput)
        statsAccumulator.updateCacheGauges(
            currentEntries: probabilityLRU.count,
            capacityEntries: decisionRecord.waitSettings.cacheEntries
        )
        _ = statsAccumulator.flushIfDue()
        return try ItemBatchResponse(
            requestId: req.requestId,
            token: req.token,
            effectiveRevision: serialOutcome.effectiveRevision,
            results: serialOutcome.results,
            stateTransition: serialOutcome.stateTransition
        )
    }

    private func preflightBatch(
        req: ItemBatchRequest,
        context: ExtensionBatchContext,
        initialRev: EffectiveStateRevision
    ) throws(ContractDecodeError) -> ItemBatchResponse? {
        guard context.auth.isAuthorized && req.expectedEffectiveRevision == initialRev else {
            return try makeUniformBatchResponse(
                req: req,
                effectiveRevision: initialRev,
                reason: .staleRevision,
                stateTransition: .stopAndReveal
            )
        }
        recordActivationToken(req.token)
        if isSuperseded(req.token) {
            return try makeUniformBatchResponse(
                req: req,
                effectiveRevision: initialRev,
                reason: .superseded,
                stateTransition: nil
            )
        }
        return nil
    }

    private func syncRuntimeSettings(
        req: ItemBatchRequest,
        decisionRecord: FilterSettingsStoreComposition.DecisionRecord
    ) {
        let waitSettings = decisionRecord.waitSettings
        probabilityLRU.updateMaxEntries(waitSettings.cacheEntries)
        statsAccumulator.syncGeneration(decisionRecord.statsResetGeneration)
        statsAccumulator.updateCacheGauges(
            currentEntries: probabilityLRU.count,
            capacityEntries: waitSettings.cacheEntries
        )
        if req.prefetchedEnteredViewportDelta > 0 {
            statsAccumulator.recordPrefetchedEnteredViewport(
                delta: req.prefetchedEnteredViewportDelta,
                isCurrentRevision: true
            )
        }
    }

    private func runSerialBatch(
        _ input: SerialBatchInput
    ) throws(ContractDecodeError) -> SerialBatchOutcome {
        let serialResult: Result<SerialBatchOutcome, ContractDecodeError> = inferenceQueue.sync {
            do throws(ContractDecodeError) {
                return .success(try executeBatchOnSerialQueue(input))
            } catch {
                return .failure(error)
            }
        }
        return try serialResult.get()
    }

    private func executeBatchOnSerialQueue(
        _ input: SerialBatchInput
    ) throws(ContractDecodeError) -> SerialBatchOutcome {
        let batchStartMs = clockMs()
        if isSuperseded(input.req.token) {
            return SerialBatchOutcome(
                effectiveRevision: input.initialRevision,
                results: try makeUndecidedResults(input.req.items, reason: .superseded),
                stateTransition: nil
            )
        }
        let loadedTuple: ModelTuple
        switch engine.ensureLoadedForBatch(timeoutMs: config.warmupTimeoutMs) {
        case .success(let tuple):
            loadedTuple = tuple
        case .failure(.unavailable(.slowDevicePause)):
            return SerialBatchOutcome(
                effectiveRevision: input.initialRevision,
                results: try makeUndecidedResults(input.req.items, reason: .deferred),
                stateTransition: nil
            )
        case .failure:
            return SerialBatchOutcome(
                effectiveRevision: input.initialRevision,
                results: try makeUndecidedResults(input.req.items, reason: .unavailable),
                stateTransition: .stopAndReveal
            )
        }
        if input.activeQuestions.isEmpty {
            return try makeAllVisibleOutcome(input)
        }

        var results: [BatchItemResult] = []
        results.reserveCapacity(input.req.items.count)
        var loopState = BatchLoopState(latestRevision: input.initialRevision)
        for item in input.req.items {
            let result = try evaluateSingleBatchItem(
                item: item,
                input: input,
                loadedTuple: loadedTuple,
                batchStartMs: batchStartMs,
                loopState: &loopState
            )
            results.append(result)
        }
        return SerialBatchOutcome(
            effectiveRevision: loopState.latestRevision,
            results: results,
            stateTransition: loopState.batchTransition
        )
    }

    private func makeAllVisibleOutcome(
        _ input: SerialBatchInput
    ) throws(ContractDecodeError) -> SerialBatchOutcome {
        var visibleResults: [BatchItemResult] = []
        visibleResults.reserveCapacity(input.req.items.count)
        for item in input.req.items {
            visibleResults.append(
                try BatchItemResult(
                    itemId: item.itemId,
                    sightingId: item.sightingId,
                    contentRevision: item.contentRevision,
                    decision: .visible(observations: [])
                )
            )
        }
        return SerialBatchOutcome(
            effectiveRevision: input.initialRevision,
            results: visibleResults,
            stateTransition: nil
        )
    }

    private func evaluateSingleBatchItem(
        item: BatchItem,
        input: SerialBatchInput,
        loadedTuple: ModelTuple,
        batchStartMs: Int64,
        loopState: inout BatchLoopState
    ) throws(ContractDecodeError) -> BatchItemResult {
        if isSuperseded(input.req.token) {
            return try makeUndecidedResult(item, reason: .superseded)
        }
        if let cachedDecision = tryEvaluateFromCache(
            item: item,
            siteId: input.req.siteId,
            modelTuple: loadedTuple,
            activeQuestions: input.activeQuestions
        ) {
            return try BatchItemResult(
                itemId: item.itemId,
                sightingId: item.sightingId,
                contentRevision: item.contentRevision,
                decision: cachedDecision
            )
        }
        if config.isMobilePlatform && loopState.uncachedDecodesCompleted >= 1 {
            return try makeUndecidedResult(item, reason: .deferred)
        }
        return try decodeAndFinalizeItem(
            item: item,
            input: input,
            loadedTuple: loadedTuple,
            batchStartMs: batchStartMs,
            loopState: &loopState
        )
    }

    private func decodeAndFinalizeItem(
        item: BatchItem,
        input: SerialBatchInput,
        loadedTuple: ModelTuple,
        batchStartMs: Int64,
        loopState: inout BatchLoopState
    ) throws(ContractDecodeError) -> BatchItemResult {
        let nowBeforeDecode = clockMs()
        let remainingMs = item.remainingMs.milliseconds - Int(max(0, nowBeforeDecode - batchStartMs))
        if let rejected = try checkUncachedAdmission(
            item: item, remainingMs: remainingMs, nowMs: nowBeforeDecode, decisionRecord: input.decisionRecord
        ) {
            return rejected
        }

        let decodeStartMs = clockMs()
        let evaluated = decodeUncachedItem(
            item: item, siteId: input.req.siteId, modelTuple: loadedTuple,
            activeQuestions: input.activeQuestions
        )
        let decodeDurationMs = max(1, Int(clockMs() - decodeStartMs))
        loopState.uncachedDecodesCompleted += 1
        admissionLock.withLock { $0.lastDecodeMs = decodeDurationMs }

        let postAuth = input.context.consentAuthority.currentAuthorization()
        let postRev =
            (try? input.context.preferencesAuthority.currentEffectiveRevision(
                consentRevision: postAuth.consentRevision,
                modelGeneration: input.context.modelGeneration
            )) ?? input.initialRevision
        if !postAuth.isAuthorized || postRev != input.req.expectedEffectiveRevision {
            loopState.latestRevision = postRev
            loopState.batchTransition = .stopAndReveal
            return try makeUndecidedResult(item, reason: .staleRevision)
        }
        guard let decision = evaluated else {
            return try makeUndecidedResult(item, reason: .unavailable)
        }
        return try applyPostDecodeTimeliness(
            item: item,
            decision: decision,
            remainingMs: remainingMs,
            decodeDurationMs: decodeDurationMs,
            lateAction: input.decisionRecord.waitSettings.lateDecisionAction
        )
    }

    private func checkUncachedAdmission(
        item: BatchItem,
        remainingMs: Int,
        nowMs: Int64,
        decisionRecord: FilterSettingsStoreComposition.DecisionRecord
    ) throws(ContractDecodeError) -> BatchItemResult? {
        let admission = evaluateUncachedAdmission(
            remainingMs: remainingMs, nowMs: nowMs, decisionRecord: decisionRecord
        )
        switch admission {
        case .expiredBeforeStart, .predictiveDrop:
            statsAccumulator.recordExpiredBeforeStart()
            return try makeUndecidedResult(item, reason: .expired)
        case .capReached:
            statsAccumulator.recordCapReached()
            return try makeUndecidedResult(item, reason: .capReached)
        case .admit:
            return nil
        }
    }

    private func applyPostDecodeTimeliness(
        item: BatchItem,
        decision: ItemDecision,
        remainingMs: Int,
        decodeDurationMs: Int,
        lateAction: LateDecisionAction
    ) throws(ContractDecodeError) -> BatchItemResult {
        let completion = ModelManagementStoreComposition.AdmissionPolicy.decideAfterDecode(
            remainingMs: remainingMs,
            elapsedMs: decodeDurationMs,
            lateDecisionAction: lateAction
        )
        switch completion {
        case .onTime:
            statsAccumulator.recordDecode(
                durationMs: decodeDurationMs, timeliness: .onTime, isVisible: item.isVisible
            )
            return try BatchItemResult(
                itemId: item.itemId,
                sightingId: item.sightingId,
                contentRevision: item.contentRevision,
                decision: decision
            )
        case .lateCacheOnly:
            statsAccumulator.recordDecode(
                durationMs: decodeDurationMs, timeliness: .lateCacheOnly, isVisible: item.isVisible
            )
            return try makeUndecidedResult(item, reason: .lateCacheOnly)
        case .lateDimWhenReady:
            statsAccumulator.recordDecode(
                durationMs: decodeDurationMs, timeliness: .lateDimmed, isVisible: item.isVisible
            )
            return try BatchItemResult(
                itemId: item.itemId,
                sightingId: item.sightingId,
                contentRevision: item.contentRevision,
                decision: decision
            )
        }
    }

    private func makeCacheKey(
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

    private func tryEvaluateFromCache(
        item: BatchItem,
        siteId: SiteId,
        modelTuple: ModelTuple,
        activeQuestions: [ActiveFilterQuestionSpec]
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
                statsAccumulator.recordCacheActivity(hits: 1)
                return .covered(
                    byFilterId: spec.filterId, questionId: spec.questionId, observations: observations)
            }
        }
        statsAccumulator.recordCacheActivity(hits: 1)
        return .visible(observations: observations)
    }

    private func evaluateUncachedAdmission(
        remainingMs: Int,
        nowMs: Int64,
        decisionRecord: FilterSettingsStoreComposition.DecisionRecord
    ) -> ModelManagementStoreComposition.PreDecodeDecision {
        let waitSettings = decisionRecord.waitSettings
        return admissionLock.withLock { state in
            let currentPruned = state.slidingCap.pruned(nowMs: nowMs)
            state.slidingCap = currentPruned
            let capHasRoom =
                currentPruned.admittedTimestampsMs.count < max(1, waitSettings.classificationCapPerMinute)
            let decision = ModelManagementStoreComposition.AdmissionPolicy.decideBeforeDecode(
                remainingMs: remainingMs,
                lastDecodeMs: state.lastDecodeMs,
                lateDecisionAction: waitSettings.lateDecisionAction,
                capAllowed: capHasRoom
            )
            if decision == .admit {
                let (_, updated) = state.slidingCap.evaluateAdmission(
                    nowMs: nowMs,
                    capPerMinute: waitSettings.classificationCapPerMinute
                )
                state.slidingCap = updated
            }
            return decision
        }
    }

    private func decodeUncachedItem(
        item: BatchItem,
        siteId: SiteId,
        modelTuple: ModelTuple,
        activeQuestions: [ActiveFilterQuestionSpec]
    ) -> ItemDecision? {
        try? engine.withPrefilledState(
            item: item.item,
            siteId: siteId,
            maxStateTokens: config.maxStateTokens,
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
            probabilityLRU.put(
                storeKey,
                entry: ModelManagementStoreComposition.CacheEntry(
                    probabilities: answered.probabilities,
                    questionDigest: answered.questionDigest,
                    modelTupleSha256: answered.modelTupleSha256,
                    language: resolvedLang,
                    keyEstimatedBytes: storeKey.estimatedBytes
                )
            )
            if spec.covers(answered.probabilities) {
                return .covered(
                    byFilterId: spec.filterId, questionId: spec.questionId, observations: observations)
            }
        }
        return .visible(observations: observations)
    }

    private func readDecisionSettings(
        from stores: FilterSettingsStoreComposition.Stores
    ) -> FilterSettingsStoreComposition.DecisionRecord {
        if case .success(.present(let record)) = stores.decisionSettings.read() {
            return record
        }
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

    private func readFilterRecord(
        from stores: FilterSettingsStoreComposition.Stores
    ) -> FilterSettingsStoreComposition.FilterRecord? {
        if case .success(.present(let record)) = stores.filterRevision.read() {
            return record
        }
        return nil
    }

    private func makeUndecidedResult(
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

    private func makeUndecidedResults(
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

    private func makeUniformBatchResponse(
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

    private func installLifecycleHooks() {
        let memorySource = DispatchSource.makeMemoryPressureSource(
            eventMask: [.warning, .critical],
            queue: hookQueue
        )
        memorySource.setEventHandler { [weak self] in
            guard let self else { return }
            let event = memorySource.data
            let shouldUnload = self.config.isMobilePlatform || event.contains(.critical)
            self.handleMemoryPressure(unloadEngine: shouldUnload)
        }
        memorySource.resume()

        let termSource = DispatchSource.makeSignalSource(signal: SIGTERM, queue: hookQueue)
        termSource.setEventHandler { [weak self] in
            self?.handleProcessTermination()
        }
        termSource.resume()

        hooksLock.withLock { state in
            state.memoryPressureSource = memorySource
            state.sigtermSource = termSource
        }
    }
}
