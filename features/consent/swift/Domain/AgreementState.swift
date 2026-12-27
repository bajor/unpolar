import SharedContracts

/// Pure FIPS 180-4 SHA-256 implementation over UTF-8 bytes so `ConsentDomain` stays free of
/// platform crypto/IO imports (`PURE-01`, `032`).
enum PureSHA256: Sendable {
    private static let initialHash: [UInt32] = [
        0x6a09_e667, 0xbb67_ae85, 0x3c6e_f372, 0xa54f_f53a,
        0x510e_527f, 0x9b05_688c, 0x1f83_d9ab, 0x5be0_cd19,
    ]

    private static let roundConstants: [UInt32] = [
        0x428a_2f98, 0x7137_4491, 0xb5c0_fbcf, 0xe9b5_dba5, 0x3956_c25b, 0x59f1_11f1, 0x923f_82a4,
        0xab1c_5ed5,
        0xd807_aa98, 0x1283_5b01, 0x2431_85be, 0x550c_7dc3, 0x72be_5d74, 0x80de_b1fe, 0x9bdc_06a7,
        0xc19b_f174,
        0xe49b_69c1, 0xefbe_4786, 0x0fc1_9dc6, 0x240c_a1cc, 0x2de9_2c6f, 0x4a74_84aa, 0x5cb0_a9dc,
        0x76f9_88da,
        0x983e_5152, 0xa831_c66d, 0xb003_27c8, 0xbf59_7fc7, 0xc6e0_0bf3, 0xd5a7_9147, 0x06ca_6351,
        0x1429_2967,
        0x27b7_0a85, 0x2e1b_2138, 0x4d2c_6dfc, 0x5338_0d13, 0x650a_7354, 0x766a_0abb, 0x81c2_c92e,
        0x9272_2c85,
        0xa2bf_e8a1, 0xa81a_664b, 0xc24b_8b70, 0xc76c_51a3, 0xd192_e819, 0xd699_0624, 0xf40e_3585,
        0x106a_a070,
        0x19a4_c116, 0x1e37_6c08, 0x2748_774c, 0x34b0_bcb5, 0x391c_0cb3, 0x4ed8_aa4a, 0x5b9c_ca4f,
        0x682e_6ff3,
        0x748f_82ee, 0x78a5_636f, 0x84c8_7814, 0x8cc7_0208, 0x90be_fffa, 0xa450_6ceb, 0xbef9_a3f7,
        0xc671_78f2,
    ]

    private static let hexCharacters: [Character] = Array("0123456789abcdef")

    static func digestHex(_ input: [UInt8]) -> String {
        let padded = padMessage(input)
        var state = initialHash
        var offset = 0
        while offset < padded.count {
            state = compressBlock(padded, offset: offset, state: state)
            offset += 64
        }
        var hex = ""
        hex.reserveCapacity(64)
        for word in state {
            for shift in stride(from: 28, through: 0, by: -4) {
                hex.append(hexCharacters[Int((word >> shift) & 0x0f)])
            }
        }
        return hex
    }

    private static func padMessage(_ input: [UInt8]) -> [UInt8] {
        let bitLength = UInt64(input.count) &* 8
        var padded = input
        padded.append(0x80)
        while padded.count % 64 != 56 {
            padded.append(0x00)
        }
        for shift in stride(from: 56, through: 0, by: -8) {
            padded.append(UInt8(truncatingIfNeeded: bitLength >> shift))
        }
        return padded
    }

    private static func compressBlock(_ bytes: [UInt8], offset: Int, state: [UInt32]) -> [UInt32] {
        var schedule = [UInt32](repeating: 0, count: 64)
        for idx in 0..<16 {
            let base = offset + idx * 4
            schedule[idx] =
                (UInt32(bytes[base]) << 24)
                | (UInt32(bytes[base + 1]) << 16)
                | (UInt32(bytes[base + 2]) << 8)
                | UInt32(bytes[base + 3])
        }
        for idx in 16..<64 {
            let sigma0 =
                rotateRight(schedule[idx - 15], 7) ^ rotateRight(schedule[idx - 15], 18)
                ^ (schedule[idx - 15] >> 3)
            let sigma1 =
                rotateRight(schedule[idx - 2], 17) ^ rotateRight(schedule[idx - 2], 19)
                ^ (schedule[idx - 2] >> 10)
            schedule[idx] = schedule[idx - 16] &+ sigma0 &+ schedule[idx - 7] &+ sigma1
        }
        var regA = state[0]
        var regB = state[1]
        var regC = state[2]
        var regD = state[3]
        var regE = state[4]
        var regF = state[5]
        var regG = state[6]
        var regH = state[7]
        for idx in 0..<64 {
            let sum1 = rotateRight(regE, 6) ^ rotateRight(regE, 11) ^ rotateRight(regE, 25)
            let choice = (regE & regF) ^ (~regE & regG)
            let temp1 = regH &+ sum1 &+ choice &+ roundConstants[idx] &+ schedule[idx]
            let sum0 = rotateRight(regA, 2) ^ rotateRight(regA, 13) ^ rotateRight(regA, 22)
            let maj = (regA & regB) ^ (regA & regC) ^ (regB & regC)
            let temp2 = sum0 &+ maj
            regH = regG
            regG = regF
            regF = regE
            regE = regD &+ temp1
            regD = regC
            regC = regB
            regB = regA
            regA = temp1 &+ temp2
        }
        return [
            state[0] &+ regA, state[1] &+ regB, state[2] &+ regC, state[3] &+ regD,
            state[4] &+ regE, state[5] &+ regF, state[6] &+ regG, state[7] &+ regH,
        ]
    }

    private static func rotateRight(_ value: UInt32, _ bits: UInt32) -> UInt32 {
        (value >> bits) | (value << (32 - bits))
    }
}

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
