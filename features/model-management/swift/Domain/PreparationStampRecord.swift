import SharedContracts

/// Explicit schema version and file-name constants for `PreparationStamp` persistence (`030`, `058`).
public enum PreparationStampStoreSchema: Sendable {
    public static let currentVersion = 1
    public static let subdirectoryName = "Sensitive"
    public static let fileName = "preparation-stamp.v1.json"
}

/// Process role selecting write coordination behavior (`ADR-0064` decision 10).
public enum PreparationStampWriteRole: Equatable, Sendable {
    case containingApp
    case extensionHandler
}

/// Typed read result for the device-local `PreparationStamp` store.
public enum PreparationStampReadResult: Equatable, Sendable {
    case absent
    case present(PreparationStampRecord)
}

/// Closed, privacy-safe error taxonomy for `PreparationStampFileStore` (`030`, `031`, `058`).
public enum PreparationStampStoreError: Error, Equatable, Hashable, Sendable {
    case unavailable(reason: String)
    case locked
    case corrupt
    case unsupportedSchemaVersion(Int)
    case revisionConflict(expected: Int64, actual: Int64)
    case noSpace
    case ioFailure(errno: Int32)
}

extension PreparationStampStoreError: CustomStringConvertible, CustomDebugStringConvertible {
    public var description: String {
        switch self {
        case .unavailable(let reason):
            return "PreparationStampStoreError.unavailable(\(reason))"
        case .locked:
            return "PreparationStampStoreError.locked"
        case .corrupt:
            return "PreparationStampStoreError.corrupt"
        case .unsupportedSchemaVersion(let version):
            return "PreparationStampStoreError.unsupportedSchemaVersion(\(version))"
        case .revisionConflict(let expected, let actual):
            return "PreparationStampStoreError.revisionConflict(expected=\(expected), actual=\(actual))"
        case .noSpace:
            return "PreparationStampStoreError.noSpace"
        case .ioFailure(let code):
            return "PreparationStampStoreError.ioFailure(errno=\(code))"
        }
    }

    public var debugDescription: String { description }
}

/// Immutable 5-field `PreparationStamp` record (`model-management` owner, ADR-0064 decision 11, `PRIV-03`).
/// Deliberately omits `osBuild` and `appBuildNumber` so routine OS/app updates stay usable.
public struct PreparationStampRecord: Equatable, Hashable, Sendable {
    public let schemaVersion: Int
    public let stampRevision: Int64
    public let artifactDigest: SHA256Digest
    public let artifactValidationVersion: String
    public let runtimeBinaryDigest: SHA256Digest
    public let tokenizerDigest: SHA256Digest
    public let nUbatch: Int

    public init(
        schemaVersion: Int = PreparationStampStoreSchema.currentVersion,
        stampRevision: Int64,
        artifactDigest: SHA256Digest,
        artifactValidationVersion: String,
        runtimeBinaryDigest: SHA256Digest,
        tokenizerDigest: SHA256Digest,
        nUbatch: Int
    ) throws(PreparationStampStoreError) {
        guard schemaVersion == PreparationStampStoreSchema.currentVersion else {
            throw .unsupportedSchemaVersion(schemaVersion)
        }
        guard stampRevision >= 1, stampRevision <= EffectiveStateRevision.maxSafeRevision else {
            throw .corrupt
        }
        guard !artifactValidationVersion.utf8.isEmpty, artifactValidationVersion.utf8.count <= 64 else {
            throw .corrupt
        }
        guard nUbatch >= 1, nUbatch <= 4096 else {
            throw .corrupt
        }
        self.schemaVersion = schemaVersion
        self.stampRevision = stampRevision
        self.artifactDigest = artifactDigest
        self.artifactValidationVersion = artifactValidationVersion
        self.runtimeBinaryDigest = runtimeBinaryDigest
        self.tokenizerDigest = tokenizerDigest
        self.nUbatch = nUbatch
    }
}

/// Pure strict RFC 8259 JSON codec for `PreparationStampRecord` (`PURE-01`, `030`, `058`).
public enum PreparationStampRecordCodec: Sendable {
    private static let allowedKeys: Set<String> = [
        "schemaVersion",
        "stampRevision",
        "artifactDigest",
        "artifactValidationVersion",
        "runtimeBinaryDigest",
        "tokenizerDigest",
        "nUbatch",
    ]

    public static func encode(_ record: PreparationStampRecord) -> [UInt8] {
        PureJSON.encodeCanonicalUTF8(
            .object([
                "schemaVersion": .int(Int64(record.schemaVersion)),
                "stampRevision": .int(record.stampRevision),
                "artifactDigest": .string(record.artifactDigest.rawValue),
                "artifactValidationVersion": .string(record.artifactValidationVersion),
                "runtimeBinaryDigest": .string(record.runtimeBinaryDigest.rawValue),
                "tokenizerDigest": .string(record.tokenizerDigest.rawValue),
                "nUbatch": .int(Int64(record.nUbatch)),
            ])
        )
    }

    public static func decode(
        _ utf8Bytes: [UInt8]
    ) throws(PreparationStampStoreError) -> PreparationStampRecord {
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
            let schema = Int(exactly: rawSchema)
        else {
            throw .corrupt
        }
        guard schema == PreparationStampStoreSchema.currentVersion else {
            throw .unsupportedSchemaVersion(schema)
        }
        guard Set(map.keys) == allowedKeys else {
            throw .corrupt
        }
        guard case .int(let revision)? = map["stampRevision"],
            case .string(let rawArtifact)? = map["artifactDigest"],
            case .string(let validationVersion)? = map["artifactValidationVersion"],
            case .string(let rawRuntime)? = map["runtimeBinaryDigest"],
            case .string(let rawTokenizer)? = map["tokenizerDigest"],
            case .int(let rawUbatch)? = map["nUbatch"],
            let nUbatch = Int(exactly: rawUbatch)
        else {
            throw .corrupt
        }
        let artifactDigest: SHA256Digest
        let runtimeDigest: SHA256Digest
        let tokenizerDigest: SHA256Digest
        do {
            artifactDigest = try SHA256Digest(rawArtifact, field: "artifactDigest")
            runtimeDigest = try SHA256Digest(rawRuntime, field: "runtimeBinaryDigest")
            tokenizerDigest = try SHA256Digest(rawTokenizer, field: "tokenizerDigest")
        } catch {
            throw .corrupt
        }
        return try PreparationStampRecord(
            schemaVersion: schema,
            stampRevision: revision,
            artifactDigest: artifactDigest,
            artifactValidationVersion: validationVersion,
            runtimeBinaryDigest: runtimeDigest,
            tokenizerDigest: tokenizerDigest,
            nUbatch: nUbatch
        )
    }
}

/// Compile-time PRIV-03 (B5) guard declared alongside `PreparationStampRecord` in
/// `ModelManagementDomain`: paired non-mutating concrete overloads intentionally create compile-time
/// overload ambiguity on `"\(record)"` for every consumer importing Domain, Adapters, or Composition
/// (direct, typealias, and pattern-bound bindings).
extension DefaultStringInterpolation {
    public func appendInterpolation(
        _ value: PreparationStampRecord, priv03ForbiddenInterpolationA: Bool = false
    ) {}
    public func appendInterpolation(
        _ value: PreparationStampRecord, priv03ForbiddenInterpolationB: UInt8 = 0
    ) {}
}
