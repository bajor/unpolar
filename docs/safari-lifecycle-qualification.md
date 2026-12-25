# Safari Lifecycle Qualification Record (Task 023)

Authoritative device qualification record for R1 Safari lifecycle assumptions in
`github.com/bajor/unpolar` (`023`, `023-bdd`, `003`, `SITE-01`, `LEGAL-01`,
`PERF-06`), paired with machine-readable
[safari-lifecycle-qualification.json](safari-lifecycle-qualification.json) and
the synced authoritative contract in
[state-freshness-contract.yaml](architecture/specs/state-freshness-contract.yaml).

## Qualification Scope and Test Harness

- **Isolated fixture host (`020a`):** Strictly `http://127.0.0.1:41973`
  (`/lifecycle-canary`, `/bridge-probe`, `/bridge-origin-mismatch`) with
  `Cache-Control: no-store` and strict `connect-src 'none'; script-src 'none'`
  CSP. Synthetic HTML only; zero external hosts, zero persistent capture, zero
  real-user text (`A3`).
- **Debug-only isolation:** Canary scripts (`fixtureLifecycleBackground.ts`,
  `fixtureLifecyclePopup.ts`, `/lifecycle-canary` path in
  `fixtureBridgeProbe.ts`) bundle exclusively into `build/web-extension-fixture/`
  when `UNPOLAR_SAFARI_FIXTURE_ROUTE=YES` (`Debug`), never into production
  `platform/web-extension/dist/` (`Release`). Native canary state and monotonic
  `beginRequest` trace (`LifecycleCanaryStore.swift`,
  `LifecycleCanaryDebugPanel.swift`) compile strictly under `#if DEBUG` and
  clean up `FixtureCanary/` to `0` leftover entries at test teardown (`A3`).
- **Toolchain:** Xcode `26.6` (`17F113`), Swift `6.3.3`, host `macOS 26.5.2`
  (`25F84`), `Safari 26.5.2` (macOS) and `Safari 27.2.1` (iPadOS).
- **Hard R1 boundaries preserved (`A2`):** `optional_host_permissions` remains
  absent (`false`), zero constant polling (`polling_timer_messages = 0`), zero
  app-to-page push, and zero always-running containing app requirement.

## Device Coverage Matrix (`29.5` — `A1`)

Every device class in
[section 29.5](architecture/29-device-performance.md#295-device-coverage) is
explicitly labeled `observed` or `missing` (never implicitly supported):

| Row ID | Matrix Class | Device (`Hardware ID`) | Role | Status | OS / Safari | Scenarios & Evidence |
|---|---|---|---|---|---|---|
| `floor-ipad` | Floor iPad (mobile floor, default) | iPad Air M3 (`iPad15,3`) | Required | **observed** | iPadOS `27.2.1` (`24B156`), Safari `27.2.1` (wireless LAN) | `UnpolarIOSSafariLifecycleTests` 5/5 PASS + live popup tap `B1` PASS (`B1`, `B2`, `B4`, `B5`, `B6`, `A3`) |
| `floor-iphone` | Floor iPhone (mobile floor, optional substitute) | iPhone Air (`iPhone18,4`) | Optional | **missing** | — | Not run in `023` (`ADR-0065` single mobile floor satisfied by `floor-ipad`); not implicitly supported |
| `floor-mac` | Floor Mac | MacBook Air M4 16 GB (`Mac16,12`) | Required | **observed** | macOS `26.5.2` (`25F84`), Safari `26.5.2` | `UnpolarMacOSSafariLifecycleTests` 5/5 PASS + `UnpolarMacOSSafariFixtureRouteTests` 3/3 PASS (`B1`, `B2`, `B3`, `B4`, `B6`, `A3`) |
| `admitted-iphone-15-pro-16` | Admitted but untested | iPhone 15 Pro and iPhone 16 models | Admitted | **missing** | — | No lab hardware; not implicitly supported |
| `admitted-ipad-m1-m2` | Admitted but untested | M1 and M2 iPads | Admitted | **missing** | — | No lab hardware; not implicitly supported |
| `admitted-ipad-mini-a17-pro` | Admitted but untested | iPad mini (A17 Pro) | Admitted | **missing** | — | No lab hardware; not implicitly supported |
| `admitted-mac-m1-m3` | Admitted but untested | M1 to M3 Macs (including 8 GB models) | Admitted | **missing** | — | No lab hardware; not implicitly supported |

*Supplementary non-qualifying check:* `make apple-test TARGET=ios-simulator`
passed `18/18` tests on `iPad Air 11-inch (M4)` (`iOS 26.5`) for Swift unit
coverage only; per `ADR-0078`, simulator runs never substitute for physical
Safari qualification.

## Observed APIs, Events, and Negative Cases (`B1`–`B6`, `A2`)

### 1. Popup Access, Badge Visibility, and `permissions.contains` (`B1`)

- **iPadOS `27.2.1` (`floor-ipad`):**
  - Safari pins the `unpolar` button directly inside the address bar beside
    `127.0.0.1`. Tapping it opened `action.default_popup`, executed `popupProbe`
    (`popupOpenedCount = 1`), and rendered
    `unpolar-023-popup:granted=true:ungranted=true:badge=!:optHost=false:rev=0:status=paused.agreementMissing`.
  - `browser.action.setBadgeText({ text: "!" })` succeeded (`getBadgeText`
    returned `"!"`) and visually rendered a **blue circular status dot** on the
    top-right corner of the address-bar icon (not the literal `"!"` glyph).
  - *UI input for task `039`:* iPadOS Safari sizes the popup popover very
    narrowly unless `popup.css` declares an explicit `min-width`.
- **macOS `26.5.2` (`floor-mac`):**
  - `browser.action.setBadgeText({ text: "!" })` succeeded (`getBadgeText`
    returned `"!"`), and `WebExtension-app.unpolar.macos.safari` appears in
    Safari's `TB Default Item Identifiers`.
  - **Negative case (customized toolbar):** When the user has a customized
    macOS Safari toolbar (`TB Item Identifiers` differs from defaults),
    enabling Unpolar in Safari Settings does **not** auto-insert the extension
    button onto the toolbar, hiding both the toolbar popup trigger and its `"!"`
    badge until added via *Customize Toolbar* (live toolbar-click popup open on
    macOS was therefore `missing` on the customized toolbar without altering
    user Safari preferences). Therefore `NeedsPreparation` and status guidance
    must remain primary in the containing app and popup, never relying solely on
    a toolbar badge.
- **`browser.permissions.contains` negative case (both platforms):**
  - `hasPermissionsContains = true`, `manifestHasOptionalHostPermissions = false`,
    and `permissions.contains({ origins: ["http://127.0.0.1/*"] })` returned
    `true`.
  - **Negative case:** When Safari has *"Always Allow on Every Website"*
    (`*://*/*`) granted, `permissions.contains({ origins: ["https://example.invalid/*"] })`
    also returned **`true`** even though `https://example.invalid/*` is absent
    from `manifest.json` `host_permissions`. Consequently, `permissions.contains`
    cannot be used to prove manifest host scope under Safari's wildcard grant;
    `SITE-01` manifest patterns and content-script reporting remain
    authoritative, and the popup falls back to `NeedsSafariAccess` with
    platform Safari Settings guidance when a supported tab's content script did
    not report.

### 2. Concurrent `sendNativeMessage` Ordering (`B2`, Section `30.9` Item 11)

- **Strictly serialized on BOTH floor devices:**
  - `floor-ipad` (`iPadOS 27.2.1`, `.appex` monotonic clock): `Warmup`
    (`holdMs = 800`, keeping `NSExtensionContext` open) ran for `805 ms`;
    concurrently dispatched `GetSiteStatus`, `Supersede`, and `ItemBatch`
    (dispatched from JS at `t = 102 ms`) did not enter
    `SafariWebExtensionHandler.beginRequest` until `3–4 ms` **after** `Warmup`
    exited `completeRequest`. Completion order:
    `["Warmup", "GetSiteStatus", "Supersede", "ItemBatch"]`.
  - `floor-mac` (`macOS 26.5.2`, `.appex` monotonic clock): `Warmup`
    (`holdMs = 800`) ran for `801 ms`; concurrently dispatched `GetSiteStatus`,
    `Supersede`, and `ItemBatch` (dispatched at `t = 101 ms`) entered
    `beginRequest` `6–14 ms` **after** `Warmup` exited. Completion order:
    `["Warmup", "GetSiteStatus", "Supersede", "ItemBatch"]`.
  - On both platforms, `popupStatusDuringWarmup` resolved immediately to
    `paused.warmingUp` via the JS background local `warmingUp` flag.
- **Authoritative contract outcome:** Activates the pre-specified section `30.2`
  fallback for R1:
  1. JS `background` maintains a display-only local `warmingUp` flag for
     immediate `Paused(warmingUp)` popup replies (never authorizing reading,
     inference, or dimming).
  2. iOS/iPadOS runs `Warmup` synchronously within a ~3 s cap without closing
     `NSExtensionContext` mid-load (avoiding immediate `SIGSTOP`).
  3. `ItemBatch` uses single-decode early `deferred` replies for remaining
     items so queued control messages during `ItemBatch` wait at most one decode
     (queued native toggles still wait for any in-flight `Warmup`).

### 3. `windows.WINDOW_ID_NONE` & Mobile Return-to-Safari (`B2`, `B5`)

- On `floor-ipad` (`iPadOS 27.2.1`): `browser.windows` is present with
  `WINDOW_ID_NONE = -1`, `windows.onFocusChanged`, and `tabs.onActivated`.
  Leaving Safari to `UnpolarIOS` fired `windows.onFocusChanged(-1)`
  (`observedWindowIds: [44, 44, -1, 44]`). After mutating durable App Group
  state to `rev = 2` (`off`), returning to Safari fired `window.focus`
  immediately (transitioning the page to
  `unpolar-023-state:inert:rev=2:off:stopAndReveal:window.focus`) followed
  `788 ms` later by `windows.onFocusChanged(44)`.

### 4. macOS Side-by-Side App + Visible Safari (`B3`)

- On `floor-mac` (`macOS 26.5.2`): leaving Safari to `UnpolarMacOS` fired
  `windows.onFocusChanged(-1)`; mutating durable App Group state to `rev = 2`
  (`off`) and returning focus to Safari fired both `windows.onFocusChanged(37)`
  and `window.focus`, refreshing the page to
  `unpolar-023-state:inert:rev=2:off:stopAndReveal`. An unfocused `ItemBatch`
  carrying stale `expectedEffectiveRevision = 1` was rejected natively with
  `stateTransition = stopAndReveal` and `returnedPreferencesRevision = 2`,
  broadcasting `stopAndReveal`.
- *iPadOS Split View:* not exercised in task `023` (`missing`, never implicitly
  supported; full-screen iPadOS return-to-Safari was verified in `B5`).

### 5. Live Cached Background + New Tab (`B4`)

- On **both** `floor-ipad` and `floor-mac`, Tab 1 (`active:rev=1:on`) and
  Tab 2 (`inert:rev=2:off`) shared the exact same live nonpersistent MV3
  background instance ID, proving Tab 2 ignored cached background state and
  read durable App Group state via fresh native `GetSiteStatus`.

### 6. Containing App Closed & Registration Negative Case (`B6`, `A3`)

- On **both** `floor-ipad` and `floor-mac` with the containing app terminated
  (`XCUIApplication.state == .notRunning` and zero running macOS app PIDs),
  Safari cold-launched `.appex`, read durable `rev = 1` (`on`) on
  `GetPageState`, and completed `b2-concurrent` (`holdMs = 500`, `serialized`).
  Teardown verified `FixtureCanary/` cleanup left `0` files (`leftover = 0`).
- **macOS `pluginkit` registration negative case:** When stale copies of
  `app.unpolar.macos.safari` from prior build directories remain registered in
  `pluginkit`, macOS Safari can load stale and current `.appex` bundles
  concurrently, producing duplicate content-script injection and `undefined`
  `runtime.sendMessage` replies until stale registrations are removed
  (`pluginkit -r`) and Safari restarts.
