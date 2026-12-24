import Foundation
import SharedContracts

/// Closed, privacy-safe rejection codes returned across the native bridge boundary (Task 021, B2-B5, A1).
public enum NativeBridgeErrorCode: String, Equatable, Hashable, Sendable {
    case malformedPayload = "malformed_payload"
    case unsupportedOperation = "unsupported_operation"
    case forbiddenEnvelope = "forbidden_envelope"
    case originMismatch = "origin_mismatch"
    case originUnavailable = "origin_unavailable"
    case boundExceeded = "bound_exceeded"
    case deadlineExpired = "deadline_expired"
    case duplicateRequest = "duplicate_request"
    case cancelled = "cancelled"
    case internalFailure = "internal_failure"
}

/// Privacy-safe structured error emitted by the native bridge (B5: holds zero message text).
public struct NativeBridgeError: Error, Equatable, Hashable, Sendable {
    public let code: NativeBridgeErrorCode
    public let field: String?
    public let requestId: String?
    public let retryable: Bool

    public init(
        code: NativeBridgeErrorCode,
        field: String? = nil,
        requestId: String? = nil,
        retryable: Bool = false
    ) {
        self.code = code
        self.field = field
        self.requestId = requestId
        self.retryable = retryable
    }

    /// Encode as a privacy-safe Safari native-messaging rejection dictionary (B5).
    public func toWireDictionary() -> [String: Any] {
        [
            "bridgeOutcome": "rejected",
            "code": code.rawValue,
            "field": field ?? NSNull(),
            "requestId": requestId ?? NSNull(),
            "retryable": retryable,
        ]
    }
}

extension NativeBridgeError: CustomStringConvertible, CustomDebugStringConvertible {
    public var description: String {
        let fieldLabel = field ?? "none"
        let requestLabel = requestId ?? "none"
        return "NativeBridgeError(code=\(code.rawValue), field=\(fieldLabel), "
            + "requestId=\(requestLabel), retryable=\(retryable))"
    }

    public var debugDescription: String { description }
}

/// Availability of an OS-attested web-page origin signal at the native bridge boundary (B2).
public enum PlatformOriginSignal: Equatable, Sendable {
    case verified(OriginString)
    /// Recorded Safari platform gap: `SafariServices` `NSExtensionItem.userInfo` provides only
    /// `SFExtensionMessageKey` and `SFExtensionProfileKey` (verified on MacOSX26.5 and iPhoneOS26.5 SDKs).
    case unavailableOnSafariNativeBoundary
}

/// Trusted sender metadata supplied to the native bridge boundary (Task 021, B2).
public struct NativeBridgeSenderContext: Equatable, Sendable {
    public let originSignal: PlatformOriginSignal
    public let declaredOrigin: OriginString?
    public let profileIdentifier: UUID?

    public init(
        originSignal: PlatformOriginSignal,
        declaredOrigin: OriginString? = nil,
        profileIdentifier: UUID? = nil
    ) {
        self.originSignal = originSignal
        self.declaredOrigin = declaredOrigin
        self.profileIdentifier = profileIdentifier
    }

    public static func make(
        trustedOrigin: String?,
        declaredOrigin: String? = nil,
        profileIdentifier: UUID? = nil
    ) throws -> NativeBridgeSenderContext {
        let signal: PlatformOriginSignal =
            if let trustedOrigin {
                .verified(try OriginString(trustedOrigin))
            } else {
                .unavailableOnSafariNativeBoundary
            }
        let declared = try declaredOrigin.map { try OriginString($0) }
        return NativeBridgeSenderContext(
            originSignal: signal,
            declaredOrigin: declared,
            profileIdentifier: profileIdentifier
        )
    }
}

/// Enforcement policy for trusted sender origin verification (B2).
public enum NativeBridgeOriginPolicy: Equatable, Sendable {
    /// Fail closed when the platform supplies no trusted origin signal or when origins diverge.
    case requireVerifiedOrigin
    /// Live Safari `.appex` boundary where Safari provides `SFExtensionMessageKey` and
    /// `SFExtensionProfileKey` only; enforces origin parity whenever a verified origin is supplied.
    case safariNativeExtensionBoundary
}

/// Explicit typed outcome from processing one native bridge request (B1-B5, A1).
public enum NativeBridgeOutcome: Equatable, Sendable {
    case reply(ContractMessage)
    case rejected(NativeBridgeError)

    public var isValidCon01Reply: Bool {
        guard case .reply(let message) = self else { return false }
        return (try? ContractCodec.decodeMessage(utf8Bytes: ContractCodec.encodeMessage(message))) != nil
    }
}

/// Fixed-capacity FIFO request-ID deduplication ring preventing duplicate native effects (B3, PERF-05).
public struct BoundedRequestLedger: Equatable, Sendable {
    public let capacity: Int
    private var orderedIds: [RequestId] = []
    private var membership: Set<RequestId> = []

    public init(capacity: Int = 64) {
        self.capacity = capacity
    }

    public mutating func recordIfNew(_ requestId: RequestId) -> Bool {
        if membership.contains(requestId) {
            return false
        }
        if orderedIds.count >= capacity {
            let evicted = orderedIds.removeFirst()
            membership.remove(evicted)
        }
        orderedIds.append(requestId)
        membership.insert(requestId)
        return true
    }
}

/// Pure effect sink handling validated R1 `NativeRequest` values (Task 021).
public protocol NativeBridgeEffectSink: Sendable {
    func execute(
        _ request: NativeRequest,
        profileIdentifier: UUID?
    ) -> NativeBridgeOutcome
}
