# Changelog: consent

Format: [Component changelogs and versions](../../docs/architecture/11-versioning-architecture.md#component-changelogs-and-versions).

## Unreleased

### Added
- [consent-20261226-01] (transactional-store-selection) Add pure `ConsentRecord` schema v1 domain model and strict `PureJSON` codec (`ConsentDomain`), feature-owned lock-free read / atomic POSIX `rename(2)` + `expectedRevision` CAS `ConsentFileStore` (`ConsentAdapters`), and `ConsentStoreComposition` (`ConsentComposition`) with zero held file descriptors or locks (task 030).
