import SharedContracts

/// Pure strict RFC 8259 JSON codecs for all 4 `filter-settings` device-local stores (`PURE-01`, `030`, `058`).
public enum FilterSettingsRecordCodecs: Sendable {
    private static let userPreferencesKeys: Set<String> = [
        "schemaVersion",
        "preferencesRevision",
        "globalFilteringEnabled",
        "siteChoices",
    ]
    private static let siteChoiceKeys: Set<String> = ["siteId", "enabled"]
    private static let filterRevisionKeys: Set<String> = ["schemaVersion", "filterRevision", "filters"]
    private static let domainFilterKeys: Set<String> = ["filterId", "domain", "active", "questionIds"]
    private static let decisionSettingsV1RequiredKeys: Set<String> = [
        "schemaVersion",
        "decisionSettingsRevision",
        "timeoutMs",
        "windowItems",
        "cacheEntries",
    ]
    private static let decisionSettingsV1Keys: Set<String> = decisionSettingsV1RequiredKeys.union([
        "lookaheadItems"
    ])
    private static let decisionSettingsV2Keys: Set<String> = [
        "schemaVersion",
        "decisionSettingsRevision",
        "statsResetGeneration",
        "timeoutMs",
        "lateDecisionAction",
        "windowItems",
        "lookaheadItems",
        "maxVisibleItems",
        "classificationCapPerMinute",
        "cacheEntries",
    ]
    private static let deviceSiteStateKeys: Set<String> = [
        "schemaVersion",
        "deviceSiteStateRevision",
        "seenSiteIds",
    ]
    private static let importedSiteRevisionKeys: Set<String> = [
        "schemaVersion",
        "importedSiteRevision",
        "documents",
        "removedBundledSiteIds",
    ]
    private static let importedSiteEntryKeys: Set<String> = [
        "digest",
        "format",
        "name",
        "matches",
        "registrableDomains",
        "rawDocumentJson",
    ]

    public static func encode(_ record: UserPreferencesRecord) -> [UInt8] {
        let choices: [PureJSONValue] = record.siteChoices.map { entry in
            .object([
                "siteId": .string(entry.siteId.rawValue),
                "enabled": .bool(entry.enabled),
            ])
        }
        return PureJSON.encodeCanonicalUTF8(
            .object([
                "schemaVersion": .int(Int64(record.schemaVersion)),
                "preferencesRevision": .int(record.preferencesRevision),
                "globalFilteringEnabled": .bool(record.globalFilteringEnabled),
                "siteChoices": .array(choices),
            ])
        )
    }

    public static func decodeUserPreferences(
        _ bytes: [UInt8]
    ) throws(FilterSettingsStoreError) -> UserPreferencesRecord {
        let (map, schema) = try parseRootObject(bytes, expectedKeys: userPreferencesKeys)
        guard case .int(let revision)? = map["preferencesRevision"],
            case .bool(let globalEnabled)? = map["globalFilteringEnabled"],
            case .array(let rawChoices)? = map["siteChoices"]
        else {
            throw .corrupt
        }
        var entries: [SitePreferenceEntry] = []
        entries.reserveCapacity(rawChoices.count)
        for item in rawChoices {
            guard case .object(let obj) = item,
                Set(obj.keys) == siteChoiceKeys,
                case .string(let rawId)? = obj["siteId"],
                case .bool(let enabled)? = obj["enabled"]
            else {
                throw .corrupt
            }
            let siteId = try decodeStoredSiteId(rawId)
            entries.append(SitePreferenceEntry(siteId: siteId, enabled: enabled))
        }
        return try UserPreferencesRecord(
            schemaVersion: schema,
            preferencesRevision: revision,
            globalFilteringEnabled: globalEnabled,
            siteChoices: entries
        )
    }

    public static func encode(_ record: FilterRevisionRecord) -> [UInt8] {
        let filters: [PureJSONValue] = record.filters.map { item in
            .object([
                "filterId": .string(item.filterId.rawValue),
                "domain": .string(item.domain.rawValue),
                "active": .bool(item.active),
                "questionIds": .array(item.questionIds.map { .string($0.rawValue) }),
            ])
        }
        return PureJSON.encodeCanonicalUTF8(
            .object([
                "schemaVersion": .int(Int64(record.schemaVersion)),
                "filterRevision": .int(record.filterRevision),
                "filters": .array(filters),
            ])
        )
    }

    public static func decodeFilterRevision(
        _ bytes: [UInt8]
    ) throws(FilterSettingsStoreError) -> FilterRevisionRecord {
        let (map, schema) = try parseRootObject(bytes, expectedKeys: filterRevisionKeys)
        guard case .int(let revision)? = map["filterRevision"],
            case .array(let rawFilters)? = map["filters"]
        else {
            throw .corrupt
        }
        var filters: [StoredDomainFilter] = []
        filters.reserveCapacity(rawFilters.count)
        for item in rawFilters {
            filters.append(try decodeDomainFilter(item))
        }
        return try FilterRevisionRecord(schemaVersion: schema, filterRevision: revision, filters: filters)
    }
}

extension FilterSettingsRecordCodecs {
    public static func encode(_ record: DecisionSettingsRecord) -> [UInt8] {
        PureJSON.encodeCanonicalUTF8(
            .object([
                "schemaVersion": .int(Int64(record.schemaVersion)),
                "decisionSettingsRevision": .int(record.decisionSettingsRevision),
                "statsResetGeneration": .int(record.statsResetGeneration),
                "timeoutMs": .int(Int64(record.waitSettings.timeoutMs)),
                "lateDecisionAction": .string(record.waitSettings.lateDecisionAction.rawValue),
                "windowItems": .int(Int64(record.waitSettings.windowItems)),
                "lookaheadItems": .int(Int64(record.waitSettings.lookaheadItems)),
                "maxVisibleItems": .int(Int64(record.waitSettings.maxVisibleItems)),
                "classificationCapPerMinute": .int(Int64(record.waitSettings.classificationCapPerMinute)),
                "cacheEntries": .int(Int64(record.waitSettings.cacheEntries)),
            ])
        )
    }

    public static func decodeDecisionSettings(
        _ bytes: [UInt8]
    ) throws(FilterSettingsStoreError) -> DecisionSettingsRecord {
        let (map, schema) = try parseRootObjectWithSchema(bytes)
        if schema == FilterSettingsStoreSchema.decisionSettingsV1SchemaVersion {
            return try decodeDecisionSettingsV1(map)
        }
        if schema == FilterSettingsStoreSchema.decisionSettingsSchemaVersion {
            return try decodeDecisionSettingsV2(map)
        }
        throw .unsupportedSchemaVersion(schema)
    }

    private static func decodeDecisionSettingsV1(
        _ map: [String: PureJSONValue]
    ) throws(FilterSettingsStoreError) -> DecisionSettingsRecord {
        let keys = Set(map.keys)
        guard decisionSettingsV1RequiredKeys.isSubset(of: keys),
            keys.isSubset(of: decisionSettingsV1Keys),
            case .int(let revision)? = map["decisionSettingsRevision"],
            case .int(let rawTimeout)? = map["timeoutMs"],
            case .int(let rawWindow)? = map["windowItems"],
            case .int(let rawCache)? = map["cacheEntries"],
            let timeout = Int(exactly: rawTimeout),
            let window = Int(exactly: rawWindow),
            let cache = Int(exactly: rawCache)
        else {
            throw .corrupt
        }
        // Enforce original v1 (task 040) bounds before migrating to v2 so corrupt v1 records
        // fail closed rather than silently decoding with statsResetGeneration = 0.
        guard timeout >= 3_000, timeout <= 30_000, (timeout - 3_000) % 1_000 == 0,
            window >= 1, window <= 10,
            cache >= 100, cache <= 10_000
        else {
            throw .corrupt
        }
        let defaults = DecisionWaitBounds.r1Default
        let v1LookaheadOrDefault = try parseV1Lookahead(
            map["lookaheadItems"], defaultValue: defaults.lookaheadItemsDefault
        )
        let clampedLookahead = min(min(v1LookaheadOrDefault, defaults.lookaheadItemsMax), window)
        let dto: DecisionWaitSettingsDTO
        do {
            dto = try DecisionWaitSettingsDTO(
                timeoutMs: timeout,
                lateDecisionAction: defaults.lateDecisionActionDefault,
                windowItems: window,
                lookaheadItems: clampedLookahead,
                maxVisibleItems: defaults.maxVisibleItemsDefault,
                classificationCapPerMinute: defaults.classificationCapPerMinuteDefault,
                cacheEntries: cache
            )
        } catch {
            throw .corrupt
        }
        return try DecisionSettingsRecord(
            schemaVersion: FilterSettingsStoreSchema.decisionSettingsSchemaVersion,
            decisionSettingsRevision: revision,
            statsResetGeneration: 0,
            waitSettings: dto
        )
    }

    private static func parseV1Lookahead(
        _ rawValue: PureJSONValue?,
        defaultValue: Int
    ) throws(FilterSettingsStoreError) -> Int {
        guard let rawValue else { return defaultValue }
        guard case .int(let raw) = rawValue,
            let parsed = Int(exactly: raw),
            parsed >= 0, parsed <= 10
        else {
            throw .corrupt
        }
        return parsed
    }

    private static func decodeDecisionSettingsV2(
        _ map: [String: PureJSONValue]
    ) throws(FilterSettingsStoreError) -> DecisionSettingsRecord {
        guard Set(map.keys) == decisionSettingsV2Keys,
            case .int(let revision)? = map["decisionSettingsRevision"],
            case .int(let statsResetGen)? = map["statsResetGeneration"],
            case .int(let rawTimeout)? = map["timeoutMs"],
            case .string(let rawAction)? = map["lateDecisionAction"],
            case .int(let rawWindow)? = map["windowItems"],
            case .int(let rawLookahead)? = map["lookaheadItems"],
            case .int(let rawMaxVisible)? = map["maxVisibleItems"],
            case .int(let rawCap)? = map["classificationCapPerMinute"],
            case .int(let rawCache)? = map["cacheEntries"],
            let timeout = Int(exactly: rawTimeout),
            let lateAction = LateDecisionAction(rawValue: rawAction),
            let window = Int(exactly: rawWindow),
            let lookahead = Int(exactly: rawLookahead),
            let maxVisible = Int(exactly: rawMaxVisible),
            let cap = Int(exactly: rawCap),
            let cache = Int(exactly: rawCache)
        else {
            throw .corrupt
        }
        let dto: DecisionWaitSettingsDTO
        do {
            dto = try DecisionWaitSettingsDTO(
                timeoutMs: timeout,
                lateDecisionAction: lateAction,
                windowItems: window,
                lookaheadItems: lookahead,
                maxVisibleItems: maxVisible,
                classificationCapPerMinute: cap,
                cacheEntries: cache
            )
        } catch {
            throw .corrupt
        }
        return try DecisionSettingsRecord(
            schemaVersion: FilterSettingsStoreSchema.decisionSettingsSchemaVersion,
            decisionSettingsRevision: revision,
            statsResetGeneration: statsResetGen,
            waitSettings: dto
        )
    }

    public static func encode(_ record: DeviceSiteStateRecord) -> [UInt8] {
        PureJSON.encodeCanonicalUTF8(
            .object([
                "schemaVersion": .int(Int64(record.schemaVersion)),
                "deviceSiteStateRevision": .int(record.deviceSiteStateRevision),
                "seenSiteIds": .array(record.seenSiteIds.map { .string($0.rawValue) }),
            ])
        )
    }

    public static func decodeDeviceSiteState(
        _ bytes: [UInt8]
    ) throws(FilterSettingsStoreError) -> DeviceSiteStateRecord {
        let (map, schema) = try parseRootObject(bytes, expectedKeys: deviceSiteStateKeys)
        guard case .int(let revision)? = map["deviceSiteStateRevision"],
            case .array(let rawIds)? = map["seenSiteIds"]
        else {
            throw .corrupt
        }
        var ids: [SiteId] = []
        ids.reserveCapacity(rawIds.count)
        for item in rawIds {
            guard case .string(let raw) = item else {
                throw .corrupt
            }
            ids.append(try decodeStoredSiteId(raw))
        }
        return try DeviceSiteStateRecord(
            schemaVersion: schema,
            deviceSiteStateRevision: revision,
            seenSiteIds: ids
        )
    }
}

extension FilterSettingsRecordCodecs {
    public static func encode(_ record: ImportedSiteRevisionRecord) -> [UInt8] {
        let encodedDocs: [PureJSONValue] = record.documents.map { doc in
            .object([
                "digest": .string(doc.digest.rawValue),
                "format": .int(Int64(doc.format)),
                "name": .string(doc.name),
                "matches": .array(doc.matches.map { .string($0) }),
                "registrableDomains": .array(doc.registrableDomains.map { .string($0.rawValue) }),
                "rawDocumentJson": .string(doc.rawDocumentJson),
            ])
        }
        return PureJSON.encodeCanonicalUTF8(
            .object([
                "schemaVersion": .int(Int64(record.schemaVersion)),
                "importedSiteRevision": .int(record.importedSiteRevision),
                "documents": .array(encodedDocs),
                "removedBundledSiteIds": .array(record.removedBundledSiteIds.map { .string($0.rawValue) }),
            ])
        )
    }

    public static func decodeImportedSiteRevision(
        _ bytes: [UInt8],
        psl: PublicSuffixList? = nil,
        nfcNormalize: (@Sendable (String) -> String)? = nil
    ) throws(FilterSettingsStoreError) -> ImportedSiteRevisionRecord {
        let (map, schema) = try parseRootObject(bytes, expectedKeys: importedSiteRevisionKeys)
        guard case .int(let revision)? = map["importedSiteRevision"],
            case .array(let rawDocs)? = map["documents"],
            case .array(let rawRemoved)? = map["removedBundledSiteIds"]
        else {
            throw .corrupt
        }
        var docs: [ImportedSiteRecord] = []
        docs.reserveCapacity(rawDocs.count)
        for item in rawDocs {
            docs.append(try decodeImportedSiteRecord(item, psl: psl, nfcNormalize: nfcNormalize))
        }
        var removedIds: [SiteId] = []
        removedIds.reserveCapacity(rawRemoved.count)
        for item in rawRemoved {
            guard case .string(let raw) = item else { throw .corrupt }
            let siteId = try decodeStoredSiteId(raw)
            guard !siteId.isImported else { throw .corrupt }
            removedIds.append(siteId)
        }
        return try ImportedSiteRevisionRecord(
            schemaVersion: schema,
            importedSiteRevision: revision,
            documents: docs,
            removedBundledSiteIds: removedIds
        )
    }

    private static func decodeImportedSiteRecord(
        _ raw: PureJSONValue,
        psl: PublicSuffixList?,
        nfcNormalize: (@Sendable (String) -> String)?
    ) throws(FilterSettingsStoreError) -> ImportedSiteRecord {
        guard case .object(let obj) = raw,
            Set(obj.keys) == importedSiteEntryKeys,
            case .string(let digestRaw)? = obj["digest"],
            case .int(let rawFormat)? = obj["format"],
            let format = Int(exactly: rawFormat),
            case .string(let name)? = obj["name"],
            case .array(let rawMatches)? = obj["matches"],
            case .array(let rawDomains)? = obj["registrableDomains"],
            case .string(let rawDocJson)? = obj["rawDocumentJson"]
        else {
            throw .corrupt
        }
        let digest: SHA256Digest
        do {
            digest = try SHA256Digest(digestRaw, field: "digest")
        } catch {
            throw .corrupt
        }
        let actualDigest = PureSHA256.digest(Array(rawDocJson.utf8))
        guard actualDigest == digest else { throw .corrupt }

        if format == SiteDocument.supportedFormatVersion, let psl {
            guard
                let validated = try? SiteDocumentValidator.validate(
                    utf8Bytes: Array(rawDocJson.utf8), psl: psl, nfcNormalize: nfcNormalize),
                validated.digest == digest
            else {
                throw .corrupt
            }
            return ImportedSiteRecord(imported: validated)
        }

        var matches: [String] = []
        for elem in rawMatches {
            guard case .string(let pat) = elem, pat.hasPrefix("https://") else { throw .corrupt }
            matches.append(pat)
        }
        var domains: [RegistrableDomain] = []
        for elem in rawDomains {
            guard case .string(let rawDomain) = elem, let parsed = try? RegistrableDomain(rawDomain) else {
                throw .corrupt
            }
            domains.append(parsed)
        }
        return try ImportedSiteRecord(
            digest: digest,
            format: format,
            name: name,
            matches: matches,
            registrableDomains: domains,
            rawDocumentJson: rawDocJson
        )
    }

    private static func decodeStoredSiteId(_ raw: String) throws(FilterSettingsStoreError) -> SiteId {
        if raw.hasPrefix(SiteId.importedPrefix) {
            let hex = String(raw.dropFirst(SiteId.importedPrefix.count))
            guard let digest = try? SHA256Digest(hex, field: "siteId") else { throw .corrupt }
            return SiteId(importedDigest: digest)
        }
        do {
            return try SiteId(raw)
        } catch {
            throw .corrupt
        }
    }

    private static func decodeDomainFilter(
        _ raw: PureJSONValue
    ) throws(FilterSettingsStoreError) -> StoredDomainFilter {
        guard case .object(let obj) = raw,
            Set(obj.keys) == domainFilterKeys,
            case .string(let rawFilterId)? = obj["filterId"],
            case .string(let rawDomain)? = obj["domain"],
            case .bool(let active)? = obj["active"],
            case .array(let rawQuestionIds)? = obj["questionIds"]
        else {
            throw .corrupt
        }
        let filterId: FilterId
        let domain: RegistrableDomain
        var questionIds: [QuestionId] = []
        do {
            filterId = try FilterId(rawFilterId)
            domain = try RegistrableDomain(rawDomain)
            for item in rawQuestionIds {
                guard case .string(let qidRaw) = item else {
                    throw FilterSettingsStoreError.corrupt
                }
                questionIds.append(try QuestionId(qidRaw))
            }
        } catch let err as FilterSettingsStoreError {
            throw err
        } catch {
            throw .corrupt
        }
        return try StoredDomainFilter(
            filterId: filterId,
            domain: domain,
            active: active,
            questionIds: questionIds
        )
    }

    private static func parseRootObjectWithSchema(
        _ bytes: [UInt8]
    ) throws(FilterSettingsStoreError) -> ([String: PureJSONValue], Int) {
        let parsed: PureJSONValue
        do {
            parsed = try PureJSON.parse(utf8Bytes: bytes)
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
        return (map, schema)
    }

    private static func parseRootObject(
        _ bytes: [UInt8],
        expectedKeys: Set<String>
    ) throws(FilterSettingsStoreError) -> ([String: PureJSONValue], Int) {
        let (map, schema) = try parseRootObjectWithSchema(bytes)
        guard schema == FilterSettingsStoreSchema.currentVersion else {
            throw .unsupportedSchemaVersion(schema)
        }
        guard Set(map.keys) == expectedKeys else {
            throw .corrupt
        }
        return (map, schema)
    }
}
