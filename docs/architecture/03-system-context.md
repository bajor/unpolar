---
type: Architecture View
status: Proposed
---
# 3. System context and trust boundaries

**[design choice]** V1 provides user-controlled, reversible filtering on supported
Apple devices. Inference stays local. R1 is inference only
([ADR-0055](adr/0055-inference-only-until-dss-2027.md)); R2 ships the project's
own Rust engine (unblocked from `BYOM-01`, [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md));
R3 adds BYOM custom dense model import gated by `BYOM-01`, Core ML ANE, and
imported sites; R4 adds full CUDA engine builds and the project's openly tuned
models, which the user downloads and imports as files. No release collects,
exports
or syncs user data, and no release has Premium
([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)). Other browser distributions can reuse the contracts but
must declare and verify their own bridge and permission capabilities.

```text
Legend: --> device-local IPC or a file the user moves; [ ] process.
        No arrow leaves the device with user data, in any release.
IPC means interprocess communication.

Apple device
  [Safari content script]
      --> [background/service worker]
              --> [native Safari app extension: bounded request]
                          |
                  shared App Group storage
                          |
                   [containing Apple app]
                          ^
                          | user imports a file (file picker, AirDrop)
                          |
        project release (R4) or compliant external model (R3)
                          |
          BYOM verify/probe --> explicit activation on each device
```

**[verified]** The containing app, the extension's JavaScript and the native
app extension run in separate sandboxes, and a content script reaches native
code only through the background script
([section 6](06-plugin-architecture.md#official-platform-constraints)). This
does not guarantee that the containing iOS app can serve inference while
Safari is running.

**[assumption / R1 release blocker]** The chosen native inference runtime, model
format, request lifecycle, load time and memory budget must work in the actual
supported process on physical iPhone and iPad hardware. No always-running
companion, unbounded background execution or automatic iOS app-to-page push is
assumed. Inference runs in the native extension process with the platform's
prepared profile model; the containing app prepares that model and is never on
the live path ([section 30](30-inference-placement.md)). The process ceiling
and lifetime are measured first, in Phase 0
([section 25.3](25-roadmap.md#253-phase-0-feasibility-measurement)), against
the budgets in [section 29](29-device-performance.md).
Every release uses only local inference and configuration boundaries: no
capture storage, iCloud sync, export or upload exists in any release
([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).

| Boundary | Allowed data | Authority and restrictions |
|---|---|---|
| Page to extension | Bounded selected text and minimal identity/context, only from sites that are on and that Safari allows ([section 6](06-plugin-architecture.md#choosing-sites)) | Treat page content as hostile data; validate origin, size and schema |
| JavaScript to native extension | Typed bounded request with correlation/generation IDs | Validate again; reject stale or malformed inputs; no arbitrary commands |
| Extension to App Group | R1/R2: `ConsentRecord`, `UserPreferences`, `FilterRevision`, `DecisionSettings`, `DeviceSiteState`, `PreparationStamp`, and `RuntimeState/` crash markers; R3+ adds imported site documents, imported models and model choices; no browsed or marked content in any release | Process-safe lock-free reads in `.appex`, atomic POSIX `rename(2)` writes; one logical write authority |
| User-imported file to device | Non-executable bounded model artifact: a project release (R4) or a compliant external dense model (basal or non-basal per section 36, R3) | Signature or provenance badge, digest, static + on-device probe checks, decision contract and resource caps; the app downloads no model |
| Development to CI/Entire | Synthetic fixtures, source and permitted evidence | No real user content, credentials or automatic public transcripts |

Transient unmarked text may cross device-local IPC for inference. It must not be
persisted, logged or sent off-device. An in-memory bounded cache is transient;
a crash dump or captured log can still disclose content and needs privacy controls.
The app makes no network request for a model; a model arrives only as a file
the user imports.

**Acceptance:** network-observation tests show no browsing-data egress, no
CloudKit traffic and no model download (SEC-01); app/extension termination is
tested; each supported platform has a demonstrated bridge lifecycle.
