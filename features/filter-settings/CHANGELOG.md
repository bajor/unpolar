# Changelog: filter-settings

Format: [Component changelogs and versions](../../docs/architecture/11-versioning-architecture.md#component-changelogs-and-versions).

## Unreleased

### Added
- [filter-settings-20261226-01] (transactional-store-selection) Add pure schema v1 domain models and strict `PureJSON` codecs for `UserPreferences`, `FilterRevision`, `DecisionSettings`, and `DeviceSiteState` (`FilterSettingsDomain`), feature-owned lock-free read / atomic POSIX `rename(2)` + `expectedRevision` CAS file stores with bounded reads and monotonic `previousRevision + 1` local reset (`FilterSettingsAdapters`), and `FilterSettingsStoreComposition` (`FilterSettingsComposition`) (task 030).
