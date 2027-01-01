import ConsentComposition
import Darwin
import FilterSettingsComposition
import Foundation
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
