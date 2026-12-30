---
type: Issue
id: "R4-03"
trail: R4-EXT
release: R4
repository: github.com/bajor/unpolar
depends_on: ["R4-01"]
owner_gate: false
execution_host: "any_with_bridge"
required_devices: []
status: Deferred
---
# R4-03. Desktop Chrome and Firefox MV3 WebExtensions, Rust Native Messaging host (`unpolar-host`), and `PLAT-01` gate

**[user requirement, 2026-12-26 UTC; amended 2026-12-27 UTC by [ADR-0093](../../adr/0093-r3-add-firefox-desktop-and-android-companion.md) and swapped to R4 by [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md); Deferred to R4; [ADR-0089](../../adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md)]**
Builds the shared desktop **Google Chrome MV3** and **Mozilla Firefox MV3**
extension targets (shared core across `Windows`, `Linux`, and `macOS`, with
separate browser manifests and Native Messaging registration templates),
implements the cross-platform local Rust Native Messaging host binary
(`unpolar-host`), and introduces blocking gate **`PLAT-01`** in
`github.com/bajor/unpolar`.

## Read first

- [Task R4-01](R4-01-r4-cross-platform-browser-limits-and-hardware-floor-study.md)
  (approved Chrome & Firefox Native Messaging framing, MV3 lifecycle,
  ungranted `host_permissions`, and AMO `data_collection_permissions` policy)
- [ADR-0089](../../adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md),
  [ADR-0093](../../adr/0093-r3-add-firefox-desktop-and-android-companion.md), and
  [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)
- [Section 37](../../37-cross-platform-and-browser-limits.md)
- [Section 6: Plugin architecture](../../06-plugin-architecture.md) and
  [Gate catalog (`PLAT-01`, `SITE-01`, `CON-01`, `SEC-01`, `REL-01`)](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Shared desktop Chrome MV3 & Firefox MV3 extension targets (`REQ-MULTI-BROWSER-EXTENSION`):**
   - Reuse one pure TypeScript filtering core and bundled `@unpolar/sites`
     plugins (`x`, `instagram`) plus the R1 `site-document-engine` and
     `"optional_host_permissions": ["https://*/*"]` (zero `<all_urls>` in
     required permissions; inheriting R1 imported site documents per
     [ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md))
     across two thin desktop MV3 builds:
     - **Chrome MV3 target:** `"background": { "service_worker": ... }` using
       `chrome.runtime.connectNative` and Chrome host manifest template with
       `allowed_origins` pinned strictly to the single Chrome Web Store
       extension ID.
     - **Firefox MV3 target:** `"background": { "scripts": [...] }`
       (non-persistent event page) with fixed
       `browser_specific_settings.gecko.id`, the `R4-01`-resolved
       `browser_specific_settings.gecko.data_collection_permissions` (never
       hardcoded `"none"` without `R4-01` AMO verification), explicit
       detection and user-gesture request flow for ungranted/revoked MV3
       `host_permissions` (`browser.permissions.contains` /
       `browser.permissions.request`, failing open when not granted), and
       Firefox host manifest template using **`allowed_extensions`** pinned to
       `gecko.id` (never `allowed_origins`).
   - Keep the `NativeTransport` port cleanly abstracted so `R4-07` can plug in
     the Firefox for Android background-`fetch` loopback adapter without
     duplicating filtering or DOM presentation code.
   - Preserve exact R1–R3 semantics across Chrome and Firefox:
     `REQ-REVEAL-PRECEDENCE`, `REQ-SITE-CHOICE`, `REQ-USER-FILTERS`,
     `REQ-LOCAL-INFERENCE` (fail-open when host is absent, ungranted, or timed
     out), `REQ-INFORMED-CONSENT`, and `REQ-NO-COLLECTION`.
2. **Cross-platform Rust Native Messaging host (`unpolar-host`):**
   - Implement the single local native host binary serving both Chrome and
     Firefox by wrapping `unpolar-inference` FFI (`unpolar-ffi`) over
     length-prefixed JSON `stdin`/`stdout` Native Messaging framing, enforcing
     a conservative **`<= 1,000,000`-byte** host-to-extension message cap
     (strictly under Chrome's and Firefox's documented `1 MB`
     host-to-extension limit) with chunking/bounded responses and clean
     cancellation on port disconnect.
   - Keep `unpolar-host` strictly local (zero outbound network sockets,
     `SEC-01`, `REQ-NO-COLLECTION`), keeping per-device filters and settings
     strictly local (`REQ-CONFIG-SYNC`, `CFG-01`).
   - Handle host crash/disconnect, post-port-close Chrome MV3 30 s idle
     service-worker teardown/reconnection, and Firefox MV3 event-page
     suspend/wake cleanly without re-dimming manually revealed posts
     (`REQ-REVEAL-PRECEDENCE`).
   - **Hot-path performance instrumentation & optimization:** instrument and
     minimize end-to-end overhead in both MV3 extensions and `unpolar-host`
     (keeping `unpolar-host` warm across posts with zero per-post process
     spawn, minimizing DOM-extraction / worker / event-page / JSON-framing
     latency, enforcing visible-first + 3-below batching, cache hits on
     scroll-back, and zero main-thread UI jank) so extension + IPC overhead
     leaves maximal headroom for no-dGPU laptop inference under `5 s` p95.
3. **Gate `PLAT-01` core implementation (`R4-03`-owned checks):**
   - Add automated checks (`make check-platform`) verifying:
     - both Chrome MV3 and Firefox MV3 manifests parse strictly with zero
       `<all_urls>` in required permissions, exact pinned bundled site hosts,
       and `"optional_host_permissions": ["https://*/*"]` inherited from R1
       ([ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)),
       and verify that an imported site document granted by user gesture runs
       through `site-document-engine` and survives browser restart
       (`scripting.registerContentScripts`, `SITE-02`) on both Chrome and
       desktop Firefox;
     - Chrome's Native Messaging host manifest template pins `allowed_origins`
       strictly to the single Chrome Web Store extension ID, while Firefox's
       host manifest template uses `allowed_extensions` pinned strictly to the
       fixed `browser_specific_settings.gecko.id` (rejecting mixed keys);
     - Firefox MV3 manifest uses `background.scripts` (not `service_worker`),
       pins `gecko.id`, includes the `R4-01`-approved
       `data_collection_permissions`, and passes automated tests for ungranted
       / revoked `host_permissions` fail-open and grant recovery;
     - golden `CON-01` wire fixtures round-trip between TypeScript extension
       and Rust `unpolar-host` including `<= 1,000,000`-byte host-to-extension
       framing boundary tests;
     - seeded host crash/disconnect, post-port-close service-worker /
       event-page teardown & reconnection, and missing-host fail-open
       behavioral tests pass deterministically;
     - extension + Native Messaging IPC latency-overhead benchmark bounds pass
       on synthetic fixtures;
     - Windows and Linux hardware-floor refusal fixtures prove below-floor
       machines refuse cleanly without loading weights.
     (Desktop packaging/signing checks are implemented in `R4-04`; Android
     engine and companion/loopback checks are implemented in `R4-06` and
     `R4-07`.)

## Verification and acceptance

- `PLAT-01`, `CON-01`, `SITE-01`, `SEC-01`, and `REL-01` pass on both Chrome
  MV3 and desktop Firefox MV3 targets and `unpolar-host`.
- Inline behavioral tests (`@task-R4-03`, `@REQ-MULTI-BROWSER-EXTENSION`,
  `@REQ-REVEAL-PRECEDENCE`, `@REQ-LOCAL-INFERENCE`, `@REQ-PLATFORM-FLOOR`)
  cover host disconnect/reconnect, `<= 1,000,000`-byte framing boundary,
  `allowed_origins` vs `allowed_extensions` pinning, Firefox ungranted
  `host_permissions` handling, IPC overhead bounds, hardware-floor refusal,
  and fail-open behavior.

## Stop conditions

Do not start before `R4-01` is owner-approved. Keep Android companion /
loopback implementation in `R4-07`; never add Edge or iOS Firefox targets,
never relax `SITE-01` host scoping, never add remote inference or cloud sync,
and never pull R5 BYOM into R4.
