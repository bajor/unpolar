# Isolated Safari Fixture Route (Task 020a)

Authoritative route record for real-Safari synthetic fixture testing in
`github.com/bajor/unpolar` (`020a`, `020a-bdd`, `SITE-01`, `REL-01`).

## Qualified Endpoint and Test Inputs

- **Loopback host:** `127.0.0.1` (`NWEndpoint.Host.ipv4(.loopback)` only; never
  `0.0.0.0`, which triggers an iPadOS Local Network permission prompt and blocks
  unattended `device-lab` runs).
- **Fixed port:** `41973` (port `0` ephemeral bindings are rejected at type
  construction in `FixtureLoopbackEndpoint` so Safari's persisted one-time
  loopback permission survives across repeated test runs, matching the fixed
  origin check in `fixtureCanary.ts`).
- **In-process fixture host:** `platform/apple/shared/UITests/SafariFixtureHost.swift`
  compiled strictly into `UnpolarIOSUITests` and `UnpolarMacOSUITests` (never
  linked into `Unpolar.app`, `.appex`, `.xpc`, or `UnpolarBundledModel.framework`).
  Serves synthetic-only HTML pages (`/` and `/feed`) with
  `Cache-Control: no-store` and
  `Content-Security-Policy: default-src 'self'; connect-src 'none'; img-src 'none'; script-src 'none'`.
- **Owned test inputs (`platform-web-extension`, `OWN-01`):**
  - `platform/web-extension/test/fixtures/fixture-catalog.json` (`testOnly: true`,
    `syntheticOnly: true`; never listed in `modules.yaml` `sites` or the live
    production site catalog).
  - `platform/web-extension/test/fixtures/manifest.fixture.json` (test-only
    overlay merged onto production `platform/web-extension/manifest.json` during
    the Debug fixture build: `host_permissions: ["http://127.0.0.1/*"]` —
    WebExtensions match patterns forbid port numbers while `fixtureCanary.ts`
    enforces port `41973` — plus `content_scripts` loading `content.js` and
    `fixture-canary.js`; inherits `manifest_version: 3`,
    `permissions: ["nativeMessaging", "storage", "tabs"]`, and non-persistent
    `background.scripts: ["background.js"]`, with zero `<all_urls>` and zero
    `optional_host_permissions`).
  - `platform/web-extension/test/fixtures/fixtureCanary.ts` bundled alongside
    task-019 `content.js` into `build/web-extension-fixture/fixture-canary.js`
    strictly for Debug/Test builds. Reads zero page content, sends zero network
    or native messages, and emits one write-only accessible marker
    (`unpolar-fixture-inert-loaded`).
- **Debug/Test vs Release build separation (`A3`, `SITE-01`, `REL-01`):**
  - Both configurations use the exact same native build tooling
    (`tools/repo/web_extension_build.mjs`,
    `platform/web-extension/copy-extension-resources.sh`, `project.yml`).
  - `Debug` (`UNPOLAR_SAFARI_FIXTURE_ROUTE=YES`) embeds
    `build/web-extension-fixture/manifest.json` and `fixture-canary.js` plus the
    `#if DEBUG` launch-argument App Group temp-directory override
    (`--unpolar-fixture-mode`, `--unpolar-app-group-temp-dir`) for unsigned macOS
    XCUITest on hosted `macos-26`.
  - `Release` (`UNPOLAR_SAFARI_FIXTURE_ROUTE=NO`) embeds only production
    `platform/web-extension/dist/` with zero fixture hosts, zero `http://`
    permissions, zero `fixture-canary.js`, and zero Debug launch-argument tokens.
    `tools/repo check-web-extension`, `tools/repo check-release`, and
    `tools/repo check-apple` fail closed on any leaked fixture permission, site,
    or resource in Release (`B2`, `B3`).

## Permissions and Teardown (Verified on Floor Hardware)

| Configuration / Destination | Declared Manifest Permissions | Verified Safari Site Permission | Verified Teardown |
|---|---|---|---|
| `Release` (iOS/iPadOS & macOS) | `nativeMessaging`, `storage`, `tabs` (zero `host_permissions` until `045a`; zero `optional_host_permissions` in R1) | None (`127.0.0.1` absent and rejected by `SITE-01`/`REL-01`) | Not applicable |
| `Debug` on `floor-mac` (`Mac16,12`, macOS 26.5.2, real macOS Safari) | `nativeMessaging`, `storage`, `tabs`, `host_permissions: ["http://127.0.0.1/*"]` | Unpolar Safari extension enabled once in Safari Settings and granted `Always Allow` on `127.0.0.1`; verified across consecutive `testSafariLoadsInertFixtureContentScriptAcrossRepeatedRuns` runs with zero re-prompting (per-run timings recorded in Trail/handoff evidence) | `SafariFixtureHost.stop()` awaits `NWListener` `.cancelled` on the listener queue, closes active connections, and frees `127.0.0.1:41973` immediately (verified by consecutive host re-bind and loopback-only request logs) |
| `Debug` on `floor-mobile` (`iPad Air M3`, `iPad15,3`, iPadOS 27.2.1 `24B156`, real iPadOS Safari over local network) | `nativeMessaging`, `storage`, `tabs`, `host_permissions: ["http://127.0.0.1/*"]` | Unpolar Safari extension enabled once in Settings and granted `Allow` (`Zezwalaj`) on `127.0.0.1`; verified across Safari restarts and consecutive `testSafariLoadsInertFixtureContentScriptAcrossRepeatedRuns` runs with zero re-prompting and zero iPadOS Local Network prompt (per-run timings recorded in Trail/handoff evidence) | `SafariFixtureHost.stop()` awaits `NWListener` `.cancelled` on the listener queue, closes active connections, and frees `127.0.0.1:41973` immediately (verified by `testLoopbackFixtureHostServesSyntheticPageAndTearsDownCleanly` and loopback-only request logs) |

## R1 Journey Usage and Sealed-Release Qualification

Every downstream R1 browser journey uses this route for synthetic DOM runs, while
sealed-release qualification for **both X and Instagram**
([ADR-0062](architecture/adr/0062-r1-bundles-x-and-instagram.md)) is assigned to
active R1 tasks **`075`** and **`079`**, replacing withdrawn tasks `049` and
`059` ([ADR-0064](architecture/adr/0064-architecture-review-hardening.md),
[ADR-0081](architecture/adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)),
before release tasks **`063`** and **`064`** consume their evidence.

| Task | How It Uses the `020a` Fixture Route | Qualification Scope |
|---|---|---|
| `021` | Drives content-to-background-to-native request/reply adapters against synthetic pages served on `127.0.0.1:41973` with the containing app closed, asserting trusted sender/origin validation, timeouts, and stale/duplicate reply handling | Synthetic loopback fixture (`Debug`) |
| `022` | Executes `make apple-smoke` and native `XCUITest` journeys (`SMK-01`) over `127.0.0.1:41973` for inert launch, absent consent, and typed bridge responses on simulator and macOS | Synthetic loopback fixture (`Debug`) |
| `023` | Runs the narrow Safari lifecycle canary on `127.0.0.1:41973` to verify popup access, `permissions.contains`, badge visibility, nonpersistent background restarts, and visibility/focus freshness on physical floor devices (`floor-mobile`, `floor-mac`) | Physical Safari lifecycle qualification on loopback fixture (`Debug`) |
| `042` | Verifies R1 local-inference informed-consent gating in Safari on `127.0.0.1:41973`: zero extraction or inference before acceptance and immediate `stopAndReveal` on withdrawal | Synthetic loopback fixture (`Debug`) |
| `043` | Verifies per-site and global site-choice controls (`SITE-01`) from both app and popup against synthetic fixture tabs on `127.0.0.1:41973` | Synthetic loopback fixture (`Debug`) |
| `044` | Verifies extension popup status wording, site toggles, and reveal-on-disable behavior against synthetic pages on `127.0.0.1:41973` | Synthetic loopback fixture (`Debug`) |
| `050` | Exercises bounded extraction, dim/reveal presentation, and reveal precedence (`REQ-REVEAL-PRECEDENCE`) on synthetic feed DOM fixtures served on `127.0.0.1:41973` without real accounts or production hosts | Synthetic loopback fixture (`Debug`) |
| `075` | Runs synthetic end-to-end dim/reveal and site-switching journeys on `127.0.0.1:41973` during development, and owns **sealed-release qualification for both X and Instagram** (dim/reveal and independent site switching, replacing withdrawn `049`/`059`, `ADR-0062`/`ADR-0064`/`ADR-0081`) on the sealed Release candidate before `063`/`064` | Synthetic loopback fixture (`Debug`) + **sealed-release X & Instagram qualification** (`@release`, before `063`/`064`) |
| `079` | Runs repeatable synthetic 200-item scroll benchmarks (`PERF-02`, `PERF-06`, `PERF-10`) over `127.0.0.1:41973` during unplugged battery/thermal runs, and owns **sealed-release scroll performance qualification for both X and Instagram** (replacing withdrawn `049`/`059`, `ADR-0062`/`ADR-0064`/`ADR-0081`) sharing the exact compiled binary and model payload before `063`/`064` | Synthetic loopback fixture (`Debug` / signed test harness) + **sealed-release X & Instagram scroll qualification** (`@release`, before `063`/`064`) |

## Task 021 Native Bridge Qualification and Recorded Platform Gap

- **Synthetic bridge probe paths (Debug only):** `SafariFixtureHost` additionally
  serves `/bridge-probe` (`B1`/`A2`: sends typed `GetPageState` -> background
  `GetSiteStatus` -> `.appex` `SafariWebExtensionHandler` -> `GetSiteStatusResponse`
  -> `PageStateResponse` with per-run correlation `req-safari-b1-<runSuffix>`
  derived from optional `?probeRun=<runSuffix>`, defaulting to `1`, while the
  containing app is terminated) and `/bridge-origin-mismatch` (`B2`: sends
  `GetPageState` with a spoofed self-declared origin `https://x.com` from
  `127.0.0.1:41973`, rejected as `origin_mismatch` by the background's trusted
  `sender` check).
- **Recorded Safari native-boundary platform gap (`B2` Acceptance):**
  Verified against `MacOSX26.5.sdk` and `iPhoneOS26.5.sdk`
  (`SafariServices/SFSafariApplication.h`), `NSExtensionItem.userInfo` on the
  Safari Web Extension native boundary provides only `SFExtensionMessageKey` and
  `SFExtensionProfileKey` — Safari does not supply an OS-attested web-page origin
  key to `SafariWebExtensionHandler`. Web-page origin attestation is therefore
  enforced fail-closed at the `content -> background` boundary via Safari's
  trusted `runtime.MessageSender` (`sender.id`, `sender.origin`, `sender.url`,
  `sender.tab.url`), while `NativeBridgeHandler` enforces `trustedOrigin` and
  `ItemBatch.domain` parity whenever supplied (failing closed with
  `origin_unavailable` under `.requireVerifiedOrigin`). Only the signed
  extension's own background process can invoke `sendNativeMessage`.
