---
type: ADR
status: Accepted
amends: "0076 (opens dedicated R3 desktop Chrome cross-platform limits study and native builds on Windows, macOS, and Linux beyond Apple+Safari while explicitly excluding Android, Edge, Firefox, and Flatpak/Snap Linux Chrome; Windows/Linux R3 select between ggml-cpu and ggml-vulkan while dedicated CUDA stays in R5 ENG-R5-01), 0081, 0084, 0085 (shifts post-R2 SingleSlotKvTruncate / BYOM / ANE references to R4 and generalizes PrefixReuseStrategy::MacSystemPrefix3Slot to SystemPrefix3Slot gated fail-closed by per-profile allow_system_prefix_slot: bool, default false), 0086, 0087, 0088 (shifts every release after R2 by +1: former R3->R4 BYOM/ANE/imported sites, former R4->R5 open model tuning & CUDA, former R5->R6 opt-in local pair collection/attribution/generalization guard, former R6->R7 sketch optional one-time paid automation; opens new Release R3 for desktop Chrome cross-platform limits research and native builds so release identifiers become {R1, R2, R3, R4, R5, R6, R7})"
amended_by: "0091 (inserts Release R4 for catalog-driven engine optimization after R3-05 and shifts former R4..R7 to R5..R8 so release identifiers become {R1, R2, R3, R4, R5, R6, R7, R8}; R3 desktop Chrome scope and R3-01..R3-05 remain unchanged except R3-05 now unlocks R4), 0093 (reverses the Firefox and Android exclusion and the rejection of an Android companion app with loopback transport; adds Firefox on Windows 11 x64, macOS Apple Silicon, Linux x86_64, and Android arm64 alongside desktop Chrome in R3, adds R3-06 and R3-07 with non-blocking R3-01 Android deferral, and keeps Android Chrome, iOS/iPadOS Firefox, Edge, Windows 10, other browsers, and Flatpak/Snap Linux Chrome excluded), 0095 (swaps R3 and R4 so multi-platform Chrome & Firefox limits, native builds, and Vulkan/Android optimization run in Release R4 R4-01..R4-08 after R3 Apple-first engine optimization, keeping R4-08 as R5 unlock)"
---
# ADR-0089: Shift all releases after R2 by +1 (`R3..R6 -> R4..R7`) and open new Release R3 for desktop Chrome (`macOS`, `Windows`, `Linux`) limits research and native builds

## Context

**[user requirement, 2026-12-26 UTC]** After reviewing the post-R2 roadmap and
browser/OS platform constraints, the product owner decided to:

1. **Shift every release after R2 to `R(n+1)`:**
   - Former **R3** (BYOM, Core ML ANE, imported sites, `BYOM-01`..`BYOM-07`,
     `077`, `FV-04`, `ANE-01`, `080`..`082a`, `SITE-R4-01`, `BMB-R4-01`) moves
     to **R4**.
   - Former **R4** (full CUDA builds `ENG-R5-01`, open model tuning on public
     datasets in `unpolar-post-training` `066b`..`078d`, `L0`/`L1`/`L2`/`L5`,
     and public release publication `D-01`..`D-03`) moves to **R5**.
   - Former **R5** (opt-in local-only pair collection, user self-export,
     strictly local off-app AI pair-to-question labeling `ATTR-01`, and
     strictly local off-app personal fine-tuning with generalization & local
     teacher verification guard `MEAS-04`) moves to **R6** (`R6-01`..`R6-07`).
   - Former **R6 (sketch)** (optional one-time paid automation of the exact
     same public local personalized fine-tuning pipeline using self-hosted
     local teacher models, `PAID-01`, `EPH-01`) moves to **R7 (sketch)**
     (`R7-01`..`R7-05`).
2. **Create a new Release R3 strictly focused on researching platform/browser
   limits and building native desktop Google Chrome versions on `macOS`,
   `Windows`, and `Linux` — and nothing else:**
   - **Supported platforms & browsers in total (R1–R3):**
     - R1 / R2 baseline: **`iOS / iPadOS × Safari`** and **`macOS × Safari`**.
     - New R3 additions: **`Windows 11 x64 × Chrome`**,
       **`macOS (Apple Silicon) × Chrome`**, and **`Linux (x86_64) × Chrome`**
       (native `.deb`/`.rpm` packages only).
   - **Explicit exclusions [user requirement, 2026-12-26 UTC]:**
     - **Android is completely excluded** from R3 and the product roadmap:
       Google Chrome accounts for nearly all Android mobile browsing and stock
       Chrome for Android smartphones does not support browser extensions
       (**[verified]** via
       [Chrome Web Store Help](https://support.google.com/chrome_webstore/answer/2664769),
       accessed 2026-12-26). Building a separate Android companion APK and
       loopback transport for niche non-Chrome Android browsers is rejected.
     - **Edge, Firefox, and all other non-Chrome/non-Safari browsers are
       excluded:** restricting non-Safari support strictly to desktop Google
       Chrome on `macOS`, `Windows`, and `Linux` keeps R3 to one Manifest V3
       extension bundle (Chrome Web Store), one IPC mechanism (Chrome Native
       Messaging `chrome.runtime.connectNative` -> local Rust `unpolar-host`),
       and zero multi-store/multi-engine browser fragmentation.
   - **Scope discipline:** R3 focuses solely on limit discovery, measurement,
     desktop hardware-floor locking, and building/shipping desktop Chrome
     versions over the R2 modular Rust engine (`unpolar-inference`) — zero
     BYOM, zero imported site documents, zero training, zero collection, zero
     paid features (`REL-01`).

Platform documentation facts and initial market-share prioritization driving
the R3 target matrix (full breakdown and source links live in
[section 37](../37-cross-platform-and-browser-limits.md)):

1. **Desktop OS × Chrome coverage:**
   - **[assumption — indicative late-2026 StatCounter ranges to be pinned with
     exact snapshot dates in `R3-01` under `docs/measurements/`]:** desktop OS
     share worldwide is led by Windows (~76%), macOS (~15–16%), and Linux
     (~4–6%), and Google Chrome dominates desktop browsing (~65–70% WW, ~58%
     EU/PL) ([StatCounter Global Stats](https://gs.statcounter.com/), accessed
     2026-12-26).
   - Desktop Chrome on Windows, macOS, and Linux supports Manifest V3
     extensions + **Native Messaging** (`chrome.runtime.connectNative` over
     `stdin`/`stdout` to a local `unpolar-host` Rust binary), with a
     documented **1 MB host-to-extension** (`<= 1,000,000` bytes conservative
     cap enforced in `unpolar-host`) and **64 MB extension-to-host** message
     limit (**[verified]** via
     [Chrome Native Messaging docs](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging),
     accessed 2026-12-26).
   - Since Chrome 105, an open `runtime.connectNative()` port keeps a Chromium
     MV3 service worker alive (**[verified]** via
     [Chrome Service Worker Lifecycle docs](https://developer.chrome.com/docs/extensions/develop/concepts/service-workers/lifecycle),
     accessed 2026-12-26), so the real lifecycle failure modes are host
     crash/disconnect, 30 s idle worker teardown after port closure, and
     long-running request timeouts.
2. **Owned floor hardware invariant ([ADR-0050](0050-runpod-training-and-device-tests.md), [ADR-0076](0076-r2-engine-platforms-and-per-configuration-performance-matrix.md)):**
   A platform cannot ship as a blocking product target without an owned floor
   device in `device_pool`; `R3-01` selects and registers owned Windows and
   Linux floor hardware (alongside existing `floor-mac`), or records an
   explicit owner-approved exclusion/deferral before R3 release sign-off.

## Decision

1. **Extend release identifiers to `{R1, R2, R3, R4, R5, R6, R7}` (`REL-01`)
   and shift all post-R2 releases by +1 [user requirement].**
   - **R1** (before DSS June 2027): inference only on Apple + Safari
     (unchanged).
   - **R2** (before DSS June 2027, unblocked from `BYOM-01` and `R3-01`): own
     modular Rust engine on Apple + Safari (unchanged; `REL-R2-01` now unlocks
     R3).
   - **R3 (NEW — after `REL-R2-01`, scheduled after DSS June 2027 or earlier if
     R2 finishes ahead of schedule):** **100% Free & Open Source (Apache-2.0)**
     — desktop Google Chrome (`macOS`, `Windows`, `Linux`) limits research and
     native builds (`R3-01`..`R3-05`,
     [section 37](../37-cross-platform-and-browser-limits.md)). Zero Android,
     zero Edge/Firefox, zero BYOM, zero Core ML ANE, zero imported site
     documents, zero training, zero collection, zero paid/billing code, zero
     iCloud sync (`REL-01`).
   - **R4 (former R3, gated by `BYOM-01` + `R3-05`):** BYOM custom dense model
     import (`BYOM-01`..`BYOM-07`, `077`, `FV-04`), Core ML ANE (`ANE-01`),
     imported site documents (`080`–`082a`, `SITE-R4-01`), and Bombadil Safari
     recheck (`BMB-R4-01`).
   - **R5 (former R4, after R4 ships):** full dedicated `windows-cuda` /
     `linux-cuda` engine builds and RunPod CUDA matrix runs (`ENG-R5-01`),
     plus the project's open model tuning on public datasets in
     `github.com/bajor/unpolar-post-training`
     (`066b`..`078d`, `L0`/`L1`/`L2`/`L5`) and public Hugging Face publication
     (`D-01`..`D-03`).
   - **R6 (former R5, after R5 ships, gated by `R6-01`):** opt-in (`OFF` by
     default) local-only user pair collection, user self-export, strictly local
     off-app AI pair-to-question labeling on pinned local `labeling_teacher`
     (`ATTR-01`), and strictly local off-app personal fine-tuning with
     generalization & local `verification_teacher` guard (`MEAS-04`, zero
     external LLM APIs and zero pipeline uploads; `R6-01`..`R6-07`).
   - **R7 (former R6, sketch, after R6 ships, gated by `R7-01`):** optional
     one-time paid (never subscription) automation of the exact same public R6
     export + personalized fine-tuning pipeline using self-hosted local teacher
     models inside a default-deny egress-restricted ephemeral worker (`PAID-01`,
     `EPH-01`, `R7-01`..`R7-05`).
   - **Permanent invariants unchanged:** all core and **R1–R6** capabilities
     stay permanently 100% free and open source (Apache-2.0) with zero
     billing/upload code and Apple App Privacy `Data Not Collected`; zero
     subscriptions, zero background developer telemetry/collection, zero
     CloudKit/iCloud sync, and zero in-app training in any release (`R1–R7`).
2. **Lock the R3 target scope strictly to desktop Chrome on `macOS`, `Windows`,
   and `Linux` [user requirement, design choice].**
   - R3 covers **limits research + native builds** strictly for:
     - **`Windows 11 x64 × Chrome`**,
     - **`macOS (Apple Silicon) × Chrome`**, and
     - **`Linux (x86_64) × Chrome`** (native `.deb`/`.rpm` packages only).
   - **Explicit exclusions:** **Android** (Chrome dominates Android browsing
     and lacks extension support), **Windows 10** (EOL October 2025, no owned
     floor device), **Edge**, **Firefox**, **Flatpak/Snap Linux Chrome**, and
     every other non-Chrome/non-Safari browser or OS.
   - **Platform packaging, signing, and backend strategy in R3 [user
     requirement, 2026-12-26 UTC]:**
     - **Windows 11 x64:** new backend (`backend-ggml-cpu` or
       `backend-ggml-vulkan`; dedicated CUDA stays in R5 `ENG-R5-01`),
       installer writing and cleaning up the per-user Chrome Native Messaging
       registry key (`HKCU\Software\Google\Chrome\NativeMessagingHosts`), and
       **mandatory Authenticode digital code signing** (`signtool verify /pa`)
       on both installer and `unpolar-host.exe` (necessary to avoid unsigned
       SmartScreen blocks; **[assumption]** SmartScreen also depends on
       file/publisher reputation and is empirically verified on `floor-windows`
       in `R3-01`/`R3-04`/`R3-05`).
     - **Linux x86_64:** same backend choice (`backend-ggml-cpu` or
       `backend-ggml-vulkan`), native system **`.deb` and `.rpm` packages
       only** at launch installing the Chrome Native Messaging manifest in
       `/etc/opt/chrome/native-messaging-hosts/`, and **explicit exclusion of
       Flatpak (and Snap) Chrome** at launch because sandboxed Flatpak Chrome
       may fail to connect to the local `unpolar-host` engine.
     - **macOS Apple Silicon:** non-sandboxed Developer ID signed
       **`arm64`-only** `unpolar-host` helper / DMG reusing R2's Metal Rust
       engine (outside App Store sandbox).
     - **R2 engine cross-platform readiness (`ADR-0085` amendment, `[design choice]`):**
       generalize `PrefixReuseStrategy::MacSystemPrefix3Slot` to
       `PrefixReuseStrategy::SystemPrefix3Slot` gated **fail-closed** by a
       per-profile declarative `allow_system_prefix_slot: bool` (default
       `false`; `true` on `macos-decision`, `false` on `ios-decision` and
       `macos-cpu-ref`, and declaratively opt-in for R3 desktop profiles in
       `engine-build-config.yaml` without changing `unpolar-core` or
       `unpolar-admission`), keeping `BasalFormat2` prompt rendering and
       `OptionLogits::into_probs` calibration authoritatively in
       `crates/unpolar-core` and file mapping behind an OS-scoped module.
   - **Rigorous no-dGPU laptop measurement and R3 optimization loop [user
     requirement, 2026-12-26 UTC]:** `<= 5 s` per-post (p95) on Windows and
     Linux is currently an **unmeasured `[assumption]`**, and the worst-case
     common user device is a **laptop without a strong/dedicated GPU**
     (CPU-only or weak iGPU). `R3-01` requires measuring owned no-dGPU floor
     laptops across `backend-ggml-cpu` and `backend-ggml-vulkan` plus Chrome
     MV3 extension + Native Messaging IPC overhead, and `R3-02`..`R3-04`
     include an explicit measurement-driven optimization loop for both the
     Windows/Linux engine profiles and the Chrome MV3 extension /
     `unpolar-host` bridge whenever measurements exceed `5 s` p95 (or raising
     the enforced hardware floor / recording an explicit owner exception if a
     tier cannot meet the budget).
3. **Define R3 requirements, gate `PLAT-01`, and backlog cards `R3-01`..`R3-05`.**
   - Define `REQ-CROSS-PLATFORM-LIMITS`, `REQ-PLATFORM-FLOOR`, and
     `REQ-MULTI-BROWSER-EXTENSION` in
     [section 2](../02-product-business-architecture.md#stable-requirement-references).
   - Define blocking gate **`PLAT-01`** in
     [section 20](../20-enforcement.md#203-gate-catalog) with explicit card
     ownership: `R3-03` owns Chrome MV3 manifest hygiene, `allowed_origins`
     pinning to one Chrome Web Store extension ID, Native Messaging framing
     (`<= 1,000,000` bytes conservative host->ext cap) & host-crash /
     post-port-close 30 s service-worker teardown/reconnection tests, extension
     + IPC latency-overhead benchmark bounds, and Windows/Linux hardware-floor
     refusal fixtures; `R3-04` owns Windows `signtool verify /pa` verification,
     native `.deb`/`.rpm` `/etc/opt/chrome/native-messaging-hosts/` manifest
     checks, `arm64`-only macOS `unpolar-host` verification, and floor-laptop
     Chrome E2E; and `R3-02` owns `engine-build-config` / `PERF-13` baselines.
   - Schedule five Deferred R3 cards in
     [docs/r2-delivery/README.md](../r2-delivery/README.md):
     - **`R3-01` (HARD R3 DESIGN & LIMITS GATE, `owner_gate: true`):**
       desktop Chrome (`Windows`, `Linux`, `macOS`) limits study, owned floor
       hardware selection, desktop hardware-floor lock, and build matrix
       approval.
     - **`R3-02` (`unpolar-inference`):** Windows x64 and Linux x86_64 native
       engine profiles, backend adapters, and `PERF-13` baselines.
     - **`R3-03` (`unpolar`):** Chrome MV3 WebExtension + cross-platform Rust
       Native Messaging host (`unpolar-host`) + `PLAT-01` checks.
     - **`R3-04` (`unpolar`):** Windows, Linux, and macOS Chrome desktop
       packaging, Native Messaging registration, and E2E verification.
     - **`R3-05` (`unpolar`, `owner_gate: true`):** R3 desktop Chrome release
       sign-off, Chrome Web Store & desktop distribution, `unpolar-performance`
       limits publication, and R4 unlock.

## Consequences

- `R1` and `R2` scopes, tasks, gates, and June 2027 DSS talk milestone remain
  completely unchanged (`REL-R2-01` now unlocks R3 instead of BYOM).
- Every former R3–R6 release shifts cleanly by +1 (`R4`, `R5`, `R6`, `R7`),
  with release-suffixed card IDs renamed consistently (`BMB-R3-01 -> BMB-R4-01`,
  `SITE-R3-01 -> SITE-R4-01`, `ENG-R4-01 -> ENG-R5-01`, `R5-01..R5-07 ->
  R6-01..R6-07`, `R6-01..R6-05 -> R7-01..R7-05`) and `RELEASE_ORDER`,
  `linear_plan.py`, `verify_architecture.py`, `r2-delivery-contract.yaml`, and
  `unpolar-performance` updated to `{R1, R2, R3, R4, R5, R6, R7}`.
- Historical ADRs (`0001`–`0088`) keep their original historical text and
  filenames; `0076`, `0081`, `0084`, `0086`, `0087`, and `0088` receive
  `amended_by: "0089 ..."` annotations, and
  [section 25.4](../25-roadmap.md#254-releases-after-bootstrap) records how to
  read historical release numbers.
- No R3 implementation card (`R3-02`..`R3-05`) may start before `R3-01` is
  owner-approved with real limit measurements and owned floor hardware (or an
  owner-approved exclusion/deferral of unowned targets); design-only `BYOM-01`
  (`unpolar-architecture`, `depends_on: ["065a"]`) may be drafted/approved early,
  while **no R4 implementation card** (`BYOM-02`..`BYOM-07`, `077`, `ANE-01`,
  `FV-04`, `080`..`082a`, `BMB-R4-01`) starts before both `R3-05` and `BYOM-01`
  close.

Acceptance: R1 and R2 remain untouched; `{R1, R2, R3, R4, R5, R6, R7}` is
consistent across all living docs, specs, cards, validators, and Linear plans;
Android, Edge, and Firefox are excluded from R3; `verify_architecture.py all`,
`next_ticket.py --check`, unit tests, and `verify_performance_sync.py all` pass
with zero errors.
