/// Errors reported when constructing or parsing a `ContractSchemaVersion`.
public enum ContractSchemaVersionError: Error, Equatable, Sendable {
    case nonPositiveMajor
    case negativeComponent
    case invalidFormat
}

/// Pure semantic schema version shared across native and web-extension contract boundaries.
public struct ContractSchemaVersion: Hashable, Sendable, Comparable, Codable {
    public static let current = ContractSchemaVersion(uncheckedMajor: 1, minor: 0, patch: 0)

    public let major: Int
    public let minor: Int
    public let patch: Int

    public init(major: Int, minor: Int, patch: Int) throws(ContractSchemaVersionError) {
        guard major >= 1 else {
            throw .nonPositiveMajor
        }
        guard minor >= 0, patch >= 0 else {
            throw .negativeComponent
        }
        self.major = major
        self.minor = minor
        self.patch = patch
    }

    private init(uncheckedMajor: Int, minor: Int, patch: Int) {
        self.major = uncheckedMajor
        self.minor = minor
        self.patch = patch
    }

    public var canonicalString: String {
        "\(major).\(minor).\(patch)"
    }

    public static func parse(_ raw: String) throws(ContractSchemaVersionError) -> ContractSchemaVersion {
        let parts = raw.split(separator: ".", omittingEmptySubsequences: false)
        guard parts.count == 3 else {
            throw .invalidFormat
        }
        for part in parts {
            guard !part.isEmpty, part.allSatisfy(\.isASCII), part.allSatisfy(\.isNumber) else {
                throw .invalidFormat
            }
            if part.count > 1, part.first == "0" {
                throw .invalidFormat
            }
        }
        guard let major = Int(parts[0]), let minor = Int(parts[1]), let patch = Int(parts[2]) else {
            throw .invalidFormat
        }
        return try ContractSchemaVersion(major: major, minor: minor, patch: patch)
    }

    public static func < (lhs: ContractSchemaVersion, rhs: ContractSchemaVersion) -> Bool {
        if lhs.major != rhs.major {
            return lhs.major < rhs.major
        }
        if lhs.minor != rhs.minor {
            return lhs.minor < rhs.minor
        }
        return lhs.patch < rhs.patch
    }
}
