import Foundation
import SharedContracts

/// Runtime launch state assembled by shared Apple composition for task 018 skeletons.
/// Performs zero App Group writes, zero network calls, and zero account/purchase prompts.
public struct UnpolarAppSnapshot: Equatable, Sendable {
    public let appGroupStatus: AppGroupResolution
    public let contractSchemaVersion = ContractSchemaVersion.current

    public init(appGroupStatus: AppGroupResolution) {
        self.appGroupStatus = appGroupStatus
    }
}

/// Shared Apple composition entry point for inert R1 skeleton wiring.
public enum UnpolarAppComposition {
    public static func makeInertSnapshot(
        appGroupOverride: URL? = nil,
        arguments: [String] = ProcessInfo.processInfo.arguments
    ) -> UnpolarAppSnapshot {
        let resolution = AppGroupContainerResolver.resolve(
            overrideDirectory: appGroupOverride,
            arguments: arguments
        )
        return UnpolarAppSnapshot(appGroupStatus: resolution)
    }

    public static func inertExtensionReplyPayload() -> [String: String] {
        [
            "status": "inert",
            "filtering": "off",
            "contractSchemaVersion": ContractSchemaVersion.current.canonicalString,
        ]
    }
}
