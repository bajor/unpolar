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

/// Resolves the platform-specific App Group container for `unpolar`.
///
/// - iOS / iPadOS: uses `group.app.unpolar.shared`.
/// - macOS: reads `com.apple.security.application-groups` from the signed process entitlements
///   via `SecTaskCopyValueForEntitlement` (never `Info.plist`, where `$(TeamIdentifierPrefix)`
///   expands empty).
/// - Production always fails closed (`.unavailable`) with zero fallback.
/// - Unit tests inject a temporary directory via `overrideDirectory`.
/// - Debug/test-only fixture launches (`#if DEBUG`) may pass `--unpolar-fixture-mode` together
///   with `--unpolar-app-group-temp-dir <path>` so unsigned macOS UI smoke tests run without
///   provisioning or TCC prompts; this path is compiled out in Release builds.
public enum AppGroupContainerResolver {
    public static let iosGroupIdentifier = "group.app.unpolar.shared"
    public static let macOSGroupSuffix = "app.unpolar.shared"
    public static let applicationGroupsEntitlementKey = "com.apple.security.application-groups"

    #if DEBUG
    public static let fixtureModeArgument = "--unpolar-fixture-mode"
    public static let fixtureTempDirArgument = "--unpolar-app-group-temp-dir"
    #endif

    public static func resolve(
        overrideDirectory: URL? = nil,
        arguments: [String] = ProcessInfo.processInfo.arguments,
        fileManager: FileManager = .default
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

        guard let groupID = resolveEntitlementGroupIdentifier() else {
            return .unavailable(.entitlementMissing)
        }

        guard let containerURL = fileManager.containerURL(
            forSecurityApplicationGroupIdentifier: groupID
        ) else {
            return .unavailable(.containerNotProvisioned)
        }

        return .available(containerURL)
    }

    public static func resolveEntitlementGroupIdentifier() -> String? {
        #if os(iOS)
        return iosGroupIdentifier
        #elseif os(macOS)
        return readMacOSEntitlementGroupIdentifier()
        #else
        return nil
        #endif
    }

    /// Confirms the App Group container holds zero collected records (REQ-NO-COLLECTION).
    /// Skeleton launch performs zero App Group writes.
    public static func collectedRecordCount(
        in containerURL: URL,
        fileManager: FileManager = .default
    ) -> Int {
        guard fileManager.fileExists(atPath: containerURL.path) else {
            return 0
        }
        guard let entries = try? fileManager.contentsOfDirectory(
            at: containerURL,
            includingPropertiesForKeys: nil,
            options: [.skipsHiddenFiles]
        ) else {
            return 0
        }
        return entries.count
    }

    #if os(macOS)
    private static func readMacOSEntitlementGroupIdentifier() -> String? {
        guard let task = SecTaskCreateFromSelf(nil) else {
            return nil
        }
        guard let rawValue = SecTaskCopyValueForEntitlement(
            task,
            applicationGroupsEntitlementKey as CFString,
            nil
        ) else {
            return nil
        }
        guard let groups = rawValue as? [String] else {
            return nil
        }
        return groups.first { group in
            group == macOSGroupSuffix || group.hasSuffix(".\(macOSGroupSuffix)")
        }
    }
    #endif

    #if DEBUG
    private static func resolveDebugFixtureDirectory(arguments: [String]) -> AppGroupResolution? {
        guard arguments.contains(fixtureModeArgument) else {
            return nil
        }
        guard let flagIndex = arguments.firstIndex(of: fixtureTempDirArgument) else {
            return nil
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
