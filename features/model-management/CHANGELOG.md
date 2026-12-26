# Changelog: model-management

Format: [Component changelogs and versions](../../docs/architecture/11-versioning-architecture.md#component-changelogs-and-versions).

## Unreleased

### Added
- [model-management-20261226-02] (protected-app-group-storage) Remove `CustomStringConvertible`/`CustomDebugStringConvertible` from `PreparationStampRecord` (`PRIV-03`, `B5`), harden `PreparationStampFileStore` directory/staging-temp/`.floor` protection and backup exclusion, and add `@task-031` backup-exclusion and privacy-safe diagnostic tests (task 031).
- [model-management-20261226-01] (transactional-store-selection) Add pure 5-field `PreparationStampRecord` schema v1 domain model and strict `PureJSON` codec (`ModelManagementDomain`), feature-owned lock-free read / atomic POSIX `rename(2)` + `expectedRevision` CAS `PreparationStampFileStore` (`ModelManagementAdapters`), and `ModelManagementStoreComposition` (`ModelManagementComposition`) (task 030).
