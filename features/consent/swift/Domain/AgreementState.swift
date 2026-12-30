import SharedContracts

/// One mandatory agreement document identified by stable ID, version, and SHA-256 digest (`032`, `31.5`).
public struct AgreementDocument: Equatable, Hashable, Sendable {
    public let documentId: String
    public let version: String
    public let sha256: SHA256Digest

    public init(
        documentId: String,
        version: String,
        sha256: SHA256Digest
    ) throws(ConsentStoreError) {
        guard Self.isValidIdentifier(documentId), Self.isValidVersion(version) else {
            throw .corrupt
        }
        self.documentId = documentId
        self.version = version
        self.sha256 = sha256
    }

    private static func isValidIdentifier(_ value: String) -> Bool {
        let bytes = value.utf8
        guard !bytes.isEmpty, bytes.count <= 64 else { return false }
        return bytes.allSatisfy { byte in
            (byte >= 0x30 && byte <= 0x39)
                || (byte >= 0x41 && byte <= 0x5A)
                || (byte >= 0x61 && byte <= 0x7A)
                || byte == 0x2D || byte == 0x5F || byte == 0x2E
        }
    }

    private static func isValidVersion(_ value: String) -> Bool {
        let bytes = value.utf8
        return !bytes.isEmpty && bytes.count <= 64 && !bytes.contains(0x00)
    }
}

/// Non-empty, canonically ordered set of mandatory pre-use agreement documents (`032`, `31.5`).
/// Changing any document's version or SHA-256 deterministically changes `compositeDigest`.
public struct AgreementDocumentSet: Equatable, Hashable, Sendable {
    public let agreementVersion: String
    public let documents: [AgreementDocument]
    public let compositeDigest: SHA256Digest

    public init(
        agreementVersion: String,
        documents: [AgreementDocument]
    ) throws(ConsentStoreError) {
        let versionBytes = agreementVersion.utf8
        guard !versionBytes.isEmpty, versionBytes.count <= 64, !versionBytes.contains(0x00) else {
            throw .corrupt
        }
        guard !documents.isEmpty else {
            throw .corrupt
        }
        let sorted = documents.sorted { lhs, rhs in lhs.documentId < rhs.documentId }
        let uniqueIds = Set(sorted.map(\.documentId))
        guard uniqueIds.count == sorted.count else {
            throw .corrupt
        }
        let canonicalPayload: PureJSONValue = .object([
            "agreementVersion": .string(agreementVersion),
            "documents": .array(
                sorted.map { doc in
                    .object([
                        "documentId": .string(doc.documentId),
                        "sha256": .string(doc.sha256.rawValue),
                        "version": .string(doc.version),
                    ])
                }
            ),
        ])
        let hex = PureSHA256.digestHex(PureJSON.encodeCanonicalUTF8(canonicalPayload))
        let digest: SHA256Digest
        do {
            digest = try SHA256Digest(hex, field: "compositeDigest")
        } catch {
            throw .corrupt
        }
        self.agreementVersion = agreementVersion
        self.documents = sorted
        self.compositeDigest = digest
    }
}

/// Pure device-local agreement state (`032`, `07-module-catalog-contracts.md`, `A3`).
/// Mirrors `SharedContracts.ConsentStatus` 1:1 (`missing | current | outdated`).
public enum AgreementState: String, Equatable, Hashable, Sendable, CaseIterable {
    case missing
    case current
    case outdated

    /// Only `.current` authorizes page reading or local filtering on this device.
    public var isFilteringAuthorized: Bool {
        self == .current
    }

    /// Exact 1:1 wire mirror for `GetSiteStatusResponse.consentStatus` (`CON-01`, `A3`).
    public var wireConsentStatus: ConsentStatus {
        switch self {
        case .missing: return .missing
        case .current: return .current
        case .outdated: return .outdated
        }
    }
}

/// Closed subset of `AgreementState` that does not authorize reading or filtering.
/// Makes `.unauthorized(.current, ...)` unconstructable at compile time.
public enum UnauthorizedAgreementState: String, Equatable, Hashable, Sendable, CaseIterable {
    case missing
    case outdated

    public var agreementState: AgreementState {
        switch self {
        case .missing: return .missing
        case .outdated: return .outdated
        }
    }

    public var wireConsentStatus: ConsentStatus {
        agreementState.wireConsentStatus
    }
}

/// Explicit user consent action with injected time and app version (`PURE-01`, `A2`).
public enum AgreementCommand: Equatable, Hashable, Sendable {
    case accept(documentSet: AgreementDocumentSet, recordedAtUtc: String, appVersion: String)
    case withdraw(documentSet: AgreementDocumentSet, recordedAtUtc: String, appVersion: String)
}

/// Pure result of applying one `AgreementCommand` to an optional current `ConsentRecord`.
public struct AgreementTransitionOutcome: Equatable, Hashable, Sendable {
    public let state: AgreementState
    public let record: ConsentRecord
}

/// Pure, deterministic `AgreementState` evaluator and transition machine (`032`, `PURE-01`, `A2`).
public enum AgreementStateMachine: Sendable {
    /// Evaluates whether `record` currently authorizes reading and local filtering under `currentDocuments`.
    public static func evaluate(
        record: ConsentRecord?,
        currentDocuments: AgreementDocumentSet
    ) -> AgreementState {
        guard let record else {
            return .missing
        }
        switch record.decision {
        case .withdrawn:
            return .missing
        case .accepted:
            let versionMatches = record.documentVersion == currentDocuments.agreementVersion
            let digestMatches = record.documentDigest == currentDocuments.compositeDigest
            if versionMatches && digestMatches {
                return .current
            }
            return .outdated
        }
    }

    /// Evaluates `record` against `currentDocuments` once and produces a closed authorization outcome.
    public static func authorize(
        record: ConsentRecord?,
        currentDocuments: AgreementDocumentSet
    ) -> ConsentAuthorizationOutcome {
        guard let record else {
            return .denied(.unauthorized(state: .missing, consentRevision: 0))
        }
        switch evaluate(record: record, currentDocuments: currentDocuments) {
        case .current:
            return .authorized(
                ConsentAuthorizationToken(
                    consentRevision: record.consentRevision,
                    documentVersion: record.documentVersion,
                    documentDigest: record.documentDigest
                )
            )
        case .missing:
            return .denied(.unauthorized(state: .missing, consentRevision: record.consentRevision))
        case .outdated:
            return .denied(.unauthorized(state: .outdated, consentRevision: record.consentRevision))
        }
    }

    /// Applies `command` purely with strictly monotonic `consentRevision` on both `accept` and `withdraw`.
    public static func apply(
        command: AgreementCommand,
        currentRecord: ConsentRecord?
    ) throws(ConsentStoreError) -> AgreementTransitionOutcome {
        let nextRevision = (currentRecord?.consentRevision ?? 0) + 1
        switch command {
        case .accept(let documentSet, let recordedAtUtc, let appVersion):
            let nextRecord = try ConsentRecord(
                schemaVersion: ConsentStoreSchema.currentVersion,
                consentRevision: nextRevision,
                decision: .accepted,
                documentVersion: documentSet.agreementVersion,
                documentDigest: documentSet.compositeDigest,
                recordedAtUtc: recordedAtUtc,
                appVersion: appVersion
            )
            return AgreementTransitionOutcome(
                state: evaluate(record: nextRecord, currentDocuments: documentSet),
                record: nextRecord
            )
        case .withdraw(let documentSet, let recordedAtUtc, let appVersion):
            let version = currentRecord?.documentVersion ?? documentSet.agreementVersion
            let digest = currentRecord?.documentDigest ?? documentSet.compositeDigest
            let nextRecord = try ConsentRecord(
                schemaVersion: ConsentStoreSchema.currentVersion,
                consentRevision: nextRevision,
                decision: .withdrawn,
                documentVersion: version,
                documentDigest: digest,
                recordedAtUtc: recordedAtUtc,
                appVersion: appVersion
            )
            return AgreementTransitionOutcome(
                state: evaluate(record: nextRecord, currentDocuments: documentSet),
                record: nextRecord
            )
        }
    }
}

/// Proof token issued by `issueIfAuthorized(record:currentDocuments:)` or `AgreementStateMachine.authorize`
/// strictly when `record` evaluates to `.current` against `currentDocuments` (`032`).
/// Cannot be constructed for `.missing`, `.outdated`, `.withdrawn`, or corrupt records.
public struct ConsentAuthorizationToken: Equatable, Hashable, Sendable {
    public let consentRevision: Int64
    public let documentVersion: String
    public let documentDigest: SHA256Digest

    fileprivate init(consentRevision: Int64, documentVersion: String, documentDigest: SHA256Digest) {
        self.consentRevision = consentRevision
        self.documentVersion = documentVersion
        self.documentDigest = documentDigest
    }

    /// Issues a token if and only if `record` evaluates to `.current` against `currentDocuments`.
    public static func issueIfAuthorized(
        record: ConsentRecord?,
        currentDocuments: AgreementDocumentSet
    ) -> ConsentAuthorizationToken? {
        guard
            case .authorized(let token) = AgreementStateMachine.authorize(
                record: record, currentDocuments: currentDocuments
            )
        else {
            return nil
        }
        return token
    }
}

/// Compile-time PRIV-03 guard preventing string interpolation of `ConsentAuthorizationToken`.
extension DefaultStringInterpolation {
    public func appendInterpolation(
        _ value: ConsentAuthorizationToken, priv03ForbiddenInterpolationA: Bool = false
    ) {}
    public func appendInterpolation(
        _ value: ConsentAuthorizationToken, priv03ForbiddenInterpolationB: UInt8 = 0
    ) {}
}

/// Single authoritative refusal taxonomy distinguishing unauthorized consent from screen-locked
/// storage (`.locked` -> `SiteStatus.paused(.locked)`) and storage corruption / unsupported
/// future schemas (`.storageError` -> `SiteStatus.paused(.storageError)`) (`032` Deliver #3).
public enum ConsentDenial: Error, Equatable, Sendable {
    case unauthorized(state: UnauthorizedAgreementState, consentRevision: Int64)
    case locked
    case storageError(ConsentStoreError)

    public var consentRevision: Int64 {
        switch self {
        case .unauthorized(_, let revision): return revision
        case .locked, .storageError: return 0
        }
    }

    /// Wire `ConsentStatus` mirror (`missing | outdated`, `A3`).
    /// For `.locked`/`.storageError`, `sitePausedReason` carries the authoritative distinction.
    public var wireConsentStatus: ConsentStatus {
        switch self {
        case .unauthorized(let state, _): return state.wireConsentStatus
        case .locked, .storageError: return .missing
        }
    }

    /// Exact `SiteStatus.paused(...)` mapping required by `032` Deliver #3:
    /// - `.unauthorized` (`.missing` / `.outdated`) -> `.agreementMissing`
    /// - `.locked` -> `.locked`
    /// - `.storageError` (`.corrupt`, `.unsupportedSchemaVersion`, etc.) -> `.storageError`
    public var sitePausedReason: PausedReason {
        switch self {
        case .unauthorized: return .agreementMissing
        case .locked: return .locked
        case .storageError: return .storageError
        }
    }

    /// Maps consent denial to `SetFiltering` / `SetSiteFiltering` conflict reason.
    public var filteringConflictReason: RevisionConflictReason {
        switch self {
        case .unauthorized: return .agreementMissing
        case .locked, .storageError: return .storageError
        }
    }
}

/// Closed, typed native authorization outcome (`032` Deliver #3).
public enum ConsentAuthorizationOutcome: Equatable, Sendable {
    case authorized(ConsentAuthorizationToken)
    case denied(ConsentDenial)

    public var isAuthorized: Bool {
        if case .authorized = self { return true }
        return false
    }

    public var consentRevision: Int64 {
        switch self {
        case .authorized(let token): return token.consentRevision
        case .denied(let denial): return denial.consentRevision
        }
    }

    public var wireConsentStatus: ConsentStatus {
        switch self {
        case .authorized: return .current
        case .denied(let denial): return denial.wireConsentStatus
        }
    }

    public var sitePausedReason: PausedReason? {
        switch self {
        case .authorized: return nil
        case .denied(let denial): return denial.sitePausedReason
        }
    }

    public var filteringConflictReason: RevisionConflictReason? {
        switch self {
        case .authorized: return nil
        case .denied(let denial): return denial.filteringConflictReason
        }
    }
}
