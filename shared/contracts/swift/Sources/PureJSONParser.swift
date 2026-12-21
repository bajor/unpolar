/// Pure recursive-descent RFC 8259 parser helpers for `PureJSON` (`PURE-01`, `CON-01`).
extension PureJSON {
    static func skipWhitespace(_ scalars: [Unicode.Scalar], from index: Int) -> Int {
        var cursor = index
        while cursor < scalars.count {
            switch scalars[cursor].value {
            case 0x20, 0x09, 0x0a, 0x0d: cursor += 1
            default: return cursor
            }
        }
        return cursor
    }

    struct ParseStep: Sendable {
        let value: PureJSONValue
        let next: Int
        let remainingNodes: Int
    }

    static func parseValue(
        _ scalars: [Unicode.Scalar],
        at index: Int,
        depth: Int,
        remainingNodes: Int
    ) throws(ContractDecodeError) -> ParseStep {
        guard depth <= maxNestingDepth else {
            throw jsonError("JSON nesting depth exceeds \(maxNestingDepth).")
        }
        guard remainingNodes > 0 else {
            throw jsonError("JSON total node count exceeds \(maxTotalNodes).")
        }
        let budget = remainingNodes - 1
        let cursor = skipWhitespace(scalars, from: index)
        guard cursor < scalars.count else {
            throw jsonError("Unexpected end of JSON input.")
        }
        switch scalars[cursor].value {
        case 0x7b: return try parseObject(scalars, at: cursor, depth: depth + 1, remainingNodes: budget)
        case 0x5b: return try parseArray(scalars, at: cursor, depth: depth + 1, remainingNodes: budget)
        default:
            let (value, next) = try parsePrimitiveValue(scalars, at: cursor)
            return ParseStep(value: value, next: next, remainingNodes: budget)
        }
    }

    private static func parsePrimitiveValue(
        _ scalars: [Unicode.Scalar],
        at cursor: Int
    ) throws(ContractDecodeError) -> (PureJSONValue, Int) {
        switch scalars[cursor].value {
        case 0x22:
            let (strVal, next) = try parseString(scalars, at: cursor)
            return (.string(strVal), next)
        case 0x74: return (.bool(true), try expectLiteral(scalars, at: cursor, literal: "true"))
        case 0x66: return (.bool(false), try expectLiteral(scalars, at: cursor, literal: "false"))
        case 0x6e: return (.null, try expectLiteral(scalars, at: cursor, literal: "null"))
        case 0x2d, 0x30...0x39: return try parseNumber(scalars, at: cursor)
        default: throw jsonError("Unexpected token in JSON input.")
        }
    }

    private static func expectLiteral(
        _ scalars: [Unicode.Scalar],
        at index: Int,
        literal: String
    ) throws(ContractDecodeError) -> Int {
        let expected = Array(literal.unicodeScalars)
        guard index + expected.count <= scalars.count else {
            throw jsonError("Unexpected end of JSON literal '\(literal)'.")
        }
        for offset in 0..<expected.count where scalars[index + offset] != expected[offset] {
            throw jsonError("Malformed JSON literal.")
        }
        return index + expected.count
    }

    private static let maxContainerElements = 600
    private static let maxSafeInteger: Int64 = 9_007_199_254_740_991

    private static func parseObject(
        _ scalars: [Unicode.Scalar],
        at index: Int,
        depth: Int,
        remainingNodes: Int
    ) throws(ContractDecodeError) -> ParseStep {
        var cursor = skipWhitespace(scalars, from: index + 1)
        var entries: [String: PureJSONValue] = [:]
        var budget = remainingNodes
        if cursor < scalars.count && scalars[cursor].value == 0x7d {
            return ParseStep(value: .object(entries), next: cursor + 1, remainingNodes: budget)
        }
        while true {
            guard entries.count < maxContainerElements else {
                throw jsonError("JSON object exceeds maximum key count (\(maxContainerElements)).")
            }
            cursor = skipWhitespace(scalars, from: cursor)
            guard cursor < scalars.count && scalars[cursor].value == 0x22 else {
                throw jsonError("Expected string key in JSON object.")
            }
            let (key, afterKey) = try parseString(scalars, at: cursor)
            guard entries[key] == nil else {
                throw jsonError("Duplicate JSON object key '\(key)'.")
            }
            cursor = skipWhitespace(scalars, from: afterKey)
            guard cursor < scalars.count && scalars[cursor].value == 0x3a else {
                throw jsonError("Expected ':' after JSON object key.")
            }
            let step = try parseValue(
                scalars,
                at: cursor + 1,
                depth: depth,
                remainingNodes: budget
            )
            budget = step.remainingNodes
            entries[key] = step.value
            cursor = skipWhitespace(scalars, from: step.next)
            guard cursor < scalars.count else {
                throw jsonError("Unterminated JSON object.")
            }
            if scalars[cursor].value == 0x7d {
                return ParseStep(value: .object(entries), next: cursor + 1, remainingNodes: budget)
            }
            guard scalars[cursor].value == 0x2c else {
                throw jsonError("Expected ',' or '}' in JSON object.")
            }
            cursor += 1
        }
    }

    private static func parseArray(
        _ scalars: [Unicode.Scalar],
        at index: Int,
        depth: Int,
        remainingNodes: Int
    ) throws(ContractDecodeError) -> ParseStep {
        var cursor = skipWhitespace(scalars, from: index + 1)
        var elements: [PureJSONValue] = []
        var budget = remainingNodes
        if cursor < scalars.count && scalars[cursor].value == 0x5d {
            return ParseStep(value: .array(elements), next: cursor + 1, remainingNodes: budget)
        }
        while true {
            guard elements.count < maxContainerElements else {
                throw jsonError("JSON array exceeds maximum element count (\(maxContainerElements)).")
            }
            let step = try parseValue(
                scalars,
                at: cursor,
                depth: depth,
                remainingNodes: budget
            )
            budget = step.remainingNodes
            elements.append(step.value)
            cursor = skipWhitespace(scalars, from: step.next)
            guard cursor < scalars.count else {
                throw jsonError("Unterminated JSON array.")
            }
            if scalars[cursor].value == 0x5d {
                return ParseStep(value: .array(elements), next: cursor + 1, remainingNodes: budget)
            }
            guard scalars[cursor].value == 0x2c else {
                throw jsonError("Expected ',' or ']' in JSON array.")
            }
            cursor += 1
        }
    }

    private static func parseString(
        _ scalars: [Unicode.Scalar],
        at index: Int
    ) throws(ContractDecodeError) -> (String, Int) {
        var cursor = index + 1
        var out = String.UnicodeScalarView()
        while cursor < scalars.count {
            let scalar = scalars[cursor]
            if scalar.value == 0x22 {
                return (String(out), cursor + 1)
            }
            if scalar.value < 0x20 {
                throw jsonError("Unescaped control character in JSON string.")
            }
            if scalar.value != 0x5c {
                out.append(scalar)
                cursor += 1
                continue
            }
            let (escapedScalar, nextCursor) = try parseEscapeSequence(scalars, at: cursor + 1)
            out.append(escapedScalar)
            cursor = nextCursor
        }
        throw jsonError("Unterminated JSON string.")
    }

    private static func parseEscapeSequence(
        _ scalars: [Unicode.Scalar],
        at index: Int
    ) throws(ContractDecodeError) -> (Unicode.Scalar, Int) {
        guard index < scalars.count else {
            throw jsonError("Unterminated escape sequence in JSON string.")
        }
        let escaped = scalars[index].value
        if escaped == 0x75 {
            return try parseUnicodeEscape(scalars, at: index + 1)
        }
        let simpleMap: [UInt32: Unicode.Scalar] = [
            0x22: "\"", 0x5c: "\\", 0x2f: "/",
            0x62: "\u{08}", 0x66: "\u{0c}", 0x6e: "\n", 0x72: "\r", 0x74: "\t",
        ]
        guard let mapped = simpleMap[escaped] else {
            throw jsonError("Invalid escape sequence in JSON string.")
        }
        return (mapped, index + 1)
    }

    private static func parseUnicodeEscape(
        _ scalars: [Unicode.Scalar],
        at index: Int
    ) throws(ContractDecodeError) -> (Unicode.Scalar, Int) {
        let codeUnit = try parseHex4(scalars, at: index)
        let afterFirst = index + 4
        if codeUnit >= 0xd800 && codeUnit <= 0xdbff {
            guard afterFirst + 6 <= scalars.count,
                scalars[afterFirst].value == 0x5c,
                scalars[afterFirst + 1].value == 0x75
            else {
                throw utf8Error("Unpaired UTF-16 high surrogate escape in JSON string.")
            }
            let lowUnit = try parseHex4(scalars, at: afterFirst + 2)
            guard lowUnit >= 0xdc00 && lowUnit <= 0xdfff else {
                throw utf8Error("Invalid UTF-16 low surrogate escape in JSON string.")
            }
            let combined = 0x10000 + ((UInt32(codeUnit - 0xd800) << 10) | UInt32(lowUnit - 0xdc00))
            guard let scalar = Unicode.Scalar(combined) else {
                throw utf8Error("Invalid UTF-16 surrogate pair.")
            }
            return (scalar, afterFirst + 6)
        }
        guard let scalar = Unicode.Scalar(UInt32(codeUnit)) else {
            throw utf8Error("Invalid or unpaired UTF-16 scalar escape.")
        }
        return (scalar, afterFirst)
    }

    private static func parseHex4(
        _ scalars: [Unicode.Scalar],
        at index: Int
    ) throws(ContractDecodeError) -> UInt16 {
        guard index + 4 <= scalars.count else {
            throw jsonError("Truncated \\uXXXX escape in JSON string.")
        }
        var value: UInt16 = 0
        for offset in 0..<4 {
            let scalarValue = scalars[index + offset].value
            let digit: UInt16
            if scalarValue >= 0x30 && scalarValue <= 0x39 {
                digit = UInt16(scalarValue - 0x30)
            } else if scalarValue >= 0x41 && scalarValue <= 0x46 {
                digit = UInt16(scalarValue - 0x41 + 10)
            } else if scalarValue >= 0x61 && scalarValue <= 0x66 {
                digit = UInt16(scalarValue - 0x61 + 10)
            } else {
                throw jsonError("Invalid hex digit in \\uXXXX escape.")
            }
            value = (value << 4) | digit
        }
        return value
    }

    private static func isDigit(_ scalar: Unicode.Scalar) -> Bool {
        scalar.value >= 0x30 && scalar.value <= 0x39
    }

    private static func scanDigits(_ scalars: [Unicode.Scalar], from index: Int) -> Int {
        var cursor = index
        while cursor < scalars.count && isDigit(scalars[cursor]) {
            cursor += 1
        }
        return cursor
    }

    private static func scanIntegerPart(
        _ scalars: [Unicode.Scalar],
        at index: Int
    ) throws(ContractDecodeError) -> Int {
        var cursor = scalars[index].value == 0x2d ? index + 1 : index
        guard cursor < scalars.count else {
            throw jsonError("Malformed JSON number.")
        }
        if scalars[cursor].value == 0x30 {
            cursor += 1
            if cursor < scalars.count && isDigit(scalars[cursor]) {
                throw jsonError("Leading zero forbidden in JSON number.")
            }
            return cursor
        }
        let next = scanDigits(scalars, from: cursor)
        guard next > cursor else {
            throw jsonError("Malformed JSON number.")
        }
        return next
    }

    private static func parseNumber(
        _ scalars: [Unicode.Scalar],
        at index: Int
    ) throws(ContractDecodeError) -> (PureJSONValue, Int) {
        var cursor = try scanIntegerPart(scalars, at: index)
        var isFloat = false
        if cursor < scalars.count && scalars[cursor].value == 0x2e {
            isFloat = true
            let next = scanDigits(scalars, from: cursor + 1)
            guard next > cursor + 1 else {
                throw jsonError("Malformed fraction in JSON number.")
            }
            cursor = next
        }
        if cursor < scalars.count && (scalars[cursor].value == 0x65 || scalars[cursor].value == 0x45) {
            isFloat = true
            var expStart = cursor + 1
            let hasSign =
                expStart < scalars.count
                && (scalars[expStart].value == 0x2b || scalars[expStart].value == 0x2d)
            if hasSign {
                expStart += 1
            }
            let next = scanDigits(scalars, from: expStart)
            guard next > expStart else {
                throw jsonError("Malformed exponent in JSON number.")
            }
            cursor = next
        }
        let token = String(String.UnicodeScalarView(scalars[index..<cursor]))
        let safeRange = (-maxSafeInteger)...maxSafeInteger
        if !isFloat, let intValue = Int64(token), safeRange.contains(intValue) {
            return (.int(intValue), cursor)
        }
        guard let doubleValue = Double(token), doubleValue.isFinite else {
            throw ContractDecodeError(
                code: .invalidNumber,
                field: nil,
                detail: "JSON number is not finite."
            )
        }
        return (.double(doubleValue), cursor)
    }
}
