/// Shared validation helpers for bounded identifiers, digests, and text (`CON-01`, `PURE-01`).
public enum ContractValidation: Sendable {
    public static func validateIdentifier(
        _ raw: String,
        field: String,
        maxUtf8Bytes: Int = 128,
        lowercaseSlugOnly: Bool = false
    ) throws(ContractDecodeError) -> String {
        let bytes = Array(raw.utf8)
        guard !bytes.isEmpty else {
            throw ContractDecodeError(
                code: .invalidIdentifier,
                field: field,
                detail: "Identifier '\(field)' must be non-empty."
            )
        }
        guard bytes.count <= maxUtf8Bytes else {
            throw ContractDecodeError(
                code: .utf8ByteBoundExceeded,
                field: field,
                detail: "Identifier '\(field)' exceeds \(maxUtf8Bytes) UTF-8 bytes."
            )
        }
        for (index, byte) in bytes.enumerated() {
            if lowercaseSlugOnly {
                let isLower = byte >= 97 && byte <= 122
                let isDigit = byte >= 48 && byte <= 57
                let isDash = byte == 45 && index > 0
                guard isLower || isDigit || isDash else {
                    throw ContractDecodeError(
                        code: .invalidIdentifier,
                        field: field,
                        detail: "Identifier '\(field)' contains disallowed character."
                    )
                }
            } else {
                let isAlphaNum =
                    (byte >= 48 && byte <= 57) || (byte >= 65 && byte <= 90)
                    || (byte >= 97 && byte <= 122)
                let isPunct = byte == 45 || byte == 46 || byte == 58 || byte == 95
                guard isAlphaNum || isPunct else {
                    throw ContractDecodeError(
                        code: .invalidIdentifier,
                        field: field,
                        detail: "Identifier '\(field)' contains disallowed character."
                    )
                }
            }
        }
        return raw
    }

    public static func validateBoundedText(
        _ raw: String,
        field: String,
        minChars: Int,
        maxChars: Int,
        maxUtf8Bytes: Int
    ) throws(ContractDecodeError) -> String {
        let byteCount = raw.utf8.count
        guard byteCount <= maxUtf8Bytes else {
            throw ContractDecodeError(
                code: .utf8ByteBoundExceeded,
                field: field,
                detail: "Text '\(field)' exceeds \(maxUtf8Bytes) UTF-8 bytes."
            )
        }
        let scalarCount = raw.unicodeScalars.count
        guard scalarCount >= minChars, scalarCount <= maxChars else {
            throw ContractDecodeError(
                code: .charBoundExceeded,
                field: field,
                detail: "Text '\(field)' must be \(minChars)...\(maxChars) Unicode scalars."
            )
        }
        return raw
    }
}

/// Opaque site identifier (bundled catalog slug in R1, e.g. `"x"`, `"instagram"`).
public struct SiteId: Hashable, Comparable, Sendable {
    public let rawValue: String

    public init(_ rawValue: String) throws(ContractDecodeError) {
        self.rawValue = try ContractValidation.validateIdentifier(
            rawValue,
            field: "siteId",
            maxUtf8Bytes: 64,
            lowercaseSlugOnly: true
        )
    }

    public static func < (lhs: SiteId, rhs: SiteId) -> Bool {
        lhs.rawValue < rhs.rawValue
    }
}

/// Correlation ID attached to every request/response message.
public struct RequestId: Hashable, Sendable {
    public let rawValue: String

    public init(_ rawValue: String) throws(ContractDecodeError) {
        self.rawValue = try ContractValidation.validateIdentifier(rawValue, field: "requestId")
    }
}

/// Opaque per-page session identifier.
public struct PageSessionId: Hashable, Sendable {
    public let rawValue: String

    public init(_ rawValue: String) throws(ContractDecodeError) {
        self.rawValue = try ContractValidation.validateIdentifier(rawValue, field: "pageSessionId")
    }
}

/// Opaque extracted item identifier.
public struct ItemId: Hashable, Sendable {
    public let rawValue: String

    public init(_ rawValue: String) throws(ContractDecodeError) {
        self.rawValue = try ContractValidation.validateIdentifier(rawValue, field: "itemId")
    }
}

/// Opaque viewport/lookahead sighting identifier.
public struct SightingId: Hashable, Sendable {
    public let rawValue: String

    public init(_ rawValue: String) throws(ContractDecodeError) {
        self.rawValue = try ContractValidation.validateIdentifier(rawValue, field: "sightingId")
    }
}

/// Opaque DOM presentation binding identifier.
public struct DomBindingId: Hashable, Sendable {
    public let rawValue: String

    public init(_ rawValue: String) throws(ContractDecodeError) {
        self.rawValue = try ContractValidation.validateIdentifier(rawValue, field: "domBindingId")
    }
}

/// Stable domain filter identifier.
public struct FilterId: Hashable, Sendable {
    public let rawValue: String

    public init(_ rawValue: String) throws(ContractDecodeError) {
        self.rawValue = try ContractValidation.validateIdentifier(rawValue, field: "filterId")
    }
}

/// Stable filter question identifier.
public struct QuestionId: Hashable, Sendable {
    public let rawValue: String

    public init(_ rawValue: String) throws(ContractDecodeError) {
        self.rawValue = try ContractValidation.validateIdentifier(rawValue, field: "questionId")
    }
}

/// Lowercase 64-hex-character SHA-256 digest.
public struct SHA256Digest: Hashable, Comparable, Sendable {
    public let rawValue: String

    public init(_ rawValue: String, field: String = "sha256") throws(ContractDecodeError) {
        let bytes = Array(rawValue.utf8)
        guard bytes.count == 64 else {
            throw ContractDecodeError(
                code: .invalidIdentifier,
                field: field,
                detail: "SHA-256 digest must be exactly 64 lowercase hex characters."
            )
        }
        for byte in bytes {
            let isDigit = byte >= 48 && byte <= 57
            let isHex = byte >= 97 && byte <= 102
            guard isDigit || isHex else {
                throw ContractDecodeError(
                    code: .invalidIdentifier,
                    field: field,
                    detail: "SHA-256 digest must contain only lowercase hexadecimal characters."
                )
            }
        }
        self.rawValue = rawValue
    }

    public static func < (lhs: SHA256Digest, rhs: SHA256Digest) -> Bool {
        lhs.rawValue < rhs.rawValue
    }
}

/// Canonical lowercase registrable domain (e.g. `x.com`, `instagram.com`).
public struct RegistrableDomain: Hashable, Sendable {
    public let rawValue: String

    public init(_ rawValue: String) throws(ContractDecodeError) {
        let bytes = Array(rawValue.utf8)
        guard bytes.count >= 4, bytes.count <= 253 else {
            throw ContractDecodeError(
                code: .invalidIdentifier,
                field: "domain",
                detail: "Registrable domain must be 4...253 ASCII bytes."
            )
        }
        let labels = rawValue.split(separator: ".", omittingEmptySubsequences: false)
        guard labels.count >= 2 else {
            throw ContractDecodeError(
                code: .invalidIdentifier,
                field: "domain",
                detail: "Registrable domain must contain at least two labels."
            )
        }
        for label in labels {
            let labelBytes = Array(label.utf8)
            guard !labelBytes.isEmpty, labelBytes.count <= 63 else {
                throw ContractDecodeError(
                    code: .invalidIdentifier,
                    field: "domain",
                    detail: "Domain label must be 1...63 bytes."
                )
            }
            guard labelBytes.first != 45, labelBytes.last != 45 else {
                throw ContractDecodeError(
                    code: .invalidIdentifier,
                    field: "domain",
                    detail: "Domain label cannot start or end with '-'."
                )
            }
            for byte in labelBytes {
                let allowed =
                    (byte >= 97 && byte <= 122) || (byte >= 48 && byte <= 57) || byte == 45
                guard allowed else {
                    throw ContractDecodeError(
                        code: .invalidIdentifier,
                        field: "domain",
                        detail: "Domain label contains disallowed character."
                    )
                }
            }
        }
        self.rawValue = rawValue
    }
}

/// Validated web origin (`https://<host>` or isolated loopback fixture origin).
public struct OriginString: Hashable, Sendable {
    public let rawValue: String

    public init(_ rawValue: String) throws(ContractDecodeError) {
        let bytes = Array(rawValue.utf8)
        guard !bytes.isEmpty, bytes.count <= 256 else {
            throw ContractDecodeError(
                code: .invalidIdentifier,
                field: "origin",
                detail: "Origin must be 1...256 UTF-8 bytes."
            )
        }
        let isHttps = rawValue.hasPrefix("https://") && rawValue.count > 8
        let isLoopback = rawValue.hasPrefix("http://127.0.0.1")
        guard isHttps || isLoopback else {
            throw ContractDecodeError(
                code: .invalidIdentifier,
                field: "origin",
                detail: "Origin must use https:// or loopback http://127.0.0.1."
            )
        }
        for byte in bytes {
            guard byte >= 0x21 && byte <= 0x7e else {
                throw ContractDecodeError(
                    code: .invalidIdentifier,
                    field: "origin",
                    detail: "Origin must contain printable ASCII characters only."
                )
            }
        }
        self.rawValue = rawValue
    }
}

/// Monotonic active-tab activation token (`backgroundInstanceId` + counter >= 1).
public struct ActivationToken: Hashable, Sendable {
    public let instanceId: String
    public let counter: Int64

    public init(instanceId: String, counter: Int64) throws(ContractDecodeError) {
        self.instanceId = try ContractValidation.validateIdentifier(
            instanceId,
            field: "instanceId",
            maxUtf8Bytes: 64
        )
        guard counter >= 1 else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "counter",
                detail: "ActivationToken counter must be >= 1."
            )
        }
        self.counter = counter
    }
}

/// Finite probability in `[0.0, 1.0]`.
public struct Probability: Hashable, Sendable {
    public let value: Double

    public init(_ value: Double, field: String = "probability") throws(ContractDecodeError) {
        guard value.isFinite, value >= 0.0, value <= 1.0 else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: field,
                detail: "Probability must be finite and within [0, 1]."
            )
        }
        self.value = value == 0.0 ? 0.0 : value
    }
}

/// Filter threshold in `[0.05, 0.95]` with exact `0.05` steps (stored as integer twentieths `1...19`).
public struct Threshold: Hashable, Comparable, Sendable {
    public let twentieths: Int

    public var value: Double {
        Double(twentieths) / 20.0
    }

    public init(twentieths: Int) throws(ContractDecodeError) {
        guard twentieths >= 1, twentieths <= 19 else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "threshold",
                detail: "Threshold must be a multiple of 0.05 in [0.05, 0.95]."
            )
        }
        self.twentieths = twentieths
    }

    public init(_ rawValue: Double) throws(ContractDecodeError) {
        guard rawValue.isFinite, rawValue >= 0.05 - 1e-9, rawValue <= 0.95 + 1e-9 else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "threshold",
                detail: "Threshold must be finite and within [0.05, 0.95]."
            )
        }
        let scaled = rawValue * 20.0
        let rounded = Int(scaled.rounded())
        guard abs(scaled - Double(rounded)) <= 1e-9 else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "threshold",
                detail: "Threshold must be an exact multiple of 0.05."
            )
        }
        try self.init(twentieths: rounded)
    }

    public static func < (lhs: Threshold, rhs: Threshold) -> Bool {
        lhs.twentieths < rhs.twentieths
    }
}

/// Relative remaining deadline in milliseconds (`0...timeoutMsMax`), avoiding wall-clock jumps.
public struct RemainingMs: Hashable, Comparable, Sendable {
    public let milliseconds: Int

    public init(_ milliseconds: Int, maxTimeoutMs: Int = 30000) throws(ContractDecodeError) {
        guard milliseconds >= 0, milliseconds <= maxTimeoutMs else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "remainingMs",
                detail: "remainingMs must be within [0, \(maxTimeoutMs)]."
            )
        }
        self.milliseconds = milliseconds
    }

    public static func < (lhs: RemainingMs, rhs: RemainingMs) -> Bool {
        lhs.milliseconds < rhs.milliseconds
    }
}

/// 5-field R1 combined effective state revision (strictly monotonic `previous + 1` on reset, no `resetEpoch`).
public struct EffectiveStateRevision: Hashable, Sendable {
    public let preferencesRevision: Int64
    public let consentRevision: Int64
    public let filterRevision: Int64
    public let decisionSettingsRevision: Int64
    public let modelGeneration: Int64

    public init(
        preferencesRevision: Int64,
        consentRevision: Int64,
        filterRevision: Int64,
        decisionSettingsRevision: Int64,
        modelGeneration: Int64
    ) throws(ContractDecodeError) {
        guard preferencesRevision >= 0 else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "preferencesRevision",
                detail: "preferencesRevision must be >= 0."
            )
        }
        guard consentRevision >= 0 else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "consentRevision",
                detail: "consentRevision must be >= 0."
            )
        }
        guard filterRevision >= 0 else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "filterRevision",
                detail: "filterRevision must be >= 0."
            )
        }
        guard decisionSettingsRevision >= 0 else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "decisionSettingsRevision",
                detail: "decisionSettingsRevision must be >= 0."
            )
        }
        guard modelGeneration >= 0 else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "modelGeneration",
                detail: "modelGeneration must be >= 0."
            )
        }
        self.preferencesRevision = preferencesRevision
        self.consentRevision = consentRevision
        self.filterRevision = filterRevision
        self.decisionSettingsRevision = decisionSettingsRevision
        self.modelGeneration = modelGeneration
    }

    /// Produces the strictly monotonic `previousRevision + 1` revision on reset (no `resetEpoch`).
    public func nextAfterReset() throws(ContractDecodeError) -> EffectiveStateRevision {
        guard preferencesRevision < Int64.max,
            consentRevision < Int64.max,
            filterRevision < Int64.max,
            decisionSettingsRevision < Int64.max,
            modelGeneration < Int64.max
        else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "effectiveRevision",
                detail: "Revision overflow on reset increment."
            )
        }
        return try EffectiveStateRevision(
            preferencesRevision: preferencesRevision + 1,
            consentRevision: consentRevision + 1,
            filterRevision: filterRevision + 1,
            decisionSettingsRevision: decisionSettingsRevision + 1,
            modelGeneration: modelGeneration + 1
        )
    }
}

/// Bounded item payload mirroring `InferencePort`'s `BoundedItem` DTO (`shared/contracts`, section 7).
public struct BoundedItem: Hashable, Sendable {
    public let stateText: String
    public let itemDigest: SHA256Digest
    public let contextRevision: Int64
    public let normalizationRevision: Int64

    public init(
        stateText: String,
        itemDigest: SHA256Digest,
        contextRevision: Int64,
        normalizationRevision: Int64,
        limits: ResolvedContractLimits = ContractLimits.fixtureDefaults
    ) throws(ContractDecodeError) {
        self.stateText = try ContractValidation.validateBoundedText(
            stateText,
            field: "stateText",
            minChars: 1,
            maxChars: limits.storageCharLimit,
            maxUtf8Bytes: limits.itemTextByteCap
        )
        guard contextRevision >= 1 else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "contextRevision",
                detail: "contextRevision must be >= 1."
            )
        }
        guard normalizationRevision >= 1 else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "normalizationRevision",
                detail: "normalizationRevision must be >= 1."
            )
        }
        self.itemDigest = itemDigest
        self.contextRevision = contextRevision
        self.normalizationRevision = normalizationRevision
    }
}

/// Target runtime platform for warmup and question cap selection.
public enum TargetPlatform: String, Equatable, Hashable, Sendable, CaseIterable {
    case ios
    case macos
}

/// Decision model runtime profile identifier.
public enum ModelProfile: String, Equatable, Hashable, Sendable, CaseIterable {
    case iosDecision = "ios-decision"
    case macosDecision = "macos-decision"
}

/// Mirror DTO identifying a validated basal model tuple across module boundaries.
public struct ModelTuple: Hashable, Sendable {
    public let profile: ModelProfile
    public let tupleSha256: SHA256Digest
    public let runtimeEnvelopeSha256: SHA256Digest
    public let tokenizerSha256: SHA256Digest

    public init(
        profile: ModelProfile,
        tupleSha256: SHA256Digest,
        runtimeEnvelopeSha256: SHA256Digest,
        tokenizerSha256: SHA256Digest
    ) {
        self.profile = profile
        self.tupleSha256 = tupleSha256
        self.runtimeEnvelopeSha256 = runtimeEnvelopeSha256
        self.tokenizerSha256 = tokenizerSha256
    }
}

/// Mirror DTO for a single prompt question sent across `InferencePort` / `FilterPreviewPort`.
public struct PromptQuestion: Hashable, Sendable {
    public let questionId: QuestionId
    public let question: String
    public let answers: [String]
    public let questionDigest: SHA256Digest

    public init(
        questionId: QuestionId,
        question: String,
        answers: [String],
        questionDigest: SHA256Digest,
        limits: ResolvedContractLimits = ContractLimits.fixtureDefaults
    ) throws(ContractDecodeError) {
        self.questionId = questionId
        self.question = try ContractValidation.validateBoundedText(
            question,
            field: "question",
            minChars: 1,
            maxChars: limits.questionCharsMax,
            maxUtf8Bytes: limits.questionCharsMax * 4
        )
        guard answers.count >= limits.answersMin, answers.count <= limits.answersMax else {
            throw ContractDecodeError(
                code: .collectionBoundExceeded,
                field: "answers",
                detail: "answers must contain \(limits.answersMin)...\(limits.answersMax) items."
            )
        }
        var validatedAnswers: [String] = []
        var seen: Set<String> = []
        for answer in answers {
            let valid = try ContractValidation.validateBoundedText(
                answer,
                field: "answers",
                minChars: 1,
                maxChars: limits.answerCharsMax,
                maxUtf8Bytes: limits.answerCharsMax * 4
            )
            guard !seen.contains(valid) else {
                throw ContractDecodeError(
                    code: .invariantViolation,
                    field: "answers",
                    detail: "Answer choices must be distinct."
                )
            }
            seen.insert(valid)
            validatedAnswers.append(valid)
        }
        self.answers = validatedAnswers
        self.questionDigest = questionDigest
    }
}

/// Mirror DTO for `FilterPreviewPort` ("Try it" preview without leaking `filter-settings.Domain`).
public struct PreviewQuestionDTO: Hashable, Sendable {
    public let promptQuestion: PromptQuestion
    public let hidingAnswerIndices: [Int]
    public let threshold: Threshold

    public init(
        promptQuestion: PromptQuestion,
        hidingAnswerIndices: [Int],
        threshold: Threshold
    ) throws(ContractDecodeError) {
        let answerCount = promptQuestion.answers.count
        guard !hidingAnswerIndices.isEmpty, hidingAnswerIndices.count < answerCount else {
            throw ContractDecodeError(
                code: .invariantViolation,
                field: "hidingAnswerIndices",
                detail: "hidingAnswerIndices must be a non-empty proper subset of answer indices."
            )
        }
        var previous = -1
        for index in hidingAnswerIndices {
            guard index >= 0, index < answerCount, index > previous else {
                throw ContractDecodeError(
                    code: .invariantViolation,
                    field: "hidingAnswerIndices",
                    detail: "hidingAnswerIndices must be strictly ascending valid answer indices."
                )
            }
            previous = index
        }
        self.promptQuestion = promptQuestion
        self.hidingAnswerIndices = hidingAnswerIndices
        self.threshold = threshold
    }
}
