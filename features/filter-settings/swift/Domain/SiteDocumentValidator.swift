import SharedContracts

/// Exact `SITE-02` limit identifiers matching `@unpolar/sites-contract/site-document` 1:1 (`080a`, `080a-bdd` B1–B2).
public enum SiteDocumentLimitId: String, Equatable, Hashable, Sendable, CaseIterable {
    case documentMaxUtf8Bytes = "document.max_utf8_bytes"
    case documentValidUtf8 = "document.valid_utf8"
    case documentValidJson = "document.valid_json"
    case documentRootObject = "document.root_object"
    case documentDuplicateKey = "document.duplicate_key"
    case documentUnknownKey = "document.unknown_key"
    case documentRequiredField = "document.required_field"
    case formatTypeInteger = "format.type_integer"
    case formatExactValue = "format.exact_value"
    case nameTypeString = "name.type_string"
    case nameForbiddenChars = "name.forbidden_chars"
    case nameMinLength = "name.min_length"
    case nameMaxLength = "name.max_length"
    case nameSpacing = "name.spacing"
    case nameAllowedChars = "name.allowed_chars"
    case matchesTypeArray = "matches.type_array"
    case matchesMinItems = "matches.min_items"
    case matchesMaxItems = "matches.max_items"
    case matchesItemTypeString = "matches.item_type_string"
    case matchesSchemeHttps = "matches.scheme_https"
    case matchesPathRequired = "matches.path_required"
    case matchesNoCredentials = "matches.no_credentials"
    case matchesNoPort = "matches.no_port"
    case matchesNoIpLiteral = "matches.no_ip_literal"
    case matchesNoWildcardHost = "matches.no_wildcard_host"
    case matchesHostLowercase = "matches.host_lowercase"
    case matchesHostMinLength = "matches.host_min_length"
    case matchesHostMaxLength = "matches.host_max_length"
    case matchesHostDotRequired = "matches.host_dot_required"
    case matchesHostSyntax = "matches.host_syntax"
    case matchesRegistrableDomain = "matches.registrable_domain"
    case matchesPathSyntax = "matches.path_syntax"
    case matchesPathWildcardFinalOnly = "matches.path_wildcard_final_only"
    case matchesDomainCollision = "matches.domain_collision"
    case itemsTypeArray = "items.type_array"
    case itemsMinItems = "items.min_items"
    case itemsMaxItems = "items.max_items"
    case itemsItemTypeObject = "items.item_type_object"
    case itemsContainerTypeString = "items.container_type_string"
    case itemsTextTypeArray = "items.text_type_array"
    case itemsTextMinItems = "items.text_min_items"
    case itemsTextMaxItems = "items.text_max_items"
    case itemsTextItemTypeString = "items.text_item_type_string"
    case selectorMinLength = "selector.min_length"
    case selectorMaxLength = "selector.max_length"
    case selectorNoUniversal = "selector.no_universal"
    case selectorNoPseudo = "selector.no_pseudo"
    case selectorCombinatorSyntax = "selector.combinator_syntax"
    case selectorMaxCombinators = "selector.max_combinators"
    case selectorMaxQualifiers = "selector.max_qualifiers"
    case selectorTypeSyntax = "selector.type_syntax"
    case selectorNameSyntax = "selector.name_syntax"
    case selectorAttributeSyntax = "selector.attribute_syntax"
    case selectorAttrnameSyntax = "selector.attrname_syntax"
    case selectorQuotedSyntax = "selector.quoted_syntax"
}

/// Structured, privacy-safe refusal error naming the exact failing field and limit (`SITE-02`, `080a`).
public struct SiteDocumentValidationError: Error, Equatable, Hashable, Sendable {
    public let field: String
    public let limit: SiteDocumentLimitId
    public let message: String
    public let collidingDomain: RegistrableDomain?
    public let collidingSiteName: String?

    public init(
        field: String,
        limit: SiteDocumentLimitId,
        message: String,
        collidingDomain: RegistrableDomain? = nil,
        collidingSiteName: String? = nil
    ) {
        self.field = field
        self.limit = limit
        self.message = message
        self.collidingDomain = collidingDomain
        self.collidingSiteName = collidingSiteName
    }
}

/// Validated `items` rule from a `format: 1` declarative site document (`080a`).
public struct SiteDocumentItemRule: Equatable, Hashable, Sendable {
    public let container: String
    public let text: [String]
}

/// Validated `format: 1` declarative site document (`080a`, section 6).
/// Contains no address, script, file, store, or budget fields.
public struct SiteDocument: Equatable, Hashable, Sendable {
    public static let supportedFormatVersion = 1
    public static let maxUtf8Bytes = 8192
    public static let nameMinChars = 1
    public static let nameMaxChars = 60
    public static let matchesMinItems = 1
    public static let matchesMaxItems = 4
    public static let hostMinChars = 4
    public static let hostMaxChars = 253
    public static let itemsMinRules = 1
    public static let itemsMaxRules = 8
    public static let itemTextMinSelectors = 1
    public static let itemTextMaxSelectors = 4

    public let format: Int
    public let name: String
    public let matches: [String]
    public let registrableDomains: [RegistrableDomain]
    public let items: [SiteDocumentItemRule]
}

/// Imported-site identity token constructible ONLY through validated `SiteDocument` construction
/// inside `FilterSettingsDomain` (`080a-bdd` A2, Pragmatic Type-Level Design).
public struct ImportedSiteId: Equatable, Hashable, Comparable, Sendable {
    public let digest: SHA256Digest
    public let siteId: SiteId

    internal init(digest: SHA256Digest) {
        self.digest = digest
        self.siteId = SiteId(importedDigest: digest)
    }

    public static func < (lhs: ImportedSiteId, rhs: ImportedSiteId) -> Bool {
        lhs.siteId < rhs.siteId
    }
}

/// Validated imported site ready for preview and explicit confirmation (`080a`, `081`).
public struct ImportedSite: Equatable, Hashable, Sendable {
    public let id: ImportedSiteId
    public let document: SiteDocument
    public let rawDocumentJson: String

    public var digest: SHA256Digest { id.digest }
    public var siteId: SiteId { id.siteId }
    public var digestPrefix: String { String(id.digest.rawValue.prefix(8)) }

    internal init(id: ImportedSiteId, document: SiteDocument, rawDocumentJson: String) {
        self.id = id
        self.document = document
        self.rawDocumentJson = rawDocumentJson
    }
}

/// Pure `format: 1` site-document validator and 1-adapter-per-domain collision guard (`PURE-01`, `SITE-02`, `080a`).
public enum SiteDocumentValidator: Sendable {
    private static let rootRequiredKeys: [String] = ["format", "name", "matches", "items"]
    private static let rootAllowedKeys: Set<String> = Set(rootRequiredKeys)
    private static let itemRequiredKeys: [String] = ["container", "text"]
    private static let itemAllowedKeys: Set<String> = Set(itemRequiredKeys)
    private static let allowedNamePunctuation: Set<UInt32> = Set(
        " .,:;!?()&'+/-".unicodeScalars.map(\.value)
    )

    /// Validates raw UTF-8 bytes of a `format: 1` site document strictly without domain-collision checks.
    /// Used directly by conformance fixtures (`080a-bdd` B1) and as the first stage of `validateForImport`.
    public static func validate(
        utf8Bytes: [UInt8],
        psl: PublicSuffixList,
        nfcNormalize: ((String) -> String)? = nil
    ) throws(SiteDocumentValidationError) -> ImportedSite {
        guard utf8Bytes.count <= SiteDocument.maxUtf8Bytes else {
            throw SiteDocumentValidationError(
                field: "$",
                limit: .documentMaxUtf8Bytes,
                message:
                    "Document size \(utf8Bytes.count) UTF-8 bytes exceeds \(SiteDocument.maxUtf8Bytes) bytes"
            )
        }
        guard let decodedText = String(validating: utf8Bytes, as: UTF8.self) else {
            throw SiteDocumentValidationError(
                field: "$",
                limit: .documentValidUtf8,
                message: "Document bytes are not valid UTF-8"
            )
        }
        let parsed: SiteDocumentJSONValue
        do {
            parsed = try SiteDocumentJSONParser.parse(decodedText)
        } catch let jsonError {
            switch jsonError {
            case .duplicateKey(let field, let message):
                throw SiteDocumentValidationError(
                    field: field, limit: .documentDuplicateKey, message: message)
            case .syntax(let message):
                throw SiteDocumentValidationError(field: "$", limit: .documentValidJson, message: message)
            }
        }

        let document = try validateRoot(parsed, psl: psl, nfcNormalize: nfcNormalize)
        let digest = PureSHA256.digest(utf8Bytes)
        return ImportedSite(
            id: ImportedSiteId(digest: digest), document: document, rawDocumentJson: decodedText)
    }

    /// Validates pasted text and checks 1-adapter-per-`RegistrableDomain` against all `effectivelyActive`
    /// adapters (non-removed, non-suppressed bundled catalog plugins + saved imported documents; `ADR-0098`, B2).
    /// Re-pasting identical bytes of an already-saved imported document is admitted as idempotent (`B4`).
    public static func validateForImport(
        utf8Bytes: [UInt8],
        psl: PublicSuffixList,
        catalog: SiteCatalog,
        importedSites: ImportedSiteRevisionRecord?,
        nfcNormalize: ((String) -> String)? = nil
    ) throws(SiteDocumentValidationError) -> ImportedSite {
        let imported = try validate(utf8Bytes: utf8Bytes, psl: psl, nfcNormalize: nfcNormalize)
        if let existing = importedSites?.documents.first(where: { $0.digest == imported.digest }) {
            if existing.rawDocumentJson == imported.rawDocumentJson {
                return imported
            }
        }
        try checkDomainCollisions(
            for: imported,
            catalog: catalog,
            importedSites: importedSites
        )
        return imported
    }

    private static func checkDomainCollisions(
        for candidate: ImportedSite,
        catalog: SiteCatalog,
        importedSites: ImportedSiteRevisionRecord?
    ) throws(SiteDocumentValidationError) {
        let activeOwners = ImportedSiteRevisionRecord.activeDomainOwners(
            catalog: catalog,
            importedSites: importedSites
        )
        for (idx, pattern) in candidate.document.matches.enumerated() {
            let host = extractHost(fromHttpsPattern: pattern)
            for domain in candidate.document.registrableDomains
            where host == domain.rawValue || host.hasSuffix(".\(domain.rawValue)") {
                if let owner = activeOwners[domain] {
                    let msg =
                        "Domain '\(domain.rawValue)' is already covered by '\(owner.siteName)'. "
                        + "Remove '\(owner.siteName)' first before importing a replacement."
                    throw SiteDocumentValidationError(
                        field: "matches[\(idx)]",
                        limit: .matchesDomainCollision,
                        message: msg,
                        collidingDomain: domain,
                        collidingSiteName: owner.siteName
                    )
                }
            }
        }
    }

    private static func extractHost(fromHttpsPattern pattern: String) -> String {
        let rest = pattern.dropFirst("https://".count)
        guard let slash = rest.firstIndex(of: "/") else { return String(rest) }
        return String(rest[..<slash])
    }

    private static func validateRoot(
        _ value: SiteDocumentJSONValue,
        psl: PublicSuffixList,
        nfcNormalize: ((String) -> String)?
    ) throws(SiteDocumentValidationError) -> SiteDocument {
        guard case .object(let root) = value else {
            throw SiteDocumentValidationError(
                field: "$", limit: .documentRootObject, message: "Site document root must be a JSON object")
        }
        for key in root.keys where !rootAllowedKeys.contains(key) {
            throw SiteDocumentValidationError(
                field: key, limit: .documentUnknownKey, message: "Unknown field '\(key)'")
        }
        for reqKey in rootRequiredKeys where root.entries[reqKey] == nil {
            throw SiteDocumentValidationError(
                field: reqKey, limit: .documentRequiredField, message: "Missing required field '\(reqKey)'")
        }
        let format = try validateFormat(root.entries["format"]!)
        let name = try validateName(root.entries["name"]!, nfcNormalize: nfcNormalize)
        let (patterns, domains) = try validateMatches(root.entries["matches"]!, psl: psl)
        let items = try validateItems(root.entries["items"]!)
        return SiteDocument(
            format: format,
            name: name,
            matches: patterns,
            registrableDomains: domains,
            items: items
        )
    }

    private static func validateFormat(
        _ value: SiteDocumentJSONValue
    ) throws(SiteDocumentValidationError) -> Int {
        guard case .number(let intVal?, true) = value, let formatInt = Int(exactly: intVal) else {
            throw SiteDocumentValidationError(
                field: "format", limit: .formatTypeInteger, message: "Field 'format' must be a JSON integer")
        }
        guard formatInt == SiteDocument.supportedFormatVersion else {
            throw SiteDocumentValidationError(
                field: "format",
                limit: .formatExactValue,
                message:
                    "Unsupported format version \(formatInt) (expected \(SiteDocument.supportedFormatVersion))"
            )
        }
        return formatInt
    }

    private static func validateName(
        _ value: SiteDocumentJSONValue,
        nfcNormalize: ((String) -> String)?
    ) throws(SiteDocumentValidationError) -> String {
        guard case .string(let rawStr) = value else {
            throw SiteDocumentValidationError(
                field: "name", limit: .nameTypeString, message: "Field 'name' must be a JSON string")
        }
        if rawStr.hasLoneSurrogate || rawStr.text.unicodeScalars.contains(where: isForbiddenNameScalar) {
            throw SiteDocumentValidationError(
                field: "name",
                limit: .nameForbiddenChars,
                message: "Field 'name' must not contain control, formatting, or bidirectional characters"
            )
        }
        let normalized = nfcNormalize?(rawStr.text) ?? pureNormalizeNameNFC(rawStr.text)
        let scalarCount = normalized.unicodeScalars.count
        guard scalarCount >= SiteDocument.nameMinChars else {
            throw SiteDocumentValidationError(
                field: "name", limit: .nameMinLength, message: "Field 'name' must have at least 1 character")
        }
        guard scalarCount <= SiteDocument.nameMaxChars else {
            throw SiteDocumentValidationError(
                field: "name",
                limit: .nameMaxLength,
                message: "Field 'name' length \(scalarCount) exceeds \(SiteDocument.nameMaxChars) characters"
            )
        }
        if normalized.hasPrefix(" ") || normalized.hasSuffix(" ") || normalized.contains("  ") {
            throw SiteDocumentValidationError(
                field: "name",
                limit: .nameSpacing,
                message: "Field 'name' must not have leading, trailing, or repeated spaces"
            )
        }
        for scalar in normalized.unicodeScalars where !isAllowedNameScalar(scalar) {
            throw SiteDocumentValidationError(
                field: "name",
                limit: .nameAllowedChars,
                message:
                    "Field 'name' contains a character outside letters, digits, spaces, and .,:;!?()&'+/-"
            )
        }
        return normalized
    }
}

extension SiteDocumentValidator {
    private static let commonCompositionPairs: [UInt64: Unicode.Scalar] = [
        (0x61 << 32) | 0x0328: "\u{0105}",
        (0x41 << 32) | 0x0328: "\u{0104}",
        (0x63 << 32) | 0x0301: "\u{0107}",
        (0x43 << 32) | 0x0301: "\u{0106}",
        (0x65 << 32) | 0x0328: "\u{0119}",
        (0x45 << 32) | 0x0328: "\u{0118}",
        (0x65 << 32) | 0x0301: "\u{00e9}",
        (0x45 << 32) | 0x0301: "\u{00c9}",
        (0x6e << 32) | 0x0301: "\u{0144}",
        (0x4e << 32) | 0x0301: "\u{0143}",
        (0x6f << 32) | 0x0301: "\u{00f3}",
        (0x4f << 32) | 0x0301: "\u{00d3}",
        (0x73 << 32) | 0x0301: "\u{015b}",
        (0x53 << 32) | 0x0301: "\u{015a}",
        (0x7a << 32) | 0x0301: "\u{017a}",
        (0x5a << 32) | 0x0301: "\u{0179}",
        (0x7a << 32) | 0x0307: "\u{017c}",
        (0x5a << 32) | 0x0307: "\u{017b}",
        (0x61 << 32) | 0x0301: "\u{00e1}",
        (0x61 << 32) | 0x0308: "\u{00e4}",
        (0x6f << 32) | 0x0308: "\u{00f6}",
        (0x75 << 32) | 0x0308: "\u{00fc}",
    ]

    private static func isForbiddenNameScalar(_ scalar: Unicode.Scalar) -> Bool {
        switch scalar.properties.generalCategory {
        case .control, .format, .lineSeparator, .paragraphSeparator, .surrogate, .privateUse, .unassigned:
            return true
        default:
            return false
        }
    }

    private static func isAllowedNameScalar(_ scalar: Unicode.Scalar) -> Bool {
        if allowedNamePunctuation.contains(scalar.value) { return true }
        switch scalar.properties.generalCategory {
        case .uppercaseLetter, .lowercaseLetter, .titlecaseLetter, .modifierLetter, .otherLetter,
            .decimalNumber:
            return true
        default:
            return false
        }
    }

    /// Minimal pure-Swift NFC composition for common Latin/Polish combining pairs when no normalizer is injected.
    private static func pureNormalizeNameNFC(_ text: String) -> String {
        let scalars = Array(text.unicodeScalars)
        var out = String.UnicodeScalarView()
        var idx = 0
        while idx < scalars.count {
            if idx + 1 < scalars.count, let composed = composeCommonPair(scalars[idx], scalars[idx + 1]) {
                out.append(composed)
                idx += 2
            } else {
                out.append(scalars[idx])
                idx += 1
            }
        }
        return String(out)
    }

    private static func composeCommonPair(
        _ base: Unicode.Scalar,
        _ mark: Unicode.Scalar
    ) -> Unicode.Scalar? {
        commonCompositionPairs[(UInt64(base.value) << 32) | UInt64(mark.value)]
    }

    private static func validateMatches(
        _ value: SiteDocumentJSONValue,
        psl: PublicSuffixList
    ) throws(SiteDocumentValidationError) -> ([String], [RegistrableDomain]) {
        guard case .array(let items) = value else {
            throw SiteDocumentValidationError(
                field: "matches", limit: .matchesTypeArray, message: "Field 'matches' must be a JSON array")
        }
        guard items.count >= SiteDocument.matchesMinItems else {
            throw SiteDocumentValidationError(
                field: "matches",
                limit: .matchesMinItems,
                message: "Field 'matches' must contain at least \(SiteDocument.matchesMinItems) pattern"
            )
        }
        guard items.count <= SiteDocument.matchesMaxItems else {
            throw SiteDocumentValidationError(
                field: "matches",
                limit: .matchesMaxItems,
                message: "Field 'matches' exceeds \(SiteDocument.matchesMaxItems) patterns"
            )
        }
        var patterns: [String] = []
        var domains: [RegistrableDomain] = []
        var seenDomains: Set<RegistrableDomain> = []
        for (idx, item) in items.enumerated() {
            let (pattern, domain) = try validateMatchPattern(item, idx: idx, psl: psl)
            patterns.append(pattern)
            if seenDomains.insert(domain).inserted {
                domains.append(domain)
            }
        }
        return (patterns, domains)
    }

    private static func validateMatchPattern(
        _ value: SiteDocumentJSONValue,
        idx: Int,
        psl: PublicSuffixList
    ) throws(SiteDocumentValidationError) -> (String, RegistrableDomain) {
        let field = "matches[\(idx)]"
        guard case .string(let rawStr) = value else {
            throw SiteDocumentValidationError(
                field: field, limit: .matchesItemTypeString, message: "Field '\(field)' must be a JSON string"
            )
        }
        let raw = rawStr.text
        guard raw.hasPrefix("https://") else {
            throw SiteDocumentValidationError(
                field: field, limit: .matchesSchemeHttps,
                message: "Field '\(field)' must start with 'https://'")
        }
        let rest = raw.dropFirst("https://".count)
        guard let slashIdx = rest.firstIndex(of: "/") else {
            throw SiteDocumentValidationError(
                field: field,
                limit: .matchesPathRequired,
                message: "Field '\(field)' must include a path starting with '/'"
            )
        }
        let authority = String(rest[..<slashIdx])
        let pathTail = String(rest[rest.index(after: slashIdx)...])
        let domain = try validateHostAuthority(authority, field: field, psl: psl)
        if rawStr.hasLoneSurrogate || pathTail.unicodeScalars.contains(where: isForbiddenPathScalar) {
            throw SiteDocumentValidationError(
                field: field,
                limit: .matchesPathSyntax,
                message: "Field '\(field)' path must not contain whitespace, control characters, or '#'"
            )
        }
        if let starIdx = pathTail.firstIndex(of: "*") {
            let lastIdx = pathTail.index(before: pathTail.endIndex)
            guard starIdx == lastIdx else {
                throw SiteDocumentValidationError(
                    field: field,
                    limit: .matchesPathWildcardFinalOnly,
                    message: "Field '\(field)' path allows '*' only as the final character"
                )
            }
        }
        return (raw, domain)
    }

    private static func isForbiddenPathScalar(_ scalar: Unicode.Scalar) -> Bool {
        if scalar.value == 0x23 || scalar.properties.isWhitespace { return true }
        switch scalar.properties.generalCategory {
        case .control, .format, .surrogate: return true
        default: return false
        }
    }

    private static func isNumericHostLabel(_ label: Substring) -> Bool {
        guard !label.isEmpty else { return false }
        if label.unicodeScalars.allSatisfy({ $0.value >= 0x30 && $0.value <= 0x39 }) {
            return true
        }
        if label.hasPrefix("0x") {
            return label.dropFirst(2).unicodeScalars.allSatisfy { scalar in
                (scalar.value >= 0x30 && scalar.value <= 0x39)
                    || (scalar.value >= 0x61 && scalar.value <= 0x66)
            }
        }
        return false
    }

    private static func isIpv4Host(_ authority: String) -> Bool {
        if isNumericHostLabel(authority[...]) { return true }
        guard authority.contains(".") else { return false }
        guard let last = authority.split(separator: ".", omittingEmptySubsequences: false).last else {
            return false
        }
        return isNumericHostLabel(last)
    }

    private static func isValidHostLabel(_ label: Substring) -> Bool {
        let bytes = Array(label.utf8)
        guard !bytes.isEmpty, bytes.count <= 63 else { return false }
        guard bytes.first != 0x2d, bytes.last != 0x2d else { return false }
        return bytes.allSatisfy { byte in
            (byte >= 0x61 && byte <= 0x7a) || (byte >= 0x30 && byte <= 0x39) || byte == 0x2d
        }
    }

    private static func validateHostAuthority(
        _ authority: String,
        field: String,
        psl: PublicSuffixList
    ) throws(SiteDocumentValidationError) -> RegistrableDomain {
        try rejectForbiddenHostSyntax(authority, field: field)
        try validateHostLengthAndLabels(authority, field: field)
        guard let registrable = psl.registrableDomain(for: authority) else {
            throw SiteDocumentValidationError(
                field: field,
                limit: .matchesRegistrableDomain,
                message: "Match pattern host '\(authority)' has no registrable domain under the pinned PSL"
            )
        }
        return registrable
    }

    private static func rejectForbiddenHostSyntax(
        _ authority: String,
        field: String
    ) throws(SiteDocumentValidationError) {
        if authority.contains("@") {
            throw SiteDocumentValidationError(
                field: field, limit: .matchesNoCredentials,
                message: "Match pattern host must not include credentials")
        }
        if authority.contains("*") {
            throw SiteDocumentValidationError(
                field: field, limit: .matchesNoWildcardHost,
                message: "Match pattern host must not contain '*'")
        }
        if authority.contains("[") || authority.contains("]") || isIpv4Host(authority) {
            throw SiteDocumentValidationError(
                field: field, limit: .matchesNoIpLiteral,
                message: "Match pattern host must not be an IP literal")
        }
        if authority.contains(":") {
            throw SiteDocumentValidationError(
                field: field, limit: .matchesNoPort, message: "Match pattern host must not include a port")
        }
        if authority.unicodeScalars.contains(where: { $0.value >= 0x41 && $0.value <= 0x5a }) {
            throw SiteDocumentValidationError(
                field: field, limit: .matchesHostLowercase, message: "Match pattern host must be lowercase")
        }
    }

    private static func validateHostLengthAndLabels(
        _ authority: String,
        field: String
    ) throws(SiteDocumentValidationError) {
        let hostLen = authority.unicodeScalars.count
        guard hostLen >= SiteDocument.hostMinChars else {
            throw SiteDocumentValidationError(
                field: field,
                limit: .matchesHostMinLength,
                message:
                    "Match pattern host length \(hostLen) is below \(SiteDocument.hostMinChars) characters"
            )
        }
        guard hostLen <= SiteDocument.hostMaxChars else {
            throw SiteDocumentValidationError(
                field: field,
                limit: .matchesHostMaxLength,
                message:
                    "Match pattern host length \(hostLen) exceeds \(SiteDocument.hostMaxChars) characters"
            )
        }
        guard authority.contains(".") else {
            throw SiteDocumentValidationError(
                field: field, limit: .matchesHostDotRequired, message: "Match pattern host must contain a dot"
            )
        }
        let labels = authority.split(separator: ".", omittingEmptySubsequences: false)
        guard labels.allSatisfy(isValidHostLabel) else {
            throw SiteDocumentValidationError(
                field: field, limit: .matchesHostSyntax,
                message: "Match pattern host has invalid DNS label syntax")
        }
    }

    private static func validateItems(
        _ value: SiteDocumentJSONValue
    ) throws(SiteDocumentValidationError) -> [SiteDocumentItemRule] {
        guard case .array(let items) = value else {
            throw SiteDocumentValidationError(
                field: "items", limit: .itemsTypeArray, message: "Field 'items' must be a JSON array")
        }
        guard items.count >= SiteDocument.itemsMinRules else {
            throw SiteDocumentValidationError(
                field: "items",
                limit: .itemsMinItems,
                message: "Field 'items' must contain at least \(SiteDocument.itemsMinRules) rule"
            )
        }
        guard items.count <= SiteDocument.itemsMaxRules else {
            throw SiteDocumentValidationError(
                field: "items",
                limit: .itemsMaxItems,
                message: "Field 'items' exceeds \(SiteDocument.itemsMaxRules) rules"
            )
        }
        return try items.enumerated().map { idx, item throws(SiteDocumentValidationError) in
            try validateItemRule(item, idx: idx)
        }
    }

    private static func validateItemRule(
        _ value: SiteDocumentJSONValue,
        idx: Int
    ) throws(SiteDocumentValidationError) -> SiteDocumentItemRule {
        let field = "items[\(idx)]"
        guard case .object(let obj) = value else {
            throw SiteDocumentValidationError(
                field: field, limit: .itemsItemTypeObject, message: "Field '\(field)' must be a JSON object")
        }
        for key in obj.keys where !itemAllowedKeys.contains(key) {
            throw SiteDocumentValidationError(
                field: "\(field).\(key)",
                limit: .documentUnknownKey,
                message: "Unknown field '\(field).\(key)'"
            )
        }
        for reqKey in itemRequiredKeys where obj.entries[reqKey] == nil {
            throw SiteDocumentValidationError(
                field: "\(field).\(reqKey)",
                limit: .documentRequiredField,
                message: "Missing required field '\(field).\(reqKey)'"
            )
        }
        guard case .string(let containerRaw) = obj.entries["container"]! else {
            throw SiteDocumentValidationError(
                field: "\(field).container",
                limit: .itemsContainerTypeString,
                message: "Field '\(field).container' must be a JSON string"
            )
        }
        let container = try SiteDocumentSelectorValidator.validate(containerRaw, field: "\(field).container")
        let textSelectors = try validateItemTextSelectors(obj.entries["text"]!, field: field)
        return SiteDocumentItemRule(container: container, text: textSelectors)
    }

    private static func validateItemTextSelectors(
        _ rawTextValue: SiteDocumentJSONValue,
        field: String
    ) throws(SiteDocumentValidationError) -> [String] {
        guard case .array(let textValues) = rawTextValue else {
            throw SiteDocumentValidationError(
                field: "\(field).text",
                limit: .itemsTextTypeArray,
                message: "Field '\(field).text' must be a JSON array"
            )
        }
        guard textValues.count >= SiteDocument.itemTextMinSelectors else {
            throw SiteDocumentValidationError(
                field: "\(field).text",
                limit: .itemsTextMinItems,
                message:
                    "Field '\(field).text' must contain at least \(SiteDocument.itemTextMinSelectors) selector"
            )
        }
        guard textValues.count <= SiteDocument.itemTextMaxSelectors else {
            throw SiteDocumentValidationError(
                field: "\(field).text",
                limit: .itemsTextMaxItems,
                message: "Field '\(field).text' exceeds \(SiteDocument.itemTextMaxSelectors) selectors"
            )
        }
        var textSelectors: [String] = []
        textSelectors.reserveCapacity(textValues.count)
        for (selIdx, entry) in textValues.enumerated() {
            let selField = "\(field).text[\(selIdx)]"
            guard case .string(let selRaw) = entry else {
                throw SiteDocumentValidationError(
                    field: selField,
                    limit: .itemsTextItemTypeString,
                    message: "Field '\(selField)' must be a JSON string"
                )
            }
            textSelectors.append(try SiteDocumentSelectorValidator.validate(selRaw, field: selField))
        }
        return textSelectors
    }
}
