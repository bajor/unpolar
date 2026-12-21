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

    /// Strictly validates UTF-8 bytes (rejecting truncated multi-byte sequences, overlongs, and surrogates).
    public static func validateUTF8(_ bytes: [UInt8]) throws(ContractDecodeError) -> String {
        var idx = 0
        var scalars = String.UnicodeScalarView()
        scalars.reserveCapacity(bytes.count)
        while idx < bytes.count {
            let (scalar, nextIdx) = try decodeUTF8Scalar(bytes, at: idx)
            scalars.append(scalar)
            idx = nextIdx
        }
        return String(scalars)
    }

    /// Parses strict UTF-8 JSON bytes rejecting duplicate keys, lone surrogates, and trailing tokens.
    public static func parse(utf8Bytes: [UInt8]) throws(ContractDecodeError) -> PureJSONValue {
        let text = try validateUTF8(utf8Bytes)
        let scalars = Array(text.unicodeScalars)
        let start = skipWhitespace(scalars, from: 0)
        let (value, afterValue) = try parseValue(scalars, at: start, depth: 0)
        let end = skipWhitespace(scalars, from: afterValue)
        guard end == scalars.count else {
            throw jsonError("Unexpected trailing data after JSON root value.")
        }
        return value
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
            let sorted = entries.sorted { compareUTF16CodeUnits($0.key, $1.key) }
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

    private static func decodeUTF8Scalar(
        _ bytes: [UInt8],
        at idx: Int
    ) throws(ContractDecodeError) -> (Unicode.Scalar, Int) {
        let lead = bytes[idx]
        if lead < 0x80 {
            guard let scalar = Unicode.Scalar(UInt32(lead)) else {
                throw utf8Error("Invalid ASCII byte.")
            }
            return (scalar, idx + 1)
        }
        if lead >= 0xc2 && lead <= 0xdf {
            return try decodeTwoByteUTF8(bytes, at: idx, lead: lead)
        }
        if lead >= 0xe0 && lead <= 0xef {
            return try decodeThreeByteUTF8(bytes, at: idx, lead: lead)
        }
        if lead >= 0xf0 && lead <= 0xf4 {
            return try decodeFourByteUTF8(bytes, at: idx, lead: lead)
        }
        throw utf8Error("Invalid UTF-8 lead byte.")
    }

    private static func decodeTwoByteUTF8(
        _ bytes: [UInt8],
        at idx: Int,
        lead: UInt8
    ) throws(ContractDecodeError) -> (Unicode.Scalar, Int) {
        guard idx + 1 < bytes.count else {
            throw utf8Error("Truncated 2-byte UTF-8 sequence.")
        }
        let byte1 = bytes[idx + 1]
        guard (byte1 & 0xc0) == 0x80 else {
            throw utf8Error("Invalid 2-byte UTF-8 continuation byte.")
        }
        let codepoint = (UInt32(lead & 0x1f) << 6) | UInt32(byte1 & 0x3f)
        guard let scalar = Unicode.Scalar(codepoint) else {
            throw utf8Error("Invalid 2-byte Unicode scalar.")
        }
        return (scalar, idx + 2)
    }

    private static func decodeThreeByteUTF8(
        _ bytes: [UInt8],
        at idx: Int,
        lead: UInt8
    ) throws(ContractDecodeError) -> (Unicode.Scalar, Int) {
        guard idx + 2 < bytes.count else {
            throw utf8Error("Truncated 3-byte UTF-8 sequence.")
        }
        let byte1 = bytes[idx + 1]
        let byte2 = bytes[idx + 2]
        guard (byte1 & 0xc0) == 0x80, (byte2 & 0xc0) == 0x80 else {
            throw utf8Error("Invalid 3-byte UTF-8 continuation byte.")
        }
        if lead == 0xe0 && byte1 < 0xa0 {
            throw utf8Error("Overlong 3-byte UTF-8 encoding.")
        }
        if lead == 0xed && byte1 >= 0xa0 {
            throw utf8Error("UTF-16 surrogate codepoint forbidden in UTF-8.")
        }
        let codepoint =
            (UInt32(lead & 0x0f) << 12) | (UInt32(byte1 & 0x3f) << 6) | UInt32(byte2 & 0x3f)
        guard let scalar = Unicode.Scalar(codepoint) else {
            throw utf8Error("Invalid 3-byte Unicode scalar.")
        }
        return (scalar, idx + 3)
    }

    private static func decodeFourByteUTF8(
        _ bytes: [UInt8],
        at idx: Int,
        lead: UInt8
    ) throws(ContractDecodeError) -> (Unicode.Scalar, Int) {
        guard idx + 3 < bytes.count else {
            throw utf8Error("Truncated 4-byte UTF-8 sequence.")
        }
        let byte1 = bytes[idx + 1]
        let byte2 = bytes[idx + 2]
        let byte3 = bytes[idx + 3]
        guard (byte1 & 0xc0) == 0x80, (byte2 & 0xc0) == 0x80, (byte3 & 0xc0) == 0x80 else {
            throw utf8Error("Invalid 4-byte UTF-8 continuation byte.")
        }
        if (lead == 0xf0 && byte1 < 0x90) || (lead == 0xf4 && byte1 > 0x8f) {
            throw utf8Error("Overlong or out-of-range 4-byte UTF-8 sequence.")
        }
        let codepoint =
            (UInt32(lead & 0x07) << 18)
            | (UInt32(byte1 & 0x3f) << 12)
            | (UInt32(byte2 & 0x3f) << 6)
            | UInt32(byte3 & 0x3f)
        guard let scalar = Unicode.Scalar(codepoint) else {
            throw utf8Error("Invalid 4-byte Unicode scalar.")
        }
        return (scalar, idx + 4)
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
        return String(value)
    }

    private static func compareUTF16CodeUnits(_ lhs: String, _ rhs: String) -> Bool {
        var leftIter = lhs.utf16.makeIterator()
        var rightIter = rhs.utf16.makeIterator()
        while true {
            switch (leftIter.next(), rightIter.next()) {
            case (nil, nil): return false
            case (nil, .some): return true
            case (.some, nil): return false
            case (.some(let left), .some(let right)) where left != right: return left < right
            default: continue
            }
        }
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
