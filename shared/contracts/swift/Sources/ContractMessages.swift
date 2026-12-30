/// Warmup request keeping `NSExtensionContext` open on iOS/iPadOS (~3s cap) or bounded on macOS.
public struct WarmupRequest: Hashable, Sendable {
    public let requestId: RequestId
    public let token: ActivationToken
    public let expectedEffectiveRevision: EffectiveStateRevision
    public let platform: TargetPlatform
    public let warmupTimeoutMs: Int

    public init(
        requestId: RequestId,
        token: ActivationToken,
        expectedEffectiveRevision: EffectiveStateRevision,
        platform: TargetPlatform,
        warmupTimeoutMs: Int,
        limits: ResolvedContractLimits = ContractLimits.fixtureDefaults
    ) throws(ContractDecodeError) {
        let cap =
            platform == .ios
            ? limits.iosSyncWarmupCapMs
            : limits.loadWarmupTimeoutMsMacOS
        guard warmupTimeoutMs >= 1, warmupTimeoutMs <= cap else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "warmupTimeoutMs",
                detail: "warmupTimeoutMs must be in [1, \(cap)] for \(platform.rawValue)."
            )
        }
        self.requestId = requestId
        self.token = token
        self.expectedEffectiveRevision = expectedEffectiveRevision
        self.platform = platform
        self.warmupTimeoutMs = warmupTimeoutMs
    }
}

/// Warmup response reporting current `ModelReadiness` and durable `EffectiveStateRevision`.
public struct WarmupResponse: Hashable, Sendable {
    public let requestId: RequestId
    public let token: ActivationToken
    public let readiness: ModelReadiness
    public let effectiveRevision: EffectiveStateRevision

    public init(
        requestId: RequestId,
        token: ActivationToken,
        readiness: ModelReadiness,
        effectiveRevision: EffectiveStateRevision
    ) {
        self.requestId = requestId
        self.token = token
        self.readiness = readiness
        self.effectiveRevision = effectiveRevision
    }
}

/// Batched inference request with piggybacked `WindowSnapshot` (`native_batch.max_items = 8`).
public struct ItemBatchRequest: Hashable, Sendable {
    public let requestId: RequestId
    public let token: ActivationToken
    public let siteId: SiteId
    public let domain: RegistrableDomain
    public let expectedEffectiveRevision: EffectiveStateRevision
    public let window: WindowSnapshot
    public let items: [BatchItem]
    public let prefetchedEnteredViewportDelta: Int

    public init(
        requestId: RequestId,
        token: ActivationToken,
        siteId: SiteId,
        domain: RegistrableDomain,
        expectedEffectiveRevision: EffectiveStateRevision,
        window: WindowSnapshot,
        items: [BatchItem],
        prefetchedEnteredViewportDelta: Int = 0,
        limits: ResolvedContractLimits = ContractLimits.fixtureDefaults
    ) throws(ContractDecodeError) {
        guard !items.isEmpty, items.count <= limits.nativeBatchMaxItems else {
            throw ContractDecodeError(
                code: .collectionBoundExceeded,
                field: "items",
                detail: "ItemBatch items must contain 1...\(limits.nativeBatchMaxItems) entries."
            )
        }
        guard window.token == token else {
            throw ContractDecodeError(
                code: .invariantViolation,
                field: "window",
                detail: "Piggybacked window token must match ItemBatch activation token."
            )
        }
        guard prefetchedEnteredViewportDelta >= 0,
            prefetchedEnteredViewportDelta <= Int(Int32.max)
        else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "prefetchedEnteredViewportDelta",
                detail: "prefetchedEnteredViewportDelta must be in [0, \(Int32.max)]."
            )
        }
        self.requestId = requestId
        self.token = token
        self.siteId = siteId
        self.domain = domain
        self.expectedEffectiveRevision = expectedEffectiveRevision
        self.window = window
        self.items = items
        self.prefetchedEnteredViewportDelta = prefetchedEnteredViewportDelta
    }
}

/// Native inference response carrying per-item decisions and optional durable state transition.
public struct ItemBatchResponse: Hashable, Sendable {
    public let requestId: RequestId
    public let token: ActivationToken
    public let effectiveRevision: EffectiveStateRevision
    public let results: [BatchItemResult]
    public let stateTransition: SiteStateTransition?

    public init(
        requestId: RequestId,
        token: ActivationToken,
        effectiveRevision: EffectiveStateRevision,
        results: [BatchItemResult],
        stateTransition: SiteStateTransition? = nil,
        limits: ResolvedContractLimits = ContractLimits.fixtureDefaults
    ) throws(ContractDecodeError) {
        guard results.count <= limits.nativeBatchMaxItems else {
            throw ContractDecodeError(
                code: .collectionBoundExceeded,
                field: "results",
                detail: "ItemBatchResponse results exceed \(limits.nativeBatchMaxItems) entries."
            )
        }
        self.requestId = requestId
        self.token = token
        self.effectiveRevision = effectiveRevision
        self.results = results
        self.stateTransition = stateTransition
    }
}

/// Standalone `Window` priority update sent when no `ItemBatch` is in flight.
public struct WindowUpdateRequest: Hashable, Sendable {
    public let requestId: RequestId
    public let window: WindowSnapshot
    public let prefetchedEnteredViewportDelta: Int

    public init(
        requestId: RequestId,
        window: WindowSnapshot,
        prefetchedEnteredViewportDelta: Int = 0
    ) throws(ContractDecodeError) {
        guard prefetchedEnteredViewportDelta >= 0,
            prefetchedEnteredViewportDelta <= Int(Int32.max)
        else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "prefetchedEnteredViewportDelta",
                detail: "prefetchedEnteredViewportDelta must be in [0, \(Int32.max)]."
            )
        }
        self.requestId = requestId
        self.window = window
        self.prefetchedEnteredViewportDelta = prefetchedEnteredViewportDelta
    }
}

/// Acknowledgement for standalone `Window` updates.
public struct WindowAckResponse: Hashable, Sendable {
    public let requestId: RequestId
    public let token: ActivationToken
    public let acceptedSequence: Int64

    public init(
        requestId: RequestId,
        token: ActivationToken,
        acceptedSequence: Int64
    ) throws(ContractDecodeError) {
        guard acceptedSequence >= 1 else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "acceptedSequence",
                detail: "acceptedSequence must be >= 1."
            )
        }
        self.requestId = requestId
        self.token = token
        self.acceptedSequence = acceptedSequence
    }
}

/// Control message superseding prior active-tab work (bypasses serial inference executor).
public struct SupersedeRequest: Hashable, Sendable {
    public let requestId: RequestId
    public let token: ActivationToken

    public init(requestId: RequestId, token: ActivationToken) {
        self.requestId = requestId
        self.token = token
    }
}

/// Acknowledgement for `Supersede`.
public struct SupersedeAckResponse: Hashable, Sendable {
    public let requestId: RequestId
    public let token: ActivationToken

    public init(requestId: RequestId, token: ActivationToken) {
        self.requestId = requestId
        self.token = token
    }
}

/// Control message querying authoritative durable App Group site status.
public struct GetSiteStatusRequest: Hashable, Sendable {
    public let requestId: RequestId
    public let safariAccess: [SiteSafariAccess]
    public let pluginHealth: [SitePluginHealth]

    public init(
        requestId: RequestId,
        safariAccess: [SiteSafariAccess],
        pluginHealth: [SitePluginHealth]
    ) throws(ContractDecodeError) {
        guard Set(safariAccess.map(\.siteId)).count == safariAccess.count else {
            throw ContractDecodeError(
                code: .invariantViolation,
                field: "safariAccess",
                detail: "Duplicate siteId in safariAccess."
            )
        }
        guard Set(pluginHealth.map(\.siteId)).count == pluginHealth.count else {
            throw ContractDecodeError(
                code: .invariantViolation,
                field: "pluginHealth",
                detail: "Duplicate siteId in pluginHealth."
            )
        }
        self.requestId = requestId
        self.safariAccess = safariAccess
        self.pluginHealth = pluginHealth
    }
}

/// Authoritative native status response.
public struct GetSiteStatusResponse: Hashable, Sendable {
    public let requestId: RequestId
    public let effectiveRevision: EffectiveStateRevision
    public let consentStatus: ConsentStatus
    public let globalFilteringEnabled: Bool
    public let modelReadiness: ModelReadiness
    public let waitSettings: DecisionWaitSettingsDTO
    public let sites: [SiteStatusEntry]
    public let importedSites: [ImportedSiteWireEntry]

    public init(
        requestId: RequestId,
        effectiveRevision: EffectiveStateRevision,
        consentStatus: ConsentStatus,
        globalFilteringEnabled: Bool,
        modelReadiness: ModelReadiness,
        waitSettings: DecisionWaitSettingsDTO,
        sites: [SiteStatusEntry],
        importedSites: [ImportedSiteWireEntry] = []
    ) throws(ContractDecodeError) {
        guard Set(sites.map(\.siteId)).count == sites.count else {
            throw ContractDecodeError(
                code: .invariantViolation,
                field: "sites",
                detail: "Duplicate siteId in GetSiteStatusResponse."
            )
        }
        guard importedSites.count <= 32,
            Set(importedSites.map(\.siteId)).count == importedSites.count
        else {
            throw ContractDecodeError(
                code: .invariantViolation,
                field: "importedSites",
                detail: "importedSites must contain at most 32 unique siteIds."
            )
        }
        self.requestId = requestId
        self.effectiveRevision = effectiveRevision
        self.consentStatus = consentStatus
        self.globalFilteringEnabled = globalFilteringEnabled
        self.modelReadiness = modelReadiness
        self.waitSettings = waitSettings
        self.sites = sites
        self.importedSites = importedSites
    }
}

/// Control message toggling one site's filtering choice with compare-and-swap `expectedRevision`.
public struct SetSiteFilteringRequest: Hashable, Sendable {
    public let requestId: RequestId
    public let siteId: SiteId
    public let enabled: Bool
    public let expectedRevision: Int64

    public init(
        requestId: RequestId,
        siteId: SiteId,
        enabled: Bool,
        expectedRevision: Int64
    ) throws(ContractDecodeError) {
        guard expectedRevision >= 0 else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "expectedRevision",
                detail: "expectedRevision must be >= 0."
            )
        }
        self.requestId = requestId
        self.siteId = siteId
        self.enabled = enabled
        self.expectedRevision = expectedRevision
    }
}

/// Control message toggling global filtering with compare-and-swap `expectedRevision`.
public struct SetFilteringRequest: Hashable, Sendable {
    public let requestId: RequestId
    public let enabled: Bool
    public let expectedRevision: Int64

    public init(
        requestId: RequestId,
        enabled: Bool,
        expectedRevision: Int64
    ) throws(ContractDecodeError) {
        guard expectedRevision >= 0 else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "expectedRevision",
                detail: "expectedRevision must be >= 0."
            )
        }
        self.requestId = requestId
        self.enabled = enabled
        self.expectedRevision = expectedRevision
    }
}

/// Response for `SetSiteFiltering` and `SetFiltering`.
public struct SetFilteringResponse: Hashable, Sendable {
    public let requestId: RequestId
    public let committed: Bool
    public let effectiveRevision: EffectiveStateRevision
    public let conflictReason: RevisionConflictReason?

    public init(
        requestId: RequestId,
        committed: Bool,
        effectiveRevision: EffectiveStateRevision,
        conflictReason: RevisionConflictReason? = nil
    ) throws(ContractDecodeError) {
        if committed, conflictReason != nil {
            throw ContractDecodeError(
                code: .invariantViolation,
                field: "conflictReason",
                detail: "Committed response cannot include conflictReason."
            )
        }
        if !committed, conflictReason == nil {
            throw ContractDecodeError(
                code: .invariantViolation,
                field: "conflictReason",
                detail: "Uncommitted response must include conflictReason."
            )
        }
        self.requestId = requestId
        self.committed = committed
        self.effectiveRevision = effectiveRevision
        self.conflictReason = conflictReason
    }
}

/// Control message recording seen sites in device-local `DeviceSiteState`.
public struct MarkSeenRequest: Hashable, Sendable {
    public let requestId: RequestId
    public let siteIds: [SiteId]

    public init(requestId: RequestId, siteIds: [SiteId]) throws(ContractDecodeError) {
        guard !siteIds.isEmpty, siteIds.count <= 32 else {
            throw ContractDecodeError(
                code: .collectionBoundExceeded,
                field: "siteIds",
                detail: "MarkSeen siteIds must contain 1...32 unique entries."
            )
        }
        guard Set(siteIds).count == siteIds.count else {
            throw ContractDecodeError(
                code: .invariantViolation,
                field: "siteIds",
                detail: "Duplicate siteId in MarkSeen."
            )
        }
        self.requestId = requestId
        self.siteIds = siteIds
    }
}

/// Acknowledgement for `MarkSeen`.
public struct MarkSeenAckResponse: Hashable, Sendable {
    public let requestId: RequestId
    public let markedSiteIds: [SiteId]

    public init(requestId: RequestId, markedSiteIds: [SiteId]) throws(ContractDecodeError) {
        guard !markedSiteIds.isEmpty, markedSiteIds.count <= 32 else {
            throw ContractDecodeError(
                code: .collectionBoundExceeded,
                field: "markedSiteIds",
                detail: "markedSiteIds must contain 1...32 entries."
            )
        }
        self.requestId = requestId
        self.markedSiteIds = markedSiteIds
    }
}

/// Closed union of all R1 JS↔Native request messages.
public enum NativeRequest: Hashable, Sendable {
    case warmup(WarmupRequest)
    case itemBatch(ItemBatchRequest)
    case window(WindowUpdateRequest)
    case supersede(SupersedeRequest)
    case getSiteStatus(GetSiteStatusRequest)
    case setSiteFiltering(SetSiteFilteringRequest)
    case setFiltering(SetFilteringRequest)
    case markSeen(MarkSeenRequest)

    /// True for control messages that execute immediately outside the serial inference executor.
    public var bypassesSerialExecutor: Bool {
        switch self {
        case .supersede, .getSiteStatus, .setSiteFiltering, .setFiltering, .markSeen:
            return true
        case .warmup, .itemBatch, .window:
            return false
        }
    }
}

/// Closed union of all R1 JS↔Native response messages.
public enum NativeResponse: Hashable, Sendable {
    case warmup(WarmupResponse)
    case itemBatch(ItemBatchResponse)
    case window(WindowAckResponse)
    case supersede(SupersedeAckResponse)
    case getSiteStatus(GetSiteStatusResponse)
    case setFiltering(SetFilteringResponse)
    case markSeen(MarkSeenAckResponse)
}

/// JS↔JS inert-start page state handshake request.
public struct GetPageStateMessage: Hashable, Sendable {
    public let requestId: RequestId
    public let siteId: SiteId
    public let origin: OriginString
    public let pageSessionId: PageSessionId

    public init(
        requestId: RequestId,
        siteId: SiteId,
        origin: OriginString,
        pageSessionId: PageSessionId
    ) {
        self.requestId = requestId
        self.siteId = siteId
        self.origin = origin
        self.pageSessionId = pageSessionId
    }
}

/// JS↔JS native-backed response to `GetPageState`.
public struct PageStateResponseMessage: Hashable, Sendable {
    public let requestId: RequestId
    public let siteId: SiteId
    public let pageSessionId: PageSessionId
    public let status: SiteStatus
    public let activeQuestions: Int
    public let effectiveRevision: EffectiveStateRevision
    public let waitSettings: DecisionWaitSettingsDTO
    public let activationToken: ActivationToken?

    public init(
        requestId: RequestId,
        siteId: SiteId,
        pageSessionId: PageSessionId,
        status: SiteStatus,
        activeQuestions: Int,
        effectiveRevision: EffectiveStateRevision,
        waitSettings: DecisionWaitSettingsDTO,
        activationToken: ActivationToken? = nil,
        limits: ResolvedContractLimits = ContractLimits.fixtureDefaults
    ) throws(ContractDecodeError) {
        guard activeQuestions >= 0, activeQuestions <= limits.questionsMaxMacOS else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "activeQuestions",
                detail: "activeQuestions must be in [0, \(limits.questionsMaxMacOS)]."
            )
        }
        self.requestId = requestId
        self.siteId = siteId
        self.pageSessionId = pageSessionId
        self.status = status
        self.activeQuestions = activeQuestions
        self.effectiveRevision = effectiveRevision
        self.waitSettings = waitSettings
        self.activationToken = activationToken
    }
}

/// JS↔JS notification activating a page under a new `ActivationToken`.
public struct ActivatedMessage: Hashable, Sendable {
    public let requestId: RequestId
    public let token: ActivationToken
    public let effectiveRevision: EffectiveStateRevision
    public let waitSettings: DecisionWaitSettingsDTO

    public init(
        requestId: RequestId,
        token: ActivationToken,
        effectiveRevision: EffectiveStateRevision,
        waitSettings: DecisionWaitSettingsDTO
    ) {
        self.requestId = requestId
        self.token = token
        self.effectiveRevision = effectiveRevision
        self.waitSettings = waitSettings
    }
}

/// JS↔JS broadcast when durable `EffectiveStateRevision` or site authorization changes.
public struct SiteStateChangedMessage: Hashable, Sendable {
    public let requestId: RequestId
    public let siteId: SiteId?
    public let status: SiteStatus
    public let activeQuestions: Int
    public let effectiveRevision: EffectiveStateRevision
    public let transition: SiteStateTransition
    public let waitSettings: DecisionWaitSettingsDTO
    public let reSubmitVisibleItems: Bool

    public init(
        requestId: RequestId,
        siteId: SiteId?,
        status: SiteStatus,
        activeQuestions: Int,
        effectiveRevision: EffectiveStateRevision,
        transition: SiteStateTransition,
        waitSettings: DecisionWaitSettingsDTO,
        reSubmitVisibleItems: Bool,
        limits: ResolvedContractLimits = ContractLimits.fixtureDefaults
    ) throws(ContractDecodeError) {
        guard activeQuestions >= 0, activeQuestions <= limits.questionsMaxMacOS else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "activeQuestions",
                detail: "activeQuestions must be in [0, \(limits.questionsMaxMacOS)]."
            )
        }
        let expectedResubmit = transition == .reEvaluateCached || transition == .reClassify
        guard reSubmitVisibleItems == expectedResubmit else {
            throw ContractDecodeError(
                code: .invariantViolation,
                field: "reSubmitVisibleItems",
                detail: "reSubmitVisibleItems must be true iff transition is reEvaluateCached or reClassify."
            )
        }
        self.requestId = requestId
        self.siteId = siteId
        self.status = status
        self.activeQuestions = activeQuestions
        self.effectiveRevision = effectiveRevision
        self.transition = transition
        self.waitSettings = waitSettings
        self.reSubmitVisibleItems = reSubmitVisibleItems
    }
}

/// JS↔JS extraction health report from content script to background.
public struct ReportPluginHealthMessage: Hashable, Sendable {
    public let requestId: RequestId
    public let siteId: SiteId
    public let pageSessionId: PageSessionId
    public let health: PluginHealth

    public init(
        requestId: RequestId,
        siteId: SiteId,
        pageSessionId: PageSessionId,
        health: PluginHealth
    ) {
        self.requestId = requestId
        self.siteId = siteId
        self.pageSessionId = pageSessionId
        self.health = health
    }
}

/// JS↔JS message recording an opaque manual reveal in `browser.storage.session` LRU.
public struct RevealItemMessage: Hashable, Sendable {
    public let requestId: RequestId
    public let siteId: SiteId
    public let itemId: ItemId
    public let origin: OriginString
    public let pageSessionId: PageSessionId

    public init(
        requestId: RequestId,
        siteId: SiteId,
        itemId: ItemId,
        origin: OriginString,
        pageSessionId: PageSessionId
    ) {
        self.requestId = requestId
        self.siteId = siteId
        self.itemId = itemId
        self.origin = origin
        self.pageSessionId = pageSessionId
    }
}

/// JS↔JS request retrieving opaque revealed item IDs for the active tab/origin session.
public struct GetRevealedItemsMessage: Hashable, Sendable {
    public let requestId: RequestId
    public let siteId: SiteId
    public let origin: OriginString

    public init(requestId: RequestId, siteId: SiteId, origin: OriginString) {
        self.requestId = requestId
        self.siteId = siteId
        self.origin = origin
    }
}

/// JS↔JS response returning bounded revealed opaque item IDs.
public struct RevealedItemsResponseMessage: Hashable, Sendable {
    public let requestId: RequestId
    public let siteId: SiteId
    public let origin: OriginString
    public let itemIds: [ItemId]

    public init(
        requestId: RequestId,
        siteId: SiteId,
        origin: OriginString,
        itemIds: [ItemId],
        limits: ResolvedContractLimits = ContractLimits.fixtureDefaults
    ) throws(ContractDecodeError) {
        guard itemIds.count <= limits.revealLruMaxEntries else {
            throw ContractDecodeError(
                code: .collectionBoundExceeded,
                field: "itemIds",
                detail: "itemIds exceeds reveal_lru_max_entries (\(limits.revealLruMaxEntries))."
            )
        }
        self.requestId = requestId
        self.siteId = siteId
        self.origin = origin
        self.itemIds = itemIds
    }
}

/// JS↔JS generation-bound presentation command (`dim | clearDim | revealAll`).
public struct PresentationCommandMessage: Hashable, Sendable {
    public let requestId: RequestId
    public let action: PresentationAction
    public let pageSessionId: PageSessionId
    public let activationToken: ActivationToken
    public let effectiveRevision: EffectiveStateRevision
    public let requestGeneration: Int64
    public let target: PresentationTarget?

    public init(
        requestId: RequestId,
        action: PresentationAction,
        pageSessionId: PageSessionId,
        activationToken: ActivationToken,
        effectiveRevision: EffectiveStateRevision,
        requestGeneration: Int64,
        target: PresentationTarget?
    ) throws(ContractDecodeError) {
        guard requestGeneration >= 1 else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: "requestGeneration",
                detail: "requestGeneration must be >= 1."
            )
        }
        switch action {
        case .dim:
            guard let target, target.coveringFilterId != nil, target.coveringQuestionId != nil else {
                throw ContractDecodeError(
                    code: .invariantViolation,
                    field: "target",
                    detail: "dim requires target with coveringFilterId and coveringQuestionId."
                )
            }
        case .clearDim:
            guard target != nil else {
                throw ContractDecodeError(
                    code: .invariantViolation,
                    field: "target",
                    detail: "clearDim requires a presentation target."
                )
            }
        case .revealAll:
            guard target == nil else {
                throw ContractDecodeError(
                    code: .invariantViolation,
                    field: "target",
                    detail: "revealAll must not carry a per-item target."
                )
            }
        }
        self.requestId = requestId
        self.action = action
        self.pageSessionId = pageSessionId
        self.activationToken = activationToken
        self.effectiveRevision = effectiveRevision
        self.requestGeneration = requestGeneration
        self.target = target
    }
}

/// Closed union of all R1 JS↔JS extension messages.
public enum ExtensionMessage: Hashable, Sendable {
    case getPageState(GetPageStateMessage)
    case pageStateResponse(PageStateResponseMessage)
    case activated(ActivatedMessage)
    case siteStateChanged(SiteStateChangedMessage)
    case reportPluginHealth(ReportPluginHealthMessage)
    case revealItem(RevealItemMessage)
    case getRevealedItems(GetRevealedItemsMessage)
    case revealedItemsResponse(RevealedItemsResponseMessage)
    case presentationCommand(PresentationCommandMessage)
}

/// Closed union of every R1 wire message decoded across Swift and TypeScript.
public enum ContractMessageBody: Hashable, Sendable {
    case nativeRequest(NativeRequest)
    case nativeResponse(NativeResponse)
    case extensionMessage(ExtensionMessage)
}

/// Versioned, capability-negotiated R1 wire message (`CON-01`).
public struct ContractMessage: Hashable, Sendable {
    public let schemaVersion: ContractSchemaVersion
    public let requiredCapabilities: [ContractCapability]
    public let body: ContractMessageBody

    public init(
        schemaVersion: ContractSchemaVersion = .current,
        requiredCapabilities: [ContractCapability] = [],
        body: ContractMessageBody
    ) throws(ContractDecodeError) {
        guard schemaVersion.major == ContractBoundaryPolicy.supportedMajor,
            schemaVersion.minor <= ContractBoundaryPolicy.maxSupportedMinor
        else {
            throw ContractDecodeError(
                code: .unsupportedVersion,
                field: "schemaVersion",
                detail: "Unsupported contract schemaVersion '\(schemaVersion.canonicalString)'."
            )
        }
        self.schemaVersion = schemaVersion
        self.requiredCapabilities = Array(Set(requiredCapabilities)).sorted()
        self.body = body
    }
}
