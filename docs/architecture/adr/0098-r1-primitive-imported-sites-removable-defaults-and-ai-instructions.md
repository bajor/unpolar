---
type: ADR
status: Accepted
amends: "0035, 0041, 0045, 0055, 0064, 0068, 0084, 0086, 0089, 0091, sections 2, 3, 6, 7, 9, 20, 25, 31, 37, r1-delivery-contract.yaml, r2-delivery-contract.yaml, state-freshness-contract.yaml, R1 cards 061, 062, 063, 080, 080a, 081, 082, 082a, R2/R4/R5 cards ENG-06, R4-01, R4-03, R4-08, BYOM-01, BYOM-07, BMB-R5-01, SITE-R5-01"
---
# ADR-0098: R1 Primitive Imported Site Documents, Removable Bundled Defaults with Restore Defaults, One Adapter per Domain, and In-App AI Authoring Instructions (`SITE-02`, `URL-01`)

## Context

Under [ADR-0035](0035-imported-site-plugins.md),
[ADR-0055](0055-inference-only.md),
[ADR-0064](0064-architecture-review-hardening.md),
[ADR-0068](0068-sites-repository-in-r1-and-github-releases.md),
[ADR-0084](0084-r2-engine-first-type-design-and-hardening.md), and
[ADR-0086](0086-in-app-ai-authoring-prompts-and-url-freshness.md):

- Imported declarative site documents (`080`–`082a`, `SITE-02`, `REQ-IMPORTED-SITES`),
  `optional_host_permissions: ["https://*/*"]`, and the Sites UI "Copy AI
  instructions" button (`SITE-R5-01`, `URL-01`) were deferred to **R5**.
- Bundled plugins (`x` and `instagram`) could only be switched `On`/`Off`,
  could never be removed by the user, and always superseded any imported
  document on overlapping patterns (`Superseded(SiteId)`).
- Removing an imported site deleted the filters of uncovered domains, and two
  imported documents could share one `RegistrableDomain` on disjoint paths.

In practice, live websites such as X and Instagram change their DOM markup
frequently. Waiting for an App Store binary update whenever a bundled plugin
breaks (`Degraded`) leaves users unable to self-repair a broken site adapter,
and treating bundled sites as immovable special cases creates unnecessary UI
and state-machine complexity (`Superseded`, `AdoptCatalog`).

**[user requirement, 2026-12-30]** Move imported site documents and the in-app
AI authoring instructions into **R1** immediately, treat all site adapters
uniformly as removable primitives in the app UI (including bundled defaults
such as `X` and `Instagram`), add a **Restore defaults** action that restores
bundled defaults and replaces any conflicting user-imported adapters for those
default domains, enforce **at most one active site adapter per registrable
domain** (so replacing an existing adapter requires removing the old one first),
and provide an accessible **`(i)`** help sheet containing a copyable AI agent
prompt (pointing to the project repositories so an assistant can generate a
valid pasteable document) alongside clear setup and one-per-domain instructions.

## Decision

1. **Promote imported site documents (`080`–`082a`), `SITE-02`, `URL-01`, and
   `optional_host_permissions: ["https://*/*"]` from R5 into R1 [user
   requirement, 2026-12-30].**
   - Cards `080` and `082` (`github.com/bajor/unpolar-sites`) and `080a`, `081`,
     and `082a` (`github.com/bajor/unpolar`) become active R1 `Planned` cards
     (with inline `-bdd` specs `status: Merged` per `ADR-0064`), unblocked from
     `BYOM-01`, `R4-08`, and `079`:
     - `080` depends on `045`, bumps `packages/contract/VERSION` (`1` -> `2`,
       `REL-02`), extends `tools/sites/{release_tags.py,release.py,protected-paths.yaml}`
       to ship/protect `packages/contract/conformance/**` and `documents/**`,
       and publishes immutable MAJOR release `v2.0.0` via `036g` on green `main`;
     - `082` depends on `080`, extends `tools/sites/{release_tags.py,release.py,protected-paths.yaml}`
       to ship/protect `packages/site-document-engine/**`, and publishes the
       immutable `v2.*` `@unpolar/sites` release tag via `036g` on green `main`
       (`v2.0.0` if merged together with `080`, or `v2.1.0` if merged after `080`);
     - `080a` depends on `038`, `045a`, and `080` (pinning `080`'s tag or
       `082`'s tag in `pnpm-lock.yaml`);
     - `081` depends on `040` and `080a`, and absorbs `SITE-R5-01` (the Sites
       UI `(i)` AI authoring sheet, `platform/apple/shared/ai-instructions/urls.json`,
       and `tools/repo check-ai-instruction-urls` / `URL-01`); `SITE-R5-01` is
       marked `Withdrawn` (folded into R1 `081`) and R5 `BYOM-07` depends on
       `081` instead of `SITE-R5-01`;
     - `082a` depends on `042`, `045a`, `081`, and `082`, updates both
       `pnpm-lock.yaml` and `urls.json` atomically whenever the `@unpolar/sites`
       pin advances (`URL-01`), updates `verify-r1-boundaries` / `SITE-01`
       manifest rules for `"optional_host_permissions": ["https://*/*"]`, and
       feeds R1 closure cards `061`, `062`, and `063`.
   - R1's `EffectiveStateRevision` expands immediately to the 6 monotonic
     components `(preferencesRevision, consentRevision, filterRevision,
     decisionSettingsRevision, modelGeneration, importedSiteRevision)`.
   - R1's Safari Web Extension manifest declares `"optional_host_permissions":
     ["https://*/*"]` (exact single entry; zero `http`, zero `<all_urls>` in
     required `host_permissions` or `content_scripts`, `SITE-01` and `SITE-02`
     active in R1).
   - **Cross-release impact (R2, R4, R5):**
     - **R2 (`r2-delivery-contract.yaml`, `ENG-06`):** retains R1's `SITE-02`,
       `URL-01`, and `optional_host_permissions: ["https://*/*"]` (still
       forbidding `NLTagger`, `CloudKit`, `StoreKit`, and `llama.cpp`).
     - **R4 (`docs/37`, `R4-01`, `R4-03`, `R4-08`):** desktop Chrome, desktop
       Firefox, and Android Firefox inherit R1's imported site documents,
       `site-document-engine`, `SITE-02`, `URL-01`, and `optional_host_permissions`
       (`https://*/*`) from the start of R4 (including browser-specific
       `scripting.registerContentScripts` persistence verification in `R4-01`
       and `R4-03`).
     - **R5 (`BYOM-01`, `BYOM-07`, `BMB-R5-01`):** focuses on custom dense
       model import (`BYOM-01`–`BYOM-07`, `077`), Core ML ANE (`ANE-01`), and
       `FV-04`, with `BYOM-07` extending the `urls.json` manifest and `URL-01`
       checker shipped in R1 `081`.

2. **Declarative JSON data only — never pasted executable code [design choice,
   preserving ADR-0035].**
   - Platform rules remain hard constraints: Manifest V3
     `scripting.registerContentScripts` executes only packaged JS files (`eval`,
     `new Function`, inline scripts are forbidden) and Apple App Store Guideline
     2.5.2 forbids executing downloaded/pasted code.
   - Users paste one strict declarative `format: 1` JSON site document (max
     `8,192` UTF-8 bytes, `1..4` literal `https://` match patterns, `1..8`
     item rules with `1..4` bounded CSS selectors from section 6's grammar).
   - Bundled `x` and `instagram` plugins stay reviewed TypeScript under the hood
     (preserving virtualized feed snapshotting, `canonicalDomainAliases`, and
     Instagram view filtering), while behaving identically to imported
     documents in the user's Sites list.

3. **One active site adapter per `RegistrableDomain` [user requirement,
   2026-12-30; design choice].**
   - Every match pattern in a site plugin (bundled or imported) resolves to a
     `RegistrableDomain` under the app's pinned Public Suffix List snapshot
     (private section included, same snapshot as `ADR-0045` / task `037`).
   - Across all **`effectivelyActive`** sites (authoritative predicate in
     [section 7](../07-module-catalog-contracts.md#important-boundaries): every
     saved imported document, plus every bundled catalog plugin that is neither
     in `removedBundledSiteIds` nor claiming any `RegistrableDomain` held by a
     saved imported document), **no `RegistrableDomain` may be claimed by more
     than one site adapter** (1:1 alignment with `ADR-0045`'s one filter per
     domain).
   - Pasting a site document whose `matches` resolve to any `RegistrableDomain`
     already owned by an active bundled site or saved imported site is refused,
     naming the colliding domain and existing site and instructing the user to
     remove the existing site first before importing.
   - A bundled plugin that claims multiple domains via `matches` (e.g., `x`
     covering `x.com` and `twitter.com`) owns all of those domains while
     active, and releases all of them when removed.

4. **Uniform removable primitives, bundled tombstones, `Restore defaults`, and
   elimination of `Superseded` [user requirement, 2026-12-30; design choice].**
   - `ImportedSiteRevision` (`Sensitive/imported-sites.v1.json`, `PRIV-03`)
     stores:
     - `schemaVersion: 1`,
     - monotonic `importedSiteRevision: Int64`,
     - `documents: [ImportedSiteRecord]` (at most `32`), and
     - `removedBundledSiteIds: [SiteId]` (sorted, deduplicated tombstones for
       bundled defaults the user removed).
   - **Removing a bundled site** (`RemoveBundledSite(SiteId)`): adds its
     `SiteId` to `removedBundledSiteIds`, drops its explicit `SitePreferenceEntry`
     from `UserPreferencesRecord`, increments `importedSiteRevision` (and
     `preferencesRevision` when changed), and frees its domain(s) so the user
     can paste a replacement JSON site document. The bundled plugin is omitted
     from native `GetSiteStatus.sites` (not given a UI `SiteStatus`), the
     background replies explicit `{ kind: "inert", reason: "siteNotActive",
     effectiveRevision }` to its static content script's JS↔JS `GetPageState`,
     so the bundled static content script remains completely `inert` (`0` DOM
     queries, `0` observers), and open tabs receive
     `SiteStateChanged(stopAndReveal)`.
   - **Removing an imported site** (`RemoveImportedSite(SiteId)`): drops the
     document from `documents`, drops its stored preference choice, increments
     `importedSiteRevision`, unregisters `site-document-engine` for its
     patterns, and reveals dimmed items on open tabs.
   - **Filters stay intact on adapter removal (amending ADR-0045 item 5):**
     removing any site adapter (bundled or imported) **never deletes the
     domain's saved filter questions**. Uncovered domain filters stay preserved
     (inactive under *"No site covers this domain"*) and re-attach automatically
     the moment a replacement adapter is imported or defaults are restored.
   - **Restoring defaults (`RestoreDefaultSites`):** a **"Restore defaults"**
     button on the Sites screen always opens a confirmation dialog. If any
     imported site occupies a `RegistrableDomain` belonging to a bundled
     default (`x`, `instagram`), the confirmation explicitly names those
     conflicting imported site(s) that will be replaced; non-conflicting
     imported sites and all saved domain filters remain untouched. Confirming
     clears `removedBundledSiteIds`, removes only colliding imported documents
     (and their stored choices), resets stored choices for restored bundled
     defaults so they return **On**, and increments `importedSiteRevision`.
   - **App updates refresh active bundled defaults only [user requirement,
     2026-12-30]:** whenever an app update ships updated bundled default
     plugins (e.g. a DOM fix for `x` or `instagram`), every `effectivelyActive`
     bundled default (not in `removedBundledSiteIds` and claiming no domain
     held by a saved imported document) is **automatically refreshed** with the
     updated bundled code while keeping its `On`/`Off` switch and domain filter
     questions intact. Conversely, if the user removed a bundled default
     (`removedBundledSiteIds`) or replaced its domain with a pasted imported
     document (or imported any other custom domain — including if a future
     update adds or expands a bundled plugin's `matches` into a domain held by
     a saved import), an app update **never** re-enables, overwrites, or
     touches that removed state or any imported document — only an explicit
     user **Restore defaults** brings back the updated bundled defaults.
   - **Coordinated fail-safe commit ordering & local reset:** removing any site
     (`RemoveBundledSite` / `RemoveImportedSite`) commits
     `ImportedSiteRevision` **first** (atomically recording the tombstone or
     dropping the document and advancing `importedSiteRevision`) and cleans up
     `UserPreferencesRecord`'s stored choice **second**; thus a crash or write
     failure between the two writes can never turn an explicitly `Off` default
     back `On`. To prevent an orphaned `Off` entry left by a crash between those
     two writes from causing a later re-import of identical bytes (same
     `SiteId`) to come back `Off`, `ImportConfirmed` also clears any orphaned
     stored `UserPreferencesRecord` entry for its `SiteId` after committing
     `ImportedSiteRevision` (so every fresh confirmed import is guaranteed `On`,
     preserving `REQ-SITE-CHOICE`). On `RestoreDefaultSites`,
     `UserPreferencesRecord` cleanup runs for restored defaults and removed
     colliding imports after committing `ImportedSiteRevision`. Local reset
     (`041a`, section 9) atomically resets `ImportedSiteRevision` to empty
     `documents: []` and `removedBundledSiteIds: []` with
     `previousRevision + 1` (restoring fresh-install defaults and advancing
     `EffectiveStateRevision`).
   - **No `Superseded` state:** if a future app update adds a newly bundled
     plugin whose domain is already held by a user-imported document, the
     user's imported document stays active (the newly bundled plugin is
     automatically suppressed while that domain is held by the imported
     document, until the user removes their document or invokes **Restore
     defaults**). `Superseded(SiteId)` and
     `AdoptCatalog` supersession pairs are removed from `SiteStatus` and
     `DeviceSiteState`. `SiteStatus` precedence in R1+ is:
     `Unsupported(format)` -> `Paused(...)` -> `Off` -> `ModelUnavailable(...)`
     -> `NeedsSafariAccess` -> `Degraded(...)` -> `On`.

5. **In-app `(i)` AI authoring sheet and `URL-01` freshness gate in R1 (`081`)
   [user requirement, 2026-12-30; design choice].**
   - The Import Site UI provides an accessible **`(i)`** button (EN/PL) that
     opens an informational sheet/popover containing:
     1. A one-tap **"Copy AI instructions"** / **„Skopiuj instrukcje dla
        agenta AI”** button (`UIPasteboard`/`NSPasteboard`, zero network
        requests `SEC-01`, zero user data `REQ-NO-COLLECTION`, brief
        *"Copied"* / *"Skopiowano"* confirmation). The copied prompt instructs
        an AI assistant to read the pinned immutable URLs in
        `github.com/bajor/unpolar-sites` (`documents/FORMAT.md`, schema,
        conformance example) and `github.com/bajor/unpolar-architecture`
        (`docs/06-plugin-architecture.md#the-site-document`,
        `docs/specs/site-document.example.json`), inspect the target website's
        DOM, and emit one valid `format: 1` JSON document ready to paste.
     2. Clear step-by-step instructions on how to paste the JSON into the
        Import box, review the preview (name, patterns, selectors, digest),
        confirm, and grant Safari access for the domain (via the popup `Allow`
        button or Safari Settings).
     3. Explicit notice of the **one adapter per domain** rule: to replace an
        existing adapter (including defaults like X or Instagram), remove the
        existing adapter first; bundled defaults can always be restored with
        **Restore defaults**.
   - `081` is the sole producer of `platform/apple/shared/ai-instructions/urls.json`
     and `tools/repo check-ai-instruction-urls` (`URL-01`, per `ADR-0086`),
     enforcing `repo_root` or lockfile-matched `immutable_pin` URLs offline in
     `make check-fast` and `--live` in Nightly/Release.

## Rejected

- **Executing user-pasted JavaScript/TypeScript directly:** violates Manifest
  V3 `scripting.registerContentScripts` packaged-file rules and Apple App Store
  Guideline 2.5.2.
- **Rewriting bundled X and Instagram plugins as `format: 1` JSON right now:**
  `x` and `instagram` already pass physical `iPad Air M3` qualification (`045a`)
  with virtualized-feed snapshotting and Instagram view exclusions that
  `format: 1` intentionally omits; keeping them as reviewed TS under the hood
  while exposing uniform primitive remove/override/restore UX gives full user
  self-repair with zero extraction regression.
- **Deleting domain filters when removing a site adapter:** forces users to
  retype filter questions whenever they delete an old adapter to paste a fixed
  one for the same domain.
- **Keeping `Superseded(SiteId)` and forcing bundled plugins to override user
  imports:** prevents users from fixing a broken bundled X/Instagram adapter
  without waiting for an App Store release.

## Consequences

- R1 adds `REQ-IMPORTED-SITES`, `SITE-02`, `URL-01`, and
  `optional_host_permissions: ["https://*/*"]`, and promotes cards `080`,
  `080a`, `081`, `082`, and `082a` into the active R1 delivery DAG ahead of
  `061`/`062`/`063`.
- R1 agreement summary (`section 31.5`, card `041`/`062`) covers user-pasted
  declarative site documents (unreviewed by unpolar, never fetched or
  auto-updated, reading only declared hosts after Safari access is granted).
- `DeviceSiteState` drops supersession pairs and stores only `seenSiteIds`;
  `SiteStatus` drops `Superseded(SiteId)` across all releases.
- `unpolar-sites` ships `documents/`, schema/validator/conformance fixtures
  (`080`, bumping `packages/contract/VERSION` to `2` for MAJOR `v2.0.0`), and
  `site-document-engine` (`082`, packaged in `@unpolar/sites` as `v2.0.0` when
  merged with `080` or `v2.1.0` when merged separately per `REL-02`).

## Verification

- `SITE-01`, `SITE-02`, `URL-01`, `PRIV-03`, `PERF-04`, `PERF-06`, `BUDGET-04`,
  `REL-01`, and `SMK-01` across `080`, `080a`, `081`, `082`, and `082a` (plus
  their merged `-bdd` behavioral scenarios).
- `verify_architecture.py all`, `next_ticket.py --check` (`R1`, `R2`, `OPT`),
  and `verify_performance_sync.py all --branch-safe` pass with `0` errors.
