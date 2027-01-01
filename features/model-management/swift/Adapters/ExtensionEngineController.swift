import BasalRuntime
import CoreFoundation
import DecisionContract
import Foundation
import ModelManagementDomain
import SharedContracts
import os

/// Lock-free `PreparationStamp` check outcome for `.appex` (`072a`, `B3`).
public enum ExtensionStampStatus: Error, Equatable, Sendable {
    case ready(SharedContracts.ModelTuple)
    case needsPreparation
    case locked
    case unavailable(ModelUnavailableReason)

    public var modelReadiness: ModelReadiness {
        switch self {
        case .ready:
            return .ready
        case .needsPreparation:
            return .needsPreparation
        case .locked:
            return .needsPreparation
        case .unavailable(let reason):
            return .unavailable(reason)
        }
    }
}

/// Privacy-safe engine memory footprint snapshot exposed without leaking `DecisionKit` types (`DEP-01`).
public struct ExtensionEngineFootprint: Equatable, Sendable {
    public let isLoaded: Bool
    public let physicalFootprintBytes: UInt64
    public let physicalFootprintPeakBytes: UInt64
    public let mappedModelBytes: UInt64

    public init(
        isLoaded: Bool,
        physicalFootprintBytes: UInt64,
        physicalFootprintPeakBytes: UInt64,
        mappedModelBytes: UInt64
    ) {
        self.isLoaded = isLoaded
        self.physicalFootprintBytes = physicalFootprintBytes
        self.physicalFootprintPeakBytes = physicalFootprintPeakBytes
        self.mappedModelBytes = mappedModelBytes
    }
}

private protocol ExtensionEngineBackend: Sendable {
    var isLoaded: Bool { get }
    var loadedModelTuple: SharedContracts.ModelTuple? { get }
    func loadPrepared(
        descriptor: BundledModelDescriptor,
        stamp: DecisionContract.PreparationStamp,
        timeoutMs: UInt64
    ) -> ModelReadiness
    func withPrefilledState<Result>(
        item: BoundedItem,
        siteId: SiteId,
        maxStateTokens: Int,
        modelTuple: SharedContracts.ModelTuple,
        _ body: (any InferenceStateSession) throws -> Result
    ) throws -> Result
    func unload()
    func footprintSnapshot() -> ExtensionEngineFootprint
}

/// Extension-side engine lifecycle controller encapsulating `DecisionKit` inside `model-management`
/// (`DEP-01`, `MODEL-03`, `ADR-0072`, `072a`).
///
/// Guarantees:
/// - Never calls `ModelPreparation.prepare(...)` (the handler never prepares an artifact itself).
/// - Compares the persisted 5-field `PreparationStamp` against compiled build constants before
///   mapping any model weights.
/// - Propagates screen-lock permission errors (`NSFileReadNoPermissionError` 257) as `.locked`.
public final class ExtensionEngineController: Sendable {
    private let descriptorProvider: @Sendable () -> BundledModelDescriptor?
    private let stampStore: PreparationStampFileStore
    private let backend: any ExtensionEngineBackend
    private let residencyLock: CrossProcessModelResidencyLock

    public init(
        descriptorProvider: @escaping @Sendable () -> BundledModelDescriptor?,
        stampStore: PreparationStampFileStore,
        inferenceAdapter: DecisionKitInferenceAdapter = DecisionKitInferenceAdapter()
    ) {
        self.descriptorProvider = descriptorProvider
        self.stampStore = stampStore
        self.backend = LiveExtensionEngineBackend(adapter: inferenceAdapter)
        self.residencyLock = CrossProcessModelResidencyLock { stampStore.containerRootURL() }
    }

    private init(
        descriptorProvider: @escaping @Sendable () -> BundledModelDescriptor?,
        stampStore: PreparationStampFileStore,
        backend: any ExtensionEngineBackend
    ) {
        self.descriptorProvider = descriptorProvider
        self.stampStore = stampStore
        self.backend = backend
        self.residencyLock = CrossProcessModelResidencyLock { stampStore.containerRootURL() }
    }

    deinit {
        residencyLock.release()
    }

    /// Creates an `ExtensionEngineController` backed by a deterministic in-process backend for
    /// host and platform tests without leaking `DecisionKit` types across `DEP-01`.
    public static func makeDeterministic(
        descriptorProvider: @escaping @Sendable () -> BundledModelDescriptor?,
        stampStore: PreparationStampFileStore,
        onLoad: @escaping @Sendable () -> ModelReadiness? = { nil },
        onAsk: @escaping @Sendable (String, SharedContracts.PromptQuestion) -> [Double] = { _, question in
            Array(
                repeating: 1.0 / Double(max(1, question.answers.count)),
                count: question.answers.count
            )
        },
        onUnload: @escaping @Sendable () -> Void = {}
    ) -> ExtensionEngineController {
        ExtensionEngineController(
            descriptorProvider: descriptorProvider,
            stampStore: stampStore,
            backend: DeterministicExtensionEngineBackend(
                onLoad: onLoad,
                onAsk: onAsk,
                onUnload: onUnload
            )
        )
    }

    public var isLoaded: Bool {
        backend.isLoaded
    }

    public var loadedModelTuple: SharedContracts.ModelTuple? {
        backend.loadedModelTuple
    }

    public func activeModelIdentity() -> ActiveModelIdentity? {
        descriptorProvider()?.activeModelIdentity
    }

    /// Evaluates the 5-field `PreparationStamp` lock-free without opening any model weight bytes (`B3`).
    public func evaluateStampStatus() -> ExtensionStampStatus {
        guard let descriptor = descriptorProvider() else {
            return .unavailable(.invalidArtifact)
        }
        switch stampStore.read() {
        case .failure(.locked):
            return .locked
        case .failure, .success(.absent):
            return .needsPreparation
        case .success(.present(let record)):
            switch PreparationStampBridge.evaluate(record, against: descriptor.expectedConstants) {
            case .usable:
                return .ready(descriptor.modelTuple)
            case .needsPreparation:
                return .needsPreparation
            }
        }
    }

    /// Synchronously loads the verified model tuple within `timeoutMs` (keeping `NSExtensionContext` open).
    /// Uses a single monotonic deadline across residency-lock wait and weight load, and invokes
    /// `shouldProceed` after acquiring residency ownership so revoked/stale requests never map weights.
    public func warmup(
        timeoutMs: UInt64,
        shouldProceed: @Sendable () -> Bool = { true }
    ) -> ModelReadiness {
        switch resolvePreparedTarget() {
        case .failure(let status):
            return status.modelReadiness
        case .success(let target):
            if backend.isLoaded && backend.loadedModelTuple == target.descriptor.modelTuple {
                return .ready
            }
            return loadPreparedWithNotification(
                target: target, timeoutMs: timeoutMs, shouldProceed: shouldProceed)
        }
    }

    /// Darwin notification posted before the extension maps/loads weights so a Split View
    /// containing app immediately unloads its preview engine (`072a`).
    public static let extensionEngineLoadingNotificationName = "app.unpolar.extension-engine-loading"

    /// Guaranteed post-token allowance derived from the active pinned model contract (`072a`).
    public func recommendedMaxStateTokens() -> Int {
        descriptorProvider()?.spec.inputContract.minPostTokenAllowance ?? 600
    }

    /// Ensures the verified model tuple is loaded before running an `ItemBatch` (`B3`).
    public func ensureLoadedForBatch(
        timeoutMs: UInt64,
        shouldProceed: @Sendable () -> Bool = { true }
    ) -> Result<SharedContracts.ModelTuple, ExtensionStampStatus> {
        switch resolvePreparedTarget() {
        case .failure(let status):
            return .failure(status)
        case .success(let target):
            if backend.isLoaded && backend.loadedModelTuple == target.descriptor.modelTuple {
                return .success(target.descriptor.modelTuple)
            }
            switch loadPreparedWithNotification(
                target: target, timeoutMs: timeoutMs, shouldProceed: shouldProceed
            ) {
            case .ready:
                return .success(target.descriptor.modelTuple)
            case .warmingUp:
                return .failure(.unavailable(.slowDevicePause))
            case .needsPreparation:
                return .failure(.needsPreparation)
            case .unavailable(let reason):
                return .failure(.unavailable(reason))
            }
        }
    }

    private func loadPreparedWithNotification(
        target: PreparedTarget,
        timeoutMs: UInt64,
        shouldProceed: @Sendable () -> Bool
    ) -> ModelReadiness {
        let startNs = DispatchTime.now().uptimeNanoseconds
        let deadlineNs = startNs &+ (timeoutMs * 1_000_000)
        CFNotificationCenterPostNotification(
            CFNotificationCenterGetDarwinNotifyCenter(),
            CFNotificationName(Self.extensionEngineLoadingNotificationName as CFString),
            nil,
            nil,
            true
        )
        let lockDeadlineNs =
            timeoutMs == 0 ? startNs &+ (2_000 * 1_000_000) : min(deadlineNs, startNs &+ (2_000 * 1_000_000))
        guard residencyLock.acquire(untilDeadlineNs: lockDeadlineNs) else {
            return .warmingUp
        }
        guard shouldProceed() else {
            residencyLock.release()
            return .warmingUp
        }
        let nowNs = DispatchTime.now().uptimeNanoseconds
        let remainingMs: UInt64
        if timeoutMs == 0 {
            remainingMs = 0
        } else {
            let remainingWholeMs = nowNs < deadlineNs ? (deadlineNs - nowNs) / 1_000_000 : 0
            guard remainingWholeMs > 0 else {
                residencyLock.release()
                return .warmingUp
            }
            remainingMs = remainingWholeMs
        }
        let readiness = backend.loadPrepared(
            descriptor: target.descriptor,
            stamp: target.stamp,
            timeoutMs: remainingMs
        )
        if readiness != .ready {
            residencyLock.release()
        }
        return readiness
    }

    /// Delegates strictly to `InferencePort` for prefilled-state inference.
    public func withPrefilledState<Result>(
        item: BoundedItem,
        siteId: SiteId,
        maxStateTokens: Int,
        modelTuple: SharedContracts.ModelTuple,
        _ body: (any InferenceStateSession) throws -> Result
    ) throws -> Result {
        try backend.withPrefilledState(
            item: item,
            siteId: siteId,
            maxStateTokens: maxStateTokens,
            modelTuple: modelTuple,
            body
        )
    }

    public func detectLanguage(stateText: String, questionText: String) -> PromptLanguage {
        DecisionKitInferenceAdapter.detectLanguage(stateText: stateText, questionText: questionText)
    }

    public func unload() {
        backend.unload()
        residencyLock.release()
    }

    public func footprintSnapshot() -> ExtensionEngineFootprint {
        backend.footprintSnapshot()
    }

    private struct PreparedTarget {
        let descriptor: BundledModelDescriptor
        let stamp: DecisionContract.PreparationStamp
    }

    private func resolvePreparedTarget() -> Result<PreparedTarget, ExtensionStampStatus> {
        guard let descriptor = descriptorProvider() else {
            return .failure(.unavailable(.invalidArtifact))
        }
        switch stampStore.read() {
        case .failure(.locked):
            return .failure(.locked)
        case .failure, .success(.absent):
            return .failure(.needsPreparation)
        case .success(.present(let record)):
            switch PreparationStampBridge.evaluate(record, against: descriptor.expectedConstants) {
            case .usable:
                guard let engineStamp = PreparationStampBridge.toEngineStamp(record) else {
                    return .failure(.needsPreparation)
                }
                return .success(PreparedTarget(descriptor: descriptor, stamp: engineStamp))
            case .needsPreparation:
                return .failure(.needsPreparation)
            }
        }
    }
}

private final class LiveExtensionEngineBackend: ExtensionEngineBackend {
    private let adapter: DecisionKitInferenceAdapter

    init(adapter: DecisionKitInferenceAdapter) {
        self.adapter = adapter
    }

    var isLoaded: Bool { adapter.isLoaded }
    var loadedModelTuple: SharedContracts.ModelTuple? { adapter.loadedModelTuple }

    func loadPrepared(
        descriptor: BundledModelDescriptor,
        stamp: DecisionContract.PreparationStamp,
        timeoutMs: UInt64
    ) -> ModelReadiness {
        let deadline: MonotonicDeadline? =
            timeoutMs > 0 ? MonotonicDeadline.after(milliseconds: timeoutMs) : nil
        do {
            let request = try descriptor.makeLoadRequest(
                preparationStamp: stamp,
                deadline: deadline
            )
            try adapter.load(request: request, productTuple: descriptor.modelTuple)
            return .ready
        } catch DecisionEngineError.loadError(.modelLoadFailed(_, cancelledByDeadline: true)) {
            return .warmingUp
        } catch DecisionEngineError.loadError(.missingMetalDeviceOnMacOS) {
            return .unavailable(.noMetal)
        } catch DecisionEngineError.stampNotUsable {
            return .needsPreparation
        } catch {
            return .unavailable(.invalidArtifact)
        }
    }

    func withPrefilledState<Result>(
        item: BoundedItem,
        siteId: SiteId,
        maxStateTokens: Int,
        modelTuple: SharedContracts.ModelTuple,
        _ body: (any InferenceStateSession) throws -> Result
    ) throws -> Result {
        try adapter.withPrefilledState(
            item: item,
            siteId: siteId,
            maxStateTokens: maxStateTokens,
            modelTuple: modelTuple,
            body
        )
    }

    func unload() {
        adapter.unload()
    }

    func footprintSnapshot() -> ExtensionEngineFootprint {
        let report = adapter.footprintReport()
        return ExtensionEngineFootprint(
            isLoaded: report.isLoaded,
            physicalFootprintBytes: report.physicalFootprintBytes,
            physicalFootprintPeakBytes: report.physicalFootprintPeakBytes,
            mappedModelBytes: report.mappedModelBytes
        )
    }
}

private struct DeterministicInferenceStateSession: InferenceStateSession {
    let stateText: String
    let modelTuple: SharedContracts.ModelTuple
    let onAsk: @Sendable (String, SharedContracts.PromptQuestion) -> [Double]

    func ask(question: SharedContracts.PromptQuestion) -> SharedContracts.FilterObservation {
        askWithMetadata(question: question).observation
    }

    func askWithMetadata(question: SharedContracts.PromptQuestion) -> InferenceObservationOutcome {
        let lang = DecisionKitInferenceAdapter.detectLanguage(
            stateText: stateText,
            questionText: question.question
        )
        let rawProbs = onAsk(stateText, question)
        var probs: [Probability] = []
        probs.reserveCapacity(rawProbs.count)
        for value in rawProbs {
            guard let prob = try? Probability(value) else {
                return InferenceObservationOutcome(
                    observation: .unavailable(.inferenceFailed),
                    language: lang,
                    stateReuseUsed: true,
                    stateWasCapped: false
                )
            }
            probs.append(prob)
        }
        guard
            let obs = try? SharedContracts.FilterObservation.makeAnswered(
                probabilities: probs,
                questionDigest: question.questionDigest,
                modelTupleSha256: modelTuple.tupleSha256
            )
        else {
            return InferenceObservationOutcome(
                observation: .unavailable(.inferenceFailed),
                language: lang,
                stateReuseUsed: true,
                stateWasCapped: false
            )
        }
        return InferenceObservationOutcome(
            observation: obs,
            language: lang,
            stateReuseUsed: true,
            stateWasCapped: false
        )
    }
}

private final class DeterministicExtensionEngineBackend: ExtensionEngineBackend {
    private let loadedLock = OSAllocatedUnfairLock<SharedContracts.ModelTuple?>(initialState: nil)
    private let onLoad: @Sendable () -> ModelReadiness?
    private let onAsk: @Sendable (String, SharedContracts.PromptQuestion) -> [Double]
    private let onUnload: @Sendable () -> Void

    init(
        onLoad: @escaping @Sendable () -> ModelReadiness?,
        onAsk: @escaping @Sendable (String, SharedContracts.PromptQuestion) -> [Double],
        onUnload: @escaping @Sendable () -> Void
    ) {
        self.onLoad = onLoad
        self.onAsk = onAsk
        self.onUnload = onUnload
    }

    var isLoaded: Bool {
        loadedLock.withLock { $0 != nil }
    }

    var loadedModelTuple: SharedContracts.ModelTuple? {
        loadedLock.withLock { $0 }
    }

    func loadPrepared(
        descriptor: BundledModelDescriptor,
        stamp _: DecisionContract.PreparationStamp,
        timeoutMs _: UInt64
    ) -> ModelReadiness {
        if let override = onLoad(), override != .ready {
            return override
        }
        loadedLock.withLock { $0 = descriptor.modelTuple }
        return .ready
    }

    func withPrefilledState<Result>(
        item: BoundedItem,
        siteId _: SiteId,
        maxStateTokens _: Int,
        modelTuple: SharedContracts.ModelTuple,
        _ body: (any InferenceStateSession) throws -> Result
    ) throws -> Result {
        guard let loaded = loadedLock.withLock({ $0 }), loaded == modelTuple else {
            return try body(UnloadedDeterministicSession())
        }
        return try body(
            DeterministicInferenceStateSession(
                stateText: item.stateText,
                modelTuple: loaded,
                onAsk: onAsk
            )
        )
    }

    func unload() {
        loadedLock.withLock { $0 = nil }
        onUnload()
    }

    func footprintSnapshot() -> ExtensionEngineFootprint {
        let loaded = isLoaded
        return ExtensionEngineFootprint(
            isLoaded: loaded,
            physicalFootprintBytes: loaded ? 64 * 1024 * 1024 : 0,
            physicalFootprintPeakBytes: loaded ? 64 * 1024 * 1024 : 0,
            mappedModelBytes: loaded ? 512 * 1024 * 1024 : 0
        )
    }
}

private struct UnloadedDeterministicSession: InferenceStateSession {
    func ask(question _: SharedContracts.PromptQuestion) -> SharedContracts.FilterObservation {
        .unavailable(.modelNotReady)
    }

    func askWithMetadata(question _: SharedContracts.PromptQuestion) -> InferenceObservationOutcome {
        InferenceObservationOutcome(
            observation: .unavailable(.modelNotReady),
            language: nil,
            stateReuseUsed: false,
            stateWasCapped: false
        )
    }
}
