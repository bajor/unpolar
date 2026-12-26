import SharedContracts

/// Explicit schema version constants for `ConsentRecord` persistence (`030`, `058`).
public enum ConsentStoreSchema: Sendable {
    public static let currentVersion = 1
    public static let fileName = "consent-record.v1.json"
    public static let subdirectoryName = "Sensitive"
}

/// Device-local agreement decision stored in `ConsentRecord`.
public enum ConsentDecisionKind: String, Equatable, Hashable, Sendable, CaseIterable {
    case accepted
    case withdrawn
}

/// Process role selecting write coordination behavior (`ADR-0064` decision 10).
/// `.extensionHandler` performs strictly lock-free reads and zero `NSFileCoordinator` XPC calls.
public enum ConsentStoreWriteRole: Equatable, Sendable {
    case containingApp
    case extensionHandler
}

/// Typed read result for the device-local `ConsentRecord` store.
public enum ConsentStoreReadResult: Equatable, Sendable {
    case absent
    case present(ConsentRecord)
}

/// Closed, privacy-safe error taxonomy for `ConsentFileStore` (`030`, `031`, `032`, `058`).
public enum ConsentStoreError: Error, Equatable, Hashable, Sendable {
    case unavailable(reason: String)
    case locked
    case corrupt
    case unsupportedSchemaVersion(Int)
    case revisionConflict(expected: Int64, actual: Int64)
    case noSpace
    case ioFailure(errno: Int32)
}

extension ConsentStoreError: CustomStringConvertible, CustomDebugStringConvertible {
    public var description: String {
        switch self {
        case .unavailable(let reason):
            return "ConsentStoreError.unavailable(\(reason))"
        case .locked:
            return "ConsentStoreError.locked"
        case .corrupt:
            return "ConsentStoreError.corrupt"
        case .unsupportedSchemaVersion(let version):
            return "ConsentStoreError.unsupportedSchemaVersion(\(version))"
        case .revisionConflict(let expected, let actual):
            return "ConsentStoreError.revisionConflict(expected=\(expected), actual=\(actual))"
        case .noSpace:
            return "ConsentStoreError.noSpace"
        case .ioFailure(let code):
            return "ConsentStoreError.ioFailure(errno=\(code))"
        }
    }

    public var debugDescription: String { description }
}

/// Immutable, revisioned device-local agreement record (`consent` feature owner, `PRIV-03`).
/// Sensitive by default: carries no printable document or consent details in descriptions.
public struct ConsentRecord: Equatable, Hashable, Sendable {
    public let schemaVersion: Int
    public let consentRevision: Int64
    public let decision: ConsentDecisionKind
    public let documentVersion: String
    public let documentDigest: SHA256Digest
    public let recordedAtUtc: String
    public let appVersion: String

    public init(
        schemaVersion: Int = ConsentStoreSchema.currentVersion,
        consentRevision: Int64,
        decision: ConsentDecisionKind,
        documentVersion: String,
        documentDigest: SHA256Digest,
        recordedAtUtc: String,
        appVersion: String
    ) throws(ConsentStoreError) {
        guard schemaVersion == ConsentStoreSchema.currentVersion else {
            throw .unsupportedSchemaVersion(schemaVersion)
        }
        guard consentRevision >= 1, consentRevision <= EffectiveStateRevision.maxSafeRevision else {
            throw .corrupt
        }
        guard Self.isValidBoundedString(documentVersion, maxBytes: 64),
            Self.isValidBoundedString(recordedAtUtc, maxBytes: 64),
            Self.isValidBoundedString(appVersion, maxBytes: 32)
        else {
            throw .corrupt
        }
        self.schemaVersion = schemaVersion
        self.consentRevision = consentRevision
        self.decision = decision
        self.documentVersion = documentVersion
        self.documentDigest = documentDigest
        self.recordedAtUtc = recordedAtUtc
        self.appVersion = appVersion
    }

    /// Produces a successor record with strictly monotonic `consentRevision + 1`.
    public func nextRecord(
        decision: ConsentDecisionKind,
        documentVersion: String,
        documentDigest: SHA256Digest,
        recordedAtUtc: String,
        appVersion: String
    ) throws(ConsentStoreError) -> ConsentRecord {
        guard consentRevision < EffectiveStateRevision.maxSafeRevision else {
            throw .corrupt
        }
        return try ConsentRecord(
            schemaVersion: ConsentStoreSchema.currentVersion,
            consentRevision: consentRevision + 1,
            decision: decision,
            documentVersion: documentVersion,
            documentDigest: documentDigest,
            recordedAtUtc: recordedAtUtc,
            appVersion: appVersion
        )
    }

    private static func isValidBoundedString(_ value: String, maxBytes: Int) -> Bool {
        let bytes = value.utf8
        return !bytes.isEmpty && bytes.count <= maxBytes
    }
}

/// Pure strict RFC 8259 JSON codec for `ConsentRecord` (`PURE-01`, `030`, `058`).
public enum ConsentRecordCodec: Sendable {
    private static let allowedKeys: Set<String> = [
        "schemaVersion",
        "consentRevision",
        "decision",
        "documentVersion",
        "documentDigest",
        "recordedAtUtc",
        "appVersion",
    ]

    public static func encode(_ record: ConsentRecord) -> [UInt8] {
        let root: PureJSONValue = .object([
            "schemaVersion": .int(Int64(record.schemaVersion)),
            "consentRevision": .int(record.consentRevision),
            "decision": .string(record.decision.rawValue),
            "documentVersion": .string(record.documentVersion),
            "documentDigest": .string(record.documentDigest.rawValue),
            "recordedAtUtc": .string(record.recordedAtUtc),
            "appVersion": .string(record.appVersion),
        ])
        return PureJSON.encodeCanonicalUTF8(root)
    }

    public static func decode(_ utf8Bytes: [UInt8]) throws(ConsentStoreError) -> ConsentRecord {
        let parsed: PureJSONValue
        do {
            parsed = try PureJSON.parse(utf8Bytes: utf8Bytes)
        } catch {
            throw .corrupt
        }
        guard case .object(let map) = parsed else {
            throw .corrupt
        }
        guard case .int(let rawSchema)? = map["schemaVersion"],
            let schemaVersion = Int(exactly: rawSchema)
        else {
            throw .corrupt
        }
        guard schemaVersion == ConsentStoreSchema.currentVersion else {
            throw .unsupportedSchemaVersion(schemaVersion)
        }
        guard Set(map.keys) == allowedKeys else {
            throw .corrupt
        }
        guard case .int(let revision)? = map["consentRevision"],
            case .string(let decisionRaw)? = map["decision"],
            let decision = ConsentDecisionKind(rawValue: decisionRaw),
            case .string(let docVersion)? = map["documentVersion"],
            case .string(let digestRaw)? = map["documentDigest"],
            case .string(let recordedAt)? = map["recordedAtUtc"],
            case .string(let appVersion)? = map["appVersion"]
        else {
            throw .corrupt
        }
        let digest: SHA256Digest
        do {
            digest = try SHA256Digest(digestRaw, field: "documentDigest")
        } catch {
            throw .corrupt
        }
        return try ConsentRecord(
            schemaVersion: schemaVersion,
            consentRevision: revision,
            decision: decision,
            documentVersion: docVersion,
            documentDigest: digest,
            recordedAtUtc: recordedAt,
            appVersion: appVersion
        )
    }
}

/// Compile-time PRIV-03 (B5) guard declared alongside `ConsentRecord` in `ConsentDomain`:
/// paired non-mutating concrete overloads intentionally create compile-time overload ambiguity on
/// `"\(record)"` for every consumer importing Domain, Adapters, or Composition (direct, typealias,
/// and pattern-bound bindings).
extension DefaultStringInterpolation {
    public func appendInterpolation(
        _ value: ConsentRecord, priv03ForbiddenInterpolationA: Bool = false
    ) {}
    public func appendInterpolation(
        _ value: ConsentRecord, priv03ForbiddenInterpolationB: UInt8 = 0
    ) {}
}
