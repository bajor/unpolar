# Changelog: consent

Format: [Component changelogs and versions](../../docs/architecture/11-versioning-architecture.md#component-changelogs-and-versions).

## Unreleased

### Added
- [consent-20261226-02] (protected-app-group-storage) Remove `CustomStringConvertible`/`CustomDebugStringConvertible` from `ConsentRecord` so `Logger` interpolation fails to compile (`PRIV-03`, `B5`), harden `ConsentFileStore` to apply iOS `.complete` protection and `isExcludedFromBackup` to existing `Sensitive/` directories, staging temp files before writing bytes, and `.floor` watermarks, and add `@task-031` backup-exclusion and privacy-safe diagnostic tests (task 031).
- [consent-20261226-01] (transactional-store-selection) Add pure `ConsentRecord` schema v1 domain model and strict `PureJSON` codec (`ConsentDomain`), feature-owned lock-free read / atomic POSIX `rename(2)` + `expectedRevision` CAS `ConsentFileStore` (`ConsentAdapters`), and `ConsentStoreComposition` (`ConsentComposition`) with zero held file descriptors or locks (task 030).
