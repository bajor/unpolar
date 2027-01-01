public import FilterSettingsAdapters
public import FilterSettingsDomain
import Foundation
import SharedContracts

/// Composition entry point exposing feature-owned `filter-settings` stores and durable
/// preferences/site-status authority to `platform-apple` (`DEP-01`, `030`, `038`).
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
    public typealias RuntimeStats = InferenceRuntimeStats
    public typealias StatsStore = InferenceStatsFileStore
    public typealias StatsFlushPolicy = InferenceStatsFlushPolicy
    public typealias StatsTimelinessOutcome = DecodedTimelinessOutcome
    public typealias StatsAccumulator = InferenceRuntimeStatsAccumulator
    public typealias TuningHint = TuningAdviceHint
    public typealias TuningSummary = TuningStatsSummary
    public typealias AdviceEngine = TuningAdviceEngine
    public typealias ImportedSitesStore = ImportedSiteRevisionFileStore
    public typealias ImportedSitesRecord = ImportedSiteRevisionRecord
    public typealias ImportedSiteEntry = ImportedSiteRecord
    public typealias ImportedSiteDraft = ImportedSite
    public typealias ImportedSiteCmd = ImportedSiteCommand
    public typealias ImportedSiteCmdResult = ImportedSiteCommandResult
    public typealias ImportedSiteError = ImportedSiteTransitionError
    public typealias RestoreDefaultsPlan = RestoreDefaultsPreview
    public typealias DocumentValidator = SiteDocumentValidator
    public typealias DocumentValidationError = SiteDocumentValidationError
    public typealias DocumentLimitId = SiteDocumentLimitId
    public typealias PSL = PublicSuffixList
    public typealias Command = PreferencesCommand
    public typealias CommandResult = PreferencesCommandResult
    public typealias DecisionCommand = DecisionSettingsCommand
    public typealias DecisionCommandResult = DecisionSettingsCommandResult
    public typealias DecisionRejection = DecisionSettingsRejection
    public typealias DecisionBounds = DecisionWaitBounds
    public typealias SitePresentation = SiteSettingsPresentation
    public typealias SwitchPresentation = SiteSwitchPresentation
    public typealias StatusWording = SiteStatusWording
    public typealias StoreHealth = SensitiveStoreHealth
    public typealias StateAuthority = PreferencesStateAuthority
    public typealias AuthoritativeStatus = AuthoritativeSiteStatus
    public typealias ResetAuthority = LocalDataResetAuthority
    public typealias ResetCachedRevisions = CachedLocalRevisions
    public typealias ResetEntityStatus = LocalDataResetEntityStatus
    public typealias ResetSummary = LocalDataResetSummary
    public typealias ResetNoSpaceSummary = LocalDataResetNoSpaceSummary
    public typealias ResetOutcome = LocalDataResetOutcome
    public static let containingAppRole: FilterSettingsWriteRole = .containingApp
    public static let extensionHandlerRole: FilterSettingsWriteRole = .extensionHandler

    public struct Stores: Sendable {
        public let userPreferences: UserPreferencesFileStore
        public let filterRevision: FilterRevisionFileStore
        public let decisionSettings: DecisionSettingsFileStore
        public let deviceSiteState: DeviceSiteStateFileStore
        public let inferenceStats: InferenceStatsFileStore
        public let importedSites: ImportedSiteRevisionFileStore

        public init(
            locationProvider: @escaping @Sendable () -> FilterSettingsContainerLocation,
            psl: PublicSuffixList? = nil
        ) {
            self.userPreferences = UserPreferencesFileStore(locationProvider: locationProvider)
            self.filterRevision = FilterRevisionFileStore(locationProvider: locationProvider)
            self.decisionSettings = DecisionSettingsFileStore(locationProvider: locationProvider)
            self.deviceSiteState = DeviceSiteStateFileStore(locationProvider: locationProvider)
            self.inferenceStats = InferenceStatsFileStore(locationProvider: locationProvider)
            self.importedSites = ImportedSiteRevisionFileStore(locationProvider: locationProvider, psl: psl)
        }

        public func preferencesAuthority(catalog: SiteCatalog) -> PreferencesStateAuthority {
            PreferencesStateAuthority(
                preferencesStore: userPreferences,
                filterStore: filterRevision,
                decisionSettingsStore: decisionSettings,
                deviceSiteStateStore: deviceSiteState,
                importedSiteStore: importedSites,
                catalog: catalog
            )
        }

        public func localDataResetAuthority() -> LocalDataResetAuthority {
            LocalDataResetAuthority(
                filterStore: filterRevision,
                decisionSettingsStore: decisionSettings,
                preferencesStore: userPreferences,
                importedSitesStore: importedSites,
                deviceSiteStateStore: deviceSiteState,
                inferenceStatsStore: inferenceStats
            )
        }
    }

    public static func makeStores(
        locationProvider: @escaping @Sendable () -> FilterSettingsContainerLocation,
        psl: PublicSuffixList? = nil
    ) -> Stores {
        Stores(locationProvider: locationProvider, psl: psl)
    }
}
