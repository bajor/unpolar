/// Typed rejection codes shared 1:1 between Swift and TypeScript contract decoders (`CON-01`).
public enum ContractDecodeErrorCode: String, Equatable, Hashable, Sendable, CaseIterable {
    case invalidUtf8 = "invalid_utf8"
    case malformedJson = "malformed_json"
    case invalidType = "invalid_type"
    case missingField = "missing_field"
    case unknownField = "unknown_field"
    case forbiddenR2Field = "forbidden_r2_field"
    case genericEnvelopeForbidden = "generic_envelope_forbidden"
    case invalidEnum = "invalid_enum"
    case invalidNumber = "invalid_number"
    case utf8ByteBoundExceeded = "utf8_byte_bound_exceeded"
    case charBoundExceeded = "char_bound_exceeded"
    case collectionBoundExceeded = "collection_bound_exceeded"
    case unsupportedVersion = "unsupported_version"
    case unknownRequiredCapability = "unknown_required_capability"
    case invalidIdentifier = "invalid_identifier"
    case invariantViolation = "invariant_violation"
    case fixtureOnlyLimitInRelease = "fixture_only_limit_in_release"
}

/// Privacy-safe structured error returned when contract decoding or limit resolution fails.
public struct ContractDecodeError: Error, Equatable, Hashable, Sendable {
    public let code: ContractDecodeErrorCode
    public let field: String?
    public let detail: String

    public init(code: ContractDecodeErrorCode, field: String? = nil, detail: String) {
        self.code = code
        self.field = field
        self.detail = detail
    }
}

/// Closed set of capabilities supported by R1 contract consumers (`CON-01`, B4).
public enum ContractCapability: String, Equatable, Hashable, Sendable, CaseIterable, Comparable {
    case r1InferenceCore = "r1.inference.core"
    case r1ControlBypass = "r1.control.bypass"
    case r1WindowPiggyback = "r1.window.piggyback"
    case r1RevealSessionLru = "r1.reveal.session-lru"

    public static func < (lhs: ContractCapability, rhs: ContractCapability) -> Bool {
        lhs.rawValue < rhs.rawValue
    }
}

/// Build configuration used to enforce that fixture-only limits never qualify release builds (B5).
public enum ContractBuildConfiguration: String, Equatable, Hashable, Sendable {
    case debug
    case test
    case release
}

/// Provenance of a contract limit value.
public enum LimitQualification: Equatable, Hashable, Sendable {
    case measured(source: String)
    case designChoice(source: String)
    case fixtureOnly(reason: String)

    public var isFixtureOnly: Bool {
        if case .fixtureOnly = self {
            return true
        }
        return false
    }
}

/// Single named contract limit with explicit qualification metadata.
public struct ContractLimitSpec: Equatable, Hashable, Sendable {
    public let name: String
    public let value: Int
    public let qualification: LimitQualification

    public init(name: String, value: Int, qualification: LimitQualification) {
        self.name = name
        self.value = value
        self.qualification = qualification
    }
}

/// Concrete resolved R1 contract limits produced by `ContractLimits.resolve(for:overrides:)`.
public struct ResolvedContractLimits: Equatable, Hashable, Sendable {
    public let storageCharLimit: Int
    public let itemTextByteCap: Int
    public let nativeBatchMaxItems: Int
    public let nativeBatchMaxBytes: Int
    public let windowMaxVisibleItems: Int
    public let windowMaxBelowItems: Int
    public let windowItemsDefault: Int
    public let lookaheadItemsMax: Int
    public let lookaheadItemsDefault: Int
    public let timeoutMsMin: Int
    public let timeoutMsMax: Int
    public let timeoutMsDefault: Int
    public let timeoutMsStep: Int
    public let loadWarmupTimeoutMsMacOS: Int
    public let classificationCapPerMinuteMin: Int
    public let classificationCapPerMinuteMax: Int
    public let classificationCapPerMinuteDefault: Int
    public let classificationCapPerMinuteStep: Int
    public let cacheEntriesMin: Int
    public let cacheEntriesMax: Int
    public let cacheEntriesDefault: Int
    public let cacheEntriesStep: Int
    public let questionsMaxIOS: Int
    public let questionsMaxMacOS: Int
    public let questionCharsMax: Int
    public let answersMin: Int
    public let answersMax: Int
    public let answerCharsMax: Int
    public let iosSyncWarmupCapMs: Int
    public let maxNativeControlPayloadBytes: Int
    public let revealLruMaxEntries: Int
}

/// Authoritative R1 contract limits, including fixture-only limits blocked in `.release` (B5).
public enum ContractLimits: Sendable {
    private static let measuredM1209 = LimitQualification.measured(source: "M-2026-12-09")
    private static let budgets = LimitQualification.designChoice(source: "perf/budgets.yaml")
    private static let adr0066 = LimitQualification.designChoice(source: "ADR-0066")

    public static let defaultSpecs: [ContractLimitSpec] = [
        ContractLimitSpec(name: "storage_char_limit", value: 1200, qualification: measuredM1209),
        ContractLimitSpec(name: "item_text_byte_cap", value: 2400, qualification: measuredM1209),
        ContractLimitSpec(name: "native_batch_max_items", value: 8, qualification: budgets),
        ContractLimitSpec(name: "native_batch_max_bytes", value: 32768, qualification: budgets),
        ContractLimitSpec(name: "window_max_visible_items", value: 16, qualification: budgets),
        ContractLimitSpec(name: "window_max_below_items", value: 20, qualification: budgets),
        ContractLimitSpec(name: "window_items_default", value: 10, qualification: budgets),
        ContractLimitSpec(name: "lookahead_items_max", value: 10, qualification: budgets),
        ContractLimitSpec(name: "lookahead_items_default", value: 3, qualification: budgets),
        ContractLimitSpec(name: "timeout_ms_min", value: 1000, qualification: budgets),
        ContractLimitSpec(name: "timeout_ms_max", value: 60000, qualification: budgets),
        ContractLimitSpec(name: "timeout_ms_default", value: 5000, qualification: budgets),
        ContractLimitSpec(name: "timeout_ms_step", value: 1000, qualification: budgets),
        ContractLimitSpec(name: "load_warmup_timeout_ms_macos", value: 15000, qualification: budgets),
        ContractLimitSpec(name: "classification_cap_per_minute_min", value: 10, qualification: budgets),
        ContractLimitSpec(name: "classification_cap_per_minute_max", value: 120, qualification: budgets),
        ContractLimitSpec(name: "classification_cap_per_minute_default", value: 60, qualification: budgets),
        ContractLimitSpec(name: "classification_cap_per_minute_step", value: 5, qualification: budgets),
        ContractLimitSpec(name: "cache_entries_min", value: 0, qualification: budgets),
        ContractLimitSpec(name: "cache_entries_max", value: 10000, qualification: budgets),
        ContractLimitSpec(name: "cache_entries_default", value: 2000, qualification: budgets),
        ContractLimitSpec(name: "cache_entries_step", value: 100, qualification: budgets),
        ContractLimitSpec(name: "questions_max_ios", value: 3, qualification: adr0066),
        ContractLimitSpec(name: "questions_max_macos", value: 9, qualification: adr0066),
        ContractLimitSpec(name: "question_chars_max", value: 300, qualification: budgets),
        ContractLimitSpec(name: "answers_min", value: 2, qualification: budgets),
        ContractLimitSpec(name: "answers_max", value: 5, qualification: budgets),
        ContractLimitSpec(name: "answer_chars_max", value: 60, qualification: budgets),
        ContractLimitSpec(
            name: "ios_sync_warmup_cap_ms",
            value: 3000,
            qualification: .fixtureOnly(reason: "unmeasured until task 023 and 078 iPad qualification")
        ),
        ContractLimitSpec(
            name: "max_native_control_payload_bytes",
            value: 16384,
            qualification: .fixtureOnly(reason: "unmeasured until task 023 and 079 qualification")
        ),
        ContractLimitSpec(
            name: "reveal_lru_max_entries",
            value: 512,
            qualification: .fixtureOnly(reason: "unmeasured until task 023 and 075 qualification")
        ),
    ]

    /// Fixture-enabled limits used in `.debug` and `.test` builds.
    public static let fixtureDefaults: ResolvedContractLimits = {
        guard let resolved = try? resolve(for: .test) else {
            preconditionFailure("Default R1 fixture limits must always resolve in test configuration")
        }
        return resolved
    }()

    /// Resolves contract limits for `configuration`; fails in `.release` naming any fixture-only limit.
    public static func resolve(
        for configuration: ContractBuildConfiguration,
        overrides: [String: ContractLimitSpec] = [:]
    ) throws(ContractDecodeError) -> ResolvedContractLimits {
        let merged = mergeSpecs(overrides: overrides)
        if configuration == .release {
            try rejectFixtureOnlySpecs(merged)
        }
        return try buildResolvedLimits(merged)
    }

    private static func mergeSpecs(
        overrides: [String: ContractLimitSpec]
    ) -> [String: ContractLimitSpec] {
        var merged: [String: ContractLimitSpec] = [:]
        for spec in defaultSpecs {
            merged[spec.name] = overrides[spec.name] ?? spec
        }
        for (name, spec) in overrides where merged[name] == nil {
            merged[name] = spec
        }
        return merged
    }

    private static func rejectFixtureOnlySpecs(
        _ merged: [String: ContractLimitSpec]
    ) throws(ContractDecodeError) {
        let sortedSpecs = merged.values.sorted { $0.name < $1.name }
        for spec in sortedSpecs where spec.qualification.isFixtureOnly {
            throw ContractDecodeError(
                code: .fixtureOnlyLimitInRelease,
                field: spec.name,
                detail: "Fixture-only limit '\(spec.name)' cannot qualify a release build."
            )
        }
    }

    private static func positiveLimit(
        _ name: String,
        from merged: [String: ContractLimitSpec]
    ) throws(ContractDecodeError) -> Int {
        guard let spec = merged[name], spec.value > 0 else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: name,
                detail: "Contract limit '\(name)' must be a positive integer."
            )
        }
        return spec.value
    }

    private static func nonNegativeLimit(
        _ name: String,
        from merged: [String: ContractLimitSpec]
    ) throws(ContractDecodeError) -> Int {
        guard let spec = merged[name], spec.value >= 0 else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: name,
                detail: "Contract limit '\(name)' must be a non-negative integer."
            )
        }
        return spec.value
    }

    private static func buildResolvedLimits(
        _ merged: [String: ContractLimitSpec]
    ) throws(ContractDecodeError) -> ResolvedContractLimits {
        ResolvedContractLimits(
            storageCharLimit: try positiveLimit("storage_char_limit", from: merged),
            itemTextByteCap: try positiveLimit("item_text_byte_cap", from: merged),
            nativeBatchMaxItems: try positiveLimit("native_batch_max_items", from: merged),
            nativeBatchMaxBytes: try positiveLimit("native_batch_max_bytes", from: merged),
            windowMaxVisibleItems: try positiveLimit("window_max_visible_items", from: merged),
            windowMaxBelowItems: try positiveLimit("window_max_below_items", from: merged),
            windowItemsDefault: try nonNegativeLimit("window_items_default", from: merged),
            lookaheadItemsMax: try nonNegativeLimit("lookahead_items_max", from: merged),
            lookaheadItemsDefault: try nonNegativeLimit("lookahead_items_default", from: merged),
            timeoutMsMin: try positiveLimit("timeout_ms_min", from: merged),
            timeoutMsMax: try positiveLimit("timeout_ms_max", from: merged),
            timeoutMsDefault: try positiveLimit("timeout_ms_default", from: merged),
            timeoutMsStep: try positiveLimit("timeout_ms_step", from: merged),
            loadWarmupTimeoutMsMacOS: try positiveLimit("load_warmup_timeout_ms_macos", from: merged),
            classificationCapPerMinuteMin: try positiveLimit(
                "classification_cap_per_minute_min", from: merged),
            classificationCapPerMinuteMax: try positiveLimit(
                "classification_cap_per_minute_max", from: merged),
            classificationCapPerMinuteDefault: try positiveLimit(
                "classification_cap_per_minute_default", from: merged),
            classificationCapPerMinuteStep: try positiveLimit(
                "classification_cap_per_minute_step", from: merged),
            cacheEntriesMin: try nonNegativeLimit("cache_entries_min", from: merged),
            cacheEntriesMax: try positiveLimit("cache_entries_max", from: merged),
            cacheEntriesDefault: try nonNegativeLimit("cache_entries_default", from: merged),
            cacheEntriesStep: try positiveLimit("cache_entries_step", from: merged),
            questionsMaxIOS: try positiveLimit("questions_max_ios", from: merged),
            questionsMaxMacOS: try positiveLimit("questions_max_macos", from: merged),
            questionCharsMax: try positiveLimit("question_chars_max", from: merged),
            answersMin: try positiveLimit("answers_min", from: merged),
            answersMax: try positiveLimit("answers_max", from: merged),
            answerCharsMax: try positiveLimit("answer_chars_max", from: merged),
            iosSyncWarmupCapMs: try positiveLimit("ios_sync_warmup_cap_ms", from: merged),
            maxNativeControlPayloadBytes: try positiveLimit("max_native_control_payload_bytes", from: merged),
            revealLruMaxEntries: try positiveLimit("reveal_lru_max_entries", from: merged)
        )
    }
}

/// Authoritative R1 schema boundary rules (`CON-01`, `REL-01`, A1, A2).
public enum ContractBoundaryPolicy: Sendable {
    public static let supportedMajor = 1
    public static let maxSupportedMinor = 0

    /// Forbidden R2/R3 collection, capture, sync, export-provider, and training fields.
    /// (`importedSiteRevision` and imported site documents were promoted to R1 by ADR-0098.)
    public static let forbiddenR2Fields: Set<String> = [
        "captureEventId",
        "captureProfile",
        "cloudSync",
        "collectionChoice",
        "collectionEnabled",
        "datasetSnapshot",
        "exportDestination",
        "exportProvider",
        "icloudRecordId",
        "minusAction",
        "okSample",
        "premiumAccess",
        "premiumEntitlement",
        "redactedText",
        "redactionProfile",
        "resetEpoch",
        "retentionPolicy",
        "subscriptionStatus",
        "syncState",
        "trainingDataset",
        "trainingJobId",
    ]

    /// Keys characteristic of a generic command envelope forbidden by A2.
    public static let genericEnvelopeFields: Set<String> = [
        "actionEnvelope",
        "args",
        "command",
        "envelope",
        "method",
        "op",
        "operation",
        "params",
        "payload",
        "rpc",
    ]

    /// Single authoritative map of every R1 wire message type to its allowed top-level field names.
    public static let r1MessageFields: [String: Set<String>] = [
        "Warmup": [
            "expectedEffectiveRevision", "platform", "requestId", "requiredCapabilities",
            "schemaVersion", "token", "type", "warmupTimeoutMs",
        ],
        "WarmupResponse": [
            "effectiveRevision", "readiness", "requestId", "requiredCapabilities",
            "schemaVersion", "token", "type",
        ],
        "ItemBatch": [
            "domain", "expectedEffectiveRevision", "items", "prefetchedEnteredViewportDelta",
            "requestId", "requiredCapabilities", "schemaVersion", "siteId", "token", "type", "window",
        ],
        "ItemBatchResponse": [
            "effectiveRevision", "requestId", "requiredCapabilities", "results",
            "schemaVersion", "stateTransition", "token", "type",
        ],
        "Window": [
            "prefetchedEnteredViewportDelta", "requestId", "requiredCapabilities", "schemaVersion",
            "type", "window",
        ],
        "WindowAck": [
            "acceptedSequence", "requestId", "requiredCapabilities", "schemaVersion", "token", "type",
        ],
        "Supersede": [
            "requestId", "requiredCapabilities", "schemaVersion", "token", "type",
        ],
        "SupersedeAck": [
            "requestId", "requiredCapabilities", "schemaVersion", "token", "type",
        ],
        "GetSiteStatus": [
            "pluginHealth", "requestId", "requiredCapabilities", "safariAccess",
            "schemaVersion", "type",
        ],
        "GetSiteStatusResponse": [
            "consentStatus", "effectiveRevision", "globalFilteringEnabled", "importedSites",
            "modelReadiness", "requestId", "requiredCapabilities", "schemaVersion", "sites",
            "type", "waitSettings",
        ],
        "SetSiteFiltering": [
            "enabled", "expectedRevision", "requestId", "requiredCapabilities",
            "schemaVersion", "siteId", "type",
        ],
        "SetFiltering": [
            "enabled", "expectedRevision", "requestId", "requiredCapabilities",
            "schemaVersion", "type",
        ],
        "SetFilteringResponse": [
            "committed", "conflictReason", "effectiveRevision", "requestId",
            "requiredCapabilities", "schemaVersion", "type",
        ],
        "MarkSeen": [
            "requestId", "requiredCapabilities", "schemaVersion", "siteIds", "type",
        ],
        "MarkSeenAck": [
            "markedSiteIds", "requestId", "requiredCapabilities", "schemaVersion", "type",
        ],
        "GetPageState": [
            "origin", "pageSessionId", "requestId", "requiredCapabilities",
            "schemaVersion", "siteId", "type",
        ],
        "PageStateResponse": [
            "activationToken", "activeQuestions", "effectiveRevision", "pageSessionId",
            "requestId", "requiredCapabilities", "schemaVersion", "siteId", "status",
            "type", "waitSettings",
        ],
        "Activated": [
            "effectiveRevision", "requestId", "requiredCapabilities", "schemaVersion",
            "token", "type", "waitSettings",
        ],
        "SiteStateChanged": [
            "activeQuestions", "effectiveRevision", "reSubmitVisibleItems", "requestId",
            "requiredCapabilities", "schemaVersion", "siteId", "status", "transition",
            "type", "waitSettings",
        ],
        "ReportPluginHealth": [
            "health", "pageSessionId", "requestId", "requiredCapabilities",
            "schemaVersion", "siteId", "type",
        ],
        "RevealItem": [
            "itemId", "origin", "pageSessionId", "requestId", "requiredCapabilities",
            "schemaVersion", "siteId", "type",
        ],
        "GetRevealedItems": [
            "origin", "requestId", "requiredCapabilities", "schemaVersion", "siteId", "type",
        ],
        "RevealedItemsResponse": [
            "itemIds", "origin", "requestId", "requiredCapabilities", "schemaVersion",
            "siteId", "type",
        ],
        "PresentationCommand": [
            "action", "activationToken", "effectiveRevision", "pageSessionId",
            "requestGeneration", "requestId", "requiredCapabilities", "schemaVersion",
            "target", "type",
        ],
    ]
}
