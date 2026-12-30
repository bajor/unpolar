---
type: Architecture View
status: Proposed
---
# 3. System context and trust boundaries

**[design choice]** V1 provides user-controlled, reversible filtering on supported
Apple devices. Inference stays local. R1 is inference only with bundled
defaults plus user-pasted imported site documents
([ADR-0055](adr/0055-inference-only.md),
[ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md));
R2 ships the project's
own Rust engine (unblocked from `BYOM-01`, [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md));
R5 adds BYOM custom dense model import gated by `BYOM-01` and Core ML ANE;
R6 adds full CUDA engine builds and the project's openly tuned
models, which the user downloads and imports as files; R7 adds explicit opt-in
(`OFF` by default) local-only user pair collection and local self-export
([ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md));
and R8 sketches an optional one-time paid (never subscription) automation of
the exact same R7 personalized training pipeline with explicit per-run consent
and zero-retention ephemeral processing
([ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)).
No release has subscriptions, background developer telemetry/collection, iCloud
sync, or in-app training
([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
[ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)). Other browser distributions can reuse the contracts but
must declare and verify their own bridge and permission capabilities.

```text
Legend: --> device-local IPC or a file the user moves; [ ] process.
        Zero background user-data egress in any release; zero egress in R1-R7.
        (R8 adds optional one-time per-run-consented ephemeral upload only.)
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
        project release (R6) or compliant external model (R5)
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
In R1–R6 every release uses only local inference and configuration boundaries;
in R7 opt-in local pair storage and user-only local self-export stay strictly
under user control with zero developer egress
([ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md));
and in R8 (`ADR-0088`) only an explicit user-purchased, per-run-consented
automated training run transmits the previewed R7 export bundle over TLS 1.3
for isolated ephemeral execution and immediate zero-retention purge (`EPH-01`).
CloudKit/iCloud sync stays forbidden in every release
([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).

| Boundary | Allowed data | Authority and restrictions |
|---|---|---|
| Page to extension | Bounded selected text and minimal identity/context, only from sites that are on and that Safari allows ([section 6](06-plugin-architecture.md#choosing-sites)) | Treat page content as hostile data; validate origin, size and schema |
| JavaScript to native extension | Typed bounded request with correlation/generation IDs | Validate again; reject stale or malformed inputs; no arbitrary commands |
| Extension to App Group | R1/R2: `ConsentRecord`, `UserPreferences`, `FilterRevision`, `DecisionSettings` (carrying monotonic `statsResetGeneration`), `ImportedSiteRevision` (imported site documents plus bundled-default removal tombstones, [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)), `DeviceSiteState`, `PreparationStamp`, `InferenceRuntimeStats` (`Sensitive/inference-stats-g<N>.json`, aggregate operational counters with zero browsing text/domains/timestamps, [ADR-0097](adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)), and `RuntimeState/` crash markers; R5+ adds imported models and model choices; R7+ adds opted-in `LocalCollectionChoice` (`OFF` by default) and bounded `LocalPairStore` (`<= N` pairs, `PRIV-03`); zero browsed/marked content stored in R1–R6 | Process-safe lock-free reads in `.appex`, atomic POSIX `rename(2)` writes; one logical write authority |
| User-imported file to device | Non-executable bounded model artifact: a project release (R6), a compliant external dense model (basal or non-basal per section 36, R5), a user-trained R7 bundle, or an R8 personalized bundle delivered after a paid one-time run | Signature or provenance badge, digest, static + on-device probe checks, decision contract and resource caps; R1–R7 download no model |
| Optional R8 paid upload to ephemeral service (R8 only, [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)) | Previewed `r6-local-export.schema.json` bundle + one-time payment receipt/token, strictly after fresh per-run GDPR Art. 9 transfer consent | TLS 1.3 + SHA-256 digest check, isolated single-user ephemeral worker running pinned public `unpolar-post-training`, immediate zero-retention purge (`EPH-01`, `PAID-01`); zero traffic when unused (`SEC-01`) |
| Development to CI/Entire | Synthetic fixtures, source and permitted evidence | No real user content, credentials or automatic public transcripts |

Transient unmarked text may cross device-local IPC for inference. It must not be
logged or sent off-device automatically, and in R1–R6 it is never persisted
beyond the memory-only decision cache (in R7+ only explicit opt-in pairs enter
`LocalPairStore` in App Group `Sensitive/`). An in-memory bounded cache is
transient; a crash dump or captured log can still disclose content and needs
privacy controls. R1–R7 make zero network requests for a model; in R8 only an
explicitly purchased, per-run-consented automation run exchanges its export
bundle and resulting model bundle over TLS 1.3 (`EPH-01`).

**Acceptance:** network-observation tests show zero browsing-data egress and no
CloudKit traffic across R1–R7 (and zero background egress for non-paying users
in R8, `SEC-01`), zero unconsented transfer in R8 (`EPH-01`); app/extension
termination is tested; each supported platform has a demonstrated bridge
lifecycle.
