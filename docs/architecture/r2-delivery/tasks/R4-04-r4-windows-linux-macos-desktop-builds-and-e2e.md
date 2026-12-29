---
type: Issue
id: "R4-04"
trail: R4-EXT
release: R4
repository: github.com/bajor/unpolar
depends_on: ["R4-02", "R4-03"]
owner_gate: false
execution_host: "any_with_bridge"
required_devices: ["floor-windows", "floor-linux", "floor-mac"]
status: Deferred
---
# R4-04. Windows 11, Linux, and macOS Chrome & Firefox desktop builds, installers, and E2E qualification

**[user requirement, 2026-12-26 UTC; amended 2026-12-27 UTC by [ADR-0093](../../adr/0093-r3-add-firefox-desktop-and-android-companion.md) and swapped to R4 by [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md); Deferred to R4; [ADR-0089](../../adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md)]**
Packages, qualifies, and verifies the desktop Google Chrome and desktop Mozilla
Firefox R4 builds strictly for:
- `Windows 11 x64 × Chrome` and `Windows 11 x64 × Firefox` (EOL Windows 10 excluded)
- `Linux (x86_64) × Chrome` (native `.deb`/`.rpm` packages only) and
  `Linux (x86_64) × Firefox` (native packages + `R4-01`-decided Snap/Flatpak
  portal support)
- `macOS (Apple Silicon) × Chrome` and `macOS (Apple Silicon) × Firefox`

## Read first

- [Task R4-01](R4-01-r4-cross-platform-browser-limits-and-hardware-floor-study.md),
  [Task R4-02](R4-02-r4-windows-linux-native-engine-builds.md), and
  [Task R4-03](R4-03-r4-chrome-mv3-extension-and-native-messaging-host.md)
- [ADR-0093](../../adr/0093-r3-add-firefox-desktop-and-android-companion.md)
  and [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)
- [Section 37](../../37-cross-platform-and-browser-limits.md)
- [Gate catalog (`PLAT-01`, `DEV-REACH-01`, `PERF-09`, `PERF-13`, `SEC-01`, `LEGAL-01`)](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Windows 11 x64 Chrome & Firefox companion, registry installer & Authenticode signing (`PLAT-01` packaging checks):**
   - Package `unpolar-host.exe` with the R4 `windows-decision` engine artifact
     (`backend-ggml-cpu` / `backend-ggml-vulkan`), default model
     (`basal-omni-pico` or `R4-01`-locked profile), per-user filter/settings
     UI, and an installer/uninstaller that writes and cleanly removes both
     per-user Native Messaging registry entries:
     - Chrome: `HKCU\Software\Google\Chrome\NativeMessagingHosts\<name>`
       (manifest with `allowed_origins`), and
     - Firefox: `HKCU\SOFTWARE\Mozilla\NativeMessagingHosts\<name>`
       (manifest with `allowed_extensions`).
   - **Digitally sign (Authenticode)** both the Windows installer and
     `unpolar-host.exe` using the `R4-01`-approved signing pipeline and add
     automated `signtool verify /pa` verification to `PLAT-01` (`make
     check-platform` release check); empirically test SmartScreen behavior on
     `floor-windows` (`[assumption]` signing is necessary to eliminate unsigned
     warnings, while SmartScreen reputation is also observed on real installs).
   - Enforce the `R4-01`-locked Windows hardware floor refusal check
     (`REQ-PLATFORM-FLOOR`) and verify clean cold-start/runtime behavior under
     Windows Defender.
2. **Linux x86_64 Chrome & Firefox companion & native `.deb` / `.rpm` packages (`PLAT-01` packaging checks):**
   - Package `unpolar-host` with the R4 `linux-decision` engine artifact
     (`backend-ggml-cpu` / `backend-ggml-vulkan`) as native system **`.deb`
     and `.rpm`** packages installing both system-wide Native Messaging
     manifests (never writing into user home directories from root packages):
     - Chrome: `/etc/opt/chrome/native-messaging-hosts/` (`allowed_origins`),
     - Firefox: `/usr/lib/mozilla/native-messaging-hosts/` (on Debian/Ubuntu
       `.deb`) and `/usr/lib64/mozilla/native-messaging-hosts/` (on Fedora/RHEL
       `.rpm`, or `/usr/lib/mozilla/native-messaging-hosts/` per distro policy
       verified in `R4-01`, with `allowed_extensions`).
   - Add package manifest, `allowed_origins`, and `allowed_extensions`
     verification to `PLAT-01`, and enforce the `R4-01`-locked Linux hardware
     floor refusal check.
   - **Browser sandbox policy:** keep Flatpak/Snap Google Chrome excluded at
     launch with clear EN/PL setup diagnostics; for **Snap and Flatpak
     Firefox**, implement and verify the exact `xdg-desktop-portal`
     (`WebExtensions`) integration or documented constraint decided in `R4-01`
     on `floor-linux`.
3. **macOS Apple Silicon Chrome & Firefox companion (`PLAT-01` packaging check):**
   - Package the `R4-01`-approved non-sandboxed Developer ID signed
     **`arm64`-only** `unpolar-host` helper / DMG installer reusing R3's
     optimized macOS Metal Rust engine (enforcing the Apple silicon floor
     directly via the single-slice `arm64` build, verified by `lipo -archs` in
     `PLAT-01`), registering both Native Messaging manifests:
     - Chrome: `~/Library/Application Support/Google/Chrome/NativeMessagingHosts/`
       (`allowed_origins`), and
     - Firefox: `~/Library/Application Support/Mozilla/NativeMessagingHosts/`
       (`allowed_extensions`),
     while keeping the App Store Safari app's sandbox untouched.
4. **Desktop Chrome & Firefox E2E and worst-case no-dGPU laptop performance qualification (`DEV-REACH-01`, `REQ-CROSS-PLATFORM-LIMITS`, `REQ-MULTI-BROWSER-EXTENSION`):**
   - Run `DEV-REACH-01` preflight, then automated Chrome **and** Firefox
     fixture scroll/dim/reveal/consent/ungranted-`host_permissions`/timeout E2E
     suites and full end-to-end latency profiling (breaking down extension +
     Native Messaging IPC + engine inference) on owned floor hardware for every
     desktop OS admitted by `R4-01` — specifically **no-dGPU floor laptops**
     for `floor-windows` and `floor-linux` (native `.deb`/`.rpm` Chrome plus
     `R4-01`-admitted Firefox packaging including Snap/Flatpak if approved)
     plus `floor-mac` — confirming `<= 5 s` p95 per-post latency on EN and PL
     `1,200`-char workloads, zero stale re-dimming after manual reveal,
     Windows/Linux hardware-floor refusal checks, valid Windows Authenticode
     signatures, and zero unauthorized network calls. Any OS given an
     owner-approved exclusion or deferral in `R4-01` stays `build-only` and is
     recorded explicitly rather than blocking closure.

## Verification and acceptance

- Every `R4-01`-admitted desktop OS (`Windows`, `Linux`, `macOS`) passes
  `DEV-REACH-01`, `PLAT-01`, `SEC-01`, Chrome and Firefox E2E fixture journeys,
  and `<= 5 s` p95 latency/memory checks on its owned floor machine (with any
  `R4-01`-excluded/deferred OS recorded as `build-only` / out of R4 closure).
- Inline behavioral tests (`@task-R4-04`, `@REQ-CROSS-PLATFORM-LIMITS`,
  `@REQ-MULTI-BROWSER-EXTENSION`, `@REQ-PLATFORM-FLOOR`) verify install,
  Chrome and Mozilla Native Messaging registration, Firefox ungranted
  `host_permissions` recovery, uninstall cleanup, and end-to-end filtering.

## Stop conditions

Do not start before `R4-02` and `R4-03` are `Done`. Keep Android packaging and
E2E isolated in `R4-07` and Vulkan/Android optimizations in `R4-05`; never add
Edge or iOS Firefox packaging. Never silently claim an OS or browser passed
without running on its owned floor hardware (`ADR-0076`).
