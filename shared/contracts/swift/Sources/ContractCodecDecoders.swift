extension ContractCodec {
    // MARK: - Sub-structure Decoders

    static func decodeCapabilities(
        _ obj: [String: PureJSONValue]
    ) throws(ContractDecodeError) -> [ContractCapability] {
        let rawList = try requireArray(obj["requiredCapabilities"], field: "requiredCapabilities")
        var out: [ContractCapability] = []
        for elem in rawList {
            guard case .string(let name) = elem else {
                throw ContractDecodeError(
                    code: .invalidType,
                    field: "requiredCapabilities",
                    detail: "Capability entries must be strings."
                )
            }
            guard let cap = ContractCapability(rawValue: name) else {
                throw ContractDecodeError(
                    code: .unknownRequiredCapability,
                    field: "requiredCapabilities",
                    detail: "Unknown required capability '\(name)'."
                )
            }
            out.append(cap)
        }
        return out
    }

    static func decodeToken(
        _ value: PureJSONValue?,
        field: String
    ) throws(ContractDecodeError) -> ActivationToken {
        let obj = try requireObject(value, field: field)
        try requireExactKeys(obj, allowed: ["counter", "instanceId"])
        return try ActivationToken(
            instanceId: try requireString(obj, key: "instanceId"),
            counter: try requireInt64(obj, key: "counter")
        )
    }

    static func decodeRevision(
        _ value: PureJSONValue?,
        field: String
    ) throws(ContractDecodeError) -> EffectiveStateRevision {
        let obj = try requireObject(value, field: field)
        try requireExactKeys(
            obj,
            allowed: [
                "consentRevision", "decisionSettingsRevision", "filterRevision",
                "importedSiteRevision", "modelGeneration", "preferencesRevision",
            ]
        )
        return try EffectiveStateRevision(
            preferencesRevision: try requireInt64(obj, key: "preferencesRevision"),
            consentRevision: try requireInt64(obj, key: "consentRevision"),
            filterRevision: try requireInt64(obj, key: "filterRevision"),
            decisionSettingsRevision: try requireInt64(obj, key: "decisionSettingsRevision"),
            modelGeneration: try requireInt64(obj, key: "modelGeneration"),
            importedSiteRevision: try requireInt64(obj, key: "importedSiteRevision")
        )
    }

    static func decodeWaitSettings(
        _ value: PureJSONValue?,
        field: String,
        limits: ResolvedContractLimits
    ) throws(ContractDecodeError) -> DecisionWaitSettingsDTO {
        let obj = try requireObject(value, field: field)
        try requireExactKeys(
            obj,
            allowed: [
                "cacheEntries", "classificationCapPerMinute", "lateDecisionAction",
                "lookaheadItems", "maxVisibleItems", "timeoutMs", "windowItems",
            ]
        )
        return try DecisionWaitSettingsDTO(
            timeoutMs: try requireInt(obj, key: "timeoutMs"),
            lateDecisionAction: try requireEnum(obj, key: "lateDecisionAction", as: LateDecisionAction.self),
            windowItems: try requireInt(obj, key: "windowItems"),
            lookaheadItems: try requireInt(obj, key: "lookaheadItems"),
            maxVisibleItems: try requireInt(obj, key: "maxVisibleItems"),
            classificationCapPerMinute: try requireInt(obj, key: "classificationCapPerMinute"),
            cacheEntries: try requireInt(obj, key: "cacheEntries"),
            limits: limits
        )
    }

    static func decodeOptionalPrefetchedDelta(
        _ obj: [String: PureJSONValue]
    ) throws(ContractDecodeError) -> Int {
        guard let raw = obj["prefetchedEnteredViewportDelta"] else {
            return 0
        }
        guard case .int(let number) = raw, let delta = Int(exactly: number) else {
            throw ContractDecodeError(
                code: .invalidType,
                field: "prefetchedEnteredViewportDelta",
                detail: "Expected integer for 'prefetchedEnteredViewportDelta'."
            )
        }
        return delta
    }

    static func decodeWindow(
        _ value: PureJSONValue?,
        field: String,
        limits: ResolvedContractLimits
    ) throws(ContractDecodeError) -> WindowSnapshot {
        let obj = try requireObject(value, field: field)
        try requireExactKeys(obj, allowed: ["below", "sequence", "token", "visible"])
        let visibleRaw = try requireArray(obj["visible"], field: "visible")
        if visibleRaw.count > limits.windowMaxVisibleItems {
            throw ContractDecodeError(
                code: .collectionBoundExceeded,
                field: "visible",
                detail: "visible exceeds \(limits.windowMaxVisibleItems)."
            )
        }
        let belowRaw = try requireArray(obj["below"], field: "below")
        if belowRaw.count > limits.windowMaxBelowItems {
            throw ContractDecodeError(
                code: .collectionBoundExceeded,
                field: "below",
                detail: "below exceeds \(limits.windowMaxBelowItems)."
            )
        }
        var visible: [SightingId] = []
        for elem in visibleRaw {
            guard case .string(let sightingRaw) = elem else {
                throw ContractDecodeError(
                    code: .invalidType, field: "visible", detail: "Expected string sightingId.")
            }
            visible.append(try SightingId(sightingRaw))
        }
        var below: [SightingId] = []
        for elem in belowRaw {
            guard case .string(let sightingRaw) = elem else {
                throw ContractDecodeError(
                    code: .invalidType, field: "below", detail: "Expected string sightingId.")
            }
            below.append(try SightingId(sightingRaw))
        }
        return try WindowSnapshot(
            token: try decodeToken(obj["token"], field: "token"),
            sequence: try requireInt64(obj, key: "sequence"),
            visible: visible,
            below: below,
            limits: limits
        )
    }

    static func decodeModelReadiness(
        _ value: PureJSONValue?,
        field: String
    ) throws(ContractDecodeError) -> ModelReadiness {
        let obj = try requireObject(value, field: field)
        let kind = try requireString(obj, key: "kind")
        switch kind {
        case "ready":
            try requireExactKeys(obj, allowed: ["kind"])
            return .ready
        case "warmingUp":
            try requireExactKeys(obj, allowed: ["kind"])
            return .warmingUp
        case "needsPreparation":
            try requireExactKeys(obj, allowed: ["kind"])
            return .needsPreparation
        case "unavailable":
            try requireExactKeys(obj, allowed: ["kind", "reason"])
            return .unavailable(try requireEnum(obj, key: "reason", as: ModelUnavailableReason.self))
        default:
            throw ContractDecodeError(
                code: .invalidEnum, field: "kind", detail: "Invalid ModelReadiness '\(kind)'.")
        }
    }

    static func decodeSiteStatus(
        _ value: PureJSONValue?,
        field: String
    ) throws(ContractDecodeError) -> SiteStatus {
        let obj = try requireObject(value, field: field)
        let kind = try requireString(obj, key: "kind")
        switch kind {
        case "unsupported":
            try requireExactKeys(obj, allowed: ["format", "kind"])
            let format = try requireInt(obj, key: "format")
            guard format >= 1 else {
                throw ContractDecodeError(
                    code: .invalidNumber, field: "format", detail: "Unsupported format must be >= 1.")
            }
            return .unsupported(format: format)
        case "paused":
            try requireExactKeys(obj, allowed: ["kind", "reason"])
            return .paused(try requireEnum(obj, key: "reason", as: PausedReason.self))
        case "off":
            try requireExactKeys(obj, allowed: ["kind"])
            return .off
        case "modelUnavailable":
            try requireExactKeys(obj, allowed: ["kind", "reason"])
            return .modelUnavailable(try requireEnum(obj, key: "reason", as: ModelUnavailableReason.self))
        case "needsSafariAccess":
            try requireExactKeys(obj, allowed: ["kind"])
            return .needsSafariAccess
        case "degraded":
            try requireExactKeys(obj, allowed: ["kind", "reason"])
            return .degraded(try requireEnum(obj, key: "reason", as: DegradedReason.self))
        case "on":
            try requireExactKeys(obj, allowed: ["kind"])
            return .active
        default:
            throw ContractDecodeError(
                code: .invalidEnum, field: "kind", detail: "Invalid SiteStatus '\(kind)'.")
        }
    }

    static func decodePluginHealth(
        _ value: PureJSONValue?,
        field: String
    ) throws(ContractDecodeError) -> PluginHealth {
        let obj = try requireObject(value, field: field)
        let kind = try requireString(obj, key: "kind")
        switch kind {
        case "ok":
            try requireExactKeys(obj, allowed: ["kind"])
            return .healthy
        case "degraded":
            try requireExactKeys(obj, allowed: ["kind", "reason"])
            return .degraded(try requireEnum(obj, key: "reason", as: DegradedReason.self))
        default:
            throw ContractDecodeError(
                code: .invalidEnum, field: "kind", detail: "Invalid PluginHealth '\(kind)'.")
        }
    }

    static func decodeBoundedItem(
        _ value: PureJSONValue?,
        field: String,
        limits: ResolvedContractLimits
    ) throws(ContractDecodeError) -> BoundedItem {
        let obj = try requireObject(value, field: field)
        try requireExactKeys(
            obj,
            allowed: ["contextRevision", "itemDigest", "normalizationRevision", "stateText"]
        )
        return try BoundedItem(
            stateText: try requireString(obj, key: "stateText"),
            itemDigest: try SHA256Digest(try requireString(obj, key: "itemDigest"), field: "itemDigest"),
            contextRevision: try requireInt64(obj, key: "contextRevision"),
            normalizationRevision: try requireInt64(obj, key: "normalizationRevision"),
            limits: limits
        )
    }

    static func decodeFilterObservation(
        _ value: PureJSONValue?,
        field: String,
        limits: ResolvedContractLimits
    ) throws(ContractDecodeError) -> FilterObservation {
        let obj = try requireObject(value, field: field)
        let kind = try requireString(obj, key: "kind")
        switch kind {
        case "answered":
            try requireExactKeys(
                obj, allowed: ["kind", "modelTupleSha256", "probabilities", "questionDigest"])
            let rawProbs = try requireArray(obj["probabilities"], field: "probabilities")
            if rawProbs.count < limits.answersMin || rawProbs.count > limits.answersMax {
                throw ContractDecodeError(
                    code: .collectionBoundExceeded,
                    field: "probabilities",
                    detail: "probabilities must have \(limits.answersMin)...\(limits.answersMax) values."
                )
            }
            var probs: [Probability] = []
            for elem in rawProbs {
                let num = try requireFiniteDouble(elem, field: "probabilities")
                probs.append(try Probability(num, field: "probabilities"))
            }
            return try FilterObservation.makeAnswered(
                probabilities: probs,
                questionDigest: try SHA256Digest(
                    try requireString(obj, key: "questionDigest"), field: "questionDigest"),
                modelTupleSha256: try SHA256Digest(
                    try requireString(obj, key: "modelTupleSha256"),
                    field: "modelTupleSha256"
                ),
                limits: limits
            )
        case "unavailable":
            try requireExactKeys(obj, allowed: ["kind", "reason"])
            return .unavailable(try requireEnum(obj, key: "reason", as: ObservationUnavailableReason.self))
        default:
            throw ContractDecodeError(
                code: .invalidEnum,
                field: "kind",
                detail: "Invalid FilterObservation '\(kind)'."
            )
        }
    }

    static func decodeItemDecision(
        _ value: PureJSONValue?,
        field: String,
        limits: ResolvedContractLimits
    ) throws(ContractDecodeError) -> ItemDecision {
        let obj = try requireObject(value, field: field)
        let kind = try requireString(obj, key: "kind")
        switch kind {
        case "covered":
            try requireExactKeys(obj, allowed: ["byFilterId", "kind", "observations", "questionId"])
            let rawObs = try requireArray(obj["observations"], field: "observations")
            var obs: [FilterObservation] = []
            for elem in rawObs {
                obs.append(try decodeFilterObservation(elem, field: "observations", limits: limits))
            }
            return .covered(
                byFilterId: try FilterId(try requireString(obj, key: "byFilterId")),
                questionId: try QuestionId(try requireString(obj, key: "questionId")),
                observations: obs
            )
        case "visible":
            try requireExactKeys(obj, allowed: ["kind", "observations"])
            let rawObs = try requireArray(obj["observations"], field: "observations")
            var obs: [FilterObservation] = []
            for elem in rawObs {
                obs.append(try decodeFilterObservation(elem, field: "observations", limits: limits))
            }
            return .visible(observations: obs)
        case "undecided":
            try requireExactKeys(obj, allowed: ["kind", "reason"])
            return .undecided(try requireEnum(obj, key: "reason", as: UndecidedReason.self))
        default:
            throw ContractDecodeError(
                code: .invalidEnum, field: "kind", detail: "Invalid ItemDecision '\(kind)'.")
        }
    }

    static func decodeWarmupRequest(
        _ obj: [String: PureJSONValue],
        limits: ResolvedContractLimits
    ) throws(ContractDecodeError) -> WarmupRequest {
        try WarmupRequest(
            requestId: try RequestId(try requireString(obj, key: "requestId")),
            token: try decodeToken(obj["token"], field: "token"),
            expectedEffectiveRevision: try decodeRevision(
                obj["expectedEffectiveRevision"],
                field: "expectedEffectiveRevision"
            ),
            platform: try requireEnum(obj, key: "platform", as: TargetPlatform.self),
            warmupTimeoutMs: try requireInt(obj, key: "warmupTimeoutMs"),
            limits: limits
        )
    }

    static func decodeWarmupResponse(
        _ obj: [String: PureJSONValue]
    ) throws(ContractDecodeError) -> WarmupResponse {
        WarmupResponse(
            requestId: try RequestId(try requireString(obj, key: "requestId")),
            token: try decodeToken(obj["token"], field: "token"),
            readiness: try decodeModelReadiness(obj["readiness"], field: "readiness"),
            effectiveRevision: try decodeRevision(obj["effectiveRevision"], field: "effectiveRevision")
        )
    }

    static func decodeItemBatchRequest(
        _ obj: [String: PureJSONValue],
        limits: ResolvedContractLimits
    ) throws(ContractDecodeError) -> ItemBatchRequest {
        let rawItems = try requireArray(obj["items"], field: "items")
        if rawItems.isEmpty || rawItems.count > limits.nativeBatchMaxItems {
            throw ContractDecodeError(
                code: .collectionBoundExceeded,
                field: "items",
                detail: "items must contain 1...\(limits.nativeBatchMaxItems) entries."
            )
        }
        var items: [BatchItem] = []
        for elem in rawItems {
            let itemObj = try requireObject(elem, field: "items")
            try requireExactKeys(
                itemObj,
                allowed: [
                    "contentRevision", "domBindingId", "isVisible",
                    "item", "itemId", "remainingMs", "sightingId",
                ]
            )
            items.append(
                try BatchItem(
                    itemId: try ItemId(try requireString(itemObj, key: "itemId")),
                    sightingId: try SightingId(try requireString(itemObj, key: "sightingId")),
                    contentRevision: try requireInt64(itemObj, key: "contentRevision"),
                    domBindingId: try DomBindingId(try requireString(itemObj, key: "domBindingId")),
                    remainingMs: try RemainingMs(
                        try requireInt(itemObj, key: "remainingMs"),
                        maxTimeoutMs: limits.timeoutMsMax
                    ),
                    item: try decodeBoundedItem(itemObj["item"], field: "item", limits: limits),
                    isVisible: try requireBool(itemObj, key: "isVisible")
                )
            )
        }
        return try ItemBatchRequest(
            requestId: try RequestId(try requireString(obj, key: "requestId")),
            token: try decodeToken(obj["token"], field: "token"),
            siteId: try SiteId(wireRawValue: try requireString(obj, key: "siteId")),
            domain: try RegistrableDomain(try requireString(obj, key: "domain")),
            expectedEffectiveRevision: try decodeRevision(
                obj["expectedEffectiveRevision"],
                field: "expectedEffectiveRevision"
            ),
            window: try decodeWindow(obj["window"], field: "window", limits: limits),
            items: items,
            prefetchedEnteredViewportDelta: try decodeOptionalPrefetchedDelta(obj),
            limits: limits
        )
    }

    static func decodeItemBatchResponse(
        _ obj: [String: PureJSONValue],
        limits: ResolvedContractLimits
    ) throws(ContractDecodeError) -> ItemBatchResponse {
        let rawResults = try requireArray(obj["results"], field: "results")
        if rawResults.count > limits.nativeBatchMaxItems {
            throw ContractDecodeError(
                code: .collectionBoundExceeded,
                field: "results",
                detail: "results exceeds \(limits.nativeBatchMaxItems)."
            )
        }
        var results: [BatchItemResult] = []
        for elem in rawResults {
            let resObj = try requireObject(elem, field: "results")
            try requireExactKeys(resObj, allowed: ["contentRevision", "decision", "itemId", "sightingId"])
            results.append(
                try BatchItemResult(
                    itemId: try ItemId(try requireString(resObj, key: "itemId")),
                    sightingId: try SightingId(try requireString(resObj, key: "sightingId")),
                    contentRevision: try requireInt64(resObj, key: "contentRevision"),
                    decision: try decodeItemDecision(resObj["decision"], field: "decision", limits: limits)
                )
            )
        }
        guard let rawTrans = obj["stateTransition"] else {
            throw ContractDecodeError(
                code: .missingField,
                field: "stateTransition",
                detail: "Missing 'stateTransition'."
            )
        }
        let transition: SiteStateTransition? =
            rawTrans == .null
            ? nil
            : try requireEnum(obj, key: "stateTransition", as: SiteStateTransition.self)
        return try ItemBatchResponse(
            requestId: try RequestId(try requireString(obj, key: "requestId")),
            token: try decodeToken(obj["token"], field: "token"),
            effectiveRevision: try decodeRevision(obj["effectiveRevision"], field: "effectiveRevision"),
            results: results,
            stateTransition: transition,
            limits: limits
        )
    }

    static func decodeGetSiteStatusRequest(
        _ obj: [String: PureJSONValue]
    ) throws(ContractDecodeError) -> GetSiteStatusRequest {
        let rawAccess = try requireArray(obj["safariAccess"], field: "safariAccess")
        var accessList: [SiteSafariAccess] = []
        for elem in rawAccess {
            let entry = try requireObject(elem, field: "safariAccess")
            try requireExactKeys(entry, allowed: ["access", "siteId"])
            accessList.append(
                SiteSafariAccess(
                    siteId: try SiteId(wireRawValue: try requireString(entry, key: "siteId")),
                    access: try requireEnum(entry, key: "access", as: SafariAccessState.self)
                )
            )
        }
        let rawHealth = try requireArray(obj["pluginHealth"], field: "pluginHealth")
        var healthList: [SitePluginHealth] = []
        for elem in rawHealth {
            let entry = try requireObject(elem, field: "pluginHealth")
            try requireExactKeys(entry, allowed: ["health", "siteId"])
            healthList.append(
                SitePluginHealth(
                    siteId: try SiteId(wireRawValue: try requireString(entry, key: "siteId")),
                    health: try decodePluginHealth(entry["health"], field: "health")
                )
            )
        }
        return try GetSiteStatusRequest(
            requestId: try RequestId(try requireString(obj, key: "requestId")),
            safariAccess: accessList,
            pluginHealth: healthList
        )
    }

    static func decodeGetSiteStatusResponse(
        _ obj: [String: PureJSONValue],
        limits: ResolvedContractLimits
    ) throws(ContractDecodeError) -> GetSiteStatusResponse {
        let rawSites = try requireArray(obj["sites"], field: "sites")
        var sites: [SiteStatusEntry] = []
        for elem in rawSites {
            let entry = try requireObject(elem, field: "sites")
            try requireExactKeys(entry, allowed: ["activeQuestions", "isNew", "siteId", "status"])
            sites.append(
                try SiteStatusEntry(
                    siteId: try SiteId(wireRawValue: try requireString(entry, key: "siteId")),
                    status: try decodeSiteStatus(entry["status"], field: "status"),
                    activeQuestions: try requireInt(entry, key: "activeQuestions"),
                    isNew: try requireBool(entry, key: "isNew"),
                    limits: limits
                )
            )
        }
        let rawImported = try requireArray(obj["importedSites"], field: "importedSites")
        guard rawImported.count <= 32 else {
            throw ContractDecodeError(
                code: .collectionBoundExceeded,
                field: "importedSites",
                detail: "importedSites exceeds 32 entries."
            )
        }
        var importedSites: [ImportedSiteWireEntry] = []
        for elem in rawImported {
            importedSites.append(try decodeImportedSiteWireEntry(elem))
        }
        return try GetSiteStatusResponse(
            requestId: try RequestId(try requireString(obj, key: "requestId")),
            effectiveRevision: try decodeRevision(obj["effectiveRevision"], field: "effectiveRevision"),
            consentStatus: try requireEnum(obj, key: "consentStatus", as: ConsentStatus.self),
            globalFilteringEnabled: try requireBool(obj, key: "globalFilteringEnabled"),
            modelReadiness: try decodeModelReadiness(obj["modelReadiness"], field: "modelReadiness"),
            waitSettings: try decodeWaitSettings(obj["waitSettings"], field: "waitSettings", limits: limits),
            sites: sites,
            importedSites: importedSites
        )
    }

    private static func decodeImportedSiteWireEntry(
        _ elem: PureJSONValue
    ) throws(ContractDecodeError) -> ImportedSiteWireEntry {
        let entry = try requireObject(elem, field: "importedSites")
        try requireExactKeys(
            entry,
            allowed: ["documentJson", "domains", "format", "matches", "name", "siteId"]
        )
        let rawMatches = try requireArray(entry["matches"], field: "matches")
        var matches: [String] = []
        for item in rawMatches {
            guard case .string(let pattern) = item else {
                throw ContractDecodeError(
                    code: .invalidType, field: "matches", detail: "Expected string match pattern.")
            }
            matches.append(pattern)
        }
        let rawDomains = try requireArray(entry["domains"], field: "domains")
        var domains: [RegistrableDomain] = []
        for item in rawDomains {
            guard case .string(let rawDomain) = item else {
                throw ContractDecodeError(
                    code: .invalidType, field: "domains", detail: "Expected string registrable domain.")
            }
            domains.append(try RegistrableDomain(rawDomain))
        }
        guard let rawDoc = entry["documentJson"] else {
            throw ContractDecodeError(
                code: .missingField, field: "documentJson", detail: "Missing 'documentJson'.")
        }
        let docJson: String?
        if rawDoc == .null {
            docJson = nil
        } else if case .string(let text) = rawDoc {
            docJson = text
        } else {
            throw ContractDecodeError(
                code: .invalidType, field: "documentJson", detail: "Expected string or null documentJson.")
        }
        return try ImportedSiteWireEntry(
            siteId: try SiteId(wireRawValue: try requireString(entry, key: "siteId")),
            name: try requireString(entry, key: "name"),
            matches: matches,
            domains: domains,
            format: try requireInt(entry, key: "format"),
            documentJson: docJson
        )
    }

    static func decodeSetFilteringResponse(
        _ obj: [String: PureJSONValue]
    ) throws(ContractDecodeError) -> SetFilteringResponse {
        guard let rawConflict = obj["conflictReason"] else {
            throw ContractDecodeError(
                code: .missingField,
                field: "conflictReason",
                detail: "Missing 'conflictReason'."
            )
        }
        let conflictReason: RevisionConflictReason? =
            rawConflict == .null
            ? nil
            : try requireEnum(obj, key: "conflictReason", as: RevisionConflictReason.self)
        return try SetFilteringResponse(
            requestId: try RequestId(try requireString(obj, key: "requestId")),
            committed: try requireBool(obj, key: "committed"),
            effectiveRevision: try decodeRevision(obj["effectiveRevision"], field: "effectiveRevision"),
            conflictReason: conflictReason
        )
    }

    static func decodeSiteIds(
        _ value: PureJSONValue?,
        field: String
    ) throws(ContractDecodeError) -> [SiteId] {
        let raw = try requireArray(value, field: field)
        if raw.isEmpty || raw.count > 32 {
            throw ContractDecodeError(
                code: .collectionBoundExceeded,
                field: field,
                detail: "\(field) must contain 1...32 entries."
            )
        }
        var out: [SiteId] = []
        for elem in raw {
            guard case .string(let siteRaw) = elem else {
                throw ContractDecodeError(code: .invalidType, field: field, detail: "Expected string siteId.")
            }
            out.append(try SiteId(wireRawValue: siteRaw))
        }
        return out
    }

    static func decodePageStateResponse(
        _ obj: [String: PureJSONValue],
        limits: ResolvedContractLimits
    ) throws(ContractDecodeError) -> PageStateResponseMessage {
        guard let rawToken = obj["activationToken"] else {
            throw ContractDecodeError(
                code: .missingField,
                field: "activationToken",
                detail: "Missing 'activationToken'."
            )
        }
        let token: ActivationToken? =
            rawToken == .null
            ? nil
            : try decodeToken(rawToken, field: "activationToken")
        return try PageStateResponseMessage(
            requestId: try RequestId(try requireString(obj, key: "requestId")),
            siteId: try SiteId(wireRawValue: try requireString(obj, key: "siteId")),
            pageSessionId: try PageSessionId(try requireString(obj, key: "pageSessionId")),
            status: try decodeSiteStatus(obj["status"], field: "status"),
            activeQuestions: try requireInt(obj, key: "activeQuestions"),
            effectiveRevision: try decodeRevision(obj["effectiveRevision"], field: "effectiveRevision"),
            waitSettings: try decodeWaitSettings(obj["waitSettings"], field: "waitSettings", limits: limits),
            activationToken: token,
            limits: limits
        )
    }

    static func decodeSiteStateChanged(
        _ obj: [String: PureJSONValue],
        limits: ResolvedContractLimits
    ) throws(ContractDecodeError) -> SiteStateChangedMessage {
        guard let rawSite = obj["siteId"] else {
            throw ContractDecodeError(
                code: .missingField,
                field: "siteId",
                detail: "Missing 'siteId'."
            )
        }
        let siteId: SiteId? =
            rawSite == .null
            ? nil
            : try SiteId(wireRawValue: try requireString(obj, key: "siteId"))
        return try SiteStateChangedMessage(
            requestId: try RequestId(try requireString(obj, key: "requestId")),
            siteId: siteId,
            status: try decodeSiteStatus(obj["status"], field: "status"),
            activeQuestions: try requireInt(obj, key: "activeQuestions"),
            effectiveRevision: try decodeRevision(obj["effectiveRevision"], field: "effectiveRevision"),
            transition: try requireEnum(obj, key: "transition", as: SiteStateTransition.self),
            waitSettings: try decodeWaitSettings(obj["waitSettings"], field: "waitSettings", limits: limits),
            reSubmitVisibleItems: try requireBool(obj, key: "reSubmitVisibleItems"),
            limits: limits
        )
    }

    static func decodeRevealedItemsResponse(
        _ obj: [String: PureJSONValue],
        limits: ResolvedContractLimits
    ) throws(ContractDecodeError) -> RevealedItemsResponseMessage {
        let rawIds = try requireArray(obj["itemIds"], field: "itemIds")
        if rawIds.count > limits.revealLruMaxEntries {
            throw ContractDecodeError(
                code: .collectionBoundExceeded,
                field: "itemIds",
                detail: "itemIds exceeds \(limits.revealLruMaxEntries)."
            )
        }
        var ids: [ItemId] = []
        for elem in rawIds {
            guard case .string(let itemRaw) = elem else {
                throw ContractDecodeError(
                    code: .invalidType, field: "itemIds", detail: "Expected string itemId.")
            }
            ids.append(try ItemId(itemRaw))
        }
        return try RevealedItemsResponseMessage(
            requestId: try RequestId(try requireString(obj, key: "requestId")),
            siteId: try SiteId(wireRawValue: try requireString(obj, key: "siteId")),
            origin: try OriginString(try requireString(obj, key: "origin")),
            itemIds: ids,
            limits: limits
        )
    }

    static func decodePresentationTarget(
        _ rawTarget: PureJSONValue
    ) throws(ContractDecodeError) -> PresentationTarget {
        let tObj = try requireObject(rawTarget, field: "target")
        try requireExactKeys(
            tObj,
            allowed: [
                "contentRevision", "coveringFilterId", "coveringQuestionId",
                "domBindingId", "itemId", "sightingId",
            ]
        )
        guard let rawFilter = tObj["coveringFilterId"] else {
            throw ContractDecodeError(
                code: .missingField, field: "coveringFilterId", detail: "Missing 'coveringFilterId'.")
        }
        let filterId: FilterId? =
            rawFilter == .null ? nil : try FilterId(try requireString(tObj, key: "coveringFilterId"))
        guard let rawQuestion = tObj["coveringQuestionId"] else {
            throw ContractDecodeError(
                code: .missingField, field: "coveringQuestionId", detail: "Missing 'coveringQuestionId'.")
        }
        let questionId: QuestionId? =
            rawQuestion == .null ? nil : try QuestionId(try requireString(tObj, key: "coveringQuestionId"))
        return try PresentationTarget(
            itemId: try ItemId(try requireString(tObj, key: "itemId")),
            sightingId: try SightingId(try requireString(tObj, key: "sightingId")),
            contentRevision: try requireInt64(tObj, key: "contentRevision"),
            domBindingId: try DomBindingId(try requireString(tObj, key: "domBindingId")),
            coveringFilterId: filterId,
            coveringQuestionId: questionId
        )
    }

    static func decodePresentationCommand(
        _ obj: [String: PureJSONValue]
    ) throws(ContractDecodeError) -> PresentationCommandMessage {
        guard let rawTarget = obj["target"] else {
            throw ContractDecodeError(code: .missingField, field: "target", detail: "Missing 'target'.")
        }
        let target = rawTarget == .null ? nil : try decodePresentationTarget(rawTarget)
        return try PresentationCommandMessage(
            requestId: try RequestId(try requireString(obj, key: "requestId")),
            action: try requireEnum(obj, key: "action", as: PresentationAction.self),
            pageSessionId: try PageSessionId(try requireString(obj, key: "pageSessionId")),
            activationToken: try decodeToken(obj["activationToken"], field: "activationToken"),
            effectiveRevision: try decodeRevision(obj["effectiveRevision"], field: "effectiveRevision"),
            requestGeneration: try requireInt64(obj, key: "requestGeneration"),
            target: target
        )
    }

    static func decodeSupersede(
        _ obj: [String: PureJSONValue]
    ) throws(ContractDecodeError) -> SupersedeRequest {
        SupersedeRequest(
            requestId: try RequestId(try requireString(obj, key: "requestId")),
            token: try decodeToken(obj["token"], field: "token")
        )
    }

    static func decodeSupersedeAck(
        _ obj: [String: PureJSONValue]
    ) throws(ContractDecodeError) -> SupersedeAckResponse {
        SupersedeAckResponse(
            requestId: try RequestId(try requireString(obj, key: "requestId")),
            token: try decodeToken(obj["token"], field: "token")
        )
    }

    static func decodeSetSiteFiltering(
        _ obj: [String: PureJSONValue]
    ) throws(ContractDecodeError) -> SetSiteFilteringRequest {
        try SetSiteFilteringRequest(
            requestId: try RequestId(try requireString(obj, key: "requestId")),
            siteId: try SiteId(wireRawValue: try requireString(obj, key: "siteId")),
            enabled: try requireBool(obj, key: "enabled"),
            expectedRevision: try requireInt64(obj, key: "expectedRevision")
        )
    }

    static func decodeSetFiltering(
        _ obj: [String: PureJSONValue]
    ) throws(ContractDecodeError) -> SetFilteringRequest {
        try SetFilteringRequest(
            requestId: try RequestId(try requireString(obj, key: "requestId")),
            enabled: try requireBool(obj, key: "enabled"),
            expectedRevision: try requireInt64(obj, key: "expectedRevision")
        )
    }

    static func decodeMarkSeen(
        _ obj: [String: PureJSONValue]
    ) throws(ContractDecodeError) -> MarkSeenRequest {
        try MarkSeenRequest(
            requestId: try RequestId(try requireString(obj, key: "requestId")),
            siteIds: try decodeSiteIds(obj["siteIds"], field: "siteIds")
        )
    }

    static func decodeMarkSeenAck(
        _ obj: [String: PureJSONValue]
    ) throws(ContractDecodeError) -> MarkSeenAckResponse {
        try MarkSeenAckResponse(
            requestId: try RequestId(try requireString(obj, key: "requestId")),
            markedSiteIds: try decodeSiteIds(obj["markedSiteIds"], field: "markedSiteIds")
        )
    }

    static func decodeGetPageState(
        _ obj: [String: PureJSONValue]
    ) throws(ContractDecodeError) -> GetPageStateMessage {
        GetPageStateMessage(
            requestId: try RequestId(try requireString(obj, key: "requestId")),
            siteId: try SiteId(wireRawValue: try requireString(obj, key: "siteId")),
            origin: try OriginString(try requireString(obj, key: "origin")),
            pageSessionId: try PageSessionId(try requireString(obj, key: "pageSessionId"))
        )
    }

    static func decodeActivated(
        _ obj: [String: PureJSONValue],
        limits: ResolvedContractLimits
    ) throws(ContractDecodeError) -> ActivatedMessage {
        ActivatedMessage(
            requestId: try RequestId(try requireString(obj, key: "requestId")),
            token: try decodeToken(obj["token"], field: "token"),
            effectiveRevision: try decodeRevision(obj["effectiveRevision"], field: "effectiveRevision"),
            waitSettings: try decodeWaitSettings(obj["waitSettings"], field: "waitSettings", limits: limits)
        )
    }

    static func decodeReportPluginHealth(
        _ obj: [String: PureJSONValue]
    ) throws(ContractDecodeError) -> ReportPluginHealthMessage {
        ReportPluginHealthMessage(
            requestId: try RequestId(try requireString(obj, key: "requestId")),
            siteId: try SiteId(wireRawValue: try requireString(obj, key: "siteId")),
            pageSessionId: try PageSessionId(try requireString(obj, key: "pageSessionId")),
            health: try decodePluginHealth(obj["health"], field: "health")
        )
    }

    static func decodeRevealItem(
        _ obj: [String: PureJSONValue]
    ) throws(ContractDecodeError) -> RevealItemMessage {
        RevealItemMessage(
            requestId: try RequestId(try requireString(obj, key: "requestId")),
            siteId: try SiteId(wireRawValue: try requireString(obj, key: "siteId")),
            itemId: try ItemId(try requireString(obj, key: "itemId")),
            origin: try OriginString(try requireString(obj, key: "origin")),
            pageSessionId: try PageSessionId(try requireString(obj, key: "pageSessionId"))
        )
    }

    static func decodeGetRevealedItems(
        _ obj: [String: PureJSONValue]
    ) throws(ContractDecodeError) -> GetRevealedItemsMessage {
        GetRevealedItemsMessage(
            requestId: try RequestId(try requireString(obj, key: "requestId")),
            siteId: try SiteId(wireRawValue: try requireString(obj, key: "siteId")),
            origin: try OriginString(try requireString(obj, key: "origin"))
        )
    }

    static func decodePreviewQuestionObject(
        _ value: PureJSONValue?,
        field: String,
        limits: ResolvedContractLimits
    ) throws(ContractDecodeError) -> PreviewQuestionDTO {
        let obj = try requireObject(value, field: field)
        try requireExactKeys(obj, allowed: ["hidingAnswerIndices", "promptQuestion", "threshold"])
        let pqObj = try requireObject(obj["promptQuestion"], field: "promptQuestion")
        try requireExactKeys(pqObj, allowed: ["answers", "question", "questionDigest", "questionId"])
        let rawAnswers = try requireArray(pqObj["answers"], field: "answers")
        var answers: [String] = []
        for elem in rawAnswers {
            guard case .string(let answerText) = elem else {
                throw ContractDecodeError(
                    code: .invalidType, field: "answers", detail: "Expected string answer.")
            }
            answers.append(answerText)
        }
        let promptQuestion = try PromptQuestion(
            questionId: try QuestionId(try requireString(pqObj, key: "questionId")),
            question: try requireString(pqObj, key: "question"),
            answers: answers,
            questionDigest: try SHA256Digest(
                try requireString(pqObj, key: "questionDigest"), field: "questionDigest"),
            limits: limits
        )
        let rawIndices = try requireArray(obj["hidingAnswerIndices"], field: "hidingAnswerIndices")
        var indices: [Int] = []
        for elem in rawIndices {
            guard case .int(let intVal) = elem, let idx = Int(exactly: intVal) else {
                throw ContractDecodeError(
                    code: .invalidType,
                    field: "hidingAnswerIndices",
                    detail: "hidingAnswerIndices elements must be integers."
                )
            }
            indices.append(idx)
        }
        let thresholdValue = try requireFiniteDouble(obj["threshold"], field: "threshold")
        return try PreviewQuestionDTO(
            promptQuestion: promptQuestion,
            hidingAnswerIndices: indices,
            threshold: try Threshold(thresholdValue)
        )
    }

    static func decodeModelTupleObject(
        _ value: PureJSONValue?,
        field: String
    ) throws(ContractDecodeError) -> ModelTuple {
        let obj = try requireObject(value, field: field)
        try requireExactKeys(
            obj,
            allowed: ["profile", "runtimeEnvelopeSha256", "tokenizerSha256", "tupleSha256"]
        )
        return ModelTuple(
            profile: try requireEnum(obj, key: "profile", as: ModelProfile.self),
            tupleSha256: try SHA256Digest(try requireString(obj, key: "tupleSha256"), field: "tupleSha256"),
            runtimeEnvelopeSha256: try SHA256Digest(
                try requireString(obj, key: "runtimeEnvelopeSha256"),
                field: "runtimeEnvelopeSha256"
            ),
            tokenizerSha256: try SHA256Digest(
                try requireString(obj, key: "tokenizerSha256"), field: "tokenizerSha256")
        )
    }

}
