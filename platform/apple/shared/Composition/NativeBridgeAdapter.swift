import Foundation
import SharedContracts
import os

/// Synthetic fixture effect sink for Task 021 proving transport independently of persistence.
/// Enforces zero persistence, zero model loads, and zero consent bypass (returns `agreementMissing`).
public struct SyntheticNativeBridgeEffectSink: NativeBridgeEffectSink, Sendable {
    public init() {}

    public func execute(
        _ request: NativeRequest,
        profileIdentifier _: UUID?
    ) -> NativeBridgeOutcome {
        do {
            let zeroRevision = try EffectiveStateRevision(
                preferencesRevision: 0,
                consentRevision: 0,
                filterRevision: 0,
                decisionSettingsRevision: 0,
                modelGeneration: 0
            )
            let defaultWait = try DecisionWaitSettingsDTO(
                timeoutMs: 5000,
                windowItems: 10,
                lookaheadItems: 3,
                cacheEntries: 2000
            )
            let response = try buildSyntheticResponse(
                for: request,
                revision: zeroRevision,
                waitSettings: defaultWait
            )
            let message = try ContractMessage(
                schemaVersion: .current,
                requiredCapabilities: [],
                body: .nativeResponse(response)
            )
            return .reply(message)
        } catch {
            return .rejected(
                NativeBridgeError(
                    code: .internalFailure,
                    field: nil,
                    requestId: Self.requestId(of: request).rawValue,
                    retryable: false
                )
            )
        }
    }

    private func buildSyntheticResponse(
        for request: NativeRequest,
        revision: EffectiveStateRevision,
        waitSettings: DecisionWaitSettingsDTO
    ) throws(ContractDecodeError) -> NativeResponse {
        switch request {
        case .getSiteStatus, .setSiteFiltering, .setFiltering, .markSeen, .supersede:
            return try buildSyntheticControlResponse(
                for: request, revision: revision, waitSettings: waitSettings)
        case .warmup(let req):
            return .warmup(
                WarmupResponse(
                    requestId: req.requestId,
                    token: req.token,
                    readiness: .needsPreparation,
                    effectiveRevision: revision
                )
            )
        case .itemBatch(let req):
            let results = try req.items.map { item throws(ContractDecodeError) in
                try BatchItemResult(
                    itemId: item.itemId,
                    sightingId: item.sightingId,
                    contentRevision: item.contentRevision,
                    decision: .undecided(.unavailable)
                )
            }
            return .itemBatch(
                try ItemBatchResponse(
                    requestId: req.requestId,
                    token: req.token,
                    effectiveRevision: revision,
                    results: results,
                    stateTransition: .stopAndReveal
                )
            )
        case .window(let req):
            return .window(
                try WindowAckResponse(
                    requestId: req.requestId,
                    token: req.window.token,
                    acceptedSequence: req.window.sequence
                )
            )
        }
    }

    private func buildSyntheticControlResponse(
        for request: NativeRequest,
        revision: EffectiveStateRevision,
        waitSettings: DecisionWaitSettingsDTO
    ) throws(ContractDecodeError) -> NativeResponse {
        switch request {
        case .getSiteStatus(let req):
            let sites = try req.safariAccess.map { entry throws(ContractDecodeError) in
                try SiteStatusEntry(
                    siteId: entry.siteId,
                    status: .paused(.agreementMissing),
                    activeQuestions: 0,
                    isNew: false
                )
            }
            return .getSiteStatus(
                try GetSiteStatusResponse(
                    requestId: req.requestId,
                    effectiveRevision: revision,
                    consentStatus: .missing,
                    globalFilteringEnabled: false,
                    modelReadiness: .needsPreparation,
                    waitSettings: waitSettings,
                    sites: sites
                )
            )
        case .supersede(let req):
            return .supersede(SupersedeAckResponse(requestId: req.requestId, token: req.token))
        case .setSiteFiltering(let req):
            return .setFiltering(
                try SetFilteringResponse(
                    requestId: req.requestId,
                    committed: false,
                    effectiveRevision: revision,
                    conflictReason: .agreementMissing
                )
            )
        case .setFiltering(let req):
            return .setFiltering(
                try SetFilteringResponse(
                    requestId: req.requestId,
                    committed: false,
                    effectiveRevision: revision,
                    conflictReason: .agreementMissing
                )
            )
        case .markSeen(let req):
            return .markSeen(try MarkSeenAckResponse(requestId: req.requestId, markedSiteIds: req.siteIds))
        case .warmup, .itemBatch, .window:
            preconditionFailure("Non-control request routed to buildSyntheticControlResponse")
        }
    }

    static func requestId(of request: NativeRequest) -> RequestId {
        switch request {
        case .warmup(let req): return req.requestId
        case .itemBatch(let req): return req.requestId
        case .window(let req): return req.requestId
        case .supersede(let req): return req.requestId
        case .getSiteStatus(let req): return req.requestId
        case .setSiteFiltering(let req): return req.requestId
        case .setFiltering(let req): return req.requestId
        case .markSeen(let req): return req.requestId
        }
    }
}

/// Thread-safe native bridge boundary adapter validating schema, bounds, origin, deadline, and deduplication.
public final class NativeBridgeHandler: Sendable {
    private struct RuntimeState: Sendable {
        var ledger: BoundedRequestLedger
        var invocationCount: Int = 0
    }

    private let state: OSAllocatedUnfairLock<RuntimeState>
    private let effectSink: any NativeBridgeEffectSink
    private let originPolicy: NativeBridgeOriginPolicy
    private let limits: ResolvedContractLimits

    public init(
        effectSink: any NativeBridgeEffectSink = SyntheticNativeBridgeEffectSink(),
        originPolicy: NativeBridgeOriginPolicy = .safariNativeExtensionBoundary,
        ledgerCapacity: Int = 64,
        limits: ResolvedContractLimits = ContractLimits.fixtureDefaults
    ) {
        self.state = OSAllocatedUnfairLock(
            initialState: RuntimeState(ledger: BoundedRequestLedger(capacity: ledgerCapacity))
        )
        self.effectSink = effectSink
        self.originPolicy = originPolicy
        self.limits = limits
    }

    /// Number of validated unique requests that reached the native effect sink (B3).
    public var effectInvocationCount: Int {
        state.withLock { $0.invocationCount }
    }

    /// Process one UTF-8 JSON wire request through strict CON-01 decoding and boundary guards.
    public func handle(
        utf8Bytes: [UInt8],
        sender: NativeBridgeSenderContext,
        deadlineEpochMs: Int64? = nil,
        nowEpochMs: Int64? = nil,
        isCancelled: Bool = false
    ) -> NativeBridgeOutcome {
        if isCancelled {
            return .rejected(
                NativeBridgeError(code: .cancelled, field: nil, requestId: nil, retryable: false))
        }
        guard utf8Bytes.count <= limits.nativeBatchMaxBytes else {
            return .rejected(
                NativeBridgeError(code: .boundExceeded, field: "root", requestId: nil, retryable: false))
        }
        let decoded: ContractMessage
        do {
            decoded = try ContractCodec.decodeMessage(utf8Bytes: utf8Bytes, limits: limits)
        } catch {
            return .rejected(mapDecodeError(error))
        }
        guard case .nativeRequest(let nativeRequest) = decoded.body else {
            return .rejected(
                NativeBridgeError(
                    code: .unsupportedOperation, field: "type", requestId: nil, retryable: false)
            )
        }
        let reqId = SyntheticNativeBridgeEffectSink.requestId(of: nativeRequest)
        if let originError = validateSenderOrigin(sender: sender, request: nativeRequest, requestId: reqId) {
            return .rejected(originError)
        }
        if let deadlineError = validateDeadline(
            request: nativeRequest,
            requestId: reqId,
            deadlineEpochMs: deadlineEpochMs,
            nowEpochMs: nowEpochMs
        ) {
            return .rejected(deadlineError)
        }
        let isNew = state.withLock { runtime in
            guard runtime.ledger.recordIfNew(reqId) else { return false }
            runtime.invocationCount += 1
            return true
        }
        guard isNew else {
            return .rejected(
                NativeBridgeError(
                    code: .duplicateRequest,
                    field: "requestId",
                    requestId: reqId.rawValue,
                    retryable: false
                )
            )
        }
        return effectSink.execute(nativeRequest, profileIdentifier: sender.profileIdentifier)
    }

    /// Handle a raw Safari `SFExtensionMessageKey` payload dictionary directly inside `.appex`.
    public func handleSafariMessageObject(
        _ messageObject: Any?,
        sender: NativeBridgeSenderContext
    ) -> [String: Any] {
        guard let utf8Bytes = Self.serializeSafariMessageObject(messageObject) else {
            return NativeBridgeError(
                code: .malformedPayload,
                field: "root",
                requestId: nil,
                retryable: false
            ).toWireDictionary()
        }
        let outcome = handle(utf8Bytes: utf8Bytes, sender: sender)
        return Self.encodeOutcomeForSafari(outcome)
    }

    public static func serializeSafariMessageObject(_ messageObject: Any?) -> [UInt8]? {
        guard let dictionary = messageObject as? [String: Any],
            JSONSerialization.isValidJSONObject(dictionary),
            let data = try? JSONSerialization.data(withJSONObject: dictionary, options: [])
        else {
            return nil
        }
        return Array(data)
    }

    public static func encodeOutcomeForSafari(_ outcome: NativeBridgeOutcome) -> [String: Any] {
        switch outcome {
        case .reply(let message):
            let bytes = ContractCodec.encodeMessage(message)
            guard let jsonObject = try? JSONSerialization.jsonObject(with: Data(bytes), options: []),
                let dictionary = jsonObject as? [String: Any]
            else {
                return NativeBridgeError(
                    code: .internalFailure,
                    field: nil,
                    requestId: nil,
                    retryable: false
                ).toWireDictionary()
            }
            return dictionary
        case .rejected(let error):
            return error.toWireDictionary()
        }
    }

    private func validateSenderOrigin(
        sender: NativeBridgeSenderContext,
        request: NativeRequest,
        requestId: RequestId
    ) -> NativeBridgeError? {
        switch sender.originSignal {
        case .unavailableOnSafariNativeBoundary:
            if originPolicy == .requireVerifiedOrigin {
                return NativeBridgeError(
                    code: .originUnavailable,
                    field: "origin",
                    requestId: requestId.rawValue,
                    retryable: false
                )
            }
            return nil
        case .verified(let trustedOrigin):
            if let declaredOrigin = sender.declaredOrigin, declaredOrigin != trustedOrigin {
                return NativeBridgeError(
                    code: .originMismatch,
                    field: "origin",
                    requestId: requestId.rawValue,
                    retryable: false
                )
            }
            if case .itemBatch(let batch) = request {
                if !Self.trustedOriginMatchesDomain(trustedOrigin, domain: batch.domain) {
                    return NativeBridgeError(
                        code: .originMismatch,
                        field: "domain",
                        requestId: requestId.rawValue,
                        retryable: false
                    )
                }
            }
            return nil
        }
    }

    private func validateDeadline(
        request: NativeRequest,
        requestId: RequestId,
        deadlineEpochMs: Int64?,
        nowEpochMs: Int64?
    ) -> NativeBridgeError? {
        if let deadline = deadlineEpochMs, let now = nowEpochMs, now >= deadline {
            return NativeBridgeError(
                code: .deadlineExpired,
                field: "deadline",
                requestId: requestId.rawValue,
                retryable: false
            )
        }
        if case .itemBatch(let batch) = request {
            if batch.items.contains(where: { $0.remainingMs.milliseconds <= 0 }) {
                return NativeBridgeError(
                    code: .deadlineExpired,
                    field: "remainingMs",
                    requestId: requestId.rawValue,
                    retryable: false
                )
            }
        }
        return nil
    }

    private func mapDecodeError(_ error: ContractDecodeError) -> NativeBridgeError {
        let code: NativeBridgeErrorCode
        switch error.code {
        case .genericEnvelopeForbidden:
            code = .forbiddenEnvelope
        case .invalidEnum where error.field == "type":
            code = .unsupportedOperation
        case .utf8ByteBoundExceeded, .charBoundExceeded, .collectionBoundExceeded:
            code = .boundExceeded
        default:
            code = .malformedPayload
        }
        return NativeBridgeError(code: code, field: error.field, requestId: nil, retryable: false)
    }

    private static func trustedOriginMatchesDomain(
        _ origin: OriginString,
        domain: RegistrableDomain
    ) -> Bool {
        let raw = origin.rawValue
        let authority: String
        if raw.hasPrefix("https://") {
            authority = String(raw.dropFirst(8))
        } else if raw.hasPrefix("http://") {
            authority = String(raw.dropFirst(7))
        } else {
            return false
        }
        let host = authority.split(separator: ":", maxSplits: 1).first.map(String.init) ?? ""
        return host == domain.rawValue || host.hasSuffix(".\(domain.rawValue)")
    }
}
