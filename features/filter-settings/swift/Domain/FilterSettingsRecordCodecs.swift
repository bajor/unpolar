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
    private static let decisionSettingsKeys: Set<String> = [
        "schemaVersion",
        "decisionSettingsRevision",
        "timeoutMs",
        "windowItems",
        "lookaheadItems",
        "cacheEntries",
    ]
    private static let deviceSiteStateKeys: Set<String> = [
        "schemaVersion",
        "deviceSiteStateRevision",
        "seenSiteIds",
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
            let siteId: SiteId
            do {
                siteId = try SiteId(rawId)
            } catch {
                throw .corrupt
            }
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

    public static func encode(_ record: DecisionSettingsRecord) -> [UInt8] {
        PureJSON.encodeCanonicalUTF8(
            .object([
                "schemaVersion": .int(Int64(record.schemaVersion)),
                "decisionSettingsRevision": .int(record.decisionSettingsRevision),
                "timeoutMs": .int(Int64(record.waitSettings.timeoutMs)),
                "windowItems": .int(Int64(record.waitSettings.windowItems)),
                "lookaheadItems": .int(Int64(record.waitSettings.lookaheadItems)),
                "cacheEntries": .int(Int64(record.waitSettings.cacheEntries)),
            ])
        )
    }

    public static func decodeDecisionSettings(
        _ bytes: [UInt8]
    ) throws(FilterSettingsStoreError) -> DecisionSettingsRecord {
        let (map, schema) = try parseRootObject(bytes, expectedKeys: decisionSettingsKeys)
        guard case .int(let revision)? = map["decisionSettingsRevision"],
            case .int(let rawTimeout)? = map["timeoutMs"],
            case .int(let rawWindow)? = map["windowItems"],
            case .int(let rawLookahead)? = map["lookaheadItems"],
            case .int(let rawCache)? = map["cacheEntries"],
            let timeout = Int(exactly: rawTimeout),
            let window = Int(exactly: rawWindow),
            let lookahead = Int(exactly: rawLookahead),
            let cache = Int(exactly: rawCache)
        else {
            throw .corrupt
        }
        let dto: DecisionWaitSettingsDTO
        do {
            dto = try DecisionWaitSettingsDTO(
                timeoutMs: timeout,
                windowItems: window,
                lookaheadItems: lookahead,
                cacheEntries: cache
            )
        } catch {
            throw .corrupt
        }
        return try DecisionSettingsRecord(
            schemaVersion: schema,
            decisionSettingsRevision: revision,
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
            do {
                ids.append(try SiteId(raw))
            } catch {
                throw .corrupt
            }
        }
        return try DeviceSiteStateRecord(
            schemaVersion: schema,
            deviceSiteStateRevision: revision,
            seenSiteIds: ids
        )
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

    private static func parseRootObject(
        _ bytes: [UInt8],
        expectedKeys: Set<String>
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
        guard schema == FilterSettingsStoreSchema.currentVersion else {
            throw .unsupportedSchemaVersion(schema)
        }
        guard Set(map.keys) == expectedKeys else {
            throw .corrupt
        }
        return (map, schema)
    }
}
