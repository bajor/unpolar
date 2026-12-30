---
type: Specification
status: Proposed
---
# 37. Cross-Platform Chrome and Firefox Limits, Native Builds, and Vulkan/Android Optimization (R4)

**[user requirement, 2026-12-26 UTC; amended 2026-12-27 UTC by [ADR-0093](adr/0093-r3-add-firefox-desktop-and-android-companion.md); [ADR-0089](adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md)]**
This chapter is the single home for **Release R4**, which focuses exclusively on
**(1) researching and empirically measuring the limits of desktop Google Chrome
(`Windows`, `macOS`, `Linux`) and Firefox across every platform where Firefox
supports extensions (`Windows`, `macOS`, `Linux`, and `Android`)** and
**(2) building, qualifying, and shipping native versions** over the R2/R3 modular
Rust engine (`github.com/bajor/unpolar-inference`,
[ADR-0074](adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md),
[ADR-0076](adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md)).

**Locked platform scope [user requirement, 2026-12-27 UTC]:** besides R1–R3's
**`iOS / iPadOS × Safari`** and **`macOS × Safari`**, R4 targets:
- **Desktop Google Chrome:** `Windows 11 x64`, `macOS (Apple Silicon)`, and
  `Linux (x86_64)` (native `.deb`/`.rpm` Chrome only; Flatpak/Snap Linux
  Chrome remains excluded);
- **Desktop Firefox:** `Windows 11 x64`, `macOS (Apple Silicon)`, and
  `Linux (x86_64)` (Snap/Flatpak Firefox Native Messaging via portal is
  empirically measured in `R4-01` before deciding support);
- **Mobile Firefox:** `Android (arm64)` via a dedicated local companion app
  with authenticated loopback HTTP (`127.0.0.1:<port>`), foreground service,
  and the Rust `unpolar-inference` engine.

**Explicit exclusions [user requirement, 2026-12-27 UTC]:**
- **`Android × Chrome`** (stock Google Chrome for Android smartphones does not
  support extensions),
- **`iOS / iPadOS × Firefox`** (WebKit-only, does not support extensions),
- **`Edge`**, **`Windows 10`** (EOL October 2025, no owned floor device),
  **Flatpak/Snap Linux Chrome**, and all other browsers/OSes.

*(Filename `docs/37-cross-platform-and-browser-limits.md` is kept unchanged for link stability per [ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md).)*

R4 ships **after `R3-08`** (inheriting R3's already-optimized Apple-first Rust engine and adding Windows/Linux Vulkan & Android `arm64` CPU optimizations in [`R4-05`](r2-delivery/tasks/R4-05-r4-windows-linux-vulkan-and-android-arm64-optimizations.md), gated by `DEV-REACH-01`). It is
100% Free & Open Source (Apache-2.0) and introduces zero BYOM, zero training,
zero data collection, zero iCloud/cloud sync, and zero paid features (`REL-01`,
while inheriting R1's user-pasted imported site documents and
`"optional_host_permissions": ["https://*/*"]` per
[ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)). Every R4 implementation card (`R4-02`..`R4-08`)
is blocked behind the hard owner design & limits gate
[`R4-01`](r2-delivery/tasks/R4-01-r4-cross-platform-browser-limits-and-hardware-floor-study.md).
**Non-blocking Android deferral rule:** if `R4-01` records an owner-approved
deferral of Android (due to missing owned `floor-android`, Firefox release
loopback restrictions, store/delivery walls, or unachievable `<= 5 s` p95),
that deferral **never blocks `R4-08` or desktop Chrome + Firefox delivery**:
`R4-01` removes `"R4-06"` from `R4-05`'s `depends_on`, `"R4-07"` from `R4-08`'s `depends_on`, and `"floor-android"` from their `required_devices` (with `DEV-REACH-01` honoring `optional_if_r4_01_deferred: true`) and records a dated
deferral note on `R4-06`/`R4-07` (keeping them `Deferred` outside R4 closure —
never falsely marked `Done` — so `next_ticket.py` stays truthful).

## 37.1 Supported OS × browser matrix and explicit exclusions

**[assumption — indicative late-2026 ranges to be pinned with exact monthly
snapshot exports in `R4-01` under `docs/measurements/`]** Market share
directions from [StatCounter Global Stats](https://gs.statcounter.com/)
(worldwide, Europe, and Poland; accessed 2026-12-26) and the
[Steam Hardware & Software Survey](https://store.steampowered.com/hwsurvey/)
(accessed 2026-12-26) anchor R4 prioritization:

- **Desktop OS share ([StatCounter Desktop OS WW](https://gs.statcounter.com/os-market-share/desktop/worldwide), late-2026 indicative ranges `[assumption]`):**
  Windows **~76%**, macOS **~15–16%**, Linux **~4–6%**. Within Windows desktop
  ([Steam Hardware Survey](https://store.steampowered.com/hwsurvey/),
  late-2026 indicative ranges `[assumption]`), Windows 11 64-bit leads (~73% of
  Steam OS share), 16 GB RAM (~41%) and 32 GB RAM (~37%) dominate, and GPU
  vendors split roughly NVIDIA ~72–73%, AMD ~19%, Intel ~8%.
- **Desktop browser coverage (`Chrome` + `Firefox`):** Google Chrome leads
  globally (**~65–70% WW**, **~58.0% EU**, **~58.2% PL** `[assumption]`),
  while adding desktop Firefox covers privacy-focused desktop users across
  Windows, macOS, and Linux (including Ubuntu's default Firefox install) by
  reusing the exact same TypeScript core, `@unpolar/sites` plugins, and Rust
  `unpolar-host` binary.
- **Why `Android × Firefox` is in scope while `Android × Chrome` and
  `iOS/iPadOS × Firefox` stay excluded [user requirement, 2026-12-27 UTC]:**
  stock Google Chrome for Android smartphones does not support browser
  extensions (**[verified]** via
  [Chrome Web Store Help](https://support.google.com/chrome_webstore/answer/2664769),
  accessed 2026-12-26), and Firefox on iOS/iPadOS does not support extensions
  (**[verified]** via
  [Mozilla Support: Add-ons in Firefox for iOS](https://support.mozilla.org/en-US/kb/add-ons-firefox-ios),
  accessed 2026-12-27). Selecting Firefox for Android (`[design choice]`;
  without `connectNative` for standard AMO add-ons `[assumption — verify in
  R4-01]`) gives Android users local filtering through a dedicated companion
  app and authenticated loopback transport
  ([section 37.3](#373-firefox-on-android-companion-app-loopback-security-and-store-limits)).

| Priority | OS × Browser combination | Status / Release | Extension | Local-inference bridge |
|---|---|---|---|---|
| Baseline | `iOS / iPadOS × Safari` | Shipped R1 / R2 | Safari Web Extension | Appex / `UnpolarEngine.xcframework` (`floor-mobile`) |
| Baseline | `macOS (Apple Silicon) × Safari` | Shipped R1 / R2 | Safari Web Extension | XPC helper + Metal Rust engine (`floor-mac`) |
| R4 (#1) | `Windows 11 x64 × Chrome` | **R4 target** | Chrome MV3 (CWS) | Native Messaging (`connectNative`, `allowed_origins`) -> Authenticode-signed installer + `unpolar-host` (`ggml-cpu` / `ggml-vulkan`) |
| R4 (#2) | `Windows 11 x64 × Firefox` | **R4 target** | Firefox MV3 (AMO, `background.scripts`) | Native Messaging (`connectNative`, `allowed_extensions`) -> same signed installer + `unpolar-host` (`HKCU\SOFTWARE\Mozilla\NativeMessagingHosts\<name>`) |
| R4 (#3) | `macOS (Apple Silicon) × Chrome` | **R4 target** | Chrome MV3 (shared) | Native Messaging -> Developer ID `arm64`-only DMG `unpolar-host` (R2/R3 Metal) |
| R4 (#4) | `macOS (Apple Silicon) × Firefox` | **R4 target** | Firefox MV3 (shared) | Native Messaging -> same `arm64`-only DMG `unpolar-host` (`~/Library/Application Support/Mozilla/NativeMessagingHosts/`) |
| R4 (#5) | `Linux (x86_64) × Chrome` (native `.deb`/`.rpm` only) | **R4 target** | Chrome MV3 (shared) | Native Messaging -> native `.deb`/`.rpm` `unpolar-host` (`/etc/opt/chrome/native-messaging-hosts/`; Flatpak/Snap Chrome excluded) |
| R4 (#6) | `Linux (x86_64) × Firefox` | **R4 target** | Firefox MV3 (shared) | Native Messaging -> same `.deb`/`.rpm` `unpolar-host` (`/usr/lib{,64}/mozilla/native-messaging-hosts/`); Snap/Flatpak portal measured in `R4-01` |
| R4 (#7) | `Android (arm64) × Firefox` | **R4 target** (non-blocking deferral allowed in `R4-01`) | Firefox for Android MV3 (`gecko_android`, AMO) | Background `fetch` -> authenticated HTTP `127.0.0.1:<port>` -> Android companion app foreground service -> `unpolar-inference` (`arm64` CPU, `16 KiB` pages) |
| Excluded | `Android × Chrome`, `iOS/iPadOS × Firefox`, `Windows 10` (EOL), `Edge`, other browsers, Flatpak/Snap Linux Chrome | **Excluded** | None | Android Chrome & iOS Firefox lack extension support; Windows 10 EOL; Edge/other browsers & Flatpak/Snap Chrome out of scope per owner decision |

Architectural leverage: **one shared pure TypeScript filtering core** and
bundled `@unpolar/sites` plugins (`x`, `instagram`) power every R4 extension
target (with thin browser-specific manifests and `NativeTransport` adapters);
**one cross-platform Rust Native Messaging host binary** (`unpolar-host`)
serves both Chrome and Firefox across all three desktop OSes; and **one shared
Rust inference engine** (`unpolar-inference`) serves desktop (`Windows`,
`macOS`, `Linux`) and `Android arm64`.

```text
Legend: --> IPC / runtime boundary; [ ] shared artifact across platforms.

DESKTOP (Chrome + Firefox)                 ANDROID (Firefox for Android)
  [Chrome MV3]        [Firefox MV3]         [Firefox Android MV3 content]
  (service_worker)    (background.scripts)                |
         \                 /                              v
     connectNative()   connectNative()      [Firefox Android MV3 background]
     (allowed_origins) (allowed_extensions)               |
           \             /                 fetch() -> HTTP 127.0.0.1:<port>
            v           v                  (paired + mutual HMAC auth)
        [unpolar-host] (Rust)                             v
                  |                        [Android app foreground service]
                  |                                       |
                  +-------------------+-------------------+
                                      v
                            [unpolar-inference]
         +--------------------+--------------------+--------------------+
         v                    v                    v                    v
   Windows x64       macOS Apple Silicon    Linux x86_64      Android arm64
 (ggml-cpu/vulkan)   (R2/R3 Metal, arm64)  (ggml-cpu/vulkan) (ggml-cpu, 16KB)
```

## 37.2 Desktop Chrome and Desktop Firefox limits researched in `R4-01`

Every R4 desktop target must pass an explicit, evidence-backed limits
investigation in `R4-01` before implementation (`R4-02`..`R4-08`) begins:

1. **Chrome MV3 & Native Messaging limits:**
   - **Message size caps ([verified]** via
     [Chrome Native Messaging docs](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging),
     accessed 2026-12-26**):** Chrome documents a **1 MB** maximum message
     size from native host to extension and **64 MB** from extension to native
     host. To stay strictly under both decimal `1 MB` and binary `1 MiB`
     interpretations, `unpolar-host` enforces a conservative **`<= 1,000,000`
     bytes** host-to-extension framing cap (`PLAT-01`, `R4-03`), and the
     Chrome host manifest pins `allowed_origins` strictly to the single Chrome
     Web Store extension ID (`R4-03`).
   - **MV3 Service Worker lifecycle ([verified]** via
     [Chrome Service Worker Lifecycle docs](https://developer.chrome.com/docs/extensions/develop/concepts/service-workers/lifecycle),
     accessed 2026-12-26**):** Since Chrome 105, an open
     `chrome.runtime.connectNative()` port keeps the MV3 service worker alive;
     idle termination (~30 s) occurs after the port closes, and individual
     events/requests remain subject to timeout ceilings. `R4-01` verifies
     host-crash/disconnect recovery, port-close -> 30 s idle worker teardown ->
     clean reconnection, in-flight request cancellation, and
     `REQ-REVEAL-PRECEDENCE` across host/worker restarts.
   - **Chrome Web Store policies:** review requirements for `nativeMessaging`,
     exact bundled site host permissions (`x.com`, `instagram.com`), and R1's
     `"optional_host_permissions": ["https://*/*"]` inherited for user-pasted
     imported site documents (`SITE-01`, `SITE-02`,
     [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md);
     zero `<all_urls>` in required permissions).
2. **Desktop Firefox MV3, Native Messaging, Snap/Flatpak portal, and AMO limits:**
   - **Shared `unpolar-host`, separate host manifest key (`allowed_extensions`):**
     Firefox Native Messaging spawns the exact same local Rust `unpolar-host`
     binary over 4-byte length-prefixed JSON `stdin`/`stdout` (also subject to
     a 1 MB host-to-extension message limit, satisfied by `unpolar-host`'s
     conservative `<= 1,000,000`-byte cap). However, Firefox host manifests
     require **`allowed_extensions`** listing the fixed Firefox add-on ID
     (`browser_specific_settings.gecko.id`), NOT Chrome's `allowed_origins`
     (**[verified]** via
     [MDN Native manifests](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/Native_manifests),
     accessed 2026-12-27).
   - **Host manifest registration paths (`R4-04`):**
     - **Windows 11 x64:** `HKCU\SOFTWARE\Mozilla\NativeMessagingHosts\<name>`
       written and removed cleanly by the same Authenticode-signed installer
       that registers Chrome's `HKCU\Software\Google\Chrome\NativeMessagingHosts`.
     - **macOS Apple Silicon:** `~/Library/Application Support/Mozilla/NativeMessagingHosts/`
       registered by the same Developer ID signed `arm64`-only DMG helper.
     - **Linux x86_64:** system-wide `/usr/lib/mozilla/native-messaging-hosts/`
       or `/usr/lib64/mozilla/native-messaging-hosts/` (distro-appropriate
       path installed by native `.deb`/`.rpm` packages; `~/.mozilla/native-messaging-hosts/`
       stays strictly for manual/developer installs).
   - **Firefox MV3 manifest dialect & ungranted `host_permissions`:**
     Firefox MV3 uses **`background.scripts`** (non-persistent event page)
     rather than Chrome's `service_worker`, and requires a fixed
     **`browser_specific_settings.gecko.id`** so Native Messaging
     `allowed_extensions` and AMO updates bind to a stable add-on identity.
     Unlike Chrome, Firefox treats MV3 `host_permissions` as user-revocable /
     potentially ungranted at install time (**[verified]** via
     [Mozilla Extension Workshop: Manifest V3 migration guide](https://extensionworkshop.com/documentation/develop/manifest-v3-migration-guide/),
     accessed 2026-12-27). The Firefox extension MUST explicitly check
     `browser.permissions.contains(...)`, surface a clear non-blocking status
     in the popup/badge when site access is not granted, provide a user-gesture
     grant flow (`browser.permissions.request(...)`), and **fail open** on any
     site lacking permission without throwing or stalling.
   - **Linux Snap and Flatpak Firefox (`R4-01` empirical decision — NOT copied
     from Chrome's exclusion):** Ubuntu ships Firefox as a **Snap** by default,
     and Snap Firefox routes Native Messaging through `xdg-desktop-portal`
     (`org.freedesktop.portal.WebExtensions` `[assumption — verify exact portal
     behavior in R4-01]`) rather than reading host filesystem manifests
     directly. Do **not** blindly copy the Flatpak/Snap
     exclusion that applies to Linux Chrome: `R4-01` must empirically measure
     Native Messaging on Ubuntu Snap Firefox (and Flatpak Firefox) on
     `floor-linux` — testing portal consent UX, startup latency, crash
     recovery, and `.deb`/`.rpm` compatibility — and only then decide whether
     Snap and/or Flatpak Firefox ship in R4 or require documented constraints.
   - **AMO `data_collection_permissions` & source-code submission (desktop AND
     Android):** Mozilla requires
     `browser_specific_settings.gecko.data_collection_permissions` in new AMO
     manifests. **Never blindly set `"none"`:** `R4-01` must verify against
     current AMO review policy whether sending extracted page post text from
     the extension to a local process outside the browser (desktop
     `unpolar-host` over `connectNative`, as well as Android companion app over
     `127.0.0.1` HTTP) requires declaring `websiteContent` in
     `data_collection_permissions`, and align AMO reviewer notes and `LEGAL-01`
     notices accordingly (making clear that zero data leaves the user's device,
     `REQ-NO-COLLECTION`). Because the extension bundles compiled TypeScript,
     `R4-01` also verifies AMO's source-code submission rules so `R4-08`
     uploads a reproducible source archive and exact build instructions with
     every AMO release.
3. **Desktop OS packaging, signing, and backend limits (`Windows`, `Linux`, `macOS`):**
   - **Windows 11 x64:** Supported Windows target is **Windows 11 x64**
     (Windows 10 reached EOL in October 2025 and has no owned floor device in
     `device_pool`, so it is excluded from R4 qualification). The Windows
     installer writes and cleanly removes both Chrome
     (`HKCU\Software\Google\Chrome\NativeMessagingHosts`) and Firefox
     (`HKCU\SOFTWARE\Mozilla\NativeMessagingHosts\<name>`) per-user registry
     entries. **Mandatory Authenticode digital code signing** applies to both
     the installer and `unpolar-host.exe` (`signtool verify /pa`, owned by
     `R4-04`): unsigned binaries trigger SmartScreen warnings immediately,
     while **[assumption]** Authenticode signing is necessary but not
     sufficient by itself because SmartScreen also scores file/publisher
     reputation; `R4-01` locks the signing pipeline/certificate choice and
     `R4-04`/`R4-08` verify actual SmartScreen behavior on `floor-windows`.
     Backend selection is strictly between `backend-ggml-cpu` (AVX2/AVX-512)
     and cross-vendor `backend-ggml-vulkan` (NVIDIA/AMD/Intel iGPU/dGPU),
     measuring idle daemon memory, Windows Defender cold-load scan latency,
     and locking an explicit user hardware floor (minimum RAM, CPU ISA,
     iGPU/CPU fallback, and clean startup refusal in `R4-01`). Dedicated CUDA
     remains in R6 (`ENG-R6-01`).
   - **Linux x86_64:** Same backend choice (`backend-ggml-cpu` or
     `backend-ggml-vulkan`) and native system packages **`.deb` and `.rpm`**
     at launch. Root `.deb`/`.rpm` packages install Chrome's system-wide
     manifest at `/etc/opt/chrome/native-messaging-hosts/` (**[verified]** via
     [Chrome Native Messaging docs](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging),
     accessed 2026-12-26) and Firefox's system-wide manifest at
     `/usr/lib/mozilla/native-messaging-hosts/` (or `/usr/lib64/mozilla/native-messaging-hosts/`
     per distro packaging conventions), never writing into user home
     directories from root packages. **Flatpak and Snap Google Chrome remain
     explicitly excluded at launch [user requirement, 2026-12-26 UTC]**,
     whereas **Snap and Flatpak Firefox** are decided strictly by `R4-01`'s
     portal measurement on `floor-linux`. `R4-01` confirms the exact manifest
     paths on `floor-linux` and locks the Linux user hardware floor and clean
     refusal mechanism.
   - **macOS Apple Silicon (`Chrome` & `Firefox`):** macOS App Sandbox wall —
     an App Store sandboxed macOS app cannot register or be spawned as an
     arbitrary Chrome or Firefox Native Messaging host. `R4-01` locks the
     non-sandboxed Developer ID signed `arm64`-only `unpolar-host` helper /
     DMG installer path reusing the R2/R3 Metal Rust engine and registering both
     Chrome (`~/Library/Application Support/Google/Chrome/NativeMessagingHosts`)
     and Firefox (`~/Library/Application Support/Mozilla/NativeMessagingHosts/`)
     manifests without compromising App Store compliance for the Safari app.
     Because DMG distribution has no App Store device-restriction manifest
     (`REQ-DEVICE-FLOOR`), `unpolar-host` is built strictly as a single-slice
     `arm64` (Apple silicon, macOS 26.0+) binary so the build itself enforces
     the Apple silicon floor.
4. **Worst-case no-dGPU laptop measurement & R4 optimization loop [user requirement, 2026-12-26 UTC]:**
   - **Unmeasured baseline (`[assumption]`):** the `<= 5 s` per-post (p95)
     target (`ADR-0057`) has **not yet been measured on Windows or Linux**.
     The realistic worst case for a large share of users is an **ordinary
     laptop without a strong / dedicated GPU** (CPU-only or weak integrated
     GPU).
   - **Mandatory floor-laptop profiling:** `floor-windows` and `floor-linux`
     in `device_pool` MUST include a representative **laptop without a
     dedicated GPU (no-dGPU floor laptop)** — not only a high-end GPU desktop
     — measured across both `ggml-cpu` and `ggml-vulkan` (iGPU where
     available) on EN and PL worst-case `1,200`-char posts.
   - **End-to-end breakdown & optimization inside R4:** `R4-01`..`R4-04`
     measure and attribute latency across three explicit stages —
     (a) **Chrome / Firefox MV3 extension overhead** (DOM extraction,
     content-script scheduling, service-worker/event-page wake & routing, JSON
     serialization),
     (b) **Native Messaging IPC & host lifecycle** (`stdin`/`stdout` framing,
     portal overhead if Snap Firefox is admitted, `unpolar-host` cold-start /
     Defender scan, persistent warm host reuse), and
     (c) **engine prefill + per-question inference** (`ggml-cpu` vs
     `ggml-vulkan`). Whenever no-dGPU floor measurements exceed `5 s` p95 (or
     extension/IPC overhead eats a material share of the budget), R4 runs a
     measurement-driven **optimization pass** across both the Windows/Linux
     engine profiles (`R4-02`) and the MV3 extensions + `unpolar-host`
     (`R4-03`). Desktop profiles (`windows-decision`, `linux-decision`,
     `macos-decision`) default to full-vocabulary `basal-omni-pico` (`248,320`
     tokens), while offline **vocabulary trimming**
     ([section 8.10](08-ml-architecture.md#810-one-training-derived-ios-model),
     [section 36.2.1](36-custom-model-verification-and-import.md#3621-vocabulary-size-constraints-and-vocabulary-trimming-ios-and-other-platforms))
     remains an explicitly available profile-level size/memory lever for
     constrained desktop hardware or installer-size caps if `R4-01`
     measurements warrant evaluating a trimmed variant (owner-approved,
     qualified directly against its own untrimmed parent under `MODEL-05` and
     the `R4-01`-locked desktop `PERF-13` / `PromptFitPort` budgets rather than
     reusing R1's iOS-only `071b` gate; mobile `android-decision` already uses
     vocab-trimmed `pico-t` by default below). If a hardware tier still cannot hit `<= 5 s` p95 after
     optimization, `R4-01`/`R4-08` raises the enforced `REQ-PLATFORM-FLOOR`
     or records an explicit owner-signed exception — never masking unmeasured
     or failing latency.
5. **Owned floor device pool rule ([ADR-0050](adr/0050-runpod-training-and-device-tests.md), [ADR-0076](adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md)):**
   `R4-01` names and registers owned floor hardware in `device_pool`
   (`floor-windows`, `floor-linux`, prioritizing no-dGPU laptops, and
   `floor-android` — an owner-owned physical Android phone — alongside
   existing `floor-mac`) for every OS admitted into R4 closure before any R4
   target enters blocking `PERF-13` release qualification. Any OS without
   owned floor hardware (or failing feasibility in `R4-01`, including Android)
   receives an explicit owner-approved exclusion or deferral in `R4-01` and
   remains `build-only` ("not measured") or deferred, so missing hardware or
   an unresolvable platform wall on one OS (specifically Android) never
   deadlocks `R4-05`, `R4-08`, desktop delivery, or R5.

## 37.3 Firefox on Android: companion app, loopback, security, and store limits

**[user requirement, 2026-12-27 UTC; [ADR-0093](adr/0093-r3-add-firefox-desktop-and-android-companion.md)]**
Ordinary Firefox for Android extensions do not have access to
`browser.runtime.connectNative` (`[assumption — verify current GeckoView /
Firefox for Android API status in R4-01]`). Running local
Rust inference on Android therefore requires a **dedicated local Android
companion app** paired with the Firefox for Android MV3 extension over
localhost HTTP:

```text
Legend: --> request/response boundary; [ ] process or script context.

  [Page DOM: x.com / instagram.com]
                 |
                 v
  [Firefox for Android content script]  (DOM extraction + dim/reveal only;
                 |                       NEVER calls 127.0.0.1 directly)
       browser.runtime.sendMessage()
                 v
  [Firefox for Android background script]  (holds pairing secret + HMAC auth;
                 |                          sole caller of fetch() to loopback)
     HTTP fetch() -> 127.0.0.1:<port>
     (Host + Origin check, mutual HMAC auth,
      bounded payload, zero CORS "*")
                 v
  [Android companion app: foreground service]  (ongoing notification,
                 |                              specialUse candidate)
          JNI / C-ABI (unpolar-ffi)
                 v
  [unpolar-inference (android-arm64 CPU)]  (16 KiB aligned ELF & arena,
                 |                          read-only mmap weights)
                 v
  [Calibrated decision JSON response] --> background --> content script
```

Every one of the eight engineering constraints below is mandatory across
`R4-01` (empirical study & owner decisions), `R4-06` (`android-decision`
engine profile in `unpolar-inference`), and `R4-07` (Android companion app,
authenticated loopback transport, Firefox for Android extension, and E2E in
`unpolar`):

1. **Transport (`fetch` from background only; no WebSocket assumption):**
   - All loopback HTTP calls (`http://127.0.0.1:<port>/...`) execute strictly
     inside the extension **background script**, **never** from a content
     script (preventing mixed-content blocks on HTTPS pages, page-context
     leakage of pairing secrets, and cross-origin exposure to website scripts).
   - **Do not assume WebSockets work on Firefox for Android:** `[assumption —
     verify in R4-01]` public reports indicate Firefox Local Network Access
     (LNA) restrictions can block WebSocket connections to `127.0.0.1` even
     from extensions. Design exclusively for bounded HTTP `fetch` request/
     response calls (with explicit per-request `AbortController` timeouts and
     cancellation).
   - **Mandatory release-channel verification on real hardware:** `R4-01` MUST
     empirically test and measure `fetch` from the MV3 background script to
     `127.0.0.1:<port>` on the **release** build of Firefox for Android on the
     owner's real `floor-android` phone (not solely Nightly or an emulator),
     confirming whether LNA prompts or blocks loopback `fetch` and measuring
     round-trip latency overhead.
2. **Loopback threat model and mandatory security controls (`PLAT-01`):**
   - **Threat model:** On Android, **any** installed app holding
     `android.permission.INTERNET` can open TCP connections to
     `127.0.0.1:<port>` (attempting to query the engine, probe active filters,
     or DoS inference), and a malicious app can bind `<port>` first to
     **impersonate** the Unpolar engine and harvest post text sent by the
     extension (port squatting / server spoofing).
   - **Mandatory controls enforced by `R4-07` and gated by `PLAT-01`:**
     1. **Bind strictly to `127.0.0.1` only and communicate port inside
        pairing:** the companion app binds strictly to `Ipv4Addr::LOCALHOST`
        (never `0.0.0.0`, `[::]`, or any non-loopback interface) using either
        an OS-assigned free ephemeral port (`127.0.0.1:0`) or a reserved port.
        If `bind()` returns `EADDRINUSE` during pairing, the companion app
        **aborts pairing immediately and alerts the user** rather than
        proceeding over a potentially squatted port. The bound port number is
        included inside the out-of-band pairing payload so the extension never
        assumes an unverified fixed port.
     2. **Port-squatting-resistant pairing (`PAKE` or `>= 128`-bit out-of-band
        secret):** a short human-typed pairing code used directly as an HMAC
        key is vulnerable to offline brute-force if a malicious local app
        squats on the port during pairing and captures the handshake
        transcript. `R4-01` locks one of two cryptographically sound options:
        - **Option A (`PAKE`):** a Password-Authenticated Key Exchange
          (`SPAKE2` or `CPace`) over the short one-time pairing code, ensuring
          a port-squatting attacker gets at most one online guess and cannot
          offline-crack the code from the transcript; OR
        - **Option B (out-of-band high-entropy secret):** a `>= 128`-bit
          cryptographically random pairing secret (plus bound port)
          transferred strictly out-of-band (e.g., copy-paste or local deep-link
          / QR code, never sent across the loopback port during pairing).
        Both sides persist the resulting shared secret locally (Android
        Keystore / encrypted local prefs in the companion app; `storage.local`
        in Firefox); re-pairing rotates and invalidates the previous secret.
     3. **Mutual authentication before sending any post text:** before any
        post text or filter question leaves the extension, the extension and
        companion app perform **mutual authentication** (HMAC-SHA256
        challenge-response with fresh nonces from both sides and authenticated
        per-request MACs with replay/timestamp/nonce checks). Because the
        extension verifies the server's HMAC proof *before* transmitting any
        post payload, a port-squatting rogue app cannot read post content;
        because the server verifies the extension's HMAC proof on every
        request, rogue local apps cannot invoke the engine or read filter
        state.
     4. **Strict `Host` and `Origin` validation + explicit CORS / loopback
        permission resolution (`R4-01`):**
        - *Threat-model boundary:* `Host` and `Origin` headers defend
          **strictly against web-page contexts (CSRF / cross-site fetch) and
          DNS rebinding**. Native Android apps can forge arbitrary HTTP
          headers; against other native Android apps, **cryptographic mutual
          authentication (PAKE / `>= 128`-bit secret + HMAC) is the sole
          security boundary**.
        - *Random Firefox UUID & `Origin` check:* Firefox generates a **random
          per-install UUID** in `moz-extension://<uuid>` (unlike Chrome's
          deterministic Web Store ID), so the companion app MUST NEVER
          hardcode an extension origin. `R4-01` empirically verifies on
          release Firefox for Android whether background `fetch` sends
          `Origin: moz-extension://<uuid>` and selects between:
          (a) **exact paired-origin CORS** (`Access-Control-Allow-Origin:
          moz-extension://<paired-uuid>` with preflight `OPTIONS` accepted
          strictly for that paired origin and rejected for all others), or
          (b) **narrow loopback permission** (`http://127.0.0.1/*` in the
          Android Firefox manifest, verifying whether Firefox MV3 grants it or
          requires user confirmation alongside bundled `@unpolar/sites`
          website host permissions). The server always rejects requests whose
          `Host` is not strictly `127.0.0.1:<port>` or whose `Origin` (when
          present / required by the `R4-01`-locked mode) does not equal the
          paired `moz-extension://<paired-uuid>`.
     5. **Zero wildcard CORS:** `Access-Control-Allow-Origin: *` is strictly
        forbidden (negative fixture in `PLAT-01`); reject any preflight or
        origin outside the single paired `moz-extension://<paired-uuid>`.
     6. **Strict payload size, concurrency, and per-connection rate limits:**
        reject request bodies exceeding the bounded batch cap (aligned with
        `storage_char_limit: 1,200` / `item_text_byte_cap: 2,400` and
        `<= 1,000,000` bytes framing ceiling), enforce strict header/read
        timeouts, cap concurrent connections and request rate, and apply
        **per-connection exponential backoff on auth failures** (NEVER a
        global lockout that would let a rogue local app permanently force the
        paired extension into fail-open DoS).
3. **Android `INTERNET` permission vs zero-egress proof (`SEC-01`, `PLAT-01`):**
   - Android requires `android.permission.INTERNET` in `AndroidManifest.xml`
     even to open local `127.0.0.1` loopback sockets. Declaring `INTERNET`
     must never weaken `REQ-NO-COLLECTION` or `SEC-01`.
   - **Static `PLAT-01` proof:**
     - `AndroidManifest.xml` declares only minimal required permissions
       (`INTERNET`, `FOREGROUND_SERVICE`, `FOREGROUND_SERVICE_SPECIAL_USE`,
       `POST_NOTIFICATIONS`), with a strict `network_security_config.xml`
       (defense-in-depth for outbound client calls: forbidding cleartext
       everywhere except `127.0.0.1` and trusting zero user/custom CAs; note
       that `network_security_config.xml` governs outbound client traffic only,
       not the inbound loopback server, so the primary zero-egress proof is the
       static dependency/bind audit plus dynamic per-UID `SEC-01` check below).
     - Dependency & code audits (`PLAT-01`) reject outbound HTTP client
       libraries, analytics/crash/telemetry SDKs, WebViews, or non-loopback
       socket calls in both Gradle and Rust dependencies, and verify the
       loopback server binds strictly to `127.0.0.1` (`Ipv4Addr::LOCALHOST`)
       with zero outbound `connect()` paths.
   - **Dynamic `SEC-01` proof (on-device / E2E):**
     - Automated `floor-android` verification captures **per-UID** network
       traffic / UID counters (e.g., `NetworkStatsManager` / `dumpsys netstats`
       filtered to the companion app's UID, or an isolated per-app VPN
       sinkhole) across the entire app lifecycle (cold launch, pairing, active
       Firefox browsing & inference, idle/background, error/disconnect paths)
       and asserts **`0` bytes for the companion app's UID** sent or received
       on any non-loopback interface (`wlan0`, `rmnet*`, etc. — strictly `0`
       egress off `lo`).
     - Release notes, Play Data Safety form (`Data Not Collected`), and
       `LEGAL-01` notices explicitly explain why `INTERNET` is declared solely
       for `127.0.0.1` loopback IPC with Firefox.
4. **Companion app lifecycle, foreground service, and fail-open behavior:**
   - **Foreground service type:** candidate **`specialUse`**
     (`android:foregroundServiceType="specialUse"` with
     `FOREGROUND_SERVICE_SPECIAL_USE` and mandatory `PROPERTY_SPECIAL_USE_FGS_SUBTYPE`
     justification). Because Google Play enforces strict policy review on
     `specialUse` foreground services (requiring a declaration form and
     demonstration video justifying why no standard FGS type fits `[assumption
     — verify current Play Console requirements in R4-01]`), `R4-01`
     must verify `specialUse` eligibility and review requirements against
     current Google Play policy before `R4-07` implements it.
   - **Persistent visible notification:** while the local inference engine is
     active, the foreground service displays an ongoing notification showing
     service status (e.g., active / idle) with a one-tap Stop/Pause action so
     the user retains explicit control (`REQ-AGENCY`).
   - **Process kill, reboot, and battery-saving / Doze / OEM behavior:**
     - *LMK / user swipe kill:* the companion process terminates cleanly; the
       Firefox extension detects connection refusal/timeout, marks the bridge
       unavailable, **fails open** immediately (all posts remain visible), and
       shows a non-intrusive status in the popup to restart the companion app.
     - *Device reboot:* the app does NOT silently auto-start inference in the
       background without explicit user action (or only if the user explicitly
       enables an opt-in restart toggle verified in `R4-01`); until started,
       Firefox fails open.
     - *Battery Saver / Doze / aggressive OEM killers:* the app detects
       restricted background/battery state, surfaces plain-language EN/PL
       guidance without coercing exemption, unloads/releases inference memory
       cleanly when stopped or idle-timed-out, and always **fails open** when
       throttled or paused.
   - **Fail-open invariant:** missing companion app, unpaired extension,
     stopped foreground service, authentication mismatch, or per-post timeout
     ALWAYS fails open (`REQ-LOCAL-INFERENCE`, `REQ-REVEAL-PRECEDENCE`).
5. **Android `arm64` Rust engine & resolution of ADR-0085 16 KiB page-size contradiction (`R4-06`):**
   - **Target & initial backend `[design choice]`:** `android-decision` targets
     `aarch64-linux-android` (`arm64-v8a` only; 32-bit `armeabi-v7a` is
     excluded) using **`backend-ggml-cpu`** initially (NEON / `armv8.2-a+dotprod`
     or `R4-01`-locked floor ISA). `Hexagon` NPU, Adreno `OpenCL`, and
     `WebGPU` are excluded from R4 and R4.
   - **16 KB (`16 KiB`) page-size resolution (amending [ADR-0085](adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)):**
     `ADR-0085` previously grouped Android with `x86_64` as a `4 KiB` page
     target (`Alignment::Page4K = 4_096`). Android 15+ devices and Google Play
     require native `arm64-v8a` libraries and memory-mapped buffers to be
     **16 KB (`16 KiB`) page-size compatible** (**[verified]** via
     [Android Developers: Support 16 KB page sizes](https://developer.android.com/guide/practices/page-sizes),
     accessed 2026-12-27). [ADR-0093](adr/0093-r3-add-firefox-desktop-and-android-companion.md)
     resolves this contradiction across two distinct layers:
     - *Arena & ELF `.so` layer (`R4-06`):* `android-decision` uses
       **`slab_align = Alignment::Page16K` (`16_384` bytes)** in `unpolar-core`
       / `unpolar-arena` (matching Apple Silicon; `Alignment::Page4K` remains
       strictly for `x86_64`), which works on both `16 KB` and `4 KB` Android
       kernels (`16_384 = 4 × 4_096`). All native `.so` artifacts
       (`libunpolar_ffi.so`, `libc++_shared.so`, etc.) are linked with
       `-Wl,-z,max-page-size=16384` and audited in `BUILD-01` / `PLAT-01` via
       `readelf -l` / `llvm-readelf` to prove every `PT_LOAD` segment has
       `Align >= 0x4000` (`16 KiB`), with zero hardcoded `4096` page
       assumptions.
     - *GGUF asset `mmap` alignment layer (`R4-07`):* `zipalign -P 16` aligns
       only uncompressed `.so` files, NOT arbitrary APK/PAD assets, while
       `mmap()` from an APK/asset-pack `AssetFileDescriptor` requires both
       uncompressed storage (`noCompress` / ZIP `STORE`) AND a file offset
       divisible by `16_384` bytes on 16 KB kernels. `PLAT-01` therefore adds a
       dedicated archive check verifying `STORE` compression + `16 KiB` offset
       alignment on bundled GGUF assets when mapped directly from APK/PAD.
6. **Model size, vocabulary trimming (`pico-t`), Google Play limits, and `docs/32` delivery compliance:**
   - **Model size & mobile vocabulary trim (`pico-t`):** `android-decision`
     ships the offline vocabulary-trimmed `pico-t` (`40,000` EN+PL tokens,
     matching `ios-decision` per
     [section 8.10](08-ml-architecture.md#810-one-training-derived-ios-model)
     and [section 36.2.1](36-custom-model-verification-and-import.md#3621-vocabulary-size-constraints-and-vocabulary-trimming-ios-and-other-platforms))
     rather than the full `248,320`-token `basal-omni-pico` (`774.23 MiB` Q8_0)
     to cut Play Asset Delivery / `filesDir` footprint, `mmap` page-in churn,
     and Android LMK memory pressure. Stock `pico-t` Q8_0 is `548.95 MiB` (`575,619,136`
     bytes **[measured, M-2026-11-24]**), and late-R1 `071c`–`071g` BF16->`Q4_K_M`/
     `Q5_K_M` `pico-t` will be smaller (`[assumption — exact size pinned by
     071e/071g]`), whereas Google Play's base AAB module download limit is
     `200 MB` (**[verified]** via
     [Android Developers: Play Asset Delivery](https://developer.android.com/guide/playcore/asset-delivery),
     accessed 2026-12-27 — well below either `pico-t` variant).
   - **Strict [section 32](32-secure-training-model-delivery.md) compliance:**
     across R1–R7, the app itself makes **zero network requests to download a
     model** (`REQ-NO-COLLECTION`, `SEC-01`, `docs/32`). Therefore:
     - **Play Asset Delivery `on-demand` asset packs are strictly FORBIDDEN**
       in R4 (because `on-demand` downloads are initiated at runtime by app
       code via Play Core API, violating `docs/32` and `SEC-01`).
     - **Candidate A (Google Play default): Play Asset Delivery
       `install-time` asset pack** — Google Play delivers the model pack
       atomically during store installation (zero app-initiated network calls,
       keeping `SEC-01` `0`-egress intact). If `R4-01` evaluates `fast-follow`
       (also Play-managed, not app-initiated), the companion app MUST **fail
       open** until the asset pack finishes arriving.
     - **Candidate B (fallback / direct distribution): signed direct APK**
       (e.g., immutable GitHub Releases) with an uncompressed (`noCompress`),
       `16 KiB`-offset-aligned GGUF asset ready for direct read-only `mmap`, if
       Play Asset Delivery limits, compression, or policy constraints block
       store delivery.
     - **`filesDir` extraction decision (`R4-01`):** if Play Asset Delivery
       cannot guarantee a `16 KiB`-aligned uncompressed GGUF offset for direct
       `AssetFileDescriptor` `mmap`, `R4-01` explicitly decides whether a
       one-time verified extraction to app-private `filesDir` (costing an extra
       ~`pico-t` disk footprint, e.g. ~`549 MiB` for Q8_0 or smaller for Q4,
       still mapped read-only via `mmap` with zero heap copy) is acceptable vs
       selecting Candidate B.
     - **Spec schema alignment (`R4-01`):** before `R4-06`/`R4-07` produce
       manifests or `PERF-13` baselines, `R4-01` extends profile enums in
       `docs/specs/secure-delivery.schema.json`,
       `docs/specs/perf-matrix-record.schema.json`, and `docs/32` to include
       all admitted R4 profiles (`windows-decision`, `linux-decision`,
       `android-decision`).
7. **AMO (`addons.mozilla.org`) metadata: `gecko_android` and
   `data_collection_permissions`:**
   - The Firefox extension manifest declares `browser_specific_settings.gecko.id`,
     `browser_specific_settings.gecko_android` (with the `R4-01`-verified
     minimum Firefox for Android version), and explicit
     `browser_specific_settings.gecko.data_collection_permissions`.
   - **Never default `data_collection_permissions` to `"none"`:** `R4-01`
     explicitly resolves whether sending post text from a web page to the
     local Android companion app over `127.0.0.1` (and to desktop
     `unpolar-host` over `connectNative`) constitutes transmission outside the
     browser requiring `websiteContent` under current AMO policy, recording
     the verified AMO guidance and required reviewer disclosure notes before
     `R4-03`/`R4-07`/`R4-08`.
8. **Hardware floor (`floor-android`) and mandatory measurements (`R4-01`,
   `R4-06`, `R4-07`):**
   - **`floor-android` MUST be an owner-owned physical Android phone**
     (`owned: true` in `device_pool`, [ADR-0050](adr/0050-runpod-training-and-device-tests.md),
     [ADR-0076](adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md)).
     Emulators and unowned devices never satisfy blocking `PERF-13`
     qualification.
   - `R4-01` measures on `floor-android` (EN and PL `1,200`-char worst-case
     posts at 1–3 active questions, matching mobile cap semantics):
     - **Per-post p95 latency (`<= 5 s` budget, [ADR-0057](adr/0057-five-seconds-per-post.md))**,
       broken down into extension extraction + background `fetch`/HMAC
       loopback IPC + Rust `android-arm64` CPU prefill & per-question compute;
     - **Memory footprint** (peak RSS / PSS / `mmap` clean vs dirty pages,
       companion app + foreground service overhead, behavior under Android LMK
       pressure alongside active Firefox tabs);
     - **Cold-start latency** (app/service start + model `mmap` + warmup);
     - **Thermal throttling & battery drain** over sustained scrolling;
     - **Release Firefox for Android `fetch` compatibility** on `127.0.0.1`.
   - **Explicit Android hardware floor (`REQ-PLATFORM-FLOOR`):** `R4-01` locks
     minimum Android API level, `arm64-v8a` ABI (`16 KiB` compatible), minimum
     RAM / CPU ISA (`armv8.2-a+dotprod`), and clean startup refusal on
     below-floor devices.
   - **Non-blocking deferral safeguard [user requirement, 2026-12-27 UTC]:**
     if `floor-android` is unavailable or `R4-01` measurements prove Android
     cannot meet `<= 5 s` p95, loopback `fetch`, security, or Google Play
     constraints, the owner may defer Android in `R4-01`. Deferring Android in
     `R4-01` removes `"R4-06"` from `R4-05`'s `depends_on`, `"R4-07"` from `R4-08`'s `depends_on`, and `"floor-android"` from their `required_devices` (with `DEV-REACH-01` honoring `optional_if_r4_01_deferred: true`) and records a dated
     deferral note on `R4-06`/`R4-07` (keeping them `Deferred` outside R4
     closure rather than falsely marking them `Done`), so it **never blocks
     `R4-08` or desktop Chrome + Firefox shipping**.

## 37.4 Invariants preserved across every R4 build (Chrome, Desktop Firefox, Android Firefox)

Every R4 build must preserve all core R1–R3 product and privacy invariants:

- **Local inference only (`REQ-LOCAL-INFERENCE`):** zero remote inference or
  cloud API calls (including `0` non-loopback egress on Android despite
  `android.permission.INTERNET`); fail-open when `unpolar-host` or the Android
  companion foreground service is absent, unpaired, stopped, or timed out.
- **5 s p95 per-post deadline (`REQ-EFFICIENCY`, [ADR-0057](adr/0057-five-seconds-per-post.md)):**
  currently **`[assumption]` (unmeasured on Windows, Linux, and Android)** —
  must be measured rigorously on EN and PL worst-case `1,200`-char posts on
  each OS's owned floor machine (no-dGPU floor laptops for `floor-windows` and
  `floor-linux`, `floor-mac`, and owner-owned `floor-android`) with the same
  visible-first + 3-below priority window and cache, and optimized in R4
  (`R4-02`/`R4-03`/`R4-04`/`R4-05`/`R4-06`/`R4-07`) whenever measurements exceed the
  budget.
- **Reveal precedence & per-site switches (`REQ-REVEAL-PRECEDENCE`, `REQ-SITE-CHOICE`):**
  stale replies never re-dim revealed posts; bundled `x` and `instagram`
  plugins from `github.com/bajor/unpolar-sites` behave identically across
  Safari, Chrome, desktop Firefox, and Firefox for Android.
- **Zero collection, zero sync, zero paid code (`REQ-NO-COLLECTION`, `REQ-CONFIG-SYNC`, `REQ-FREE`, `REQ-OPEN-SOURCE`):**
  no developer telemetry, no accounts, no cloud sync of filters, no BYOM (R5),
  no training (R6+), and 100% Apache-2.0 source code (inheriting R1's
  user-pasted imported site documents per [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)).
