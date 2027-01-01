import ConsentComposition
import Darwin
import FilterSettingsComposition
import Foundation
import ModelManagementComposition
import SharedContracts
import UnpolarBundledModel
import os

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
        var pressureUnloadGeneration: UInt64 = 0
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
    private let crashMarkerRecorder: ExtensionCrashMarkerRecorder?

    public init(
        engine: ModelManagementStoreComposition.ExtensionEngine,
        probabilityLRU: ModelManagementStoreComposition.ProbabilityCache? = nil,
        statsAccumulator: FilterSettingsStoreComposition.StatsAccumulator,
        config: ExtensionInferenceRuntimeConfig = .platformDefault,
        questionProvider: @escaping QuestionProvider = { _, _, _ in [] },
        clockMs: @escaping @Sendable () -> Int64 = {
            Int64(DispatchTime.now().uptimeNanoseconds / 1_000_000)
        },
        crashMarkerRecorder: ExtensionCrashMarkerRecorder? = nil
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
        self.crashMarkerRecorder = crashMarkerRecorder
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
        currentGeneration: Int64?,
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
    /// `NSExtensionContext` open (`ADR-0072`, `072a`). Revalidates consent and
    /// `expectedEffectiveRevision` both before queueing and on the serial executor before loading.
    public func handleWarmup(
        _ req: WarmupRequest,
        context: ExtensionBatchContext
    ) throws(ContractDecodeError) -> WarmupResponse {
        let initialRev = try context.preferencesAuthority.currentEffectiveRevision(
            consentRevision: context.auth.consentRevision,
            modelGeneration: context.modelGeneration
        )
        guard context.auth.isAuthorized && req.expectedEffectiveRevision == initialRev else {
            return WarmupResponse(
                requestId: req.requestId,
                token: req.token,
                readiness: context.auth.isAuthorized ? currentModelReadiness() : .needsPreparation,
                effectiveRevision: initialRev
            )
        }
        recordActivationToken(req.token)
        let effectiveTimeoutMs = min(config.warmupTimeoutMs, UInt64(max(1, req.warmupTimeoutMs)))
        let outcome: (ModelReadiness, EffectiveStateRevision) = inferenceQueue.sync {
            let currentAuth = context.consentAuthority.currentAuthorization()
            let currentRev =
                (try? context.preferencesAuthority.currentEffectiveRevision(
                    consentRevision: currentAuth.consentRevision,
                    modelGeneration: context.modelGeneration
                )) ?? initialRev
            guard currentAuth.isAuthorized && req.expectedEffectiveRevision == currentRev else {
                let readiness: ModelReadiness =
                    currentAuth.isAuthorized ? currentModelReadiness() : .needsPreparation
                return (readiness, currentRev)
            }
            if isSuperseded(req.token) {
                return (currentModelReadiness(), currentRev)
            }
            let unloadGenBefore = admissionLock.withLock { $0.pressureUnloadGeneration }
            let loaded = recordWithCrashMarker(.load) {
                engine.warmup(timeoutMs: effectiveTimeoutMs)
            }
            if admissionLock.withLock({ $0.pressureUnloadGeneration }) != unloadGenBefore {
                engine.unload()
                return (.warmingUp, currentRev)
            }
            return (loaded, currentRev)
        }
        return WarmupResponse(
            requestId: req.requestId,
            token: req.token,
            readiness: outcome.0,
            effectiveRevision: outcome.1
        )
    }

    /// Handles OS memory-pressure notification inside `.appex`: drops LRU cache immediately,
    /// records/executes unconditional unload on the serial executor when requested (even during
    /// an in-flight cold load), records event, and flushes dirty stats (`ADR-0072`, `ADR-0097`).
    public func handleMemoryPressure(unloadEngine: Bool) {
        let dropped = probabilityLRU.dropAllForMemoryPressure()
        if dropped > 0 {
            statsAccumulator.recordCacheActivity(evictions: Int64(dropped))
        }
        statsAccumulator.recordMemoryCacheDrop()
        statsAccumulator.updateCacheGauges(
            currentEntries: 0,
            capacityEntries: probabilityLRU.maxEntries
        )
        if unloadEngine {
            admissionLock.withLock { $0.pressureUnloadGeneration &+= 1 }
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

extension ExtensionInferenceRuntime {
    private struct SerialBatchInput {
        let req: ItemBatchRequest
        let decisionRecord: FilterSettingsStoreComposition.DecisionRecord
        let activeQuestions: [ActiveFilterQuestionSpec]
        let context: ExtensionBatchContext
        let initialRevision: EffectiveStateRevision
        let arrivalMs: Int64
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
        var invalidated: Bool = false
    }

    /// Executes `ItemBatch` through `InferencePort` with probability LRU caching, `DecisionSettings` v2
    /// cap/deadline/late-action enforcement, mobile 1-uncached-decode yield, post-decode durable
    /// revision & consent revalidation, and coalesced stats flushing (`072a`, `B3`–`B5`).
    public func handleItemBatch(
        _ req: ItemBatchRequest,
        context: ExtensionBatchContext
    ) throws(ContractDecodeError) -> ItemBatchResponse {
        let arrivalMs = clockMs()
        let initialRev = try context.preferencesAuthority.currentEffectiveRevision(
            consentRevision: context.auth.consentRevision,
            modelGeneration: context.modelGeneration
        )
        if let early = try preflightBatch(req: req, context: context, initialRev: initialRev) {
            return early
        }
        let decisionSnapshot = readDecisionSettings(from: context.decisionSettingsStore)
        if let stale = try checkDecisionSnapshotDrift(
            req: req, snapshot: decisionSnapshot, context: context, initialRev: initialRev
        ) {
            return stale
        }
        let decisionRecord = decisionSnapshot.record
        syncRuntimeSettings(req: req, snapshot: decisionSnapshot)
        guard case .ready(let activeTuple) = engine.evaluateStampStatus() else {
            return try makeUniformBatchResponse(
                req: req, effectiveRevision: initialRev, reason: .unavailable, stateTransition: .stopAndReveal
            )
        }
        let activeQuestions = Array(
            questionProvider(req.siteId, req.domain, readFilterRecord(from: context.decisionSettingsStore))
                .prefix(config.maxQuestionsPerItem)
        )
        if !activeQuestions.isEmpty {
            let fastPath = try tryResolveAllCachedFastPath(
                req: req, activeTuple: activeTuple, activeQuestions: activeQuestions,
                context: context, initialRev: initialRev
            )
            if let fastPath {
                finalizeStatsAndFlush(capacityEntries: decisionRecord.waitSettings.cacheEntries)
                return fastPath
            }
        }
        let serialInput = SerialBatchInput(
            req: req, decisionRecord: decisionRecord, activeQuestions: activeQuestions,
            context: context, initialRevision: initialRev, arrivalMs: arrivalMs
        )
        let serialOutcome = try runSerialBatch(serialInput)
        finalizeStatsAndFlush(capacityEntries: decisionRecord.waitSettings.cacheEntries)
        return try ItemBatchResponse(
            requestId: req.requestId, token: req.token, effectiveRevision: serialOutcome.effectiveRevision,
            results: serialOutcome.results, stateTransition: serialOutcome.stateTransition
        )
    }

    private func checkDecisionSnapshotDrift(
        req: ItemBatchRequest,
        snapshot: DecisionSettingsSnapshot,
        context: ExtensionBatchContext,
        initialRev: EffectiveStateRevision
    ) throws(ContractDecodeError) -> ItemBatchResponse? {
        let revDrifted =
            snapshot.wasReadSuccessful
            && snapshot.record.decisionSettingsRevision
                != req.expectedEffectiveRevision.decisionSettingsRevision
        guard revDrifted else { return nil }
        let latestRev =
            (try? context.preferencesAuthority.currentEffectiveRevision(
                consentRevision: context.auth.consentRevision,
                modelGeneration: context.modelGeneration
            )) ?? initialRev
        return try makeUniformBatchResponse(
            req: req, effectiveRevision: latestRev, reason: .staleRevision,
            stateTransition: .stopAndReveal
        )
    }

    private func finalizeStatsAndFlush(capacityEntries: Int) {
        statsAccumulator.updateCacheGauges(
            currentEntries: probabilityLRU.count,
            capacityEntries: capacityEntries
        )
        _ = statsAccumulator.flushIfDue()
    }

    private func tryResolveAllCachedFastPath(
        req: ItemBatchRequest,
        activeTuple: ModelTuple,
        activeQuestions: [ActiveFilterQuestionSpec],
        context: ExtensionBatchContext,
        initialRev: EffectiveStateRevision
    ) throws(ContractDecodeError) -> ItemBatchResponse? {
        var resolvedResults: [BatchItemResult] = []
        resolvedResults.reserveCapacity(req.items.count)
        for item in req.items {
            guard
                let decision = tryEvaluateFromCache(
                    item: item,
                    siteId: req.siteId,
                    modelTuple: activeTuple,
                    activeQuestions: activeQuestions,
                    recordHitOnMatch: false
                )
            else {
                return nil
            }
            resolvedResults.append(
                try BatchItemResult(
                    itemId: item.itemId,
                    sightingId: item.sightingId,
                    contentRevision: item.contentRevision,
                    decision: decision
                )
            )
        }
        if let invalidated = revalidateConsentAndRevision(
            expectedRevision: req.expectedEffectiveRevision, context: context, fallbackRevision: initialRev
        ) {
            return try makeUniformBatchResponse(
                req: req,
                effectiveRevision: invalidated,
                reason: .staleRevision,
                stateTransition: .stopAndReveal
            )
        }
        if !resolvedResults.isEmpty {
            statsAccumulator.recordCacheActivity(hits: Int64(resolvedResults.count))
        }
        return try ItemBatchResponse(
            requestId: req.requestId,
            token: req.token,
            effectiveRevision: initialRev,
            results: resolvedResults,
            stateTransition: nil
        )
    }

    private func revalidateConsentAndRevision(
        expectedRevision: EffectiveStateRevision,
        context: ExtensionBatchContext,
        fallbackRevision: EffectiveStateRevision
    ) -> EffectiveStateRevision? {
        let currentAuth = context.consentAuthority.currentAuthorization()
        let currentRev =
            (try? context.preferencesAuthority.currentEffectiveRevision(
                consentRevision: currentAuth.consentRevision,
                modelGeneration: context.modelGeneration
            )) ?? fallbackRevision
        if !currentAuth.isAuthorized || currentRev != expectedRevision {
            return currentRev
        }
        return nil
    }

    private func recordWithCrashMarker<Result>(
        _ phase: RuntimeCrashMarkerPhase,
        _ body: () throws -> Result
    ) rethrows -> Result {
        if let crashMarkerRecorder {
            return try crashMarkerRecorder.withPhase(phase, body)
        }
        return try body()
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
        snapshot: DecisionSettingsSnapshot
    ) {
        let waitSettings = snapshot.record.waitSettings
        let evicted = probabilityLRU.updateMaxEntries(waitSettings.cacheEntries)
        statsAccumulator.syncGeneration(snapshot.observedGeneration)
        if evicted > 0 {
            statsAccumulator.recordCacheActivity(evictions: Int64(evicted))
        }
        statsAccumulator.updateCacheGauges(
            currentEntries: probabilityLRU.count,
            capacityEntries: waitSettings.cacheEntries
        )
        let matchesSnapshotRevision =
            snapshot.wasReadSuccessful
            && snapshot.record.decisionSettingsRevision
                == req.expectedEffectiveRevision.decisionSettingsRevision
        if req.prefetchedEnteredViewportDelta > 0 && matchesSnapshotRevision {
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
        if let early = try preflightQueuedBatch(input) { return early }
        let unloadGenBeforeLoad = admissionLock.withLock { $0.pressureUnloadGeneration }
        let loadResult = recordWithCrashMarker(.load) {
            engine.ensureLoadedForBatch(timeoutMs: config.warmupTimeoutMs)
        }
        if admissionLock.withLock({ $0.pressureUnloadGeneration }) != unloadGenBeforeLoad {
            engine.unload()
            return SerialBatchOutcome(
                effectiveRevision: input.initialRevision,
                results: try makeUndecidedResults(input.req.items, reason: .deferred),
                stateTransition: nil
            )
        }
        let loadedTuple: ModelTuple
        switch loadResult {
        case .success(let tuple):
            loadedTuple = tuple
        case .failure(let status):
            return try makeLoadFailureOutcome(input, status: status)
        }
        if let early = try preflightQueuedBatch(input) { return early }
        if input.activeQuestions.isEmpty {
            return try makeAllVisibleOutcome(input)
        }
        var results: [BatchItemResult] = []
        results.reserveCapacity(input.req.items.count)
        var loopState = BatchLoopState(latestRevision: input.initialRevision)
        for item in input.req.items {
            if loopState.invalidated {
                results.append(try makeUndecidedResult(item, reason: .staleRevision))
                continue
            }
            results.append(
                try evaluateSingleBatchItem(
                    item: item, input: input, loadedTuple: loadedTuple, loopState: &loopState
                )
            )
        }
        return SerialBatchOutcome(
            effectiveRevision: loopState.latestRevision,
            results: results,
            stateTransition: loopState.batchTransition
        )
    }

    private func preflightQueuedBatch(
        _ input: SerialBatchInput
    ) throws(ContractDecodeError) -> SerialBatchOutcome? {
        if let invalidatedRev = revalidateConsentAndRevision(
            expectedRevision: input.req.expectedEffectiveRevision,
            context: input.context,
            fallbackRevision: input.initialRevision
        ) {
            return SerialBatchOutcome(
                effectiveRevision: invalidatedRev,
                results: try makeUndecidedResults(input.req.items, reason: .staleRevision),
                stateTransition: .stopAndReveal
            )
        }
        if isSuperseded(input.req.token) {
            return SerialBatchOutcome(
                effectiveRevision: input.initialRevision,
                results: try makeUndecidedResults(input.req.items, reason: .superseded),
                stateTransition: nil
            )
        }
        return nil
    }

    private func makeLoadFailureOutcome(
        _ input: SerialBatchInput,
        status: ModelManagementStoreComposition.StampStatus
    ) throws(ContractDecodeError) -> SerialBatchOutcome {
        if case .unavailable(.slowDevicePause) = status {
            return SerialBatchOutcome(
                effectiveRevision: input.initialRevision,
                results: try makeUndecidedResults(input.req.items, reason: .deferred),
                stateTransition: nil
            )
        }
        return SerialBatchOutcome(
            effectiveRevision: input.initialRevision,
            results: try makeUndecidedResults(input.req.items, reason: .unavailable),
            stateTransition: .stopAndReveal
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
        loopState: inout BatchLoopState
    ) throws(ContractDecodeError) -> BatchItemResult {
        if isSuperseded(input.req.token) {
            return try makeUndecidedResult(item, reason: .superseded)
        }
        if let cachedDecision = tryEvaluateFromCache(
            item: item,
            siteId: input.req.siteId,
            modelTuple: loadedTuple,
            activeQuestions: input.activeQuestions,
            recordHitOnMatch: true
        ) {
            return try BatchItemResult(
                itemId: item.itemId,
                sightingId: item.sightingId,
                contentRevision: item.contentRevision,
                decision: cachedDecision
            )
        }
        statsAccumulator.recordCacheActivity(misses: 1)
        if config.isMobilePlatform && loopState.uncachedDecodesCompleted >= 1 {
            return try makeUndecidedResult(item, reason: .deferred)
        }
        return try decodeAndFinalizeItem(
            item: item,
            input: input,
            loadedTuple: loadedTuple,
            loopState: &loopState
        )
    }

    private func decodeAndFinalizeItem(
        item: BatchItem,
        input: SerialBatchInput,
        loadedTuple: ModelTuple,
        loopState: inout BatchLoopState
    ) throws(ContractDecodeError) -> BatchItemResult {
        let nowBeforeDecode = clockMs()
        let clampedRemaining = min(
            item.remainingMs.milliseconds, input.decisionRecord.waitSettings.timeoutMs)
        let remainingMs = clampedRemaining - Int(max(0, nowBeforeDecode - input.arrivalMs))
        if let rejected = try checkUncachedAdmission(
            item: item, remainingMs: remainingMs, nowMs: nowBeforeDecode, decisionRecord: input.decisionRecord
        ) {
            return rejected
        }

        let decodeStartMs = clockMs()
        let evaluated = recordWithCrashMarker(.decode) {
            decodeUncachedItem(
                item: item,
                siteId: input.req.siteId,
                modelTuple: loadedTuple,
                activeQuestions: input.activeQuestions
            )
        }
        let decodeDurationMs = max(1, Int(clockMs() - decodeStartMs))
        loopState.uncachedDecodesCompleted += 1
        admissionLock.withLock { $0.lastDecodeMs = decodeDurationMs }

        if let postRev = revalidateConsentAndRevision(
            expectedRevision: input.req.expectedEffectiveRevision,
            context: input.context,
            fallbackRevision: input.initialRevision
        ) {
            loopState.latestRevision = postRev
            loopState.batchTransition = .stopAndReveal
            loopState.invalidated = true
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

        Darwin.signal(SIGTERM, SIG_IGN)
        let termSource = DispatchSource.makeSignalSource(signal: SIGTERM, queue: hookQueue)
        termSource.setEventHandler { [weak self] in
            self?.handleProcessTermination()
            Darwin.signal(SIGTERM, SIG_DFL)
            Darwin.raise(SIGTERM)
        }
        termSource.resume()

        hooksLock.withLock { state in
            state.memoryPressureSource = memorySource
            state.sigtermSource = termSource
        }
    }
}
