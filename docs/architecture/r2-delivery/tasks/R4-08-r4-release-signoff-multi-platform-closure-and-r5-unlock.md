---
type: Issue
id: "R4-08"
trail: R4-PLAT
release: R4
repository: github.com/bajor/unpolar
depends_on: ["R4-04", "R4-05", "R4-07"]
owner_gate: true
execution_host: "any_with_bridge"
required_devices: ["floor-mac", "floor-mobile", "floor-linux", "floor-windows", "floor-android"]
status: Deferred
---
# R4-08. R4 Chrome & Firefox release sign-off, store & app distribution (CWS, AMO, desktop, Android), limits publication, and R5 unlock

**[user requirement, 2026-12-26 UTC; amended 2026-12-27 UTC by [ADR-0091](../../adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md) and [ADR-0093](../../adr/0093-r3-add-firefox-desktop-and-android-companion.md) and swapped to R4 by [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md); Deferred to R4; [ADR-0089](../../adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md)]**
Formal R4 release closure and owner sign-off gate verifying every admitted
desktop Chrome, desktop Firefox (`Windows 11 x64`, `Linux x86_64`, `macOS
Apple Silicon`), and Firefox for Android (`Android arm64` companion app +
extension, if admitted by `R4-01`) build — incorporating `R4-05`'s Vulkan and
Android CPU optimization wins — publishing the measured cross-platform limits
and `B0-R1-065a -> R2 -> R3 -> R4` trajectory on `unpolar-performance`,
completing authorized Chrome Web Store, Mozilla AMO, desktop companion, and
Android companion app distribution, and unlocking Release R5 (BYOM and Core ML
ANE; imported sites shipped in R1 per [ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)).

**Non-blocking Android deferral rule [user requirement, 2026-12-27 UTC]:** if
the owner deferred Android in `R4-01`, `R4-01` removes `"R4-06"` from `R4-05`'s
`depends_on`, `"R4-07"` from `R4-08`'s `depends_on`, AND `"floor-android"` from
`R4-05` and `R4-08`'s `required_devices` (with `DEV-REACH-01` additionally
honoring `optional_if_r4_01_deferred: true`) and leaves
`R4-06`/`R4-07` `Deferred` (with a dated deferral note referencing `R4-01`,
never falsely marked `Done`), so Android deferral **never blocks `R4-05`,
`R4-08`, desktop Chrome + Firefox release closure, or R5 unlock**. `R4-08`
ships the admitted desktop matrix, records Android as explicitly owner-deferred
on `unpolar-performance` and `unpolar-website`, and unlocks R5 cleanly.

## Read first

- [Task R4-01](R4-01-r4-cross-platform-browser-limits-and-hardware-floor-study.md)
  through [Task R4-07](R4-07-r4-android-companion-app-and-firefox-extension.md)
- [ADR-0089](../../adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md),
  [ADR-0093](../../adr/0093-r3-add-firefox-desktop-and-android-companion.md),
  and [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)
- [Section 37](../../37-cross-platform-and-browser-limits.md) and
  [Section 38](../../38-r4-engine-optimization.md)
- [Gate catalog (`PLAT-01`, `OPT-01`, `DEV-REACH-01`, `PERF-09`, `PERF-13`, `SEC-01`, `LEGAL-01`, `REL-01`, `WEB-01`)](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Mandatory green R4 exit-gate audit across all admitted R4 targets (`DEV-REACH-01`):**
   - Run `DEV-REACH-01` across all `R4-01`-admitted physical floor devices and
     verify green `PLAT-01`, `OPT-01`, `OPT-GUARD-01`, `BUILD-01`, `MOD-01`,
     `TOK-02`, `PERF-09`, `PERF-13`, `TCB-01`, `078p`, `SITE-01`, `SITE-02`,
     `URL-01`, `SEC-01`
     (including `0`-byte non-loopback proof on Android despite `INTERNET`, when
     Android is admitted), `CFG-01`, `LEGAL-01`, `FREE-01`, `OSS-01`, and
     `REL-01` across all `R4-01`-admitted targets (`Windows 11 x64 ×
     Chrome/Firefox`, `Linux x86_64 × Chrome/Firefox`, `macOS Apple Silicon ×
     Chrome/Firefox`, and `Android arm64 × Firefox` if admitted, plus R1–R3
     Apple+Safari regression guard), proving an imported site document granted
     by user gesture runs and survives browser restart on every admitted
     browser (`SITE-02`, [ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md))
     and confirming zero R5 BYOM/ANE code, zero training code, zero collection,
     and zero paid/billing code entered R4.
2. **Cross-platform limits & baseline publication (`unpolar-performance`):**
   - Publish frozen R4 baselines, cumulative trajectory charts (`B0-R1-065a ->
     R2 -> R3 -> R4`), `R4-05` Vulkan & Android optimization records, and
     measured cross-platform limits (Chrome & Firefox Native Messaging
     `<= 1,000,000`-byte conservative cap, `allowed_origins` vs
     `allowed_extensions`, MV3 service-worker & `background.scripts` event-page
     lifecycles, Firefox ungranted `host_permissions`, Windows 11 / Linux
     `backend-ggml-cpu` vs `backend-ggml-vulkan` no-dGPU laptop measurements &
     optimization deltas, Windows Authenticode signing + observed SmartScreen
     behavior & Chrome/Mozilla registry installer, native Linux `.deb`/`.rpm`
     system manifests with Flatpak/Snap Chrome excluded and `R4-01`-measured
     Snap/Flatpak Firefox outcome, macOS `arm64`-only Developer ID helper,
     AMO `data_collection_permissions` disposition, Android `floor-android`
     `16 KiB` `arm64` CPU + authenticated `127.0.0.1` loopback + `specialUse`
     FGS + `docs/32` model delivery measurements or owner deferral record, and
     explicit `Android × Chrome` / `iOS/iPadOS × Firefox` / `Windows 10` /
     `Edge` exclusion notes) on `github.com/bajor/unpolar-performance` via
     `refresh-limits` + `bro-visual-review`.
3. **Owner-authorized distribution & store submissions:**
   - Publish authorized builds/extensions for the verified R4 matrix:
     - **Chrome Web Store:** Chrome MV3 extension;
     - **Mozilla Add-ons (AMO):** Firefox MV3 extension (desktop + Android
       `gecko_android` if admitted, with `R4-01`-verified
       `data_collection_permissions`, reviewer notes, and the required
       reproducible AMO source-code archive + build instructions for compiled
       TypeScript);
     - **Desktop companions:** Authenticode-signed Windows installer +
       `unpolar-host.exe` (`signtool verify /pa`), native Linux `.deb`/`.rpm`
       packages, and Developer ID signed `arm64`-only macOS DMG;
     - **Android companion app (if admitted by `R4-01`):** Google Play release
       (with `specialUse` FGS declaration, Data Safety `Data Not Collected` +
       `INTERNET`-for-loopback disclosure, `16 KiB` aligned `arm64-v8a`, and
       `R4-01`-approved `docs/32` model delivery) and/or signed direct APK
       channel approved in `R4-01`.
   - Update `github.com/bajor/unpolar-website` (`WEB-01`) with supported
     platforms (`iOS/iPadOS/macOS Safari`, `Windows/Linux/macOS Chrome &
     Firefox`, and `Android Firefox` if admitted), hardware requirements, and
     plain-language limits.
4. **R5 unlock:**
   - Record owner sign-off closing R4 and unlocking Release R5 implementation
     cards (`BMB-R5-01`, `BYOM-02`..`BYOM-07`, `077`, `ANE-01`, `FV-04`).

## Verification and acceptance

- All owned floor devices for `R4-01`-admitted targets (plus Apple baseline
  `floor-mobile` and `floor-mac`, with Android or any other `R4-01`-deferred
  OS explicitly recorded as owner-deferred / out of R4 closure so missing
  hardware or an Android deferral never deadlocks desktop R4 or R5) have green
  archived R4 evidence with zero regressions on Apple R1–R3 targets.
- `unpolar-performance` passes `make build && make check` and
  `verify_performance_sync.py all`.
- Owner sign-off is recorded before any R5 implementation card starts.

## Stop conditions

Do not start before `R4-04`, `R4-05`, and (unless removed by an `R4-01` owner
Android deferral) `R4-07` are `Done`. Never publish store builds without
explicit owner authorization. Never distribute unsigned Windows installers or
`unpolar-host.exe` binaries (`signtool verify /pa` mandatory; SmartScreen
reputation also verified on `floor-windows`).
