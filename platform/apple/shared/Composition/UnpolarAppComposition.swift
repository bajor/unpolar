import Foundation

/// Immutable inert launch snapshot for task 018 app and extension skeletons.
///
/// Carries zero network sessions, zero purchase/account gates, zero collection stores,
/// and zero model weights.
public struct UnpolarAppSnapshot: Equatable, Sendable {
    public let requiresAccount: Bool
    public let requiresPurchase: Bool
    public let makesExternalRequests: Bool
    public let isInert: Bool
    public let appGroupStatus: AppGroupResolution

    public init(
        requiresAccount: Bool,
        requiresPurchase: Bool,
        makesExternalRequests: Bool,
        isInert: Bool,
        appGroupStatus: AppGroupResolution
    ) {
        self.requiresAccount = requiresAccount
        self.requiresPurchase = requiresPurchase
        self.makesExternalRequests = makesExternalRequests
        self.isInert = isInert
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
        return UnpolarAppSnapshot(
            requiresAccount: false,
            requiresPurchase: false,
            makesExternalRequests: false,
            isInert: true,
            appGroupStatus: resolution
        )
    }

    public static func inertExtensionReplyPayload() -> [String: String] {
        [
            "status": "inert",
            "filtering": "off",
        ]
    }
}
