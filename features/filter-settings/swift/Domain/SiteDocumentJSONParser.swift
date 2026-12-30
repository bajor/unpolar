/// Pure strict RFC 8259 JSON parser tailored for `SiteDocument` validation (`PURE-01`, `080a`).
/// Tracks field paths on duplicate keys (`document.duplicate_key`), distinguishes integer tokens
/// from fractional/exponent numbers (`format.type_integer`), and flags lone UTF-16 surrogate escapes
/// so field validators report exact `SITE-02` refusal limits matching `@unpolar/sites`.
struct SiteDocumentJSONString: Equatable, Hashable, Sendable {
    let text: String
    let hasLoneSurrogate: Bool
}

struct SiteDocumentJSONObject: Equatable, Hashable, Sendable {
    let keys: [String]
    let entries: [String: SiteDocumentJSONValue]
}

enum SiteDocumentJSONValue: Equatable, Hashable, Sendable {
    case null
    case bool(Bool)
    case number(intValue: Int64?, isIntegerToken: Bool)
    case string(SiteDocumentJSONString)
    case array([SiteDocumentJSONValue])
    case object(SiteDocumentJSONObject)
}

enum SiteDocumentJSONError: Error, Equatable, Sendable {
    case duplicateKey(field: String, message: String)
    case syntax(message: String)
}

enum SiteDocumentJSONParser: Sendable {
    private static let maxNestingDepth = 32
    private static let maxTotalNodes = 4096
    private static let maxSafeInteger: Int64 = 9_007_199_254_740_991

    private static let simpleEscapes: [UInt32: Unicode.Scalar] = [
        0x22: "\"",
        0x5c: "\\",
        0x2f: "/",
        0x62: "\u{08}",
        0x66: "\u{0c}",
        0x6e: "\n",
        0x72: "\r",
        0x74: "\t",
    ]

    private struct Cursor: Sendable {
        let index: Int
        let remaining: Int
    }

    private struct EscapeResult: Sendable {
        let scalar: Unicode.Scalar
        let isLoneSurrogate: Bool
        let nextIndex: Int
    }

    static func parse(_ text: String) throws(SiteDocumentJSONError) -> SiteDocumentJSONValue {
        let scalars = Array(text.unicodeScalars)
        let (value, after) = try parseValue(
            scalars,
            cursor: Cursor(index: 0, remaining: maxTotalNodes),
            depth: 0,
            path: ""
        )
        let endIndex = skipWhitespace(scalars, from: after.index)
        guard endIndex == scalars.count else {
            throw .syntax(message: "Unexpected trailing token in JSON document")
        }
        return value
    }

    private static func skipWhitespace(_ scalars: [Unicode.Scalar], from start: Int) -> Int {
        var index = start
        while index < scalars.count {
            switch scalars[index].value {
            case 0x20, 0x09, 0x0a, 0x0d: index += 1
            default: return index
            }
        }
        return index
    }

    private static func parseValue(
        _ scalars: [Unicode.Scalar],
        cursor: Cursor,
        depth: Int,
        path: String
    ) throws(SiteDocumentJSONError) -> (SiteDocumentJSONValue, Cursor) {
        guard depth <= maxNestingDepth else {
            throw .syntax(message: "JSON nesting depth exceeds \(maxNestingDepth)")
        }
        guard cursor.remaining > 0 else {
            throw .syntax(message: "JSON node count exceeds \(maxTotalNodes)")
        }
        let nextRemaining = cursor.remaining - 1
        let start = skipWhitespace(scalars, from: cursor.index)
        guard start < scalars.count else {
            throw .syntax(message: "Unexpected end of JSON input")
        }
        let stepped = Cursor(index: start, remaining: nextRemaining)
        switch scalars[start].value {
        case 0x7b:
            return try parseObject(scalars, cursor: stepped, depth: depth + 1, path: path)
        case 0x5b:
            return try parseArray(scalars, cursor: stepped, depth: depth + 1, path: path)
        case 0x22:
            let (str, nextIdx) = try parseString(scalars, from: start)
            return (.string(str), Cursor(index: nextIdx, remaining: nextRemaining))
        default:
            let (primitive, nextIdx) = try parsePrimitive(scalars, from: start)
            return (primitive, Cursor(index: nextIdx, remaining: nextRemaining))
        }
    }

    private static func parsePrimitive(
        _ scalars: [Unicode.Scalar],
        from start: Int
    ) throws(SiteDocumentJSONError) -> (SiteDocumentJSONValue, Int) {
        switch scalars[start].value {
        case 0x74:
            return (.bool(true), try expectLiteral(scalars, from: start, literal: "true"))
        case 0x66:
            return (.bool(false), try expectLiteral(scalars, from: start, literal: "false"))
        case 0x6e:
            return (.null, try expectLiteral(scalars, from: start, literal: "null"))
        case 0x2d, 0x30...0x39:
            return try parseNumber(scalars, from: start)
        default:
            throw .syntax(message: "Unexpected token in JSON input")
        }
    }

    private static func parseObject(
        _ scalars: [Unicode.Scalar],
        cursor: Cursor,
        depth: Int,
        path: String
    ) throws(SiteDocumentJSONError) -> (SiteDocumentJSONValue, Cursor) {
        var idx = skipWhitespace(scalars, from: cursor.index + 1)
        var remaining = cursor.remaining
        var keys: [String] = []
        var entries: [String: SiteDocumentJSONValue] = [:]
        if idx < scalars.count && scalars[idx].value == 0x7d {
            return (
                .object(SiteDocumentJSONObject(keys: keys, entries: entries)),
                Cursor(index: idx + 1, remaining: remaining)
            )
        }
        while true {
            idx = skipWhitespace(scalars, from: idx)
            guard idx < scalars.count && scalars[idx].value == 0x22 else {
                throw .syntax(message: "Expected object property name string")
            }
            let (rawKey, afterKey) = try parseString(scalars, from: idx)
            let childPath = path.isEmpty ? rawKey.text : "\(path).\(rawKey.text)"
            guard entries[rawKey.text] == nil else {
                throw .duplicateKey(field: childPath, message: "Duplicate JSON key '\(childPath)'")
            }
            let colonIdx = skipWhitespace(scalars, from: afterKey)
            guard colonIdx < scalars.count && scalars[colonIdx].value == 0x3a else {
                throw .syntax(message: "Expected ':' after JSON key")
            }
            let (val, afterVal) = try parseValue(
                scalars,
                cursor: Cursor(index: colonIdx + 1, remaining: remaining),
                depth: depth,
                path: childPath
            )
            keys.append(rawKey.text)
            entries[rawKey.text] = val
            remaining = afterVal.remaining
            idx = skipWhitespace(scalars, from: afterVal.index)
            guard idx < scalars.count else {
                throw .syntax(message: "Unterminated JSON object")
            }
            if scalars[idx].value == 0x7d {
                return (
                    .object(SiteDocumentJSONObject(keys: keys, entries: entries)),
                    Cursor(index: idx + 1, remaining: remaining)
                )
            }
            guard scalars[idx].value == 0x2c else {
                throw .syntax(message: "Expected ',' or '}' in JSON object")
            }
            idx += 1
        }
    }

    private static func parseArray(
        _ scalars: [Unicode.Scalar],
        cursor: Cursor,
        depth: Int,
        path: String
    ) throws(SiteDocumentJSONError) -> (SiteDocumentJSONValue, Cursor) {
        var idx = skipWhitespace(scalars, from: cursor.index + 1)
        var remaining = cursor.remaining
        var items: [SiteDocumentJSONValue] = []
        if idx < scalars.count && scalars[idx].value == 0x5d {
            return (.array(items), Cursor(index: idx + 1, remaining: remaining))
        }
        var itemIndex = 0
        while true {
            let itemPath = "\(path)[\(itemIndex)]"
            let (val, afterVal) = try parseValue(
                scalars,
                cursor: Cursor(index: idx, remaining: remaining),
                depth: depth,
                path: itemPath
            )
            items.append(val)
            itemIndex += 1
            remaining = afterVal.remaining
            idx = skipWhitespace(scalars, from: afterVal.index)
            guard idx < scalars.count else {
                throw .syntax(message: "Unterminated JSON array")
            }
            if scalars[idx].value == 0x5d {
                return (.array(items), Cursor(index: idx + 1, remaining: remaining))
            }
            guard scalars[idx].value == 0x2c else {
                throw .syntax(message: "Expected ',' or ']' in JSON array")
            }
            idx += 1
        }
    }
}

extension SiteDocumentJSONParser {
    private static func parseString(
        _ scalars: [Unicode.Scalar],
        from start: Int
    ) throws(SiteDocumentJSONError) -> (SiteDocumentJSONString, Int) {
        var idx = start + 1
        var out = String.UnicodeScalarView()
        var hasLoneSurrogate = false
        while idx < scalars.count {
            let scalar = scalars[idx]
            if scalar.value == 0x22 {
                let result = SiteDocumentJSONString(text: String(out), hasLoneSurrogate: hasLoneSurrogate)
                return (result, idx + 1)
            }
            if scalar.value < 0x20 {
                throw .syntax(message: "Unescaped control character in JSON string")
            }
            if scalar.value != 0x5c {
                out.append(scalar)
                idx += 1
                continue
            }
            let escaped = try parseEscape(scalars, from: idx + 1)
            out.append(escaped.scalar)
            if escaped.isLoneSurrogate { hasLoneSurrogate = true }
            idx = escaped.nextIndex
        }
        throw .syntax(message: "Unterminated JSON string")
    }

    private static func parseEscape(
        _ scalars: [Unicode.Scalar],
        from start: Int
    ) throws(SiteDocumentJSONError) -> EscapeResult {
        guard start < scalars.count else {
            throw .syntax(message: "Unterminated escape sequence in JSON string")
        }
        let code = scalars[start].value
        let next = start + 1
        if let mapped = simpleEscapes[code] {
            return EscapeResult(scalar: mapped, isLoneSurrogate: false, nextIndex: next)
        }
        if code == 0x75 {
            return try parseUnicodeEscape(scalars, from: next)
        }
        throw .syntax(message: "Invalid escape sequence in JSON string")
    }

    private static func parseUnicodeEscape(
        _ scalars: [Unicode.Scalar],
        from start: Int
    ) throws(SiteDocumentJSONError) -> EscapeResult {
        let (unit, afterHigh) = try parseHex4(scalars, from: start)
        if unit >= 0xd800 && unit <= 0xdbff {
            let hasLowPair =
                afterHigh + 6 <= scalars.count && scalars[afterHigh].value == 0x5c
                && scalars[afterHigh + 1].value == 0x75
            if hasLowPair {
                let (low, afterLow) = try parseHex4(scalars, from: afterHigh + 2)
                if low >= 0xdc00 && low <= 0xdfff {
                    let combined = 0x10000 + ((UInt32(unit - 0xd800) << 10) | UInt32(low - 0xdc00))
                    if let scalar = Unicode.Scalar(combined) {
                        return EscapeResult(scalar: scalar, isLoneSurrogate: false, nextIndex: afterLow)
                    }
                }
            }
            return EscapeResult(scalar: "\u{fffd}", isLoneSurrogate: true, nextIndex: afterHigh)
        }
        if unit >= 0xdc00 && unit <= 0xdfff {
            return EscapeResult(scalar: "\u{fffd}", isLoneSurrogate: true, nextIndex: afterHigh)
        }
        guard let scalar = Unicode.Scalar(UInt32(unit)) else {
            return EscapeResult(scalar: "\u{fffd}", isLoneSurrogate: true, nextIndex: afterHigh)
        }
        return EscapeResult(scalar: scalar, isLoneSurrogate: false, nextIndex: afterHigh)
    }

    private static func parseHex4(
        _ scalars: [Unicode.Scalar],
        from start: Int
    ) throws(SiteDocumentJSONError) -> (UInt16, Int) {
        guard start + 4 <= scalars.count else {
            throw .syntax(message: "Truncated \\uXXXX escape in JSON string")
        }
        var value: UInt16 = 0
        for offset in 0..<4 {
            let scalarVal = scalars[start + offset].value
            let digit: UInt16
            if scalarVal >= 0x30 && scalarVal <= 0x39 {
                digit = UInt16(scalarVal - 0x30)
            } else if scalarVal >= 0x41 && scalarVal <= 0x46 {
                digit = UInt16(scalarVal - 0x41 + 10)
            } else if scalarVal >= 0x61 && scalarVal <= 0x66 {
                digit = UInt16(scalarVal - 0x61 + 10)
            } else {
                throw .syntax(message: "Invalid hex digit in \\uXXXX escape")
            }
            value = (value << 4) | digit
        }
        return (value, start + 4)
    }

    private static func expectLiteral(
        _ scalars: [Unicode.Scalar],
        from start: Int,
        literal: String
    ) throws(SiteDocumentJSONError) -> Int {
        var idx = start
        for expected in literal.unicodeScalars {
            guard idx < scalars.count && scalars[idx] == expected else {
                throw .syntax(message: "Malformed JSON literal")
            }
            idx += 1
        }
        return idx
    }

    private static func parseNumber(
        _ scalars: [Unicode.Scalar],
        from start: Int
    ) throws(SiteDocumentJSONError) -> (SiteDocumentJSONValue, Int) {
        let afterInt = try scanNumberIntegerPart(scalars, from: start)
        let (afterFrac, hasFrac) = try scanNumberFraction(scalars, from: afterInt)
        let (endIdx, hasExp) = try scanNumberExponent(scalars, from: afterFrac)
        let isIntegerToken = !hasFrac && !hasExp
        let token = String(String.UnicodeScalarView(scalars[start..<endIdx]))
        let safeRange = (-maxSafeInteger)...maxSafeInteger
        if isIntegerToken, let intVal = Int64(token), safeRange.contains(intVal) {
            return (.number(intValue: intVal, isIntegerToken: true), endIdx)
        }
        guard let dbl = Double(token), dbl.isFinite else {
            throw .syntax(message: "Non-finite JSON number")
        }
        return (.number(intValue: nil, isIntegerToken: false), endIdx)
    }

    private static func scanNumberIntegerPart(
        _ scalars: [Unicode.Scalar],
        from start: Int
    ) throws(SiteDocumentJSONError) -> Int {
        var idx = start
        if scalars[idx].value == 0x2d { idx += 1 }
        guard idx < scalars.count else { throw .syntax(message: "Malformed JSON number") }
        if scalars[idx].value == 0x30 {
            idx += 1
            if idx < scalars.count && isDigit(scalars[idx]) {
                throw .syntax(message: "Leading zero forbidden in JSON number")
            }
            return idx
        }
        let dStart = idx
        while idx < scalars.count && isDigit(scalars[idx]) { idx += 1 }
        guard idx > dStart else { throw .syntax(message: "Malformed JSON number") }
        return idx
    }

    private static func scanNumberFraction(
        _ scalars: [Unicode.Scalar],
        from start: Int
    ) throws(SiteDocumentJSONError) -> (Int, Bool) {
        guard start < scalars.count && scalars[start].value == 0x2e else { return (start, false) }
        var idx = start + 1
        let fStart = idx
        while idx < scalars.count && isDigit(scalars[idx]) { idx += 1 }
        guard idx > fStart else { throw .syntax(message: "Malformed fraction in JSON number") }
        return (idx, true)
    }

    private static func scanNumberExponent(
        _ scalars: [Unicode.Scalar],
        from start: Int
    ) throws(SiteDocumentJSONError) -> (Int, Bool) {
        guard start < scalars.count && (scalars[start].value == 0x65 || scalars[start].value == 0x45) else {
            return (start, false)
        }
        var idx = start + 1
        if idx < scalars.count && (scalars[idx].value == 0x2b || scalars[idx].value == 0x2d) {
            idx += 1
        }
        let eStart = idx
        while idx < scalars.count && isDigit(scalars[idx]) { idx += 1 }
        guard idx > eStart else { throw .syntax(message: "Malformed exponent in JSON number") }
        return (idx, true)
    }

    private static func isDigit(_ scalar: Unicode.Scalar) -> Bool {
        scalar.value >= 0x30 && scalar.value <= 0x39
    }
}
