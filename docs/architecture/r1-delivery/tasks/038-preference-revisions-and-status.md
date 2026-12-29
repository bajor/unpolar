---
id: "038"
trail: E
repository: github.com/bajor/unpolar
depends_on: ["032", "037", "023"]
status: Done
completed_at: 2026-12-27
completed_commit: "8e62b0e67f1ad580c5fe9af5ce6e992917ef2123"
completed_ref: "https://entire.com/gh/bajor/-/trails/251/changes/unpolar/47"
---
# 038. Implement preference revisions and site status

**[design choice]** Share one native state authority between app and popup.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Site settings](../../06-plugin-architecture.md#choosing-sites)
- [PreferencesTransition and SiteStatus](../../07-module-catalog-contracts.md#important-boundaries)
- [R1 delivery contract](001-r1-delivery-contract.md)

## Deliver

1. Implement pure global/per-site commands with expected revisions, catalog-derived
   IDs, the on-by-default rule (a site without a stored choice is on) and explicit
   conflicts ([ADR-0041](../../adr/0041-sites-on-by-default.md)).
   `AdoptCatalog` and imported-site supersession wait for imported site
   documents ([080a](080a-site-document-in-the-app.md),
   [081](081-site-import-and-list.md),
   [082a](082a-run-imported-sites.md)). No release has a `SetCollection`
   command: unpolar collects nothing ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
   Persist through the protected store.
2. Compute status from current consent, activation choices, available Safari access
   information and JS-reported `pluginHealth` (`ReportPluginHealth` cached per tab
   by background and passed to `GetSiteStatus(safariAccess, pluginHealth)`).
   Handle `MarkSeen(SiteId[])` as a control message outside the serial inference
   executor so newly added sites clear their "New" badge without committing a
   preferences revision.
   Preserve unknown future IDs as inactive.
3. Report typed `SiteStatus` (`Paused(locked | storageError | agreementMissing | filteringOff | settingsPending | needsPreparation | warmingUp)`,
   serving `Paused(warmingUp)` directly from the JS `background` local `warmingUp` flag
   when `023` confirms Safari serializes `sendNativeMessage`, `Paused(locked)`
   on `NSFileReadNoPermissionError` 257 on any `Sensitive/` store, and
   `Paused(storageError)` on corrupt store / unknown schema version per `058`),
   `Off` ordered before `ModelUnavailable(ModelUnavailableReason)` (`memory | thermal | lowPowerMode | repeatedCrashes | slowDevicePause | noMetal | invalidArtifact`), and
   `Degraded(extractionBroken | slowDevice | memoryPressure)` using `ModelReadiness`
   (`shared/contracts`) from [section 7](../../07-module-catalog-contracts.md#important-boundaries)
   and [section 30.6](../../30-inference-placement.md#306-lifecycle-fallback-and-recovery)
   (emitting typed enum cases and parameters such as `activeQuestions` over
   IPC, localized on the JS/SwiftUI UI side rather than sending raw English
   prose over IPC)
   so a missing preparation stamp, locked storage, cold warmup (`Warming up`), or governor pause
   is surfaced truthfully while user-disabled sites remain `Off`.

## Verification and evidence

Generate catalog additions/removals, unknown IDs and concurrent commands. Show
every new site starts on, a stored off survives every catalog change, and stale
revisions cannot overwrite newer choices. (Imported-site supersession tests
wait for R2 cards 080a/081/082a.)
Verify status precedence against the approved native contract, including unknown access.

## Stop conditions

Do not use wall-clock last-write-wins or a second browser preference store.
Unspecified defaults return to task 001.

## Acceptance

One revisioned state determines R1 filtering activation and typed `SiteStatus`
(including `Paused(locked | storageError | needsPreparation | warmingUp)` and `Off` before
`ModelUnavailable(ModelUnavailableReason)`) consistently for
both UIs, with explicit stale-write handling, every site on by default and no
lost explicit off.
