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

        /// Atomically resets only the four resettable `filter-settings` entities (`031`, `041a`),
        /// advancing each revision to `previousRevision + 1` while leaving `ConsentRecord` and
        /// `PreparationStamp` untouched.
        public func resetAllResettableStores(
            role: FilterSettingsWriteRole
        ) -> Result<ResetSummary, FilterSettingsStoreError> {
            let prefs: UserPreferencesRecord
            let filters: FilterRevisionRecord
            let decision: DecisionSettingsRecord
            let siteState: DeviceSiteStateRecord
            switch userPreferences.resetAtomically(role: role) {
            case .success(let val): prefs = val
            case .failure(let err): return .failure(err)
            }
            switch filterRevision.resetAtomically(role: role) {
            case .success(let val): filters = val
            case .failure(let err): return .failure(err)
            }
            switch decisionSettings.resetAtomically(role: role) {
            case .success(let val): decision = val
            case .failure(let err): return .failure(err)
            }
            switch deviceSiteState.resetAtomically(role: role) {
            case .success(let val): siteState = val
            case .failure(let err): return .failure(err)
            }
            return .success(
                ResetSummary(
                    preferencesRevision: prefs.preferencesRevision,
                    filterRevision: filters.filterRevision,
                    decisionSettingsRevision: decision.decisionSettingsRevision,
                    deviceSiteStateRevision: siteState.deviceSiteStateRevision
                )
            )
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
