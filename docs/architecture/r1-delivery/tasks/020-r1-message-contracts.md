---
id: "020"
trail: C
repository: github.com/bajor/unpolar
depends_on: ["017", "019"]
status: Done
completed_at: 2026-12-21
completed_commit: "de88c811b7e68503978ae47cec3271635e480fd2"
completed_ref: "https://entire.com/gh/bajor/-/trails/159/changes/unpolar/30"
---
# 020. Implement R1 message schemas and boundary decoding

**[design choice]** Contracts admit only bounded, typed R1 operations.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Contract vocabulary](../../07-module-catalog-contracts.md#common-contract-vocabulary)
- [Compatibility](../../07-module-catalog-contracts.md#compatibility-and-substitution)
- [Capture contract approval](005-capture-contract-approval.md)

## Deliver

1. Define R1 inference, settings, consent-status, JS↔Native messages
   (`Warmup(token)` keeping `NSExtensionContext` open on iOS/iPadOS
   under a short ~3 s sync cap if Safari serializes `sendNativeMessage` and up
   to `load_warmup_timeout_ms` on macOS, `ItemBatch` with piggybacked `Window`,
   standalone `Window(token, sequence, visible, below)`,
   `Supersede`, control messages `GetSiteStatus(safariAccess, pluginHealth)`,
   `SetSiteFiltering`, `SetFiltering`, `MarkSeen(SiteId[])` bypassing the
   serial inference executor, plus `BoundedItem`, `ModelReadiness`,
   `PreviewQuestionDTO`, and typed `SiteStatus` (including
   `Paused(locked | storageError | agreementMissing | filteringOff | settingsPending | needsPreparation | warmingUp)`,
   `Off` ordered before closed `ModelUnavailable(ModelUnavailableReason)`, and
   closed `Degraded(extractionBroken | slowDevice | memoryPressure)` per
   [section 7](../../07-module-catalog-contracts.md#important-boundaries))),
   and JS↔JS extension messages
   (`GetPageState(siteId, origin)`, `Activated`, `SiteStateChanged`,
   `ReportPluginHealth`, `RevealItem` / `GetRevealedItems`, `PresentationCommand`
   with `action: dim | clearDim | revealAll`, plus re-submission on
   `reEvaluateCached`) in `shared/contracts`, including IDs, 5-field R1
   combined effective revisions (`preferencesRevision`, monotonic
   `consentRevision`, `filterRevision`, `decisionSettingsRevision`,
   `modelGeneration` with strictly monotonic `previousRevision + 1` on reset,
   no `resetEpoch`), correlation,
   relative `remainingMs` deadlines and limits
   ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md),
   [ADR-0064](../../adr/0064-architecture-review-hardening.md)).
2. Handwrite strict Swift/TypeScript decoding and shared golden fixtures. Keep
   collection, capture, sync, export-provider and training fields out of R1
   messages; no release adds them (ADR-0055, ADR-0081).
3. Cover Unicode/UTF-8 bounds, malformed enum/numeric values, unknown required
   capabilities and version negotiation. Use fixture-only limits until measured;
   fixture limits must not qualify a release build.

## Verification and evidence

Run CON-01 through both language consumers. Change a fixture field in an isolated
candidate and show incompatibility fails. Check encoded/decoded observable values
and rejection outcomes, not internal decoder structure.

## Stop conditions

Ambiguous raw-text ownership, replay equality or normalization returns to task 005.
Do not make permissive coercion or a generic command envelope the compatibility path.

## Acceptance

Both languages agree on each allowed R1 message and reject invalid or incompatible
input explicitly before it reaches native effects.
