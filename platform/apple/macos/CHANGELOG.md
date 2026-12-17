# Changelog: platform-apple-macos

Format: [Component changelogs and versions](../../../docs/architecture/11-versioning-architecture.md#component-changelogs-and-versions).

## Unreleased

### Added
- [platform-apple-macos-20261217-01] (macos-target-skeletons) Add inert arm64-only macOS containing app (`app.unpolar.macos`), Safari Web Extension (`app.unpolar.macos.safari`), embedded sandboxed persistent XPC service (`app.unpolar.macos.inference-xpc`, ADR-0072), `$(TeamIdentifierPrefix)app.unpolar.shared` entitlements with zero network access, Required Reason privacy manifests, and native Swift Testing skeleton suite with XCUITest launch/idle smoke target.
