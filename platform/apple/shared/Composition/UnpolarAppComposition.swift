import ConsentComposition
import FilterSettingsComposition
import Foundation
import ModelManagementComposition
import SharedContracts

/// Feature-owned R1 stores and protected App Group boundary assembled at `platform-apple`
/// composition (`030`, `031`, `DEP-01`).
public struct UnpolarR1Stores: Sendable {
    public let appGroup: AppGroupStore
    public let consent: ConsentStoreComposition.Store
    public let filterSettings: FilterSettingsStoreComposition.Stores
    public let preparationStamp: ModelManagementStoreComposition.Store

    public init(
        appGroupOverride: URL? = nil,
        arguments: [String] = ProcessInfo.processInfo.arguments
    ) {
        let resolveRoot: @Sendable () -> AppGroupResolution = {
            AppGroupContainerResolver.resolve(
                overrideDirectory: appGroupOverride,
                arguments: arguments
            )
        }
        self.appGroup = AppGroupStore(resolutionProvider: resolveRoot)
        self.consent = ConsentStoreComposition.makeStore {
            Self.mapResolution(
                resolveRoot(), available: { .available($0) }, unavailable: { .unavailable(reason: $0) })
        }
        self.filterSettings = FilterSettingsStoreComposition.makeStores {
            Self.mapResolution(
                resolveRoot(), available: { .available($0) }, unavailable: { .unavailable(reason: $0) })
        }
        self.preparationStamp = ModelManagementStoreComposition.makePreparationStampStore {
            Self.mapResolution(
                resolveRoot(), available: { .available($0) }, unavailable: { .unavailable(reason: $0) })
        }
    }

    /// Resets only the four resettable `filter-settings` stores (`031`, `041a`), leaving
    /// `ConsentRecord` and `PreparationStamp` intact.
    public func resetFilterSettings(
        role: FilterSettingsStoreComposition.WriteRole
    ) -> Result<FilterSettingsStoreComposition.ResetSummary, FilterSettingsStoreComposition.StoreError> {
        filterSettings.resetAllResettableStores(role: role)
    }

    private static func mapResolution<Location>(
        _ resolution: AppGroupResolution,
        available: (URL) -> Location,
        unavailable: (String) -> Location
    ) -> Location {
        switch resolution {
        case .available(let url): return available(url)
        case .unavailable(let failure): return unavailable(String(describing: failure))
        }
    }
}

/// Runtime launch state assembled by shared Apple composition for task 018/022 skeletons.
/// Performs zero App Group writes, zero network calls, and zero account/purchase prompts.
public struct UnpolarAppSnapshot: Equatable, Sendable {
    public let appGroupStatus: AppGroupResolution
    public let consentStatus: ConsentStatus
    public let contractSchemaVersion = ContractSchemaVersion.current

    public init(appGroupStatus: AppGroupResolution, consentStatus: ConsentStatus) {
        self.appGroupStatus = appGroupStatus
        self.consentStatus = consentStatus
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
        return UnpolarAppSnapshot(appGroupStatus: resolution, consentStatus: .missing)
    }

    public static func makeR1Stores(
        appGroupOverride: URL? = nil,
        arguments: [String] = ProcessInfo.processInfo.arguments
    ) -> UnpolarR1Stores {
        UnpolarR1Stores(appGroupOverride: appGroupOverride, arguments: arguments)
    }

    public static func inertExtensionReplyPayload() -> [String: String] {
        [
            "status": "inert",
            "filtering": "off",
            "contractSchemaVersion": ContractSchemaVersion.current.canonicalString,
        ]
    }
}
