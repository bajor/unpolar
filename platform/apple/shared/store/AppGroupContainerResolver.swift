import Foundation

#if os(macOS)
    import Security
#endif

/// Fail-closed App Group resolution error (task 018, ADR-0064).
/// Production never falls back to temporary or home directories when the App Group is unavailable.
public enum AppGroupResolutionFailure: Error, Equatable, Sendable {
    case entitlementMissing
    case containerNotProvisioned
    case fixtureOverrideInvalid
}

/// Resolution result for the platform-specific App Group container.
public enum AppGroupResolution: Equatable, Sendable {
    case available(URL)
    case unavailable(AppGroupResolutionFailure)
}

/// Read-only snapshot of signing entitlements relevant to App Group resolution.
public struct AppGroupEntitlementSnapshot: Equatable, Sendable {
    public let applicationGroups: [String]
    public let teamIdentifier: String?

    public init(applicationGroups: [String], teamIdentifier: String?) {
        self.applicationGroups = applicationGroups
        self.teamIdentifier = teamIdentifier
    }
}

/// Resolves the platform-specific App Group container for `unpolar`.
///
/// - iOS / iPadOS: uses `group.app.unpolar.shared`.
/// - macOS: reads `com.apple.security.application-groups` and `com.apple.developer.team-identifier`
///   from the signed process entitlements via `SecTaskCopyValueForEntitlement` (never `Info.plist`,
///   where `$(TeamIdentifierPrefix)` expands empty). Fails closed unless a valid 10-character
///   Apple Team ID (`^[A-Z0-9]{10}$`) matches `<TeamID>.app.unpolar.shared` verbatim.
/// - Production always fails closed (`.unavailable`) with zero fallback.
/// - Unit tests inject a temporary directory or synthetic entitlement snapshot via DI.
/// - Debug/test-only fixture launches (`#if DEBUG`) pass `--unpolar-fixture-mode` together
///   with `--unpolar-app-group-temp-dir <path>` so unsigned macOS/simulator UI smoke tests run
///   without provisioning or TCC prompts; this path is compiled out in Release builds.
public enum AppGroupContainerResolver {
    public static let iosGroupIdentifier = "group.app.unpolar.shared"
    public static let macOSGroupSuffix = "app.unpolar.shared"
    public static let applicationGroupsEntitlementKey = "com.apple.security.application-groups"
    public static let teamIdentifierEntitlementKey = "com.apple.developer.team-identifier"

    #if DEBUG
        public static let fixtureModeArgument = "--unpolar-fixture-mode"
        public static let fixtureTempDirArgument = "--unpolar-app-group-temp-dir"
    #endif

    public static func resolve(
        overrideDirectory: URL? = nil,
        arguments: [String] = ProcessInfo.processInfo.arguments,
        entitlementsProvider: () -> AppGroupEntitlementSnapshot = readLiveEntitlements,
        containerURLProvider: (String) -> URL? = { groupID in
            FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: groupID)
        }
    ) -> AppGroupResolution {
        if let overrideDirectory {
            return .available(overrideDirectory)
        }

        #if DEBUG
            if let debugResolution = resolveDebugFixtureDirectory(arguments: arguments) {
                return debugResolution
            }
        #else
            _ = arguments
        #endif

        guard
            let groupID = resolveEntitlementGroupIdentifier(
                entitlements: entitlementsProvider()
            )
        else {
            return .unavailable(.entitlementMissing)
        }

        guard let containerURL = containerURLProvider(groupID) else {
            return .unavailable(.containerNotProvisioned)
        }

        return .available(containerURL)
    }

    public static func resolveEntitlementGroupIdentifier(
        entitlements: AppGroupEntitlementSnapshot = readLiveEntitlements()
    ) -> String? {
        #if os(iOS)
            _ = entitlements
            return iosGroupIdentifier
        #elseif os(macOS)
            return validateMacOSAppGroupIdentifier(entitlements: entitlements)
        #else
            _ = entitlements
            return nil
        #endif
    }

    /// Validates that `teamIdentifier` is a 10-character uppercase alphanumeric Apple Team ID
    /// and that `applicationGroups` explicitly contains `<TeamID>.app.unpolar.shared`.
    /// Rejects empty prefixes (`app.unpolar.shared` from ad-hoc builds) and mismatched Team IDs.
    public static func validateMacOSAppGroupIdentifier(
        entitlements: AppGroupEntitlementSnapshot
    ) -> String? {
        guard let teamID = entitlements.teamIdentifier, isValidAppleTeamIdentifier(teamID) else {
            return nil
        }
        let expected = "\(teamID).\(macOSGroupSuffix)"
        guard entitlements.applicationGroups.contains(expected) else {
            return nil
        }
        return expected
    }

    public static func isValidAppleTeamIdentifier(_ candidate: String) -> Bool {
        guard candidate.count == 10 else {
            return false
        }
        return candidate.unicodeScalars.allSatisfy { scalar in
            (scalar.value >= 0x30 && scalar.value <= 0x39)
                || (scalar.value >= 0x41 && scalar.value <= 0x5A)
        }
    }

    public static func readLiveEntitlements() -> AppGroupEntitlementSnapshot {
        #if os(macOS)
            guard let task = SecTaskCreateFromSelf(nil) else {
                return AppGroupEntitlementSnapshot(applicationGroups: [], teamIdentifier: nil)
            }
            let rawGroups = SecTaskCopyValueForEntitlement(
                task,
                applicationGroupsEntitlementKey as CFString,
                nil
            )
            let groups = (rawGroups as? [String]) ?? []

            let rawTeamID = SecTaskCopyValueForEntitlement(
                task,
                teamIdentifierEntitlementKey as CFString,
                nil
            )
            let teamID = (rawTeamID as? String) ?? readCodeSignatureTeamIdentifier()
            return AppGroupEntitlementSnapshot(applicationGroups: groups, teamIdentifier: teamID)
        #else
            return AppGroupEntitlementSnapshot(applicationGroups: [iosGroupIdentifier], teamIdentifier: nil)
        #endif
    }

    #if os(macOS)
        private static func readCodeSignatureTeamIdentifier() -> String? {
            var selfCode: SecCode?
            guard SecCodeCopySelf([], &selfCode) == errSecSuccess, let selfCode else {
                return nil
            }
            var staticCode: SecStaticCode?
            guard SecCodeCopyStaticCode(selfCode, [], &staticCode) == errSecSuccess, let staticCode else {
                return nil
            }
            var info: CFDictionary?
            guard
                SecCodeCopySigningInformation(
                    staticCode,
                    SecCSFlags(rawValue: kSecCSSigningInformation),
                    &info
                ) == errSecSuccess,
                let dict = info as? [String: Any]
            else {
                return nil
            }
            return dict[kSecCodeInfoTeamIdentifier as String] as? String
        }
    #endif

    /// Recursively counts all files and subdirectories inside the container (including hidden files).
    /// Throws on unreadable directories so callers never mistake a read failure for an empty container.
    public static func containerEntryCount(
        in containerURL: URL,
        fileManager: FileManager = .default
    ) throws -> Int {
        guard fileManager.fileExists(atPath: containerURL.path) else {
            return 0
        }
        var enumerationError: Error?
        guard
            let enumerator = fileManager.enumerator(
                at: containerURL,
                includingPropertiesForKeys: nil,
                options: [],
                errorHandler: { _, error in
                    enumerationError = error
                    return false
                }
            )
        else {
            throw CocoaError(.fileReadUnknown)
        }
        var count = 0
        for _ in enumerator {
            count += 1
        }
        if let enumerationError {
            throw enumerationError
        }
        return count
    }

    #if DEBUG
        private static func resolveDebugFixtureDirectory(arguments: [String]) -> AppGroupResolution? {
            guard arguments.contains(fixtureModeArgument) else {
                return nil
            }
            let equalsPrefix = "\(fixtureTempDirArgument)="
            if let combined = arguments.first(where: { $0.hasPrefix(equalsPrefix) }) {
                let rawPath = String(combined.dropFirst(equalsPrefix.count))
                    .trimmingCharacters(in: .whitespacesAndNewlines)
                guard !rawPath.isEmpty else {
                    return .unavailable(.fixtureOverrideInvalid)
                }
                return .available(URL(fileURLWithPath: rawPath, isDirectory: true))
            }
            guard let flagIndex = arguments.firstIndex(of: fixtureTempDirArgument) else {
                return .unavailable(.fixtureOverrideInvalid)
            }
            let valueIndex = arguments.index(after: flagIndex)
            guard valueIndex < arguments.endIndex else {
                return .unavailable(.fixtureOverrideInvalid)
            }
            let rawPath = arguments[valueIndex].trimmingCharacters(in: .whitespacesAndNewlines)
            guard !rawPath.isEmpty else {
                return .unavailable(.fixtureOverrideInvalid)
            }
            return .available(URL(fileURLWithPath: rawPath, isDirectory: true))
        }
    #endif
}
