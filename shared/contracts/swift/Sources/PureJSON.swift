/// Pure Swift RFC 8259 strict JSON value, UTF-8 validator, and canonical encoder (`PURE-01`, `CON-01`).
public enum PureJSONValue: Equatable, Hashable, Sendable {
    case null
    case bool(Bool)
    case int(Int64)
    case double(Double)
    case string(String)
    case array([PureJSONValue])
    case object([String: PureJSONValue])
}

/// Pure strict UTF-8 / JSON parser and deterministic canonical serializer matching TypeScript byte-for-byte.
public enum PureJSON: Sendable {
    static let maxNestingDepth = 32
    static let maxTotalNodes = 4096

    public static func validateUTF8(_ bytes: [UInt8]) throws(ContractDecodeError) -> String {
        guard let decoded = String(validating: bytes, as: UTF8.self) else {
            throw utf8Error("Invalid or truncated UTF-8 byte sequence.")
        }
        return decoded
    }

    /// Parses strict UTF-8 JSON bytes rejecting duplicate keys, lone surrogates, and trailing tokens.
    public static func parse(utf8Bytes: [UInt8]) throws(ContractDecodeError) -> PureJSONValue {
        let text = try validateUTF8(utf8Bytes)
        let scalars = Array(text.unicodeScalars)
        let step = try parseValue(
            scalars,
            at: 0,
            depth: 0,
            remainingNodes: maxTotalNodes
        )
        let end = skipWhitespace(scalars, from: step.next)
        guard end == scalars.count else {
            throw jsonError("Unexpected trailing data after JSON root value.")
        }
        return step.value
    }

    /// Encodes a `PureJSONValue` deterministically as compact UTF-8 JSON with sorted keys.
    public static func encodeCanonicalUTF8(_ value: PureJSONValue) -> [UInt8] {
        Array(encodeCanonicalString(value).utf8)
    }

    public static func encodeCanonicalString(_ value: PureJSONValue) -> String {
        switch value {
        case .null: return "null"
        case .bool(let flag): return flag ? "true" : "false"
        case .int(let number): return String(number)
        case .double(let number): return formatCanonicalDouble(number)
        case .string(let text): return escapeString(text)
        case .array(let elements):
            return "[" + elements.map { encodeCanonicalString($0) }.joined(separator: ",") + "]"
        case .object(let entries):
            let sorted = entries.sorted { $0.key.utf16.lexicographicallyPrecedes($1.key.utf16) }
            let pairs = sorted.map { escapeString($0.key) + ":" + encodeCanonicalString($0.value) }
            return "{" + pairs.joined(separator: ",") + "}"
        }
    }

    static func utf8Error(_ detail: String) -> ContractDecodeError {
        ContractDecodeError(code: .invalidUtf8, field: nil, detail: detail)
    }

    static func jsonError(_ detail: String) -> ContractDecodeError {
        ContractDecodeError(code: .malformedJson, field: nil, detail: detail)
    }

    private static func formatCanonicalDouble(_ value: Double) -> String {
        guard value.isFinite else {
            return "null"
        }
        if value == 0.0 {
            return "0"
        }
        let maxSafe = 9_007_199_254_740_991.0
        if value.rounded(.towardZero) == value && value >= -maxSafe && value <= maxSafe {
            return String(Int64(value))
        }
        let sign = value < 0 ? "-" : ""
        let raw = String(abs(value))
        return sign + normalizeECMAScriptNumber(raw)
    }

    private static func normalizeECMAScriptNumber(_ raw: String) -> String {
        guard let expIdx = raw.firstIndex(where: { $0 == "e" || $0 == "E" }) else {
            return raw.hasSuffix(".0") ? String(raw.dropLast(2)) : raw
        }
        let mantissa = String(raw[..<expIdx])
        let expStr = String(raw[raw.index(after: expIdx)...])
        guard let exponent = Int(expStr) else {
            return raw
        }
        let digits = String(mantissa.filter { $0 != "." })
        let dotOffset: Int =
            mantissa.firstIndex(of: ".").map {
                mantissa.distance(from: mantissa.startIndex, to: $0)
            } ?? digits.count
        let decimalPos: Int = dotOffset + exponent

        if exponent >= -6 && exponent < 21 {
            return formatFixedECMAScript(digits: digits, decimalPos: decimalPos)
        }
        let expSign = exponent >= 0 ? "+" : "-"
        let expMag = abs(exponent)
        if digits.count == 1 {
            return "\(digits)e\(expSign)\(expMag)"
        }
        return "\(digits.prefix(1)).\(digits.dropFirst())e\(expSign)\(expMag)"
    }

    private static func formatFixedECMAScript(digits: String, decimalPos: Int) -> String {
        if decimalPos <= 0 {
            return "0." + String(repeating: "0", count: 0 - decimalPos) + digits
        }
        if decimalPos >= digits.count {
            return digits + String(repeating: "0", count: decimalPos - digits.count)
        }
        let split = digits.index(digits.startIndex, offsetBy: decimalPos)
        return String(digits[..<split]) + "." + String(digits[split...])
    }

    private static func escapeString(_ text: String) -> String {
        var out = "\""
        for scalar in text.unicodeScalars {
            switch scalar.value {
            case 0x08: out += "\\b"
            case 0x09: out += "\\t"
            case 0x0a: out += "\\n"
            case 0x0c: out += "\\f"
            case 0x0d: out += "\\r"
            case 0x22: out += "\\\""
            case 0x5c: out += "\\\\"
            case 0x00..<0x20: out += formatLowControlEscape(scalar.value)
            default: out.unicodeScalars.append(scalar)
            }
        }
        out += "\""
        return out
    }

    private static func formatLowControlEscape(_ value: UInt32) -> String {
        let digits: [Character] = Array("0123456789abcdef")
        let high = digits[Int((value >> 4) & 0x0f)]
        let low = digits[Int(value & 0x0f)]
        return "\\u00\(high)\(low)"
    }
}
