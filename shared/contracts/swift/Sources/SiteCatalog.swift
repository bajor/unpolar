/// Scope-only bundled site catalog types generated from `@unpolar/sites` (`037`, `SITE-01`, `GEN-01`).
/// Carries declared scope only (zero activation state or default; `filter-settings` owns site choices).
public struct SiteCatalogMatch: Equatable, Hashable, Sendable {
    public let pattern: String
    public let registrableDomain: RegistrableDomain
    public let canonicalDomain: RegistrableDomain

    public init(
        pattern: String,
        registrableDomain: RegistrableDomain,
        canonicalDomain: RegistrableDomain
    ) throws(ContractDecodeError) {
        guard pattern.hasPrefix("https://") else {
            throw ContractDecodeError(
                code: .invalidIdentifier,
                field: "pattern",
                detail: "Site catalog match pattern must be a literal https:// pattern."
            )
        }
        let remainder = pattern.dropFirst("https://".count)
        guard let slashIndex = remainder.firstIndex(of: "/") else {
            throw ContractDecodeError(
                code: .invalidIdentifier,
                field: "pattern",
                detail: "Site catalog match pattern must include a host and path."
            )
        }
        let host = String(remainder[..<slashIndex])
        guard !host.contains("*"), (try? RegistrableDomain(host)) != nil else {
            throw ContractDecodeError(
                code: .invalidIdentifier,
                field: "pattern",
                detail: "Site catalog match pattern must use a literal lowercase host."
            )
        }
        let pathTail = remainder[remainder.index(after: slashIndex)...]
        guard !pathTail.unicodeScalars.contains(where: \.properties.isWhitespace) else {
            throw ContractDecodeError(
                code: .invalidIdentifier,
                field: "pattern",
                detail: "Site catalog match pattern path must not contain whitespace."
            )
        }
        if let starIndex = pathTail.firstIndex(of: "*") {
            let lastIndex = pathTail.index(before: pathTail.endIndex)
            guard starIndex == lastIndex else {
                throw ContractDecodeError(
                    code: .invalidIdentifier,
                    field: "pattern",
                    detail: "Site catalog match pattern allows '*' only as the final path character."
                )
            }
        }
        self.pattern = pattern
        self.registrableDomain = registrableDomain
        self.canonicalDomain = canonicalDomain
    }
}

/// One bundled site plugin's scope entry in `shared/contracts/sites/catalog.json` (`037-bdd` B4).
public struct SiteCatalogEntry: Equatable, Hashable, Sendable {
    public let siteId: SiteId
    public let name: String
    public let matches: [SiteCatalogMatch]
    public let reads: [String]

    public init(
        siteId: SiteId,
        name: String,
        matches: [SiteCatalogMatch],
        reads: [String]
    ) throws(ContractDecodeError) {
        let scalars = name.unicodeScalars
        guard
            let first = scalars.first,
            let last = scalars.last,
            !first.properties.isWhitespace,
            !last.properties.isWhitespace,
            scalars.count <= 60
        else {
            throw ContractDecodeError(
                code: .invalidIdentifier,
                field: "name",
                detail: "Site catalog name must be a trimmed 1...60 character string."
            )
        }
        guard !matches.isEmpty else {
            throw ContractDecodeError(
                code: .invalidIdentifier,
                field: "matches",
                detail: "Site catalog entry must declare at least one match pattern."
            )
        }
        guard !reads.isEmpty else {
            throw ContractDecodeError(
                code: .invalidIdentifier,
                field: "reads",
                detail: "Site catalog entry must declare at least one read description."
            )
        }
        for readItem in reads {
            let readScalars = readItem.unicodeScalars
            guard
                let first = readScalars.first,
                let last = readScalars.last,
                !first.properties.isWhitespace,
                !last.properties.isWhitespace,
                readScalars.count <= 64
            else {
                throw ContractDecodeError(
                    code: .invalidIdentifier,
                    field: "reads",
                    detail: "Each site catalog read description must be a trimmed 1...64 character string."
                )
            }
        }
        self.siteId = siteId
        self.name = name
        self.matches = matches
        self.reads = reads
    }
}

/// Immutable generated site catalog (`shared/contracts/sites/catalog.json`, `037`).
public struct SiteCatalog: Equatable, Hashable, Sendable {
    public static let currentSchemaVersion = 1

    public let schema = SiteCatalog.currentSchemaVersion
    public let sites: [SiteCatalogEntry]

    public init(sites: [SiteCatalogEntry]) throws(ContractDecodeError) {
        var seenIds: Set<SiteId> = []
        for entry in sites {
            guard seenIds.insert(entry.siteId).inserted else {
                throw ContractDecodeError(
                    code: .invalidIdentifier,
                    field: "siteId",
                    detail: "Duplicate siteId in site catalog."
                )
            }
        }
        self.sites = sites
    }

    public static let empty: SiteCatalog = {
        do {
            return try SiteCatalog(sites: [])
        } catch {
            preconditionFailure("Empty SiteCatalog construction must always succeed.")
        }
    }()
}

/// Pure strict RFC 8259 JSON decoder for `shared/contracts/sites/catalog.json` (`037`, `040`, `SITE-01`).
/// Rejects unknown fields, forbidden activation/default keys, and invalid domains/patterns.
public enum SiteCatalogCodec: Sendable {
    private static let rootKeys: Set<String> = ["schema", "sites"]
    private static let entryKeys: Set<String> = ["siteId", "name", "matches", "reads"]
    private static let matchKeys: Set<String> = ["pattern", "registrableDomain", "canonicalDomain"]

    public static func decode(utf8Bytes: [UInt8]) throws(ContractDecodeError) -> SiteCatalog {
        let parsed = try PureJSON.parse(utf8Bytes: utf8Bytes)
        let root = try ContractCodec.requireObject(parsed, field: "root")
        try ContractCodec.requireExactKeys(root, allowed: rootKeys)
        let schema = try ContractCodec.requireInt64(root, key: "schema")
        guard schema == Int64(SiteCatalog.currentSchemaVersion) else {
            throw ContractDecodeError(
                code: .unsupportedVersion,
                field: "schema",
                detail: "Site catalog schema must be \(SiteCatalog.currentSchemaVersion)."
            )
        }
        let rawSites = try ContractCodec.requireArray(root["sites"], field: "sites")
        return try SiteCatalog(sites: rawSites.map(decodeEntry))
    }

    private static func decodeEntry(_ raw: PureJSONValue) throws(ContractDecodeError) -> SiteCatalogEntry {
        let map = try ContractCodec.requireObject(raw, field: "sites")
        try ContractCodec.requireExactKeys(map, allowed: entryKeys)
        let rawMatches = try ContractCodec.requireArray(map["matches"], field: "matches")
        let rawReads = try ContractCodec.requireArray(map["reads"], field: "reads")
        let reads: [String] = try rawReads.map { readValue throws(ContractDecodeError) in
            guard case .string(let text) = readValue else {
                throw ContractDecodeError(
                    code: .invalidType,
                    field: "reads",
                    detail: "Site catalog read description must be a string."
                )
            }
            return text
        }
        return try SiteCatalogEntry(
            siteId: try SiteId(try ContractCodec.requireString(map, key: "siteId")),
            name: try ContractCodec.requireString(map, key: "name"),
            matches: try rawMatches.map(decodeMatch),
            reads: reads
        )
    }

    private static func decodeMatch(_ raw: PureJSONValue) throws(ContractDecodeError) -> SiteCatalogMatch {
        let map = try ContractCodec.requireObject(raw, field: "matches")
        try ContractCodec.requireExactKeys(map, allowed: matchKeys)
        return try SiteCatalogMatch(
            pattern: try ContractCodec.requireString(map, key: "pattern"),
            registrableDomain: try RegistrableDomain(
                try ContractCodec.requireString(map, key: "registrableDomain")),
            canonicalDomain: try RegistrableDomain(
                try ContractCodec.requireString(map, key: "canonicalDomain"))
        )
    }
}
