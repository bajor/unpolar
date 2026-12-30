/// Canonical JSON encoders for `ContractCodec` (`CON-01`, `PURE-01`).
extension ContractCodec {
    static func encodeMessageToJSON(_ message: ContractMessage) -> PureJSONValue {
        var fields: [String: PureJSONValue] = [
            "requiredCapabilities": .array(message.requiredCapabilities.map { .string($0.rawValue) }),
            "schemaVersion": .string(message.schemaVersion.canonicalString),
        ]
        fields.merge(encodeBodyFields(message.body)) { _, bodyValue in bodyValue }
        return .object(fields)
    }

    static func encodeBodyFields(_ body: ContractMessageBody) -> [String: PureJSONValue] {
        switch body {
        case .nativeRequest(let req):
            return encodeNativeRequestFields(req)
        case .nativeResponse(let res):
            return encodeNativeResponseFields(res)
        case .extensionMessage(let msg):
            return encodeExtensionMessageFields(msg)
        }
    }

    static func encodeNativeRequestFields(_ req: NativeRequest) -> [String: PureJSONValue] {
        switch req {
        case .warmup(let msg): return encodeWarmupRequestFields(msg)
        case .itemBatch(let msg): return encodeItemBatchRequestFields(msg)
        case .window(let msg):
            var fields: [String: PureJSONValue] = [
                "requestId": .string(msg.requestId.rawValue),
                "type": .string("Window"),
                "window": encodeWindow(msg.window),
            ]
            if msg.prefetchedEnteredViewportDelta > 0 {
                fields["prefetchedEnteredViewportDelta"] = .int(Int64(msg.prefetchedEnteredViewportDelta))
            }
            return fields
        case .supersede(let msg):
            return [
                "requestId": .string(msg.requestId.rawValue),
                "token": encodeToken(msg.token),
                "type": .string("Supersede"),
            ]
        case .getSiteStatus(let msg): return encodeGetSiteStatusRequestFields(msg)
        case .setSiteFiltering(let msg):
            return [
                "enabled": .bool(msg.enabled),
                "expectedRevision": .int(msg.expectedRevision),
                "requestId": .string(msg.requestId.rawValue),
                "siteId": .string(msg.siteId.rawValue),
                "type": .string("SetSiteFiltering"),
            ]
        case .setFiltering(let msg):
            return [
                "enabled": .bool(msg.enabled),
                "expectedRevision": .int(msg.expectedRevision),
                "requestId": .string(msg.requestId.rawValue),
                "type": .string("SetFiltering"),
            ]
        case .markSeen(let msg):
            return [
                "requestId": .string(msg.requestId.rawValue),
                "siteIds": .array(msg.siteIds.map { .string($0.rawValue) }),
                "type": .string("MarkSeen"),
            ]
        }
    }

    private static func encodeWarmupRequestFields(_ msg: WarmupRequest) -> [String: PureJSONValue] {
        [
            "expectedEffectiveRevision": encodeRevision(msg.expectedEffectiveRevision),
            "platform": .string(msg.platform.rawValue),
            "requestId": .string(msg.requestId.rawValue),
            "token": encodeToken(msg.token),
            "type": .string("Warmup"),
            "warmupTimeoutMs": .int(Int64(msg.warmupTimeoutMs)),
        ]
    }

    private static func encodeItemBatchRequestFields(_ msg: ItemBatchRequest) -> [String: PureJSONValue] {
        var fields: [String: PureJSONValue] = [
            "domain": .string(msg.domain.rawValue),
            "expectedEffectiveRevision": encodeRevision(msg.expectedEffectiveRevision),
            "items": .array(msg.items.map(encodeBatchItem)),
            "requestId": .string(msg.requestId.rawValue),
            "siteId": .string(msg.siteId.rawValue),
            "token": encodeToken(msg.token),
            "type": .string("ItemBatch"),
            "window": encodeWindow(msg.window),
        ]
        if msg.prefetchedEnteredViewportDelta > 0 {
            fields["prefetchedEnteredViewportDelta"] = .int(Int64(msg.prefetchedEnteredViewportDelta))
        }
        return fields
    }

    private static func encodeGetSiteStatusRequestFields(
        _ msg: GetSiteStatusRequest
    ) -> [String: PureJSONValue] {
        [
            "pluginHealth": .array(
                msg.pluginHealth.map { entry in
                    .object([
                        "health": encodePluginHealth(entry.health),
                        "siteId": .string(entry.siteId.rawValue),
                    ])
                }
            ),
            "requestId": .string(msg.requestId.rawValue),
            "safariAccess": .array(
                msg.safariAccess.map { entry in
                    .object([
                        "access": .string(entry.access.rawValue),
                        "siteId": .string(entry.siteId.rawValue),
                    ])
                }
            ),
            "type": .string("GetSiteStatus"),
        ]
    }

    static func encodeNativeResponseFields(_ res: NativeResponse) -> [String: PureJSONValue] {
        switch res {
        case .warmup(let msg):
            return [
                "effectiveRevision": encodeRevision(msg.effectiveRevision),
                "readiness": encodeModelReadiness(msg.readiness),
                "requestId": .string(msg.requestId.rawValue),
                "token": encodeToken(msg.token),
                "type": .string("WarmupResponse"),
            ]
        case .itemBatch(let msg):
            return [
                "effectiveRevision": encodeRevision(msg.effectiveRevision),
                "requestId": .string(msg.requestId.rawValue),
                "results": .array(msg.results.map(encodeBatchItemResult)),
                "stateTransition": msg.stateTransition.map { .string($0.rawValue) } ?? .null,
                "token": encodeToken(msg.token),
                "type": .string("ItemBatchResponse"),
            ]
        case .window(let msg):
            return [
                "acceptedSequence": .int(msg.acceptedSequence),
                "requestId": .string(msg.requestId.rawValue),
                "token": encodeToken(msg.token),
                "type": .string("WindowAck"),
            ]
        case .supersede(let msg):
            return [
                "requestId": .string(msg.requestId.rawValue),
                "token": encodeToken(msg.token),
                "type": .string("SupersedeAck"),
            ]
        case .getSiteStatus(let msg): return encodeGetSiteStatusResponseFields(msg)
        case .setFiltering(let msg):
            return [
                "committed": .bool(msg.committed),
                "conflictReason": msg.conflictReason.map { .string($0.rawValue) } ?? .null,
                "effectiveRevision": encodeRevision(msg.effectiveRevision),
                "requestId": .string(msg.requestId.rawValue),
                "type": .string("SetFilteringResponse"),
            ]
        case .markSeen(let msg):
            return [
                "markedSiteIds": .array(msg.markedSiteIds.map { .string($0.rawValue) }),
                "requestId": .string(msg.requestId.rawValue),
                "type": .string("MarkSeenAck"),
            ]
        }
    }

    private static func encodeGetSiteStatusResponseFields(
        _ msg: GetSiteStatusResponse
    ) -> [String: PureJSONValue] {
        [
            "consentStatus": .string(msg.consentStatus.rawValue),
            "effectiveRevision": encodeRevision(msg.effectiveRevision),
            "globalFilteringEnabled": .bool(msg.globalFilteringEnabled),
            "importedSites": .array(msg.importedSites.map(encodeImportedSiteWireEntry)),
            "modelReadiness": encodeModelReadiness(msg.modelReadiness),
            "requestId": .string(msg.requestId.rawValue),
            "sites": .array(
                msg.sites.map { entry in
                    .object([
                        "activeQuestions": .int(Int64(entry.activeQuestions)),
                        "isNew": .bool(entry.isNew),
                        "siteId": .string(entry.siteId.rawValue),
                        "status": encodeSiteStatus(entry.status),
                    ])
                }
            ),
            "type": .string("GetSiteStatusResponse"),
            "waitSettings": encodeWaitSettings(msg.waitSettings),
        ]
    }

    private static func encodeImportedSiteWireEntry(
        _ entry: ImportedSiteWireEntry
    ) -> PureJSONValue {
        .object([
            "documentJson": entry.documentJson.map { .string($0) } ?? .null,
            "domains": .array(entry.domains.map { .string($0.rawValue) }),
            "format": .int(Int64(entry.format)),
            "matches": .array(entry.matches.map { .string($0) }),
            "name": .string(entry.name),
            "siteId": .string(entry.siteId.rawValue),
        ])
    }

    static func encodeExtensionMessageFields(_ msg: ExtensionMessage) -> [String: PureJSONValue] {
        switch msg {
        case .getPageState(let payload): return encodeGetPageStateFields(payload)
        case .pageStateResponse(let payload): return encodePageStateResponseFields(payload)
        case .activated(let payload): return encodeActivatedFields(payload)
        case .siteStateChanged(let payload): return encodeSiteStateChangedFields(payload)
        case .reportPluginHealth(let payload): return encodeReportPluginHealthFields(payload)
        case .revealItem(let payload): return encodeRevealItemFields(payload)
        case .getRevealedItems(let payload): return encodeGetRevealedItemsFields(payload)
        case .revealedItemsResponse(let payload): return encodeRevealedItemsResponseFields(payload)
        case .presentationCommand(let payload): return encodePresentationCommandFields(payload)
        }
    }

    private static func encodeGetPageStateFields(_ msg: GetPageStateMessage) -> [String: PureJSONValue] {
        [
            "origin": .string(msg.origin.rawValue),
            "pageSessionId": .string(msg.pageSessionId.rawValue),
            "requestId": .string(msg.requestId.rawValue),
            "siteId": .string(msg.siteId.rawValue),
            "type": .string("GetPageState"),
        ]
    }

    private static func encodePageStateResponseFields(
        _ msg: PageStateResponseMessage
    ) -> [String: PureJSONValue] {
        [
            "activationToken": msg.activationToken.map(encodeToken) ?? .null,
            "activeQuestions": .int(Int64(msg.activeQuestions)),
            "effectiveRevision": encodeRevision(msg.effectiveRevision),
            "pageSessionId": .string(msg.pageSessionId.rawValue),
            "requestId": .string(msg.requestId.rawValue),
            "siteId": .string(msg.siteId.rawValue),
            "status": encodeSiteStatus(msg.status),
            "type": .string("PageStateResponse"),
            "waitSettings": encodeWaitSettings(msg.waitSettings),
        ]
    }

    private static func encodeActivatedFields(_ msg: ActivatedMessage) -> [String: PureJSONValue] {
        [
            "effectiveRevision": encodeRevision(msg.effectiveRevision),
            "requestId": .string(msg.requestId.rawValue),
            "token": encodeToken(msg.token),
            "type": .string("Activated"),
            "waitSettings": encodeWaitSettings(msg.waitSettings),
        ]
    }

    private static func encodeSiteStateChangedFields(
        _ msg: SiteStateChangedMessage
    ) -> [String: PureJSONValue] {
        [
            "activeQuestions": .int(Int64(msg.activeQuestions)),
            "effectiveRevision": encodeRevision(msg.effectiveRevision),
            "reSubmitVisibleItems": .bool(msg.reSubmitVisibleItems),
            "requestId": .string(msg.requestId.rawValue),
            "siteId": msg.siteId.map { .string($0.rawValue) } ?? .null,
            "status": encodeSiteStatus(msg.status),
            "transition": .string(msg.transition.rawValue),
            "type": .string("SiteStateChanged"),
            "waitSettings": encodeWaitSettings(msg.waitSettings),
        ]
    }

    private static func encodeReportPluginHealthFields(
        _ msg: ReportPluginHealthMessage
    ) -> [String: PureJSONValue] {
        [
            "health": encodePluginHealth(msg.health),
            "pageSessionId": .string(msg.pageSessionId.rawValue),
            "requestId": .string(msg.requestId.rawValue),
            "siteId": .string(msg.siteId.rawValue),
            "type": .string("ReportPluginHealth"),
        ]
    }

    private static func encodeRevealItemFields(_ msg: RevealItemMessage) -> [String: PureJSONValue] {
        [
            "itemId": .string(msg.itemId.rawValue),
            "origin": .string(msg.origin.rawValue),
            "pageSessionId": .string(msg.pageSessionId.rawValue),
            "requestId": .string(msg.requestId.rawValue),
            "siteId": .string(msg.siteId.rawValue),
            "type": .string("RevealItem"),
        ]
    }

    private static func encodeGetRevealedItemsFields(
        _ msg: GetRevealedItemsMessage
    ) -> [String: PureJSONValue] {
        [
            "origin": .string(msg.origin.rawValue),
            "requestId": .string(msg.requestId.rawValue),
            "siteId": .string(msg.siteId.rawValue),
            "type": .string("GetRevealedItems"),
        ]
    }

    private static func encodeRevealedItemsResponseFields(
        _ msg: RevealedItemsResponseMessage
    ) -> [String: PureJSONValue] {
        [
            "itemIds": .array(msg.itemIds.map { .string($0.rawValue) }),
            "origin": .string(msg.origin.rawValue),
            "requestId": .string(msg.requestId.rawValue),
            "siteId": .string(msg.siteId.rawValue),
            "type": .string("RevealedItemsResponse"),
        ]
    }

    private static func encodePresentationCommandFields(
        _ msg: PresentationCommandMessage
    ) -> [String: PureJSONValue] {
        [
            "action": .string(msg.action.rawValue),
            "activationToken": encodeToken(msg.activationToken),
            "effectiveRevision": encodeRevision(msg.effectiveRevision),
            "pageSessionId": .string(msg.pageSessionId.rawValue),
            "requestGeneration": .int(msg.requestGeneration),
            "requestId": .string(msg.requestId.rawValue),
            "target": msg.target.map(encodePresentationTarget) ?? .null,
            "type": .string("PresentationCommand"),
        ]
    }

    static func encodeToken(_ token: ActivationToken) -> PureJSONValue {
        .object(["counter": .int(token.counter), "instanceId": .string(token.instanceId)])
    }

    static func encodeRevision(_ rev: EffectiveStateRevision) -> PureJSONValue {
        .object([
            "consentRevision": .int(rev.consentRevision),
            "decisionSettingsRevision": .int(rev.decisionSettingsRevision),
            "filterRevision": .int(rev.filterRevision),
            "importedSiteRevision": .int(rev.importedSiteRevision),
            "modelGeneration": .int(rev.modelGeneration),
            "preferencesRevision": .int(rev.preferencesRevision),
        ])
    }

    static func encodeWaitSettings(_ wait: DecisionWaitSettingsDTO) -> PureJSONValue {
        .object([
            "cacheEntries": .int(Int64(wait.cacheEntries)),
            "classificationCapPerMinute": .int(Int64(wait.classificationCapPerMinute)),
            "lateDecisionAction": .string(wait.lateDecisionAction.rawValue),
            "lookaheadItems": .int(Int64(wait.lookaheadItems)),
            "maxVisibleItems": .int(Int64(wait.maxVisibleItems)),
            "timeoutMs": .int(Int64(wait.timeoutMs)),
            "windowItems": .int(Int64(wait.windowItems)),
        ])
    }

    static func encodeWindow(_ win: WindowSnapshot) -> PureJSONValue {
        .object([
            "below": .array(win.below.map { .string($0.rawValue) }),
            "sequence": .int(win.sequence),
            "token": encodeToken(win.token),
            "visible": .array(win.visible.map { .string($0.rawValue) }),
        ])
    }

    static func encodeModelReadiness(_ readiness: ModelReadiness) -> PureJSONValue {
        switch readiness {
        case .ready: return .object(["kind": .string("ready")])
        case .warmingUp: return .object(["kind": .string("warmingUp")])
        case .needsPreparation: return .object(["kind": .string("needsPreparation")])
        case .unavailable(let reason):
            return .object(["kind": .string("unavailable"), "reason": .string(reason.rawValue)])
        }
    }

    static func encodeSiteStatus(_ status: SiteStatus) -> PureJSONValue {
        switch status {
        case .unsupported(let format):
            return .object(["format": .int(Int64(format)), "kind": .string("unsupported")])
        case .paused(let reason):
            return .object(["kind": .string("paused"), "reason": .string(reason.rawValue)])
        case .off:
            return .object(["kind": .string("off")])
        case .modelUnavailable(let reason):
            return .object(["kind": .string("modelUnavailable"), "reason": .string(reason.rawValue)])
        case .needsSafariAccess:
            return .object(["kind": .string("needsSafariAccess")])
        case .degraded(let reason):
            return .object(["kind": .string("degraded"), "reason": .string(reason.rawValue)])
        case .active:
            return .object(["kind": .string("on")])
        }
    }

    static func encodePluginHealth(_ health: PluginHealth) -> PureJSONValue {
        switch health {
        case .healthy: return .object(["kind": .string("ok")])
        case .degraded(let reason):
            return .object(["kind": .string("degraded"), "reason": .string(reason.rawValue)])
        }
    }

    static func encodeBoundedItem(_ item: BoundedItem) -> PureJSONValue {
        .object([
            "contextRevision": .int(item.contextRevision),
            "itemDigest": .string(item.itemDigest.rawValue),
            "normalizationRevision": .int(item.normalizationRevision),
            "stateText": .string(item.stateText),
        ])
    }

    static func encodeBatchItem(_ item: BatchItem) -> PureJSONValue {
        .object([
            "contentRevision": .int(item.contentRevision),
            "domBindingId": .string(item.domBindingId.rawValue),
            "isVisible": .bool(item.isVisible),
            "item": encodeBoundedItem(item.item),
            "itemId": .string(item.itemId.rawValue),
            "remainingMs": .int(Int64(item.remainingMs.milliseconds)),
            "sightingId": .string(item.sightingId.rawValue),
        ])
    }

    static func encodeFilterObservation(_ obs: FilterObservation) -> PureJSONValue {
        switch obs {
        case .answered(let answered):
            return .object([
                "kind": .string("answered"),
                "modelTupleSha256": .string(answered.modelTupleSha256.rawValue),
                "probabilities": .array(answered.probabilities.map { .double($0.value) }),
                "questionDigest": .string(answered.questionDigest.rawValue),
            ])
        case .unavailable(let reason):
            return .object(["kind": .string("unavailable"), "reason": .string(reason.rawValue)])
        }
    }

    static func encodeItemDecision(_ decision: ItemDecision) -> PureJSONValue {
        switch decision {
        case .covered(let filterId, let questionId, let obs):
            return .object([
                "byFilterId": .string(filterId.rawValue),
                "kind": .string("covered"),
                "observations": .array(obs.map(encodeFilterObservation)),
                "questionId": .string(questionId.rawValue),
            ])
        case .visible(let obs):
            return .object([
                "kind": .string("visible"),
                "observations": .array(obs.map(encodeFilterObservation)),
            ])
        case .undecided(let reason):
            return .object(["kind": .string("undecided"), "reason": .string(reason.rawValue)])
        }
    }

    static func encodeBatchItemResult(_ res: BatchItemResult) -> PureJSONValue {
        .object([
            "contentRevision": .int(res.contentRevision),
            "decision": encodeItemDecision(res.decision),
            "itemId": .string(res.itemId.rawValue),
            "sightingId": .string(res.sightingId.rawValue),
        ])
    }

    static func encodePresentationTarget(_ target: PresentationTarget) -> PureJSONValue {
        .object([
            "contentRevision": .int(target.contentRevision),
            "coveringFilterId": target.coveringFilterId.map { .string($0.rawValue) } ?? .null,
            "coveringQuestionId": target.coveringQuestionId.map { .string($0.rawValue) } ?? .null,
            "domBindingId": .string(target.domBindingId.rawValue),
            "itemId": .string(target.itemId.rawValue),
            "sightingId": .string(target.sightingId.rawValue),
        ])
    }

    static func encodePreviewQuestionJSON(_ dto: PreviewQuestionDTO) -> PureJSONValue {
        .object([
            "hidingAnswerIndices": .array(dto.hidingAnswerIndices.map { .int(Int64($0)) }),
            "promptQuestion": .object([
                "answers": .array(dto.promptQuestion.answers.map { .string($0) }),
                "question": .string(dto.promptQuestion.question),
                "questionDigest": .string(dto.promptQuestion.questionDigest.rawValue),
                "questionId": .string(dto.promptQuestion.questionId.rawValue),
            ]),
            "threshold": .double(dto.threshold.value),
        ])
    }

    static func encodeModelTupleJSON(_ tuple: ModelTuple) -> PureJSONValue {
        .object([
            "profile": .string(tuple.profile.rawValue),
            "runtimeEnvelopeSha256": .string(tuple.runtimeEnvelopeSha256.rawValue),
            "tokenizerSha256": .string(tuple.tokenizerSha256.rawValue),
            "tupleSha256": .string(tuple.tupleSha256.rawValue),
        ])
    }
}
