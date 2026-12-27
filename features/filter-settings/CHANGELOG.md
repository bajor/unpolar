# Changelog: filter-settings

Format: [Component changelogs and versions](../../docs/architecture/11-versioning-architecture.md#component-changelogs-and-versions).

## Unreleased

### Added
- [filter-settings-20261227-02] (preference-revisions-and-status) Add pure `PreferencesTransition` (`SetFiltering`, `SetSiteFiltering`) with expected-revision CAS, catalog-derived `SiteId` validation, unknown future ID preservation, and explicit conflicts, pure `DeviceSiteStateTransition` (`MarkSeen` outside `EffectiveStateRevision`), pure `SiteStatusEvaluator` following section 6/7 precedence (`Paused(locked | storageError | agreementMissing | filteringOff | settingsPending | needsPreparation | warmingUp)` -> `Off` -> `ModelUnavailable` -> `NeedsSafariAccess` -> `Degraded` -> `On`), durable `PreferencesStateAuthority` over the protected App Group `Sensitive/` stores, and `@task-038` `B1`–`B8`/`A1`/`A3` Swift Testing + `PropertyBased` suites (task 038).
- [filter-settings-20261227-01] (site-catalog-generation) Add pure `SafariHostAccess`, `UserPreferencesRecord.isSiteEnabled(_:)`, and `UserPreferencesRecord.canReadSite(_:safariHostAccess:)` resolving unstored catalog sites as enabled by default, preserving stored `off` choices across catalog additions, and keeping Safari host access as an explicit gate (`SITE-01`, task 037).
- [filter-settings-20261226-02] (protected-app-group-storage) Remove `CustomStringConvertible`/`CustomDebugStringConvertible` from all five sensitive `filter-settings` domain record types (`PRIV-03`, `B5`), harden `FilterSettingsAtomicFileIO` directory/staging-temp/`.floor` protection and backup exclusion, and add `@task-031` protected storage tests (task 031).
- [filter-settings-20261226-01] (transactional-store-selection) Add pure schema v1 domain models and strict `PureJSON` codecs for `UserPreferences`, `FilterRevision`, `DecisionSettings`, and `DeviceSiteState` (`FilterSettingsDomain`), feature-owned lock-free read / atomic POSIX `rename(2)` + `expectedRevision` CAS file stores with bounded reads and monotonic `previousRevision + 1` local reset (`FilterSettingsAdapters`), and `FilterSettingsStoreComposition` (`FilterSettingsComposition`) (task 030).
