---
id: "058"
trail: H
repository: github.com/bajor/unpolar
depends_on: ["076", "050b"]
status: Planned
---
# 058. Verify update and migration recovery

**[design choice]** An update must preserve ownership, erasure and consent authority.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Migration protocol](../../11-versioning-architecture.md#migration-protocol)
- [Compatibility](../../07-module-catalog-contracts.md#compatibility-and-substitution)
- [Persistence and recovery](../../09-data-architecture.md#persistence-and-egress-policy)

## Deliver

1. Declare the actual supported schema/message versions and fixture upgrade paths.
   For a first release, use explicit development fixtures, not invented prior customers.
2. Exercise interrupted atomic revision-file upgrades (`FilterRevision`,
   `DecisionSettings` including lossless `schemaVersion: 1 -> 2` migration per
   [ADR-0097](../../adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md),
   `UserPreferences`, `DeviceSiteState`, `ConsentRecord`),
   app/extension version boundaries, changed consent documents and the 5-field
   `PreparationStamp` of a bundled model after an update (verifying a routine
   app-build-only update stays `Usable` while a stamp-bound field change yields
   `NeedsPreparation` with toolbar badge, [ADR-0064](../../adr/0064-architecture-review-hardening.md)
   decision 11).
3. Keep profile provenance authoritative. Use bounded migration work without
   raw temporary copies. No release has collected rows, so there are no
   retention or erasure generations to migrate ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
4. Verify `uninstall/reinstall` behavior across platforms: clean-slate removal on
   iOS/iPadOS, and on macOS (where deleting `unpolar.app` preserves
   `~/Library/Group Containers/<TeamID>.app.unpolar.shared/`) handling a
   surviving App Group store gracefully alongside the `041a` pre-uninstall
   local reset procedure so sensitive filters and `ConsentRecord` behave as
   documented.

## Verification and evidence

Interrupt each relevant atomic-file migration rename boundary, restart and
compare surviving data with the approved expected state. Unknown schema
versions or corrupt store files map explicitly to `SiteStatus.Paused(storageError)`
and fail without wiping the store or reporting an empty successful state.
(No collection deletion, re-redaction or replay races exist: unpolar collects nothing, `ADR-0081`.)

## Stop conditions

Do not add speculative compatibility layers, reset user data, expand stored text
or auto-accept new documents to make an update work.

## Acceptance

Supported updates recover safely, preserve retained content and profile identity,
and cannot resume filtering under outdated consent.
