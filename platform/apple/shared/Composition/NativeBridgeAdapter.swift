import ConsentComposition
import FilterSettingsComposition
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
                NativeBridgeError(code: .internalFailure, requestId: Self.requestId(of: request).rawValue)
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
        case .setSiteFiltering, .setFiltering:
            return .setFiltering(
                try SetFilteringResponse(
                    requestId: Self.requestId(of: request),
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

/// Live consent-enforcing native bridge effect sink (`032`, `032-bdd` B1–B6).
/// Queries `ConsentAuthority` live from the protected App Group store on every request
/// and exposes `executeRevalidated` for callers holding a token across async work (`B6`,
/// post-decode pre-reply in tasks 038/041). Delegates paused/conflict semantics directly to
/// `ConsentStoreComposition.Denial` so there is one source of truth.
public struct ConsentGatedNativeBridgeEffectSink: NativeBridgeEffectSink, Sendable {
    public typealias AuthorizedEffect =
        @Sendable (
            NativeRequest,
            ConsentStoreComposition.AuthorizationToken,
            UUID?
        ) -> NativeBridgeOutcome

    private let authority: ConsentStoreComposition.Authority
    private let authorizedEffect: AuthorizedEffect

    public init(
        authority: ConsentStoreComposition.Authority,
        authorizedEffect: @escaping AuthorizedEffect
    ) {
        self.authority = authority
        self.authorizedEffect = authorizedEffect
    }

    public func execute(
        _ request: NativeRequest,
        profileIdentifier: UUID?
    ) -> NativeBridgeOutcome {
        switch authority.currentAuthorization() {
        case .authorized(let token):
            return authorizedEffect(request, token, profileIdentifier)
        case .denied(let denial):
            return Self.wrapDeniedResponse(for: request, denial: denial)
        }
    }

    /// Revalidates a previously acquired `AuthorizationToken` immediately before executing
    /// `authorizedEffect` (`B6`). Refuses the effect without invoking `authorizedEffect` if
    /// consent was withdrawn, documents changed, or storage became locked or corrupt.
    public func executeRevalidated(
        _ request: NativeRequest,
        token: ConsentStoreComposition.AuthorizationToken,
        profileIdentifier: UUID? = nil
    ) -> NativeBridgeOutcome {
        let result = authority.withRevalidatedAuthorization(token) { freshToken in
            authorizedEffect(request, freshToken, profileIdentifier)
        }
        switch result {
        case .success(let outcome):
            return outcome
        case .failure(let denial):
            return Self.wrapDeniedResponse(for: request, denial: denial)
        }
    }

    /// Revalidates `token` for a raw Safari message dictionary in unit tests without exposing a
    /// public bypass of `NativeBridgeHandler` (`B6`).
    func executeRevalidatedSafariMessageObject(
        _ messageObject: Any?,
        token: ConsentStoreComposition.AuthorizationToken,
        profileIdentifier: UUID? = nil
    ) -> [String: Any] {
        guard let dictionary = messageObject as? [String: Any],
            JSONSerialization.isValidJSONObject(dictionary),
            let data = try? JSONSerialization.data(withJSONObject: dictionary, options: []),
            let decoded = try? ContractCodec.decodeMessage(
                utf8Bytes: Array(data), limits: ContractLimits.fixtureDefaults
            ),
            case .nativeRequest(let request) = decoded.body
        else {
            return NativeBridgeError(code: .malformedPayload, field: "root").toWireDictionary()
        }
        return NativeBridgeHandler.encodeOutcomeForSafari(
            executeRevalidated(request, token: token, profileIdentifier: profileIdentifier)
        )
    }

    /// Read-only authorized effect for pre-engine wiring and tests. Never reports `committed: true`
    /// on `SetFiltering`/`SetSiteFiltering` or fakes durable persistence on `MarkSeen`.
    public static func inertAuthorizedEffect(
        _ request: NativeRequest,
        token: ConsentStoreComposition.AuthorizationToken,
        profileIdentifier _: UUID?
    ) -> NativeBridgeOutcome {
        wrapOutcome(for: request, denial: nil) {
            try EffectiveStateRevision(
                preferencesRevision: 0, consentRevision: token.consentRevision,
                filterRevision: 0, decisionSettingsRevision: 0, modelGeneration: 0
            )
        }
    }

    private static func wrapDeniedResponse(
        for request: NativeRequest,
        denial: ConsentStoreComposition.Denial
    ) -> NativeBridgeOutcome {
        wrapOutcome(for: request, denial: denial) {
            try deniedRevision(for: request, denial: denial)
        }
    }

    private static func wrapOutcome(
        for request: NativeRequest,
        denial: ConsentStoreComposition.Denial?,
        revisionBuilder: () throws -> EffectiveStateRevision
    ) -> NativeBridgeOutcome {
        if case .markSeen(let req) = request {
            return .rejected(
                NativeBridgeError(
                    code: .unsupportedOperation,
                    field: denial == nil ? "markSeen" : "consent",
                    requestId: req.requestId.rawValue
                )
            )
        }
        do {
            let revision = try revisionBuilder()
            let response = try buildResponse(for: request, revision: revision, denial: denial)
            let message = try ContractMessage(
                schemaVersion: .current, requiredCapabilities: [], body: .nativeResponse(response)
            )
            return .reply(message)
        } catch {
            return .rejected(
                NativeBridgeError(
                    code: .internalFailure,
                    requestId: SyntheticNativeBridgeEffectSink.requestId(of: request).rawValue
                )
            )
        }
    }

    private static func deniedRevision(
        for request: NativeRequest,
        denial: ConsentStoreComposition.Denial
    ) throws(ContractDecodeError) -> EffectiveStateRevision {
        switch request {
        case .itemBatch(let req):
            let exp = req.expectedEffectiveRevision
            return try EffectiveStateRevision(
                preferencesRevision: exp.preferencesRevision,
                consentRevision: max(exp.consentRevision, denial.consentRevision),
                filterRevision: exp.filterRevision,
                decisionSettingsRevision: exp.decisionSettingsRevision,
                modelGeneration: exp.modelGeneration,
                importedSiteRevision: exp.importedSiteRevision
            )
        case .setFiltering(let req):
            return try EffectiveStateRevision(
                preferencesRevision: req.expectedRevision,
                consentRevision: denial.consentRevision,
                filterRevision: 0,
                decisionSettingsRevision: 0,
                modelGeneration: 0
            )
        case .setSiteFiltering(let req):
            return try EffectiveStateRevision(
                preferencesRevision: req.expectedRevision,
                consentRevision: denial.consentRevision,
                filterRevision: 0,
                decisionSettingsRevision: 0,
                modelGeneration: 0
            )
        default:
            // ponytail: GetSiteStatusRequest carries no revision; tasks 038/041 must apply
            // SiteStatus.paused(.locked/.storageError) unconditionally rather than discarding on rev=0.
            return try EffectiveStateRevision(
                preferencesRevision: 0,
                consentRevision: denial.consentRevision,
                filterRevision: 0,
                decisionSettingsRevision: 0,
                modelGeneration: 0
            )
        }
    }

    private static func buildResponse(
        for request: NativeRequest,
        revision: EffectiveStateRevision,
        denial: ConsentStoreComposition.Denial?
    ) throws(ContractDecodeError) -> NativeResponse {
        switch request {
        case .getSiteStatus(let req):
            return try buildSiteStatusResponse(req, revision: revision, denial: denial)
        case .itemBatch(let req):
            return try buildItemBatchResponse(req, revision: revision, stopAndReveal: denial != nil)
        case .setSiteFiltering, .setFiltering:
            return .setFiltering(
                try SetFilteringResponse(
                    requestId: SyntheticNativeBridgeEffectSink.requestId(of: request),
                    committed: false,
                    effectiveRevision: revision,
                    conflictReason: denial?.filteringConflictReason ?? .storageError
                )
            )
        case .warmup(let req):
            return .warmup(
                WarmupResponse(
                    requestId: req.requestId,
                    token: req.token,
                    readiness: .needsPreparation,
                    effectiveRevision: revision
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
        case .supersede(let req):
            return .supersede(SupersedeAckResponse(requestId: req.requestId, token: req.token))
        case .markSeen:
            preconditionFailure("MarkSeen is rejected in wrapOutcome before buildResponse")
        }
    }

    private static func buildSiteStatusResponse(
        _ req: GetSiteStatusRequest,
        revision: EffectiveStateRevision,
        denial: ConsentStoreComposition.Denial?
    ) throws(ContractDecodeError) -> NativeResponse {
        let waitSettings = try DecisionWaitSettingsDTO(
            timeoutMs: 5000, windowItems: 10, lookaheadItems: 3, cacheEntries: 2000
        )
        let siteStatus: SiteStatus = denial.map { .paused($0.sitePausedReason) } ?? .off
        let sites = try req.safariAccess.map { entry throws(ContractDecodeError) in
            try SiteStatusEntry(siteId: entry.siteId, status: siteStatus, activeQuestions: 0, isNew: false)
        }
        return .getSiteStatus(
            try GetSiteStatusResponse(
                requestId: req.requestId,
                effectiveRevision: revision,
                consentStatus: denial?.wireConsentStatus ?? .current,
                globalFilteringEnabled: false,
                modelReadiness: .needsPreparation,
                waitSettings: waitSettings,
                sites: sites
            )
        )
    }

    private static func buildItemBatchResponse(
        _ req: ItemBatchRequest,
        revision: EffectiveStateRevision,
        stopAndReveal: Bool
    ) throws(ContractDecodeError) -> NativeResponse {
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
                stateTransition: stopAndReveal ? .stopAndReveal : nil
            )
        )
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
        originPolicy: NativeBridgeOriginPolicy = .safariNativeExtensionBoundary
    ) {
        self.state = OSAllocatedUnfairLock(initialState: RuntimeState(ledger: BoundedRequestLedger()))
        self.effectSink = effectSink
        self.originPolicy = originPolicy
        self.limits = ContractLimits.fixtureDefaults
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
            return .rejected(NativeBridgeError(code: .cancelled))
        }
        guard utf8Bytes.count <= limits.nativeBatchMaxBytes else {
            return .rejected(NativeBridgeError(code: .boundExceeded, field: "root"))
        }
        let decoded: ContractMessage
        do {
            decoded = try ContractCodec.decodeMessage(utf8Bytes: utf8Bytes, limits: limits)
        } catch {
            return .rejected(mapDecodeError(error))
        }
        guard case .nativeRequest(let nativeRequest) = decoded.body else {
            return .rejected(NativeBridgeError(code: .unsupportedOperation, field: "type"))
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
                NativeBridgeError(code: .duplicateRequest, field: "requestId", requestId: reqId.rawValue)
            )
        }
        return effectSink.execute(nativeRequest, profileIdentifier: sender.profileIdentifier)
    }

    /// Handle a raw Safari `SFExtensionMessageKey` payload dictionary directly inside `.appex`.
    public func handleSafariMessageObject(
        _ messageObject: Any?,
        sender: NativeBridgeSenderContext
    ) -> [String: Any] {
        guard let dictionary = messageObject as? [String: Any],
            JSONSerialization.isValidJSONObject(dictionary),
            let data = try? JSONSerialization.data(withJSONObject: dictionary, options: [])
        else {
            return NativeBridgeError(code: .malformedPayload, field: "root").toWireDictionary()
        }
        return Self.encodeOutcomeForSafari(handle(utf8Bytes: Array(data), sender: sender))
    }

    public static func encodeOutcomeForSafari(_ outcome: NativeBridgeOutcome) -> [String: Any] {
        switch outcome {
        case .reply(let message):
            let bytes = ContractCodec.encodeMessage(message)
            guard let jsonObject = try? JSONSerialization.jsonObject(with: Data(bytes), options: []),
                let dictionary = jsonObject as? [String: Any]
            else {
                return NativeBridgeError(code: .internalFailure).toWireDictionary()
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
                    code: .originUnavailable, field: "origin", requestId: requestId.rawValue)
            }
            return nil
        case .verified(let trustedOrigin):
            if let declaredOrigin = sender.declaredOrigin, declaredOrigin != trustedOrigin {
                return NativeBridgeError(
                    code: .originMismatch, field: "origin", requestId: requestId.rawValue)
            }
            if case .itemBatch(let batch) = request {
                let matches = Self.trustedOriginMatchesDomain(trustedOrigin, domain: batch.domain)
                if !matches {
                    return NativeBridgeError(
                        code: .originMismatch, field: "domain", requestId: requestId.rawValue)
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
                code: .deadlineExpired, field: "deadline", requestId: requestId.rawValue)
        }
        if case .itemBatch(let batch) = request {
            let expired = batch.items.contains { $0.remainingMs.milliseconds <= 0 }
            if expired {
                return NativeBridgeError(
                    code: .deadlineExpired, field: "remainingMs", requestId: requestId.rawValue)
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
        let safeField: String? =
            switch error.code {
            case .unknownField, .invalidUtf8, .genericEnvelopeForbidden, .forbiddenR2Field:
                "root"
            default:
                error.field
            }
        return NativeBridgeError(code: code, field: safeField)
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

/// Live durable native bridge sink combining `ConsentAuthority` and `PreferencesStateAuthority` (`038`).
/// Handles `GetSiteStatus`, `SetFiltering`, `SetSiteFiltering`, and `MarkSeen` directly outside any
/// serial inference executor against the shared protected App Group `Sensitive/` stores.
public struct SiteStatusNativeBridgeEffectSink: NativeBridgeEffectSink, Sendable {
    private let consentAuthority: ConsentStoreComposition.Authority
    private let preferencesAuthority: FilterSettingsStoreComposition.StateAuthority
    private let filterStores: FilterSettingsStoreComposition.Stores?
    private let extensionRuntime: ExtensionInferenceRuntime?
    private let modelReadinessProvider: @Sendable () -> ModelReadiness
    private let modelGenerationProvider: @Sendable () -> Int64

    public init(
        consentAuthority: ConsentStoreComposition.Authority,
        preferencesAuthority: FilterSettingsStoreComposition.StateAuthority,
        modelReadinessProvider: @escaping @Sendable () -> ModelReadiness = { .needsPreparation },
        modelGenerationProvider: @escaping @Sendable () -> Int64 = { 0 },
        filterStores: FilterSettingsStoreComposition.Stores? = nil,
        extensionRuntime: ExtensionInferenceRuntime? = nil
    ) {
        self.consentAuthority = consentAuthority
        self.preferencesAuthority = preferencesAuthority
        self.filterStores = filterStores
        self.extensionRuntime = extensionRuntime
        self.modelReadinessProvider = modelReadinessProvider
        self.modelGenerationProvider = modelGenerationProvider
    }

    public func execute(
        _ request: NativeRequest,
        profileIdentifier _: UUID?
    ) -> NativeBridgeOutcome {
        let auth = consentAuthority.currentAuthorization()
        if case .markSeen(let req) = request {
            return handleMarkSeen(req, auth: auth)
        }
        do {
            let response = try dispatchNonMarkSeen(
                request,
                auth: auth,
                modelGeneration: max(0, modelGenerationProvider())
            )
            let message = try ContractMessage(
                schemaVersion: .current, requiredCapabilities: [], body: .nativeResponse(response)
            )
            return .reply(message)
        } catch {
            return .rejected(
                NativeBridgeError(
                    code: .internalFailure,
                    requestId: SyntheticNativeBridgeEffectSink.requestId(of: request).rawValue
                )
            )
        }
    }

    private func dispatchNonMarkSeen(
        _ request: NativeRequest,
        auth: ConsentStoreComposition.AuthorizationOutcome,
        modelGeneration: Int64
    ) throws(ContractDecodeError) -> NativeResponse {
        switch request {
        case .getSiteStatus(let req):
            return try handleGetSiteStatus(req, auth: auth, modelGeneration: modelGeneration)
        case .setFiltering(let req):
            return try handlePreferencesMutation(
                requestId: req.requestId,
                command: .setFiltering(enabled: req.enabled, expectedRevision: req.expectedRevision),
                auth: auth,
                modelGeneration: modelGeneration
            )
        case .setSiteFiltering(let req):
            return try handlePreferencesMutation(
                requestId: req.requestId,
                command: .setSiteFiltering(
                    siteId: req.siteId, enabled: req.enabled, expectedRevision: req.expectedRevision),
                auth: auth,
                modelGeneration: modelGeneration
            )
        case .supersede(let req):
            extensionRuntime?.recordActivationToken(req.token)
            return .supersede(SupersedeAckResponse(requestId: req.requestId, token: req.token))
        case .window(let req):
            return try handleWindow(req, auth: auth)
        case .warmup(let req):
            return try handleWarmup(req, auth: auth, modelGeneration: modelGeneration)
        case .itemBatch(let req):
            return try handleItemBatch(req, auth: auth, modelGeneration: modelGeneration)
        case .markSeen:
            preconditionFailure("MarkSeen is handled before dispatchNonMarkSeen")
        }
    }
}

extension SiteStatusNativeBridgeEffectSink {
    private func handleWindow(
        _ req: WindowUpdateRequest,
        auth _: ConsentStoreComposition.AuthorizationOutcome
    ) throws(ContractDecodeError) -> NativeResponse {
        if let extensionRuntime {
            // CON-01 WindowUpdateRequest carries no expectedEffectiveRevision to bind against durable
            // stats-reset generation; only revision-checked ItemBatch credits prefetchedEnteredViewportDelta.
            extensionRuntime.recordWindowUpdate(
                req,
                currentGeneration: currentStatsGeneration(),
                authorizedAndCurrent: false
            )
        }
        return .window(
            try WindowAckResponse(
                requestId: req.requestId,
                token: req.window.token,
                acceptedSequence: req.window.sequence
            )
        )
    }

    private func handleWarmup(
        _ req: WarmupRequest,
        auth: ConsentStoreComposition.AuthorizationOutcome,
        modelGeneration: Int64
    ) throws(ContractDecodeError) -> NativeResponse {
        if let extensionRuntime, let filterStores {
            let batchContext = ExtensionBatchContext(
                auth: auth,
                consentAuthority: consentAuthority,
                preferencesAuthority: preferencesAuthority,
                decisionSettingsStore: filterStores,
                modelGeneration: modelGeneration
            )
            return .warmup(try extensionRuntime.handleWarmup(req, context: batchContext))
        }
        let rev = try preferencesAuthority.currentEffectiveRevision(
            consentRevision: auth.consentRevision, modelGeneration: modelGeneration
        )
        return .warmup(
            WarmupResponse(
                requestId: req.requestId,
                token: req.token,
                readiness: auth.isAuthorized ? modelReadinessProvider() : .needsPreparation,
                effectiveRevision: rev
            )
        )
    }

    private func handleGetSiteStatus(
        _ req: GetSiteStatusRequest,
        auth: ConsentStoreComposition.AuthorizationOutcome,
        modelGeneration: Int64
    ) throws(ContractDecodeError) -> NativeResponse {
        let consentHealth = Self.consentStoreHealth(from: auth)
        let (effectiveHealth, effectiveReadiness):
            (FilterSettingsStoreComposition.StoreHealth, ModelReadiness)
        if let extensionRuntime {
            let stampStatus = extensionRuntime.stampStatus()
            let stampHealth: FilterSettingsStoreComposition.StoreHealth =
                stampStatus == .locked ? .locked : .healthy
            effectiveHealth = FilterSettingsStoreComposition.StoreHealth.combined([
                consentHealth, stampHealth,
            ])
            effectiveReadiness = stampStatus.modelReadiness
        } else {
            effectiveHealth = consentHealth
            effectiveReadiness = modelReadinessProvider()
        }
        let authoritative = try preferencesAuthority.evaluateSiteStatus(
            consentStatus: auth.wireConsentStatus,
            consentRevision: auth.consentRevision,
            consentStoreHealth: effectiveHealth,
            modelReadiness: effectiveReadiness,
            modelGeneration: modelGeneration,
            safariAccess: req.safariAccess,
            pluginHealth: req.pluginHealth
        )
        let importedWireEntries = try authoritative.importedSites.map { record throws(ContractDecodeError) in
            try record.toWireEntry()
        }
        return .getSiteStatus(
            try GetSiteStatusResponse(
                requestId: req.requestId,
                effectiveRevision: authoritative.effectiveRevision,
                consentStatus: authoritative.snapshot.consentStatus,
                globalFilteringEnabled: authoritative.snapshot.globalFilteringEnabled,
                modelReadiness: authoritative.snapshot.modelReadiness,
                waitSettings: authoritative.waitSettings,
                sites: authoritative.snapshot.sites,
                importedSites: importedWireEntries
            )
        )
    }

    private func handlePreferencesMutation(
        requestId: RequestId,
        command: FilterSettingsStoreComposition.Command,
        auth: ConsentStoreComposition.AuthorizationOutcome,
        modelGeneration: Int64
    ) throws(ContractDecodeError) -> NativeResponse {
        guard case .authorized(let token) = auth else {
            let rev = try preferencesAuthority.currentEffectiveRevision(
                consentRevision: auth.consentRevision, modelGeneration: modelGeneration
            )
            return .setFiltering(
                try SetFilteringResponse(
                    requestId: requestId,
                    committed: false,
                    effectiveRevision: rev,
                    conflictReason: auth.filteringConflictReason ?? .agreementMissing
                )
            )
        }
        let outcome = preferencesAuthority.apply(
            command, role: FilterSettingsStoreComposition.extensionHandlerRole
        )
        let rev = try preferencesAuthority.currentEffectiveRevision(
            consentRevision: token.consentRevision, modelGeneration: modelGeneration
        )
        let (committed, conflictReason): (Bool, RevisionConflictReason?) =
            switch outcome {
            case .committed:
                (true, nil)
            case .conflict(let conflict, _):
                (false, conflict.wireConflictReason)
            case .storageFailure:
                (false, .storageError)
            }
        return .setFiltering(
            try SetFilteringResponse(
                requestId: requestId,
                committed: committed,
                effectiveRevision: rev,
                conflictReason: conflictReason
            )
        )
    }

    private func handleMarkSeen(
        _ req: MarkSeenRequest,
        auth: ConsentStoreComposition.AuthorizationOutcome
    ) -> NativeBridgeOutcome {
        guard case .authorized = auth else {
            return .rejected(
                NativeBridgeError(
                    code: .unsupportedOperation, field: "consent", requestId: req.requestId.rawValue
                )
            )
        }
        switch preferencesAuthority.markSeen(
            req.siteIds, role: FilterSettingsStoreComposition.extensionHandlerRole
        ) {
        case .committed:
            do {
                let ack = try MarkSeenAckResponse(requestId: req.requestId, markedSiteIds: req.siteIds)
                let msg = try ContractMessage(
                    schemaVersion: .current, requiredCapabilities: [], body: .nativeResponse(.markSeen(ack))
                )
                return .reply(msg)
            } catch {
                return .rejected(
                    NativeBridgeError(code: .internalFailure, requestId: req.requestId.rawValue)
                )
            }
        case .rejected(.unknownSite):
            return .rejected(
                NativeBridgeError(
                    code: .malformedPayload, field: "siteIds", requestId: req.requestId.rawValue
                )
            )
        case .rejected, .storageFailure:
            return .rejected(
                NativeBridgeError(code: .internalFailure, requestId: req.requestId.rawValue)
            )
        }
    }

    private func handleItemBatch(
        _ req: ItemBatchRequest,
        auth: ConsentStoreComposition.AuthorizationOutcome,
        modelGeneration: Int64
    ) throws(ContractDecodeError) -> NativeResponse {
        if let extensionRuntime, let filterStores {
            let batchContext = ExtensionBatchContext(
                auth: auth,
                consentAuthority: consentAuthority,
                preferencesAuthority: preferencesAuthority,
                decisionSettingsStore: filterStores,
                modelGeneration: modelGeneration
            )
            return .itemBatch(try extensionRuntime.handleItemBatch(req, context: batchContext))
        }
        let rev = try preferencesAuthority.currentEffectiveRevision(
            consentRevision: auth.consentRevision, modelGeneration: modelGeneration
        )
        let isAuthorizedAndCurrent = auth.isAuthorized && req.expectedEffectiveRevision == rev
        let results = try req.items.map { item throws(ContractDecodeError) in
            try BatchItemResult(
                itemId: item.itemId,
                sightingId: item.sightingId,
                contentRevision: item.contentRevision,
                decision: .undecided(isAuthorizedAndCurrent ? .unavailable : .staleRevision)
            )
        }
        return .itemBatch(
            try ItemBatchResponse(
                requestId: req.requestId,
                token: req.token,
                effectiveRevision: rev,
                results: results,
                stateTransition: isAuthorizedAndCurrent ? nil : .stopAndReveal
            )
        )
    }

    private func currentStatsGeneration() -> Int64? {
        guard let filterStores else { return nil }
        switch filterStores.decisionSettings.read() {
        case .success(.present(let record)):
            return record.statsResetGeneration
        case .success(.absent):
            return 0
        case .failure:
            return nil
        }
    }

    private static func consentStoreHealth(
        from auth: ConsentStoreComposition.AuthorizationOutcome
    ) -> FilterSettingsStoreComposition.StoreHealth {
        switch auth {
        case .authorized, .denied(.unauthorized):
            return .healthy
        case .denied(.locked):
            return .locked
        case .denied(.storageError):
            return .storageError
        }
    }
}
