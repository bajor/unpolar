---
type: ADR
status: Proposed
amends: "0028 (every site starts off) and 0035 (an import is saved off; a superseded document is switched off)"
amended_by: "0051 (the minus control and OK samples only while collection is on), 0059 (no settings/config sync in R2+), 0063 (no iCloud sync in R1)"
---
# ADR-0041: Every supported site is on by default

**Amended on 2026-12-06–09 by [ADR-0059](0059-r2-capture-sync-and-free-model-import.md) and [ADR-0063](0063-icloud-syncs-only-collected-data.md):**
R1 has no iCloud sync and no setting/preference syncs in any release (`ADR-0056`, `ADR-0059`, `ADR-0063`); references below to synced preferences are historical.

## Context

[ADR-0028](0028-site-plugins-and-site-choice.md) started every site off,
including a plugin added by an update, and rejected "new sites on by default"
because an update would start reading a site the user never chose. It noted
that the owner may reverse this default.
[ADR-0035](0035-imported-site-plugins.md) saved every imported site off, and
section 6 switched off an imported document that a later bundled plugin
replaces.

**[user requirement, 2026-11-29]** The owner reversed the default. Each
supported website resolves to one effective plugin, and that plugin is on by
default in unpolar: for bundled sites, for sites an update introduces and for
sites the user imports successfully. An explicit choice to turn a site off is
kept, including when a bundled plugin replaces an imported one. The
agreement, the global filtering switch and Safari's per-site permission stay
activation gates, and a site that is on with no filter attached dims nothing.

## Decision

**[user requirement, 2026-11-29; design choice where marked]**

1. **One effective plugin per website.** For a page, the effective plugin is
   the bundled plugin whose patterns match it, otherwise the one saved imported
   document whose patterns match it. Overlapping imports are still refused, so
   at most one document matches. A document is superseded as a whole when a
   bundled plugin matches any of its patterns, and a superseded document is
   never effective; the user is told which of its hosts are no longer covered
   ([section 6](../06-plugin-architecture.md#the-site-document)).
2. **On unless the user said off.** `filter-settings` stores a site choice only
   when the user makes one. A site without a stored choice is on. This covers a
   fresh install, a plugin added by an update and a confirmed import, with no
   migration step.
3. **An explicit off survives replacement [user requirement; the mechanism
   is a design choice].** `AdoptCatalog` runs on every store open and every
   synced revision while the catalog matches any saved document. It records
   the supersession pair in a per-device `DeviceSiteState`, outside the
   synced configuration, because supersession depends on this device's
   catalog; the pair keeps the document superseded on this device if a later
   catalog drops the plugin. For a bundled plugin without a stored choice it
   records off, in the synced preferences, if any document it supersedes is
   explicitly off, including an off that syncs in later. A stored choice for
   the bundled plugin is never overwritten. Until it first commits, that
   bundled plugin is `Paused(settingsPending)`, so a conflict or a failed
   write fails closed. Removing a document drops its stored choice, so the
   same text imported again is on. The rule's single home is
   [section 7](../07-module-catalog-contracts.md#important-boundaries).
4. **The other gates are unchanged.** Nothing runs until the agreement is
   accepted. The global switch is on by default and turns every site off at
   once. Safari's per-site access is still the user's and per device: a site
   that is on but not allowed in Safari is `NeedsSafariAccess` and reads
   nothing, and a denial never changes the stored choice.
5. **No filter, no dimming.** An effective plugin on a site with no active
   filter attached sends no item to inference and dims nothing. The minus
   control and its OK sample still work, because collection does not depend
   on filters (REQ-MINUS-UNDO).

Rejected:

- **Keep every site off (ADR-0028).** The owner reversed it.
- **A stored on/off value for every site, written on first launch and on
  update.** That needs a migration for each catalog change and an extra write
  path that can disagree with the default. Absence meaning on needs neither.
- **Supersede only the overlapping patterns.** One document would then be
  two sites with one choice, and its remaining patterns would come back to
  life if the bundled plugin left the catalog. Whole-document supersession
  with a notice keeps one site, one choice.
- **Compute the inherited off from the superseded document on each read.**
  Removing that document would then turn the bundled site on without a user
  action. A committed choice does not depend on the document staying saved.
- **Inherit off only when every superseded document was off.** That could
  start reading a host the user had turned off. Any one explicit off is enough.

## Consequences

- REQ-SITE-CHOICE and REQ-IMPORTED-SITES change in section 2.
  `PreferencesTransition` gains `AdoptCatalog` and `MarkSeen`, a per-device
  `DeviceSiteState` holds supersession pairs and seen sites, configuration
  merges compare site switches by effective value
  ([section 9](../09-data-architecture.md#configuration-sync-and-restorable-history)),
  and `SiteStatus` gains `Superseded(SiteId)`, `Unsupported(format)` and
  `Paused(settingsPending)` ([section 7](../07-module-catalog-contracts.md#important-boundaries)).
  Gates SITE-01, SITE-02 and LEGAL-01 change ([section 20](../20-enforcement.md#203-gate-catalog)).
- **[assumption]** An update that adds a bundled plugin starts reading the new
  site only where Safari already allows it (risk row in
  [section 18](../18-risks-and-unknowns.md)). A user who allowed the extension on
  every website in Safari gets the new site at once. The agreement says that
  supported sites, including new ones, are on by default
  ([section 31.5](../31-privacy-consent-and-legal-notices.md#315-notices-and-consent-before-first-use)),
  so adding a plugin still changes neither the agreement nor the Privacy
  Policy.
- The app cannot request Safari access, so a site imported in the app is on
  but `NeedsSafariAccess` until the user presses Allow in the popup or allows
  it in Safari's settings ([section 6](../06-plugin-architecture.md#the-site-document-engine)).
- Onboarding shows every site on and lets the user turn any off before going
  to Safari's settings.
- R1 tasks 038, 039, 041, 045a, 051a, 064, 081 and 082a change their checks.

## Verification

SITE-01 and SITE-02 in [section 20](../20-enforcement.md#203-gate-catalog),
with the fresh-install, denied-permission and upgrade cases in
[section 6](../06-plugin-architecture.md#compatibility-and-resilience).
