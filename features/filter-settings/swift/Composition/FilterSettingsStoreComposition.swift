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
    }

    public static func makeStores(
        locationProvider: @escaping @Sendable () -> FilterSettingsContainerLocation
    ) -> Stores {
        Stores(locationProvider: locationProvider)
    }
}
