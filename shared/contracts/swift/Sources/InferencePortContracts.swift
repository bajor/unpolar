/// Resolved format-2 prompt language (`FORMAT2.md` §3.3, `072a`).
public enum PromptLanguage: String, Equatable, Hashable, CaseIterable, Sendable {
    case english = "en"
    case polish = "pl"
}

/// Exact format-2 prompt token overhead and remaining post allowance returned by `PromptFitPort` (`068`, `072a`).
public struct PromptFitResult: Equatable, Hashable, Sendable {
    public let filterTokens: Int
    public let postTokenAllowance: Int
    public let maxContextTokens: Int
    public let minPostTokenAllowance: Int
    public let fits: Bool

    public init(
        filterTokens: Int,
        postTokenAllowance: Int,
        maxContextTokens: Int,
        minPostTokenAllowance: Int
    ) {
        self.filterTokens = max(0, filterTokens)
        self.postTokenAllowance = max(0, postTokenAllowance)
        self.maxContextTokens = max(0, maxContextTokens)
        self.minPostTokenAllowance = max(0, minPostTokenAllowance)
        self.fits = (maxContextTokens - filterTokens) >= minPostTokenAllowance
    }
}

/// Typed, privacy-safe failure reason from `PromptFitPort` (`072a`, `PRIV-03`).
public enum PromptFitError: Error, Equatable, Hashable, Sendable, CustomStringConvertible {
    case tokenizerUnavailable(String)
    case invalidQuestion(String)

    public var description: String {
        switch self {
        case .tokenizerUnavailable(let reason):
            return "PromptFitError.tokenizerUnavailable(\(reason))"
        case .invalidQuestion(let reason):
            return "PromptFitError.invalidQuestion(\(reason))"
        }
    }
}

/// Lightweight containing-app prompt-fit port over the pinned tokenizer counter (`section 7`, `072a`).
/// Runs strictly without loading GGUF weights or Metal shaders (`BUDGET-04`, `DEP-01`).
public protocol PromptFitPort: Sendable {
    func measurePromptFit(
        questionDraft: String,
        answersDraft: [String],
        activeModelTuple: ModelTuple
    ) async -> Result<PromptFitResult, PromptFitError>
}

/// Observation paired with resolved prompt language and state-reuse provenance (`072a`).
public struct InferenceObservationOutcome: Hashable, Sendable {
    public let observation: FilterObservation
    public let language: PromptLanguage?
    public let stateReuseUsed: Bool
    public let stateWasCapped: Bool

    public init(
        observation: FilterObservation,
        language: PromptLanguage?,
        stateReuseUsed: Bool,
        stateWasCapped: Bool
    ) {
        self.observation = observation
        self.language = language
        self.stateReuseUsed = stateReuseUsed
        self.stateWasCapped = stateWasCapped
    }
}

/// Scoped per-item prefilled-state inference session (`section 7`, `072a`).
public protocol InferenceStateSession {
    func ask(question: PromptQuestion) -> FilterObservation
    func askWithMetadata(question: PromptQuestion) -> InferenceObservationOutcome
}

/// Policy-free inference port defined for `content-filtering` and provided by `model-management` (`section 7`, `072a`).
public protocol InferencePort: Sendable {
    func withPrefilledState<Result>(
        item: BoundedItem,
        siteId: SiteId,
        maxStateTokens: Int,
        modelTuple: ModelTuple,
        _ body: (any InferenceStateSession) throws -> Result
    ) throws -> Result
}

/// Privacy-safe active validated model provenance exposed by `model-management` (`072a`, `041a`, `074`).
public struct ActiveModelIdentity: Equatable, Hashable, Sendable, CustomStringConvertible {
    public let profile: ModelProfile
    public let releaseId: String
    public let modelId: String
    public let modelFilename: String
    public let tupleSha256: SHA256Digest
    public let tokenizerSha256: SHA256Digest
    public let runtimeBinaryDigest: SHA256Digest
    public let artifactValidationVersion: Int
    public let nUbatch: Int

    public var description: String {
        let tuplePrefix = tupleSha256.rawValue.prefix(12)
        return "ActiveModelIdentity(profile=\(profile.rawValue), model=\(modelId), "
            + "tuple=\(tuplePrefix), v\(artifactValidationVersion), u\(nUbatch))"
    }

    public init(
        profile: ModelProfile,
        releaseId: String,
        modelId: String,
        modelFilename: String,
        tupleSha256: SHA256Digest,
        tokenizerSha256: SHA256Digest,
        runtimeBinaryDigest: SHA256Digest,
        artifactValidationVersion: Int,
        nUbatch: Int
    ) {
        self.profile = profile
        self.releaseId = releaseId
        self.modelId = modelId
        self.modelFilename = modelFilename
        self.tupleSha256 = tupleSha256
        self.tokenizerSha256 = tokenizerSha256
        self.runtimeBinaryDigest = runtimeBinaryDigest
        self.artifactValidationVersion = artifactValidationVersion
        self.nUbatch = nUbatch
    }
}

/// Canonical probability cache key (`section 9`, `072a-bdd` B4; never includes hiding answers or threshold).
public struct ProbabilityCacheKey: Hashable, Sendable, CustomStringConvertible {
    public let siteId: SiteId
    public let itemDigest: SHA256Digest
    public let contextRevision: Int64
    public let normalizationRevision: Int64
    public let questionDigest: SHA256Digest
    public let language: PromptLanguage
    public let modelTupleHash: SHA256Digest

    public var description: String {
        "ProbabilityCacheKey(site=\(siteId.rawValue), item=\(itemDigest.rawValue.prefix(8)), "
            + "q=\(questionDigest.rawValue.prefix(8)), lang=\(language.rawValue), "
            + "model=\(modelTupleHash.rawValue.prefix(8)))"
    }

    public init(
        siteId: SiteId,
        itemDigest: SHA256Digest,
        contextRevision: Int64,
        normalizationRevision: Int64,
        questionDigest: SHA256Digest,
        language: PromptLanguage,
        modelTupleHash: SHA256Digest
    ) {
        self.siteId = siteId
        self.itemDigest = itemDigest
        self.contextRevision = contextRevision
        self.normalizationRevision = normalizationRevision
        self.questionDigest = questionDigest
        self.language = language
        self.modelTupleHash = modelTupleHash
    }

    /// Deterministic UTF-8 byte cost estimate for the `2.0 MiB` `result-cache` ledger bound.
    public var estimatedBytes: Int {
        siteId.rawValue.utf8.count
            + 64 + 64 + 64
            + 16
            + 2
            + 64
    }
}

/// Single authoritative probability-vs-threshold gate (`FILTER-01`).
public enum FilterGate: Sendable {
    public static func covers(
        probabilities: [Probability],
        hidingAnswerIndices: Set<Int>,
        threshold: Double
    ) -> Bool {
        var total = 0.0
        for index in hidingAnswerIndices where index >= 0 && index < probabilities.count {
            total += probabilities[index].value
        }
        return total >= threshold
    }
}
