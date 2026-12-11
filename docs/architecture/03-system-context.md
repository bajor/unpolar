---
type: Architecture View
status: Proposed
---
# 3. System context and trust boundaries

**[design choice]** V1 provides user-controlled, reversible filtering on supported
Apple devices. Inference stays local. Collection and fine-tuning are Premium
only in R2 or later ([ADR-0058](adr/0058-premium-collection-and-training.md)). Other browser distributions can reuse the contracts but
must declare and verify their own bridge and permission capabilities.

```text
Legend: --> device-local IPC; ==> explicit external transfer; [ ] process
        Collection and training edges below are Premium only, R2 or later.
IPC means interprocess communication.

Apple device
  [Safari content script]
      --> [background/service worker]
              --> [native Safari app extension: bounded request]
                          |
                  shared App Group storage
                          |
                   [containing Apple app]
                      |             |
   Premium captures ==> iCloud      ==> consented file/user training endpoint
                                    [Premium training provider]
                                          |
                        trained Mac model + derived iOS model
                                          |
                              explicit import on each device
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
R1 uses only local inference and configuration boundaries and has no iCloud
sync. Capture storage, capture sync and training transfers below require
Premium and consent in R2 or later.
[ADR-0059](adr/0059-r2-capture-sync-and-free-model-import.md) reserves
CloudKit for Premium collection, and
[ADR-0063](adr/0063-icloud-syncs-only-collected-data.md) limits it to
collected data: no setting syncs.

| Boundary | Allowed data | Authority and restrictions |
|---|---|---|
| Page to extension | Bounded selected text and minimal identity/context, only from sites that are on and that Safari allows ([section 6](06-plugin-architecture.md#choosing-sites)) | Treat page content as hostile data; validate origin, size and schema |
| JavaScript to native extension | Typed bounded request with correlation/generation IDs | Validate again; reject stale or malformed inputs; no arbitrary commands |
| Extension to App Group | R1: `ConsentRecord`, `UserPreferences`, `FilterRevision`, `DecisionSettings`, `DeviceSiteState`, `PreparationStamp`, and `RuntimeState/` crash markers; R2+ adds durable marked captures with their OK samples, and outbox | Process-safe lock-free reads in `.appex`, atomic POSIX `rename(2)` writes; account partition (R2+); one logical write authority |
| Device to CloudKit, Premium only | Marked captures and OK samples, feedback events, their removal tombstones and sync metadata; no setting, site document or filter ([ADR-0063](adr/0063-icloud-syncs-only-collected-data.md)) | User account only; account change never reassigns old queued content |
| Device to trainer | Explicitly authorized immutable export snapshot with the filters shown in its preview | Recheck destination consent; never export unmarked browsing other than the OK samples paired with marks |
| Trainer to device | Non-executable bounded model artifact with its trained and suggested filters | Trust enrollment, digest, signature, basal contract and lineage, compatibility and resource checks |
| Development to CI/Entire | Synthetic fixtures, source and permitted evidence | No real user content, credentials or automatic public transcripts |

Transient unmarked text may cross device-local IPC for inference. It must not be
persisted, logged or sent off-device. An in-memory bounded cache is transient;
a crash dump or captured log can still disclose content and needs privacy controls.
Model downloads are network operations but do not authorize uploading user data.

**Acceptance:** network-observation tests show no browsing-data egress without
explicit destination consent; in R2+ Premium builds, collection survives
missing inference; app/extension termination is tested; each supported
platform has a demonstrated bridge lifecycle.
Unavailable iCloud leaves local work pending rather than silently changing accounts
or exporting a supposedly complete cross-device dataset.
