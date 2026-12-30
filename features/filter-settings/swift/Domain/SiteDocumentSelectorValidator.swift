/// Pure section 6 CSS selector grammar validator matching `@unpolar/sites-contract/site-document`
/// (`PURE-01`, `SITE-02`, `080a`).
public enum SiteDocumentSelectorValidator: Sendable {
    public static let minChars = 1
    public static let maxChars = 120
    public static let maxCombinators = 3
    public static let maxQualifiers = 3
    public static let quotedMaxChars = 64

    static func validate(
        _ raw: SiteDocumentJSONString,
        field: String
    ) throws(SiteDocumentValidationError) -> String {
        let scalars = Array(raw.text.unicodeScalars)
        guard scalars.count >= minChars else {
            throw SiteDocumentValidationError(
                field: field, limit: .selectorMinLength, message: "Selector must not be empty")
        }
        guard scalars.count <= maxChars else {
            throw SiteDocumentValidationError(
                field: field,
                limit: .selectorMaxLength,
                message: "Selector length \(scalars.count) exceeds \(maxChars) characters"
            )
        }

        var pos = 0
        var combinators = 0
        while pos < scalars.count {
            pos = try parseSimpleSelector(
                scalars,
                start: pos,
                field: field,
                stringHasLoneSurrogate: raw.hasLoneSurrogate
            )
            if pos >= scalars.count { break }
            combinators += 1
            guard combinators <= maxCombinators else {
                throw SiteDocumentValidationError(
                    field: field,
                    limit: .selectorMaxCombinators,
                    message: "Selector exceeds \(maxCombinators) combinators"
                )
            }
            pos = try parseCombinator(scalars, start: pos, field: field)
        }
        return raw.text
    }

    private static func isControlCode(_ code: UInt32) -> Bool {
        code <= 0x1f || (code >= 0x7f && code <= 0x9f)
    }

    private static func isCombinatorBoundary(_ scalar: Unicode.Scalar) -> Bool {
        switch scalar.value {
        case 0x20, 0x3e, 0x2c, 0x2b, 0x7e, 0x09, 0x0a, 0x0d: return true
        default: return false
        }
    }

    private static func isSimpleDelimiter(_ scalar: Unicode.Scalar) -> Bool {
        if isCombinatorBoundary(scalar) { return true }
        switch scalar.value {
        case 0x2e, 0x23, 0x5b, 0x3a, 0x2a: return true
        default: return false
        }
    }

    private static func isNameDelimiter(_ scalar: Unicode.Scalar) -> Bool {
        if isSimpleDelimiter(scalar) { return true }
        switch scalar.value {
        case 0x5d, 0x22, 0x27, 0x3d: return true
        default: return false
        }
    }

    private static func isValidTypeToken(_ slice: ArraySlice<Unicode.Scalar>) -> Bool {
        guard !slice.isEmpty, slice.count <= 16, let first = slice.first else { return false }
        guard first.value >= 0x61 && first.value <= 0x7a else { return false }
        return slice.allSatisfy { scalar in
            (scalar.value >= 0x61 && scalar.value <= 0x7a)
                || (scalar.value >= 0x30 && scalar.value <= 0x39)
        }
    }

    private static func isValidNameToken(_ slice: ArraySlice<Unicode.Scalar>) -> Bool {
        guard !slice.isEmpty, slice.count <= 64 else { return false }
        return slice.allSatisfy { scalar in
            (scalar.value >= 0x41 && scalar.value <= 0x5a)
                || (scalar.value >= 0x61 && scalar.value <= 0x7a)
                || (scalar.value >= 0x30 && scalar.value <= 0x39)
                || scalar.value == 0x5f || scalar.value == 0x2d
        }
    }

    private static func isValidAttrNameToken(_ slice: ArraySlice<Unicode.Scalar>) -> Bool {
        guard !slice.isEmpty, slice.count <= 32 else { return false }
        return slice.allSatisfy { scalar in
            (scalar.value >= 0x61 && scalar.value <= 0x7a) || scalar.value == 0x2d
        }
    }

    private static func isAttrTerminator(_ value: UInt32) -> Bool {
        switch value {
        case 0x3d, 0x5d, 0x7e, 0x7c, 0x5e, 0x24, 0x2a, 0x20, 0x09: return true
        default: return false
        }
    }
}

extension SiteDocumentSelectorValidator {
    private static func parseNameQualifier(
        _ scalars: [Unicode.Scalar],
        start: Int,
        field: String
    ) throws(SiteDocumentValidationError) -> Int {
        let prefix = scalars[start].value == 0x2e ? "class" : "id"
        var pos = start + 1
        while pos < scalars.count && !isNameDelimiter(scalars[pos]) {
            pos += 1
        }
        let token = scalars[(start + 1)..<pos]
        guard isValidNameToken(token) else {
            throw SiteDocumentValidationError(
                field: field,
                limit: .selectorNameSyntax,
                message: "Invalid \(prefix) name (expected 1..64 of A-Za-z0-9_-)"
            )
        }
        return pos
    }

    private static func parseAttributeQuotedValue(
        _ scalars: [Unicode.Scalar],
        quoteStart: Int,
        field: String,
        stringHasLoneSurrogate: Bool
    ) throws(SiteDocumentValidationError) -> Int {
        var pos = quoteStart + 1
        while pos < scalars.count {
            let scalar = scalars[pos]
            if scalar.value == 0x22 {
                try validateQuotedClosing(
                    scalars,
                    quoteStart: quoteStart,
                    quoteEnd: pos,
                    field: field,
                    stringHasLoneSurrogate: stringHasLoneSurrogate
                )
                return pos + 2
            }
            if scalar.value == 0x5c || isControlCode(scalar.value) {
                throw SiteDocumentValidationError(
                    field: field,
                    limit: .selectorQuotedSyntax,
                    message: "Quoted attribute value must not contain backslash or control characters"
                )
            }
            pos += 1
        }
        throw SiteDocumentValidationError(
            field: field,
            limit: .selectorAttributeSyntax,
            message: "Unterminated quoted value in attribute selector"
        )
    }

    private static func validateQuotedClosing(
        _ scalars: [Unicode.Scalar],
        quoteStart: Int,
        quoteEnd: Int,
        field: String,
        stringHasLoneSurrogate: Bool
    ) throws(SiteDocumentValidationError) {
        let valueSlice = scalars[(quoteStart + 1)..<quoteEnd]
        let afterQuote: Unicode.Scalar? = (quoteEnd + 1 < scalars.count) ? scalars[quoteEnd + 1] : nil
        if afterQuote?.value != 0x5d {
            let closeIdx = scalars[(quoteEnd + 1)...].firstIndex(where: { $0.value == 0x5d })
            let quoteIdx = scalars[(quoteEnd + 1)...].firstIndex(where: { $0.value == 0x22 })
            if let qIdx = quoteIdx, closeIdx == nil || qIdx < closeIdx! {
                throw SiteDocumentValidationError(
                    field: field,
                    limit: .selectorQuotedSyntax,
                    message: "Quoted attribute value must not contain '\"'"
                )
            }
            throw SiteDocumentValidationError(
                field: field,
                limit: .selectorAttributeSyntax,
                message: "Attribute selector must end immediately with ']'"
            )
        }
        if stringHasLoneSurrogate && valueSlice.contains(where: { $0.value == 0xfffd }) {
            throw SiteDocumentValidationError(
                field: field,
                limit: .selectorQuotedSyntax,
                message: "Quoted attribute value must not contain lone surrogates"
            )
        }
        guard valueSlice.count >= 1, valueSlice.count <= quotedMaxChars else {
            throw SiteDocumentValidationError(
                field: field,
                limit: .selectorQuotedSyntax,
                message: "Quoted attribute value length \(valueSlice.count) must be 1..\(quotedMaxChars)"
            )
        }
    }

    private static func parseAttributeQualifier(
        _ scalars: [Unicode.Scalar],
        start: Int,
        field: String,
        stringHasLoneSurrogate: Bool
    ) throws(SiteDocumentValidationError) -> Int {
        var pos = start + 1
        while pos < scalars.count && !isAttrTerminator(scalars[pos].value) {
            pos += 1
        }
        let attrSlice = scalars[(start + 1)..<pos]
        guard pos < scalars.count && scalars[pos].value == 0x3d else {
            throw SiteDocumentValidationError(
                field: field,
                limit: .selectorAttributeSyntax,
                message: "Attribute selector must use exact equality [attrname=\"quoted\"]"
            )
        }
        guard isValidAttrNameToken(attrSlice) else {
            throw SiteDocumentValidationError(
                field: field,
                limit: .selectorAttrnameSyntax,
                message: "Invalid attribute name (expected 1..32 of a-z and '-')"
            )
        }
        let quotePos = pos + 1
        guard quotePos < scalars.count && scalars[quotePos].value == 0x22 else {
            throw SiteDocumentValidationError(
                field: field,
                limit: .selectorAttributeSyntax,
                message: "Attribute selector value must be double-quoted"
            )
        }
        return try parseAttributeQuotedValue(
            scalars,
            quoteStart: quotePos,
            field: field,
            stringHasLoneSurrogate: stringHasLoneSurrogate
        )
    }

    private static func parseSimpleSelector(
        _ scalars: [Unicode.Scalar],
        start: Int,
        field: String,
        stringHasLoneSurrogate: Bool
    ) throws(SiteDocumentValidationError) -> Int {
        let first = scalars[start]
        try rejectForbiddenSimpleStart(first, field: field)
        let (afterType, hasType) = try parseOptionalTypeToken(scalars, start: start, field: field)
        let (endPos, qualifiers) = try parseQualifiers(
            scalars,
            start: afterType,
            field: field,
            stringHasLoneSurrogate: stringHasLoneSurrogate
        )
        guard hasType || qualifiers > 0 else {
            throw SiteDocumentValidationError(
                field: field, limit: .selectorCombinatorSyntax, message: "Empty simple selector")
        }
        return endPos
    }

    private static func rejectForbiddenSimpleStart(
        _ first: Unicode.Scalar,
        field: String
    ) throws(SiteDocumentValidationError) {
        if first.value == 0x2a {
            throw SiteDocumentValidationError(
                field: field, limit: .selectorNoUniversal, message: "Universal selector '*' is forbidden")
        }
        if first.value == 0x3a {
            throw SiteDocumentValidationError(
                field: field,
                limit: .selectorNoPseudo,
                message: "Pseudo-classes and pseudo-elements are forbidden"
            )
        }
        if isCombinatorBoundary(first) {
            throw SiteDocumentValidationError(
                field: field,
                limit: .selectorCombinatorSyntax,
                message: "Unexpected combinator or whitespace in selector"
            )
        }
    }

    private static func parseOptionalTypeToken(
        _ scalars: [Unicode.Scalar],
        start: Int,
        field: String
    ) throws(SiteDocumentValidationError) -> (Int, Bool) {
        let code = scalars[start].value
        if code == 0x2e || code == 0x23 || code == 0x5b {
            return (start, false)
        }
        var pos = start
        while pos < scalars.count && !isSimpleDelimiter(scalars[pos]) {
            pos += 1
        }
        guard isValidTypeToken(scalars[start..<pos]) else {
            throw SiteDocumentValidationError(
                field: field,
                limit: .selectorTypeSyntax,
                message: "Invalid type selector (expected 1..16 lowercase a-z/0-9 starting with a-z)"
            )
        }
        return (pos, true)
    }

    private static func parseQualifiers(
        _ scalars: [Unicode.Scalar],
        start: Int,
        field: String,
        stringHasLoneSurrogate: Bool
    ) throws(SiteDocumentValidationError) -> (Int, Int) {
        var pos = start
        var qualifiers = 0
        while pos < scalars.count && !isCombinatorBoundary(scalars[pos]) {
            let code = scalars[pos].value
            if code == 0x3a {
                throw SiteDocumentValidationError(
                    field: field,
                    limit: .selectorNoPseudo,
                    message: "Pseudo-classes and pseudo-elements are forbidden"
                )
            }
            if code == 0x2a {
                throw SiteDocumentValidationError(
                    field: field, limit: .selectorNoUniversal, message: "Universal selector '*' is forbidden")
            }
            if code == 0x2e || code == 0x23 || code == 0x5b {
                qualifiers += 1
                guard qualifiers <= maxQualifiers else {
                    throw SiteDocumentValidationError(
                        field: field,
                        limit: .selectorMaxQualifiers,
                        message: "Simple selector exceeds \(maxQualifiers) qualifiers"
                    )
                }
                pos =
                    code == 0x5b
                    ? try parseAttributeQualifier(
                        scalars, start: pos, field: field, stringHasLoneSurrogate: stringHasLoneSurrogate)
                    : try parseNameQualifier(scalars, start: pos, field: field)
                continue
            }
            throw SiteDocumentValidationError(
                field: field,
                limit: .selectorTypeSyntax,
                message: "Unexpected token inside simple selector"
            )
        }
        return (pos, qualifiers)
    }

    private static func parseCombinator(
        _ scalars: [Unicode.Scalar],
        start: Int,
        field: String
    ) throws(SiteDocumentValidationError) -> Int {
        let isChildCombinator =
            start + 2 < scalars.count && scalars[start].value == 0x20 && scalars[start + 1].value == 0x3e
            && scalars[start + 2].value == 0x20
        if isChildCombinator {
            guard start + 3 < scalars.count else {
                throw SiteDocumentValidationError(
                    field: field,
                    limit: .selectorCombinatorSyntax,
                    message: "Trailing ' > ' combinator in selector"
                )
            }
            return start + 3
        }
        if scalars[start].value == 0x20 {
            guard start + 1 < scalars.count, !isCombinatorBoundary(scalars[start + 1]) else {
                throw SiteDocumentValidationError(
                    field: field,
                    limit: .selectorCombinatorSyntax,
                    message: "Selector allows only single-space (' ') or child (' > ') combinators"
                )
            }
            return start + 1
        }
        throw SiteDocumentValidationError(
            field: field,
            limit: .selectorCombinatorSyntax,
            message: "Unsupported combinator in selector"
        )
    }
}
