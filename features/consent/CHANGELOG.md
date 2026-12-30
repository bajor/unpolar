# Changelog: consent

Format: [Component changelogs and versions](../../docs/architecture/11-versioning-architecture.md#component-changelogs-and-versions).

## Unreleased

### Changed
- [consent-20261230-01] (deduplicate-pure-sha256) Reuse `SharedContracts.PureSHA256` from `AgreementState.swift` instead of a duplicate local copy (`PURE-01`, task 080a).

### Added
- [consent-20261227-01] (consent-state-and-record) Add pure FIPS 180-4 `PureSHA256`, `AgreementDocument`/`AgreementDocumentSet`, `AgreementState` (`missing`/`current`/`outdated`), `AgreementCommand`, deterministic `AgreementStateMachine` with monotonic `consentRevision` on accept and withdraw, unconstructable unauthorized `ConsentAuthorizationToken` (with compile-time `PRIV-03` interpolation guard), single-source `ConsentDenial` + `ConsentAuthorizationOutcome`, stateless live `ConsentAuthority` with pre-effect revalidation (`B6`), and `@task-032` behavioral, property, and concurrency tests (task 032).
- [consent-20261226-02] (protected-app-group-storage) Remove `CustomStringConvertible`/`CustomDebugStringConvertible` from `ConsentRecord` so `Logger` interpolation fails to compile (`PRIV-03`, `B5`), harden `ConsentFileStore` to apply iOS `.complete` protection and `isExcludedFromBackup` to existing `Sensitive/` directories, staging temp files before writing bytes, and `.floor` watermarks, and add `@task-031` backup-exclusion and privacy-safe diagnostic tests (task 031).
- [consent-20261226-01] (transactional-store-selection) Add pure `ConsentRecord` schema v1 domain model and strict `PureJSON` codec (`ConsentDomain`), feature-owned lock-free read / atomic POSIX `rename(2)` + `expectedRevision` CAS `ConsentFileStore` (`ConsentAdapters`), and `ConsentStoreComposition` (`ConsentComposition`) with zero held file descriptors or locks (task 030).
