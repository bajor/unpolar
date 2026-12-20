/// Errors reported when constructing a `BoundedText` value.
public enum BoundedTextError: Error, Equatable, Sendable {
    case invalidLimit
    case empty
    case exceedsUTF8ByteLimit(actual: Int, limit: Int)
}

/// Pure immutable non-empty trimmed UTF-8 text bounded by an explicit byte cap.
public struct BoundedText: Hashable, Sendable, Codable {
    public let value: String

    public init(_ raw: String, maxUTF8Bytes: Int) throws(BoundedTextError) {
        guard maxUTF8Bytes > 0 else {
            throw .invalidLimit
        }
        let trimmed = Self.trimWhitespaceAndNewlines(raw)
        guard !trimmed.isEmpty else {
            throw .empty
        }
        let byteCount = trimmed.utf8.count
        guard byteCount <= maxUTF8Bytes else {
            throw .exceedsUTF8ByteLimit(actual: byteCount, limit: maxUTF8Bytes)
        }
        self.value = trimmed
    }

    public var utf8ByteCount: Int {
        value.utf8.count
    }

    private static func trimWhitespaceAndNewlines(_ input: String) -> String {
        let scalars = input.unicodeScalars
        guard let first = scalars.firstIndex(where: { !$0.properties.isWhitespace }),
            let last = scalars.lastIndex(where: { !$0.properties.isWhitespace })
        else {
            return ""
        }
        return String(scalars[first...last])
    }
}
