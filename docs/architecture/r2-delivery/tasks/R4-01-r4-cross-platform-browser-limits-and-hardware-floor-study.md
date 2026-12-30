---
type: Issue
id: "R4-01"
trail: R4-PLAT
release: R4
repository: github.com/bajor/unpolar-architecture
depends_on: ["R3-08"]
owner_gate: true
execution_host: "any_with_bridge"
required_devices: ["floor-mac", "floor-windows", "floor-linux", "floor-android"]
status: Deferred
---
# R4-01. Desktop Chrome & Firefox (`Windows`, `Linux`, `macOS`) and Firefox for Android (`arm64`) limits study, hardware floors, and R4 build matrix gate

**[user requirement, 2026-12-26 UTC; amended 2026-12-27 UTC by [ADR-0093](../../adr/0093-r3-add-firefox-desktop-and-android-companion.md) and swapped to R4 by [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md); HARD R4 PRE-IMPLEMENTATION DESIGN & LIMITS GATE; [ADR-0089](../../adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md)]**
No R4 implementation card (`R4-02`..`R4-08`) may start until this research and
design gate is completed with empirical measurements (starting from R3's
already-optimized `unpolar-inference` engine) and explicitly approved by the
product owner. Scope covers **desktop Google Chrome (`Windows 11 x64`, `macOS
Apple Silicon`, `Linux x86_64`)** and **Firefox across every platform where
Firefox supports extensions (`Windows 11 x64`, `macOS Apple Silicon`, `Linux
x86_64`, and `Android arm64`)** alongside R1–R3 Apple+Safari. `Android ×
Chrome`, `iOS/iPadOS × Firefox`, `Edge`, `Windows 10` (EOL), other browsers,
and Flatpak/Snap Linux Chrome remain explicitly excluded.

**Non-blocking Android deferral rule [user requirement, 2026-12-27 UTC]:** if
`R4-01` finds that Android cannot meet feasibility, hardware-floor, loopback
`fetch`, store, or latency constraints and the owner explicitly defers Android
in `R4-01`, **that deferral MUST NOT block `R4-05`, `R4-08`, or desktop Chrome
+ Firefox delivery**: `R4-01` removes `"R4-06"` from `R4-05`'s `depends_on`
list, removes `"R4-07"` from `R4-08`'s `depends_on` list, AND removes
`"floor-android"` from `R4-05` and `R4-08`'s `required_devices` (with
`DEV-REACH-01` additionally honoring `optional_if_r4_01_deferred: true`), and
records a dated deferral note on `R4-06`/`R4-07` (keeping them `Deferred` outside R4 closure —
never falsely marked `Done` — so `next_ticket.py` stays truthful).

## Read first

- [ADR-0089](../../adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md),
  [ADR-0093](../../adr/0093-r3-add-firefox-desktop-and-android-companion.md),
  and [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)
- [Section 37: Cross-Platform Chrome and Firefox Limits and Native Builds (R4)](../../37-cross-platform-and-browser-limits.md)
- [ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md),
  [ADR-0076](../../adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md),
  [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md), and
  [ADR-0057](../../adr/0057-five-seconds-per-post.md)
- [Section 32: Model delivery constraints](../../32-secure-training-model-delivery.md)
- [`device-reachability.example.yaml`](../../specs/device-reachability.example.yaml),
  [`engine-build-config.example.yaml`](../../specs/engine-build-config.example.yaml), and
  [`engine-perf-matrix.example.yaml`](../../specs/engine-perf-matrix.example.yaml)
- [Gate catalog (`PLAT-01`, `DEV-REACH-01`, `SEC-01`, `PERF-13`, `BUILD-01`, `REL-01`)](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Owned floor device pool selection & `DEV-REACH-01` multi-OS reachability map (`ADR-0050`, `ADR-0076`, `ADR-0095`):**
   - Identify and register owned floor hardware in `device_pool` and
     `device-reachability.example.yaml` for R4 (alongside existing `floor-mac`
     and `floor-mobile`), explicitly covering worst-case common hardware:
     - `floor-windows` (Windows 11 x64 floor laptop **without a dedicated GPU**
       — CPU-only / integrated GPU; recording RAM, CPU ISA AVX2/AVX-512, iGPU
       Vulkan support, plus optional dGPU comparison row);
     - `floor-linux` (Linux x86_64 floor laptop **without a dedicated GPU** or
       dual-boot partition, distinct from `linux-opt-host` Ryzen 5 2600X + RTX
       2060; recording distro, kernel, native `.deb`/`.rpm` Chrome package,
       Firefox native/Snap/Flatpak packages, CPU ISA, and Mesa Vulkan iGPU
       support); and
     - **`floor-android` (owner-owned physical Android `arm64` phone)** —
       recording SoC/CPU ISA (`armv8.2-a+dotprod`), RAM, Android version,
       kernel page size (`4 KB` vs `16 KB`), and installed **release** Firefox
       for Android build.
   - Verify live `DEV-REACH-01` probes across every active `(executing_host ->
     target_device)` combination used by `R4-02`..`R4-08`.
2. **Desktop Chrome & Desktop Firefox MV3, Native Messaging, Snap/Flatpak, and AMO limits (`REQ-CROSS-PLATFORM-LIMITS`, `REQ-MULTI-BROWSER-EXTENSION`):**
   - **Chrome MV3:** measure and document Chrome Native Messaging lifecycle
     (open `chrome.runtime.connectNative()` port keepalive since Chrome 105,
     host crash/disconnect recovery, port-close -> 30 s idle service-worker
     teardown -> clean reconnect, in-flight cancellation), `allowed_origins`
     pinning to the single Chrome Web Store extension ID, conservative
     `<= 1,000,000`-byte host-to-extension framing (`PLAT-01`), Chrome Web
     Store policy requirements for `nativeMessaging`, exact required bundled
     host permissions (`x.com`, `instagram.com`), and R1's inherited
     `"optional_host_permissions": ["https://*/*"]` plus
     `scripting.registerContentScripts` restart persistence for user-pasted
     imported site documents ([ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)).
   - **Desktop Firefox MV3:** verify `background.scripts` (event page)
     lifecycle, fixed `browser_specific_settings.gecko.id`, host manifest
     `allowed_extensions` allowlisting, OS registration paths
     (`HKCU\SOFTWARE\Mozilla\NativeMessagingHosts\<name>`,
     `~/Library/Application Support/Mozilla/NativeMessagingHosts/`,
     `/usr/lib/mozilla/native-messaging-hosts/` or
     `/usr/lib64/mozilla/native-messaging-hosts/`), and explicit handling of
     ungranted/revoked MV3 `host_permissions` (`permissions.contains` /
     `permissions.request` + fail-open).
   - **Linux Snap & Flatpak Firefox portal study (do NOT copy Chrome's
     exclusion):** empirically measure Native Messaging on Ubuntu's default
     **Snap Firefox** (through `xdg-desktop-portal` `WebExtensions`) and
     **Flatpak Firefox** on `floor-linux` — latency, portal consent UX, crash
     recovery, and `.deb`/`.rpm` host interoperability — and record an explicit
     owner decision on Snap and Flatpak Firefox support (keeping Flatpak/Snap
     Chrome excluded).
   - **AMO `data_collection_permissions` & source-code submission decision
     (desktop AND Android):** do NOT blindly set `"none"`. Verify current AMO
     policy and decide whether sending post text from a web page to local
     `unpolar-host` (desktop) or the local Android companion app (`127.0.0.1`)
     requires declaring `websiteContent` in
     `browser_specific_settings.gecko.data_collection_permissions`, plus the
     exact AMO reviewer disclosure notes, `LEGAL-01` alignment, and AMO
     source-code submission requirements for bundled TypeScript builds.
3. **Firefox for Android (`floor-android`) empirical limits & design decisions (`section 37.3`, `ADR-0093`):**
   - **Loopback `fetch`, `Origin`, and `host_permissions` / CORS on release
     Firefox for Android:** empirically verify and measure `fetch` from the MV3
     **background script** (never content script) to `127.0.0.1:<port>` on the
     **release** Firefox for Android build on `floor-android` (not assuming
     WebSockets work due to Firefox Local Network Access reports), confirm
     whether Firefox sends `Origin: moz-extension://<uuid>` on background
     `fetch`, and lock the loopback permission/CORS choice (exact paired-origin
     CORS vs narrow `http://127.0.0.1/*` `host_permissions` without weakening
     `@unpolar/sites` website host scoping).
   - **Port-squatting-resistant loopback security protocol:** lock the pairing
     and mutual-authentication protocol (`127.0.0.1`-only bind with port
     selection + `EADDRINUSE` abort/alert + port inside the pairing payload,
     **PAKE (`SPAKE2`/`CPace`) OR `>= 128`-bit out-of-band secret** preventing
     offline brute-force during pairing, HMAC-SHA256 mutual authentication
     before sending any post text, strict `Host` and paired per-install random
     `moz-extension://<uuid>` `Origin` checks for web/DNS-rebinding defense,
     zero CORS `*`, payload size caps, and per-connection backoff without
     global DoS lockout).
   - **`INTERNET` permission zero-egress proof (`SEC-01`, `PLAT-01`):**
     lock both static (`network_security_config`, manifest/dep/bind audit) and
     dynamic (`floor-android` **per-UID** `0`-byte non-loopback capture) proofs
     that the companion app emits zero external network traffic despite
     declaring `android.permission.INTERNET`.
   - **Foreground service & lifecycle policy:** verify Google Play policy
     requirements for `foregroundServiceType="specialUse"` (and review form /
     demo video), persistent notification UX, and behavior across LMK/user
     kill, reboot, and battery saver / Doze (always fail-open).
   - **Android `arm64` engine, 16 KB pages, model delivery (`docs/32`), and
     `floor-android` performance baseline:**
     - Confirm `android-decision` (`aarch64-linux-android`, `backend-ggml-cpu`
       initially `[design choice]`) with `16 KiB` alignment (`Alignment::Page16K`
       and `-Wl,-z,max-page-size=16384`, resolving ADR-0085).
     - Compare the `071g`-locked vocabulary-trimmed `pico-t` model size
       (`40,000` EN+PL tokens, matching `ios-decision` per
       [section 36.2.1](../../36-custom-model-verification-and-import.md#3621-vocabulary-size-constraints-and-vocabulary-trimming-ios-and-other-platforms))
       against Google Play's `200 MB` base AAB limit and Play Asset Delivery
       limits, lock a
       `docs/32`-compliant zero-runtime-download delivery path (**`on-demand`
       strictly forbidden**; `install-time` pack, `fast-follow` with mandatory
       fail-open while pending, or direct signed APK fallback), verify
       `noCompress` + `16 KiB` GGUF offset alignment for direct `mmap` (vs an
       explicit decision on whether one-time `filesDir` extraction is allowed).
     - Measure on owned `floor-android` at EN and PL `1,200`-char worst-case
       posts (1–3 questions): **p95 per-post latency (`<= 5 s` budget)** split
       into extension + loopback `fetch`/HMAC IPC + Rust CPU inference, peak
       RSS/PSS and Android LMK behavior, cold-start latency, and thermal /
       battery drain. Lock both the Android hardware floor
       (`REQ-PLATFORM-FLOOR`: API level, `arm64-v8a`, `16 KiB` compat, RAM/ISA,
       clean refusal), minimum `gecko_android` version, and the authoritative
       `android-decision` per-model artifact file cap (`model_artifact_mib`)
       plus peak-memory admission metric and refusal cap (peak RSS/PSS and LMK
       headroom threshold consumed by `BYOM-02` / `BYOM-03`).
4. **Desktop OS performance baseline, signing, packaging, and hardware-floor decisions (`REQ-PLATFORM-FLOOR`):**
   - **No-dGPU worst-case latency measurement (`[assumption]` -> `[measured]`):**
     measure R3-optimized `backend-ggml-cpu` (AVX2/AVX-512) and
     `backend-ggml-vulkan` (iGPU and optional dGPU) latency, memory, cold-load
     overhead (including Windows Defender scan cost), and end-to-end **Chrome &
     Firefox MV3 extension + Native Messaging IPC** overhead on `floor-windows`
     (Windows 11 x64; EOL Windows 10 excluded) and `floor-linux` no-dGPU
     laptops at the EN+PL `1,200`-char worst-case workload (`ADR-0057`). Lock
     the R4 Vulkan/Android optimization candidate queue for `R4-05` from
     `R3-01`'s deferred Vulkan/Android OSIE entries. Dedicated CUDA remains in
     R6 (`ENG-R6-01`).
   - **Windows Authenticode digital signing & SmartScreen plan:** lock the
     Authenticode pipeline (`signtool verify /pa`) for the Windows 11 installer
     (registering both Chrome and Mozilla Native Messaging keys) and
     `unpolar-host.exe` (`R4-04`, `R4-08`), observing SmartScreen reputation on
     `floor-windows`.
   - **Linux packaging & manifest paths:** lock `.deb` and `.rpm` packages
     installing Chrome's `/etc/opt/chrome/native-messaging-hosts/` (Flatpak/Snap
     Chrome excluded) and Firefox's `/usr/lib{,64}/mozilla/native-messaging-hosts/`
     (plus Snap/Flatpak Firefox outcome from item 2).
   - Lock the **Windows and Linux user hardware floors, clean refusal
     mechanism, and authoritative per-model artifact file caps
     (`model_artifact_mib`) plus peak-memory admission metrics and refusal
     caps** (peak RSS and Vulkan VRAM/host budgets for `windows-decision` and
     `linux-decision`, required unconditionally for `BYOM-02` / `BYOM-03`
     regardless of whether a trimmed desktop variant is selected;
     confirming full-vocab `basal-omni-pico` as the desktop default, or
     recording an explicit owner-approved decision if constrained floor-laptop
     memory or installer budgets warrant a vocabulary-trimmed desktop variant
     qualified directly against its own untrimmed parent under `MODEL-05` and
     the `R4-01`-locked desktop profile budgets per
     [section 36.2.1](../../36-custom-model-verification-and-import.md#3621-vocabulary-size-constraints-and-vocabulary-trimming-ios-and-other-platforms),
     leaving `071b` scoped to R1 iOS `pico-t`)
     and the **macOS non-sandboxed Developer ID `arm64`-only `unpolar-host`
     DMG** (registering both Chrome and Firefox manifests).
5. **Architecture & spec updates (with explicit non-blocking deferral record):**
   - Record all measured limits and pinned market-share snapshots under
     `docs/measurements/` (never inventing numbers), record explicit
     owner-approved exclusions or deferrals for any OS lacking owned floor
     hardware or failing feasibility — **explicitly removing `"R4-06"` from
     `R4-05`'s `depends_on`, `"R4-07"` from `R4-08`'s `depends_on`, and
     `"floor-android"` from their `required_devices` and recording dated
     deferral notes on `R4-06`/`R4-07` if Android is owner-deferred so `R4-05`,
     `R4-08`, and desktop Chrome + Firefox are never blocked and no card is
     falsely marked `Done`** — and update
     [section 37](../../37-cross-platform-and-browser-limits.md),
     `docs/32-secure-training-model-delivery.md` (`bundled-default` profile
     list), `docs/specs/secure-delivery.schema.json` (profile & `min_os_versions`
     enums), `docs/specs/perf-matrix-record.schema.json` (profile/backend
     enums), `docs/specs/engine-build-config.example.yaml`, and
     `docs/specs/engine-perf-matrix.example.yaml` with the owner-approved R4
     profiles (`windows-decision`, `linux-decision`, `android-decision`) and
     device-pool entries.

## Verification and acceptance

- Every R4 target (`Windows`, `Linux`, `macOS` × Chrome/Firefox, plus
  `Android arm64 × Firefox`) has empirical measurement records under
  `docs/measurements/` or an explicit evidence-backed owner deferral.
- Desktop and Android hardware floors, authoritative per-model artifact file
  caps (`model_artifact_mib`) plus peak-memory metrics and refusal caps for
  each shipped non-Apple profile (`windows-decision`, `linux-decision`, and
  `android-decision` if not deferred), refusal behavior,
  backend choices, Snap/Flatpak Firefox decision, AMO
  `data_collection_permissions` decision, Android loopback security & model
  delivery design, macOS Developer ID helper design, and `R4-05` Vulkan/Android
  candidate list are owner-approved.
- `verify_architecture.py all` and `verify_performance_sync.py all` pass.

## Stop conditions

Do not start before R3 release closure (`R3-08`) is `Done`. Do not start
`R4-02`..`R4-08` without explicit owner sign-off on `R4-01`. Zero `Android ×
Chrome`, `iOS/iPadOS × Firefox`, `Edge`, `Windows 10`, BYOM,
training, collection, or paid-feature scope may enter R4 (R4 inherits R1's
imported site documents per [ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)).
