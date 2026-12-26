public import FilterSettingsAdapters
public import FilterSettingsDomain
import Foundation

/// Composition entry point exposing feature-owned `filter-settings` stores to `platform-apple` (`DEP-01`).
public enum FilterSettingsStoreComposition: Sendable {
    public typealias Schema = FilterSettingsStoreSchema
    public typealias WriteRole = FilterSettingsWriteRole
    public typealias StoreError = FilterSettingsStoreError
    public typealias ContainerLocation = FilterSettingsContainerLocation
    public typealias PreferencesStore = UserPreferencesFileStore
    public typealias PreferencesRecord = UserPreferencesRecord
    public typealias PreferenceEntry = SitePreferenceEntry
    public typealias FilterRecord = FilterRevisionRecord
    public typealias DomainFilter = StoredDomainFilter
    public typealias DecisionRecord = DecisionSettingsRecord
    public typealias SiteStateRecord = DeviceSiteStateRecord

    public struct Stores: Sendable {
        public let userPreferences: UserPreferencesFileStore
        public let filterRevision: FilterRevisionFileStore
        public let decisionSettings: DecisionSettingsFileStore
        public let deviceSiteState: DeviceSiteStateFileStore

        public init(locationProvider: @escaping @Sendable () -> FilterSettingsContainerLocation) {
            self.userPreferences = UserPreferencesFileStore(locationProvider: locationProvider)
            self.filterRevision = FilterRevisionFileStore(locationProvider: locationProvider)
            self.decisionSettings = DecisionSettingsFileStore(locationProvider: locationProvider)
            self.deviceSiteState = DeviceSiteStateFileStore(locationProvider: locationProvider)
        }

        /// Atomically overwrites each of the four resettable `filter-settings` entities in sequence
        /// (`031`, `041a`), advancing each revision to `previousRevision + 1` while leaving
        /// `ConsentRecord` and `PreparationStamp` untouched.
        public func resetAllResettableStores(
            role: FilterSettingsWriteRole
        ) -> Result<ResetSummary, FilterSettingsStoreError> {
            do {
                let prefs = try userPreferences.resetAtomically(role: role).get()
                let filters = try filterRevision.resetAtomically(role: role).get()
                let decision = try decisionSettings.resetAtomically(role: role).get()
                let siteState = try deviceSiteState.resetAtomically(role: role).get()
                return .success(
                    ResetSummary(
                        preferencesRevision: prefs.preferencesRevision,
                        filterRevision: filters.filterRevision,
                        decisionSettingsRevision: decision.decisionSettingsRevision,
                        deviceSiteStateRevision: siteState.deviceSiteStateRevision
                    )
                )
            } catch {
                return .failure(error)
            }
        }
    }

    public struct ResetSummary: Equatable, Hashable, Sendable {
        public let preferencesRevision: Int64
        public let filterRevision: Int64
        public let decisionSettingsRevision: Int64
        public let deviceSiteStateRevision: Int64
    }

    public static func makeStores(
        locationProvider: @escaping @Sendable () -> FilterSettingsContainerLocation
    ) -> Stores {
        Stores(locationProvider: locationProvider)
    }
}
