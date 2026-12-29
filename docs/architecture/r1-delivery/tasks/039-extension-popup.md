---
id: "039"
trail: E
repository: github.com/bajor/unpolar
depends_on: ["038", "P12"]
status: Done
completed_at: 2026-12-28
completed_commit: "b0489d62cb5282ae2a860392e131ae97f0f178a3"
completed_ref: "https://entire.com/gh/bajor/-/trails/268/changes/unpolar/49"
---
# 039. Implement the extension popup

**[design choice]** The popup presents native state and sends typed commands.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Popup behavior](../../06-plugin-architecture.md#choosing-sites)
- [Status contract](../../07-module-catalog-contracts.md#important-boundaries)
- [Qualified Safari behavior](023-safari-lifecycle-qualification.md)

## Deliver

1. Render the current supported site first, then the generated supported-site list,
   each site's read scope/status and the switch for all filtering.
2. Send existing preference commands through the approved background/native route.
   Display committed revisions, explicit conflicts and required Safari-access guidance,
   with the status lines, the active-question count and the no-filter line of
   [section 6](../../06-plugin-architecture.md#choosing-sites) item 6 (no
   `Allow` button or `optional_host_permissions` in R1, ADR-0064 decision 12).
   In `platform/web-extension` background, render localized wording in JS from
   the typed `SiteStatus` enum + parameters, and reflect
   `Paused(agreementMissing)` and `Paused(needsPreparation)` /
   `Unavailable(needsPreparation)` by setting and clearing the Safari toolbar
   badge via `browser.action.setBadgeText(...)` (wired to real `ModelPreparation`
   in task `072a`), and render `Degraded(extractionBroken)` vs
   `Degraded(slowDevice | memoryPressure)` and `Paused(storageError)` with the
   distinct wording of section 6.
3. Use R1 filtering language with all user-facing strings localized in
   `_locales/{en,pl}/messages.json`; distinguish unsupported pages and
   unfinished plugin state. Do not expose model, training, sync or export
   controls.

## Verification and evidence

Use fixture catalogs for popup command/state checks; the live catalog is still
empty. Verify popup opening and empty/unsupported-tab behavior in real Safari.
Cover missing agreement, denied access, failed command and stale response with
fixtures; active task 075 supplies the first real-site switching journey on
both X and Instagram ([ADR-0062](../../adr/0062-r1-bundles-x-and-instagram.md),
[ADR-0064](../../adr/0064-architecture-review-hardening.md)).

## Stop conditions

Do not invent Safari settings links or permission APIs. Use observed task-023
capabilities and clear recovery instructions when access cannot be queried.

## Acceptance

The user can inspect and switch supported sites and all filtering from the popup with
truthful current status, without independent browser policy or model state.
