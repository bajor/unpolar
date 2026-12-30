---
id: "041a"
trail: E
repository: github.com/bajor/unpolar
depends_on: ["040a", "041"]
status: Planned
---
# 041a. Build the app shell, Safari setup guide, model-prep UX and local reset

**[design choice]** Unite the R1 screens in one accessible app shell so a fresh
install guides the user through Safari extension setup, first-launch model
preparation and creating a first filter, and gives them one clear way to erase
all local filters and settings.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Agreement and settings surfaces](../../31-privacy-consent-and-legal-notices.md#315-notices-and-consent-before-first-use)
- [Local data deletion](../../09-data-architecture.md#erasure-retention-and-undo)
- [Preparation stamp and recovery](../../30-inference-placement.md#306-lifecycle-fallback-and-recovery)
- [Safari enablement](../../06-plugin-architecture.md#activation-on-a-page)

## Deliver

1. Build the top-level iOS, iPadOS and macOS app navigation uniting Filters
   (wired with a ready empty state until task 074), Sites & Settings (tasks 040
   and 041) and **Legal & About**. Render inside **Legal & About** the active
   agreement and its version, the local consent record summary, the
   local-inference AI Notice, the generated Acknowledgements (from `011`'s
   `tools/repo gen-acknowledgements`, extended for bundled models/engine in
   `071a`/`072a`), and a read-only active model provenance row (populated in
   task `074` per section 25.4). Localize all shell navigation, onboarding,
   model-preparation, and reset strings in `Localizable.xcstrings` (`en`, `pl`).
2. Add the post-agreement first-run onboarding guide:
   - On macOS, query `SFSafariExtensionManager.getStateOfSafariExtension` and
     offer `SFSafariApplication.showPreferencesForExtension` to open Safari
     extension settings.
   - On iOS and iPadOS, show concise inline step-by-step instructions for
     enabling the extension and allowing `x.com` and `instagram.com` in Safari
     Settings (never use private `App-Prefs:` or `prefs:` URL schemes).
   - Hand off to the Filters tab with a clear empty state ("No filters yet —
     add one from the starter library or write your own so unpolar knows what
     to dim") so a first-time user or App Reviewer never sees an unexplained
     inert extension.
3. Add first-launch `ModelPreparation` progress, error and retry states in the
   app shell, plus a visible `NeedsPreparation` recovery banner (wired to the
   real `ModelPreparation` port in task 074; the Safari extension toolbar badge
   is owned solely by `platform/web-extension` background in tasks `039` and
   `072a` per `MODEL-03`).
4. Add a confirmed **"Delete all local filters and reset settings"** control in
   Settings (REQ-SENSITIVE-BY-DEFAULT,
   [section 31.5](../../31-privacy-consent-and-legal-notices.md#315-notices-and-consent-before-first-use)
   item 2 and [section 9](../../09-data-architecture.md#erasure-retention-and-undo)) that
   atomically overwrites every device-local `FilterRevision`,
   `DecisionSettings` (incrementing `statsResetGeneration` alongside
   `previousRevision + 1`), `UserPreferences`, `ImportedSiteRevision` (clearing
   both `documents` and `removedBundledSiteIds` with `previousRevision + 1`,
   [ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)),
   and `DeviceSiteState` file in the
   App Group `Sensitive/` container with a clean empty default state whose
   persisted revision counter is `previousRevision + 1` — and best-effort
   unlinks prior `Sensitive/inference-stats-g*.json` files (so any interleaved
   in-flight `.appex` flush for an older generation can never resurrect stats,
   [ADR-0097](../../adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)) —
   (removing prior sensitive data
   via atomic rename while preserving monotonic revision watermarks across app
   and extension restarts — never deleting counters or resetting them back to
   `0` so live extension caches cannot treat post-reset state as older/equal;
   when a corrupt file leaves `previousRevision` unreadable, fall back to a
   strictly positive monotonic watermark `max(cachedOrBootRevision, floorTimestampMs) > 0`,
   and when `ENOSPC` blocks writing a temporary file during a user-confirmed
   reset, map `ENOSPC` explicitly and permit `unlink(2)` cleanup as the
   last-resort confirmed-reset fallback)
   without touching the consent record unless the user separately withdraws.

## Verification and evidence

Native Swift Testing (`@Test`) and XCUITest behavioral checks (`@task-041a`,
`@REQ-INFORMED-CONSENT`, `@REQ-AGENCY`, `@REQ-SENSITIVE-BY-DEFAULT`):
- **B1.** Given a fresh install, when the user accepts the agreement, then the
  shell displays the platform's Safari setup guide, model-preparation state,
  and empty-filter handoff.
- **B2.** Given the user withdraws or holds an outdated agreement, when the app
  opens, then the local-settings/filter reset control remains reachable without
  a new acceptance while extension reading/filtering stays refused.
- **B3.** Given saved filters and settings, when the user confirms local reset,
  then all prior sensitive filter/settings data is removed by atomic overwrite
  of each App Group `Sensitive/` file with clean empty defaults carrying
  `previousRevision + 1` counters (or monotonic `> 0` fallback when
  `previousRevision` is unreadable, plus explicit `ENOSPC` handling), and
  defaults restore cleanly across app and extension restart.
- **B4.** Given the **Legal & About** screen and `Localizable.xcstrings` in
  both `en` and `pl`, when inspected, then all four legal elements (active
  agreement + version, local consent record summary, AI Notice, generated
  Acknowledgements) render cleanly and every shell navigation, onboarding,
  model-preparation, and reset string has `en`/`pl` parity.
- **A1.** Given iOS/iPadOS source files under `platform/apple/`, when scanned,
  then zero private URL schemes (`App-Prefs:`, `prefs:`) exist.

## Seeded deviations

- Resetting revision counters back to `0` after local reset: **B3** fails.
- Omitting any of the 4 Legal & About elements or leaving a shell key untranslated in `pl`: **B4** fails.
- Hiding or blocking the local-reset control after agreement withdrawal: **B2** fails.
- Using `App-Prefs:` or `prefs:` in iOS/iPadOS source: **A1** fails.

## Stop conditions

Do not invent deep links to iOS Settings. Do not add model import controls in
R1, nor collection, iCloud sync or Premium controls, which no release has
([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).

## Acceptance

iOS, iPadOS and macOS share one navigable app shell with truthful Safari setup
instructions, model-preparation recovery states, a first-filter handoff and a
verified local-settings/filter reset control.
