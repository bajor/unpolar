import BasalRuntime
import DecisionContract
import Foundation
import ModelManagementDomain
import SharedContracts
import os

/// Policy-free `InferencePort` backed by a pinned `DecisionKit.DecisionEngine` (`DEP-01`, `072a`).
///
/// This is the sole production consumer of `BasalRuntime` / `DecisionEngine`. It forwards
/// `withPrefilledState` directly to `DecisionEngine.withStateSession(...)` and maps observations
/// back into `SharedContracts.FilterObservation` without introducing policy or thresholds.
public final class DecisionKitInferenceAdapter: InferencePort, Sendable {
    private struct LoadedMetadata {
        let modelTuple: SharedContracts.ModelTuple
        let engineModelTuple: DecisionContract.ModelTuple
    }

    private let engine: any DecisionEngine
    private let metadataLock = OSAllocatedUnfairLock<LoadedMetadata?>(initialState: nil)

    public init(engine: any DecisionEngine = BasalRuntime()) {
        self.engine = engine
    }

    public var isLoaded: Bool {
        metadataLock.withLock { $0 != nil } && engine.footprintReport().isLoaded
    }

    public var loadedModelTuple: SharedContracts.ModelTuple? {
        metadataLock.withLock { $0?.modelTuple }
    }

    /// Loads a prepared model tuple into the underlying `DecisionEngine`, verifying the
    /// `PreparationStamp` and runtime envelope through `DecisionEngine.load(_:)`.
    public func load(
        request: PreparedModelLoadRequest,
        productTuple: SharedContracts.ModelTuple
    ) throws(DecisionEngineError) {
        try engine.load(request)
        metadataLock.withLock { state in
            state = LoadedMetadata(
                modelTuple: productTuple,
                engineModelTuple: request.modelTuple
            )
        }
    }

    /// Unloads the active `DecisionEngine` and releases mapped weights and scratch buffers.
    public func unload() {
        engine.unload()
        metadataLock.withLock { state in
            state = nil
        }
    }

    public func footprintReport() -> EngineFootprintReport {
        engine.footprintReport()
    }

    /// Resolves format-2 prompt language using pinned `DecisionKit` rules (`DEC-01`, `B4`).
    public static func detectLanguage(stateText: String, questionText: String) -> PromptLanguage {
        Format2Language.detect(state: stateText, instructions: questionText) == .polish ? .polish : .english
    }

    public func withPrefilledState<Result>(
        item: BoundedItem,
        siteId _: SiteId,
        maxStateTokens: Int,
        modelTuple: SharedContracts.ModelTuple,
        _ body: (any InferenceStateSession) throws -> Result
    ) throws -> Result {
        guard let loaded = metadataLock.withLock({ $0 }),
            loaded.modelTuple == modelTuple
        else {
            let unavailableSession = UnavailableInferenceStateSession()
            return try body(unavailableSession)
        }
        let stateText = item.stateText
        do {
            return try engine.withStateSession(
                stateText: stateText,
                maxStateTokens: maxStateTokens,
                modelTuple: loaded.engineModelTuple
            ) { engineSession in
                let adapterSession = BridgedInferenceStateSession(
                    session: engineSession,
                    modelTupleSha256: modelTuple.tupleSha256
                )
                return try body(adapterSession)
            }
        } catch is DecisionEngineError {
            let unavailableSession = UnavailableInferenceStateSession()
            return try body(unavailableSession)
        }
    }
}

private struct BridgedInferenceStateSession: InferenceStateSession {
    private let session: any DecisionStateSession
    private let modelTupleSha256: SharedContracts.SHA256Digest

    init(session: any DecisionStateSession, modelTupleSha256: SharedContracts.SHA256Digest) {
        self.session = session
        self.modelTupleSha256 = modelTupleSha256
    }

    func ask(question: SharedContracts.PromptQuestion) -> SharedContracts.FilterObservation {
        askWithMetadata(question: question).observation
    }

    func askWithMetadata(question: SharedContracts.PromptQuestion) -> InferenceObservationOutcome {
        guard let engineQuestion = try? DecisionContractBridge.toEngineQuestion(question) else {
            return InferenceObservationOutcome(
                observation: .unavailable(.inferenceFailed),
                language: nil,
                stateReuseUsed: false,
                stateWasCapped: session.stateWasCapped
            )
        }
        let raw = session.ask(question: engineQuestion)
        return DecisionContractBridge.toProductObservation(
            raw,
            expectedQuestionDigest: question.questionDigest,
            modelTupleSha256: modelTupleSha256
        )
    }
}

private struct UnavailableInferenceStateSession: InferenceStateSession {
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
