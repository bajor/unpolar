---
type: ADR
status: Accepted
amends: "0076 (adds android-decision arm64 CPU profile and owner-owned floor-android to the R3/R4 engine performance matrix subject to non-blocking R3-01 deferral), 0085 (resolves Android page-size alignment contradiction: android-arm64 uses Alignment::Page16K = 16_384 bytes and 16 KiB-aligned ELF LOAD segments per Android 15+ / Google Play 16 KB page-size compatibility, while Alignment::Page4K stays strictly for x86_64), 0089 (reverses the blanket exclusion of Firefox and Android and the rejection of a separate Android companion app with loopback transport; expands R3 to add Firefox on Windows 11 x64, macOS Apple Silicon, Linux x86_64, and Android arm64 alongside desktop Google Chrome while keeping Android Chrome, iOS/iPadOS Firefox, Edge, Windows 10, other browsers, and Flatpak/Snap Linux Chrome excluded; adds R3-06 and R3-07 and allows R3-01 owner deferral of Android without blocking R3-05 or desktop release), 0091 (adds Android arm64 CPU to the R4 catalog-driven engine optimization target platforms alongside iOS/iPadOS, macOS, Windows 11 x64, and Linux x86_64 when Android is admitted by R3-05, while keeping Hexagon, OpenCL, WebGPU, and WASM excluded)"
amended_by: "0094 (adds R2 OPT-GUARD-01 hill-climbing guardrails and R4 Linux multi-track supervisor/frontier promotion R4-00a/R4-00b/R4-07b while preserving Android arm64 CPU in R4 qualification), 0095 (moves Firefox desktop + Android arm64 companion delivery to R4 R4-01..R4-08 and Android arm64 CPU optimization to R4-05 after R3 Apple-first engine optimization, preserving non-blocking Android deferral)"
---
# ADR-0093: Add Firefox (Desktop & Android companion) to Release R3, resolve Android 16 KiB page alignment, and include Android arm64 CPU in R4

## Context

**[user requirement, 2026-12-27 UTC]** Reviewing [ADR-0089](0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md)
and browser extension availability across desktop and mobile operating systems,
the product owner decided to expand **Release R3** to include **Firefox on
every platform where Firefox supports extensions**, while keeping desktop
Google Chrome in R3 and leaving R1 and R2 completely unchanged:

1. **Added in R3 [user requirement, 2026-12-27 UTC]:**
   - **Desktop Firefox:** `Windows 11 x64 × Firefox`, `macOS (Apple Silicon) ×
     Firefox`, and `Linux (x86_64) × Firefox`.
   - **Mobile Firefox:** `Android (arm64) × Firefox` via a dedicated local
     Android companion app exposing an authenticated loopback HTTP endpoint on
     `127.0.0.1:<port>` backed by a foreground service and the Rust
     `unpolar-inference` engine (`arm64`, CPU backend initially `[design choice]`).
2. **Kept in R3:** `Windows 11 x64 × Chrome`, `macOS (Apple Silicon) × Chrome`,
   and `Linux (x86_64) × Chrome` (native `.deb`/`.rpm` only; Flatpak/Snap Linux
   Chrome remains excluded). R1 and R2 (Apple + Safari) remain untouched.
3. **Still explicitly excluded [user requirement, 2026-12-27 UTC]:**
   - **`Android × Chrome`** (stock Google Chrome for Android smartphones does
     not support extensions, **[verified]** via
     [Chrome Web Store Help](https://support.google.com/chrome_webstore/answer/2664769),
     accessed 2026-12-26).
   - **`iOS / iPadOS × Firefox`** (Firefox on iOS/iPadOS runs on WebKit and
     does not support browser extensions **[verified]** via
     [Mozilla Support: Add-ons in Firefox for iOS](https://support.mozilla.org/en-US/kb/add-ons-firefox-ios),
     accessed 2026-12-27).
   - **`Edge`**, **`Windows 10`** (EOL), and all other non-Safari / non-Chrome /
     non-Firefox browsers.
4. **Reversal of prior ADR-0089 sub-decisions:** This ADR reverses strictly the
   clauses of [ADR-0089](0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md)
   that excluded Firefox and Android and rejected an Android companion app over
   loopback transport. All other ADR-0089 invariants (R1/R2 scope, release
   numbering, no-dGPU floor laptop measurements, Authenticode signing on
   Windows, native `.deb`/`.rpm` Linux Chrome, `arm64`-only macOS helper,
   zero BYOM/imported-sites/training/collection/paid features in R3) remain in
   effect.
5. **Contradiction in ADR-0085 on Android page size:**
   [ADR-0085](0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
   (and card `ENG-02a`) previously grouped Android with x86_64 as a `4 KiB`
   page-size target (`Alignment::Page4K = 4_096`). However, Android 15+ devices
   and Google Play's native-code compatibility policy require `arm64-v8a`
   native libraries (`.so`) and memory-mapped / arena allocations to support
   **16 KB (`16 KiB`) memory page sizes** (**[verified]** via
   [Android Developers: Support 16 KB page sizes](https://developer.android.com/guide/practices/page-sizes),
   accessed 2026-12-27: `ELF` `LOAD` segment alignment `16_384` bytes, zero
   hardcoded `4096` page-size assumptions). This contradiction must be resolved
   before R3 introduces `android-decision`.

## Decision

1. **Expand Release R3 to desktop Chrome + desktop Firefox + Firefox for Android
   [user requirement, 2026-12-27 UTC].**
   - **Desktop Firefox (`Windows 11 x64`, `macOS Apple Silicon`, `Linux x86_64`):**
     - Shares the pure TypeScript filtering core, bundled `@unpolar/sites`
       plugins (`x`, `instagram`), and the same cross-platform Rust Native
       Messaging host binary (`unpolar-host`) as desktop Chrome.
     - Ships a separate Firefox MV3 manifest using `background.scripts` (event
       page) instead of `service_worker`, a fixed `browser_specific_settings.gecko.id`,
       explicit handling of ungranted/revoked MV3 `host_permissions` (detecting
       missing site access cleanly, surfacing status/prompt via
       `permissions.request`, and failing open), and Native Messaging host
       manifests using `allowed_extensions` (keyed by the fixed Firefox add-on
       ID) rather than Chrome's `allowed_origins`.
     - Host manifest registration paths (`R3-04`):
       - Windows: `HKCU\SOFTWARE\Mozilla\NativeMessagingHosts\<name>`
       - macOS: `~/Library/Application Support/Mozilla/NativeMessagingHosts/`
       - Linux: `/usr/lib/mozilla/native-messaging-hosts/` or
         `/usr/lib64/mozilla/native-messaging-hosts/` (distribution-dependent
         system path for `.deb`/`.rpm` packages).
     - **Linux Snap / Flatpak Firefox is NOT auto-excluded:** because Ubuntu
       ships Firefox as a Snap by default and Snap Firefox routes Native
       Messaging through `xdg-desktop-portal` (`org.freedesktop.portal.WebExtensions`
       `[assumption — verify exact portal behavior in R3-01]`), `R3-01` must
       empirically measure Snap and Flatpak Firefox Native Messaging on
       `floor-linux` before deciding support for sandboxed Linux Firefox
       packages (whereas Flatpak/Snap Linux Chrome stays excluded).
     - **AMO `data_collection_permissions` & source-code submission (`R3-01`, `R3-05`):**
       do NOT blindly declare `"none"`. `R3-01` must verify against current AMO
       policy whether transmitting page post text to a local process outside
       the browser (`unpolar-host` on desktop or the Android companion app over
       loopback) requires declaring `websiteContent` in
       `browser_specific_settings.gecko.data_collection_permissions` on both
       desktop and Android, while documenting clearly that zero data leaves the
       user's device (`REQ-NO-COLLECTION`, `LEGAL-01`), and verify AMO's
       source-code submission requirements for bundled TypeScript builds
       (reproducible source archive + build instructions shipped in `R3-05`).
   - **Firefox on Android (`Android arm64 × Firefox`, full specification in
     [section 37.3](../37-cross-platform-and-browser-limits.md#373-firefox-on-android-companion-app-loopback-security-and-store-limits)):**
     - Because ordinary Firefox for Android extensions do not have
       `runtime.connectNative` (`[assumption — verify current GeckoView /
       Firefox for Android API status in R3-01]`), Android uses a dedicated
       local companion app:
       `content script -> extension background -> HTTP on 127.0.0.1:<port> ->
       Android app foreground service -> Rust engine (unpolar-inference) ->
       response`.
     - **Transport:** `fetch` strictly from the extension background script,
       never from content scripts. Do not assume WebSockets work (reports
       indicate Firefox Local Network Access can block WebSockets even from
       extensions `[assumption — verify in R3-01]`). `R3-01` must empirically
       measure `fetch` to `127.0.0.1:<port>` on the **release** build of
       Firefox for Android on the owner's real phone (`floor-android`).
     - **Loopback security boundary (`PLAT-01`, `SEC-01`):** because any app on
       Android with `INTERNET` can connect to `127.0.0.1:<port>` and another
       app could squat on the port to impersonate the engine (including during
       pairing), the loopback protocol must enforce: (1) bind strictly to
       `127.0.0.1` only (`127.0.0.1:0` OS-assigned ephemeral port or reserved
       port, aborting pairing and alerting on `EADDRINUSE`, with the chosen
       port carried inside the pairing payload); (2) **port-squatting-resistant
       pairing** via either a PAKE protocol (`SPAKE2`/`CPace`, preventing
       offline guessing of a human-entered short code by a rogue listener) OR
       an out-of-band `>= 128`-bit random secret transferred outside the
       loopback port; (3) **mutual authentication** (HMAC-SHA256
       challenge-response with fresh nonces) *before* sending any post text;
       (4) strict `Host` and paired per-install random `moz-extension://<uuid>`
       `Origin` validation (noting that `Host`/`Origin` defend only against
       web-page/DNS-rebinding contexts while native local apps can spoof
       headers, so cryptographic auth is the sole native-app boundary; `R3-01`
       verifies whether Firefox background `fetch` sends `Origin` and chooses
       between narrow `http://127.0.0.1/*` `host_permissions` vs exact
       paired-origin CORS); (5) zero wildcard CORS
       (`Access-Control-Allow-Origin: *` forbidden); and (6) strict payload
       size caps and per-connection rate-limiting/backoff (never a global
       lockout that lets a rogue app DoS the paired extension).
     - **Android `INTERNET` permission vs zero-egress proof (`SEC-01`,
       `PLAT-01`):** loopback sockets on Android require
       `android.permission.INTERNET`. `PLAT-01` (static manifest/network
       security config, bind-only-`127.0.0.1` audit, zero outbound HTTP client
       or telemetry dependencies) and `SEC-01` (dynamic on-device/E2E
       **per-UID** traffic isolation check proving `0` outbound bytes off
       `lo`/`127.0.0.1` for the companion app's UID) must prove zero external
       network egress despite declaring `INTERNET`.
     - **Companion app lifecycle:** foreground service (candidate type:
       `specialUse`, requiring Google Play policy declaration verified in
       `R3-01`), persistent visible notification, deterministic handling of
       LMK/user process kill, device reboot, and battery-saving / Doze / OEM
       restrictions. Missing app, unpaired state, stopped service, or timeout
       always **fails open** (`REQ-LOCAL-INFERENCE`, `REQ-REVEAL-PRECEDENCE`).
     - **Model delivery (`docs/32` compliance & `16 KiB` asset alignment):**
       `R3-01` checks the active model file size (`pico-t`) against Google
       Play's `200 MB` base-module limit and Play Asset Delivery limits
       (**[verified]** via
       [Android Developers: Play Asset Delivery](https://developer.android.com/guide/playcore/asset-delivery),
       accessed 2026-12-27), explicitly forbids `on-demand` asset packs
       (app-initiated downloads violate [section 32](../32-secure-training-model-delivery.md)),
       requires fail-open while waiting if `fast-follow` is ever considered,
       verifies both `noCompress` (`STORE`) and `16 KiB`-aligned GGUF offsets
       when mmap'd directly from APK/PAD (because `zipalign -P 16` aligns `.so`
       files, not arbitrary assets), and decides whether a one-time `filesDir`
       extraction fallback is permitted if direct `16 KiB` asset `mmap` is
       blocked. `R3-01` also extends profile enums in
       `docs/specs/secure-delivery.schema.json`,
       `docs/specs/perf-matrix-record.schema.json`, and `docs/32` for all
       admitted R3 profiles (`windows-decision`, `linux-decision`,
       `android-decision`).
     - **AMO Android metadata:** Firefox manifest declares `gecko_android` and
       the `R3-01`-resolved `data_collection_permissions`.
     - **Hardware floor (`floor-android`):** `floor-android` must be an
       **owner-owned physical Android phone** (`owned: true` in `device_pool`,
       [ADR-0050](0050-runpod-training-and-device-tests.md),
       [ADR-0076](0076-r2-engine-platforms-and-per-configuration-performance-matrix.md)),
       measuring EN+PL `1,200`-char p95 latency (`<= 5 s` budget), peak
       RSS/PSS and LMK behavior, cold-start cost, and thermal/battery behavior.
2. **Resolve the ADR-0085 Android page-size contradiction (`16 KiB` on Android
   `arm64`) [design choice].**
   - Amends [ADR-0085](0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
     and [`ENG-02a`](../r2-delivery/tasks/ENG-02a-rust-type-level-design-and-typestates.md):
     the `android-decision` profile (`aarch64-linux-android`, `arm64-v8a`) uses
     `backend-ggml-cpu` initially `[design choice]` and requires **`16 KiB`
     page alignment** — `slab_align = Alignment::Page16K` (`16_384` bytes) in
     `unpolar-core` / `unpolar-arena` and `16 KiB`-aligned ELF `LOAD` segments
     (`-Wl,-z,max-page-size=16384`, verified by `readelf -l` / `llvm-readelf`
     in `BUILD-01` and `PLAT-01`). Because `16_384` is a multiple of `4_096`,
     `16 KiB` alignment runs cleanly on both `16 KB` Android 15+ kernels and
     legacy `4 KB` Android kernels without runtime branching.
     `Alignment::Page4K` (`4_096`) stays exclusively for `x86_64` targets.
3. **Add R3 backlog cards `R3-06` and `R3-07`, update `R3-01`/`R3-03`/`R3-04`/`R3-05`,
   and protect desktop delivery from Android deferral.**
   - **`R3-06` (`github.com/bajor/unpolar-inference`, trail `R3-PLAT`,
     `depends_on: ["R3-01"]`):** `android-decision` (`aarch64-linux-android`,
     `backend-ggml-cpu`, `16 KiB` ELF & arena alignment, `BUILD-01`/`MOD-01`/
     `TOK-02`/`MODEL-05`, and `PERF-13` baseline on owned `floor-android`).
   - **`R3-07` (`github.com/bajor/unpolar`, trail `R3-EXT`,
     `depends_on: ["R3-03", "R3-06"]`):** Android companion app (foreground
     service, model delivery, `127.0.0.1` authenticated loopback server,
     `SEC-01`/`PLAT-01` zero-egress proofs), Firefox for Android MV3 extension
     packaging (`gecko_android`, background-only `fetch`,
     `data_collection_permissions`), and end-to-end qualification on
     `floor-android`.
   - **`R3-05` (`depends_on: ["R3-04", "R3-07"]`):** adds AMO publication
     (desktop + Android if admitted) and Android companion app distribution
     alongside Chrome Web Store and desktop installers.
   - **Non-blocking Android deferral rule [user requirement, 2026-12-27 UTC]:**
     if `R3-01` determines that Android cannot ship in R3 (e.g., missing owned
     `floor-android`, Firefox release LNA blocking loopback `fetch`, Google
     Play `specialUse` / asset-delivery wall, or unachievable `<= 5 s` p95) and
     the owner records an explicit Android deferral in `R3-01`, **that deferral
     must NOT block `R3-05` or desktop Chrome + Firefox delivery**. To preserve
     truthful DAG status semantics in `next_ticket.py` / `verify_architecture.py`
     (never marking unbuilt cards as `Done`), `R3-01` (which edits
     `unpolar-architecture`) removes `"R3-07"` from `R3-05`'s `depends_on`
     list, updates `R3-06` and `R3-07` with a dated deferral note pointing
     to `R3-01` (keeping them `Deferred` for a future release rather than R3
     closure, or `Withdrawn` if permanently dropped), and leaves `R3-05`
     unblocked to ship the admitted desktop matrix and unlock R4.
4. **Include `Android arm64 CPU` in Release R4 engine optimization [user
   requirement, 2026-12-27 UTC].**
   - Amends [ADR-0091](0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md),
     [section 38](../38-r4-engine-optimization.md), `REQ-ENGINE-OPT-CATALOG`,
     and R4 backlog cards (`R4-01`, `R4-02`, `R4-03`, `R4-04`, `R4-05`,
     `R4-07`, `R4-08`) to include **`Android arm64 CPU`** (`android-decision`
     on owned `floor-android` when admitted by `R3-05`) in the R4
     catalog-driven engine optimization matrix alongside `iOS/iPadOS` ARM64
     CPU, `macOS` Metal/CPU, `Windows 11 x64` CPU/Vulkan, and `Linux x86_64`
     CPU/Vulkan.
   - **`Hexagon` NPU, `OpenCL` (Adreno / host-pointer), `WebGPU`, `WASM`, and
     `SYCL` remain strictly excluded** from R3 and R4 (and dedicated `CUDA`
     stays in R6 `ENG-R6-01`).

## Consequences

- `R1` and `R2` product scopes, gates, and the June 2027 DSS talk milestone
  remain unchanged (`ENG-02a` only updates the Android `arm64` page-alignment
  label from `4 KiB` to `16 KiB`, with zero impact on R2 Apple/Linux builds).
- Release identifiers remain `{R1, R2, R3, R4, R5, R6, R7, R8}` with zero
  release renumbering.
- Desktop Chrome and desktop Firefox reuse one pure TypeScript core, one
  bundled `@unpolar/sites` package, and one Rust `unpolar-host` binary,
  differing only in extension manifest dialect (`service_worker` vs
  `background.scripts` + `gecko.id`), host-permission UX, host manifest
  allowlist (`allowed_origins` vs `allowed_extensions`), and OS registration
  paths.
- Android adds a cleanly isolated companion-app + loopback-security +
  `android-decision` (`16 KiB` `arm64` CPU) track (`R3-06` -> `R3-07`) that
  shares the same Rust engine and `@unpolar/sites` core, is strictly gated by
  empirical `R3-01` measurements on owned `floor-android`, and can be
  owner-deferred in `R3-01` without delaying desktop R3 or R4.
- Historical ADRs (`0076`, `0085`, `0089`, `0091`) keep their original
  historical text and receive only `amended_by: "0093 ..."` annotations.

Acceptance: `ADR-0093` is accepted; `0076`, `0085`, `0089`, and `0091` carry
only `amended_by` updates; `docs/37`, `R3-01`..`R3-07`, `R4-01`/`R4-07` (and
affected R4 cards), `docs/02`, `docs/20`, `docs/r2-delivery/README.md`,
`linear_plan.py`, and all remaining Firefox/Android references are consistent;
`verify_architecture.py all`, `next_ticket.py --check`, `linear_plan.py`, and
`verify_performance_sync.py all --branch-safe` (on the feature branch) plus
strict `verify_performance_sync.py all` (on `main` after syncing
`unpolar-performance`) pass with zero errors.
