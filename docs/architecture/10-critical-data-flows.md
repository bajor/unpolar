---
type: Architecture View
status: Proposed
---
# 10. Critical flows and failure behavior

**[design choice]** Actors execute effects; domain functions only return immutable
state transitions and effect descriptions. All flows use the typed outcomes in
[section 7](07-module-catalog-contracts.md). There is no product implementation yet.
**[user requirement, 2026-12-21 UTC; amended 2026-12-24 and 2026-12-26 UTC]**
R1 infers and presents local filtering. R2 ships the project's own Rust engine.
R5 adds compliant custom dense model import (including non-basal models), Core
ML ANE, and imported site documents. R6 adds full CUDA builds and the models
the project tunes in the open on public datasets, which the user downloads as
release files and imports. R7 adds explicit opt-in (`OFF` by default)
local-only user pair collection, user-only local self-export, strictly local
off-app AI pair-to-question labeling (`ATTR-01`), and strictly local off-app
personal fine-tuning guarded by local multi-domain generalization & teacher
verification (`MEAS-04`, zero external LLM APIs and zero pipeline uploads)
([ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)).
R8 sketches an optional one-time paid (never subscription) automation of that
exact same R7 export + personalized fine-tuning pipeline with explicit per-run
consent and immediate zero-retention purge
([ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)).
No release has subscriptions, background developer collection/telemetry, iCloud
sync, or in-app training, and R1–R7 make zero network requests for a model or
user data ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
[ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)).

```text
Legend: --> device-local flow; ..> a file the user moves (download, import)
        { } where it runs

{device}
[user's filters] ----------------------------------+
                                                   v
[site observation] --> [bounded bridge] --> [local inference + pure policy]
                                                   |
                                      [generation-checked dim/reveal]

[sites, imported documents, filters] --> [device-local configuration]

{project, R6}
[public datasets] --> [scrub] --> [train, measure] --> [signed release]
                                                              :
{device}                                                      v
[external model, R5] ..> [import: verify, probe] <.. [release file, R6]
                                   |
                         [stage --> activate / roll back]
```

## Extract, classify and present

1. A site plugin acts only while its site is on
   ([section 6](06-plugin-architecture.md#activation-on-a-page)). It identifies
   the page/content revision and bounded representation.
   Content script relays to background code, then the native extension. Validate
   origin, schema, size, deadline and correlation at each boundary.
2. Classification orchestration computes the full semantic cache identity for
   the active filter of the page's domain. A hit is valid only for the exact input, filter question,
   model tuple, profile and context revisions; it holds probabilities, not a
   cover decision.
3. For a miss, the background script sends eligible items in the order of
   [section 29.9.1](29-device-performance.md#2991-per-post-wait-deadline-window-and-decision-cache): visible items first, in bounded native batches,
   then the posts below the viewport one at a time; the runtime executes the
   platform's prepared profile model behind `InferencePort` (in-process inside
   `SafariWebExtensionHandler` on iOS/iPadOS; inside the persistent macOS XPC
   service `app.unpolar.macos.inference-xpc` hosting `BasalRuntime` + Metal on
   macOS so `.appex` recycling avoids Metal/KV cold starts,
   [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md),
   [section 30](30-inference-placement.md)). For each item the runtime reads
   the state (the item text cut to the model-independent storage window) once
   using sequence-copy state reuse (`llama_memory_seq_cp`, within `MODEL-05`'s
   `0.01` tolerance, [ADR-0064](adr/0064-architecture-review-hardening.md)),
   and asks the active filter of the page's canonical domain sequentially (one
   format-2 prompt per question, up to three on iOS/iPadOS and nine on macOS,
   stopping early on the first match via `DecisionEngine`'s prefix session,
   [ADR-0066](adr/0066-three-ios-nine-macos-questions.md)); the item is covered
   when its filter gate fires
   ([section 30.5](30-inference-placement.md#305-filters-at-inference)).
   Cancellation or insufficient evidence returns a typed unavailable result.
   Only an item without readable text skips inference; it is not dimmed.
4. Pure policy combines the current filter revision, preferences and valid
   observations: it dims when, for any question the device asks of the domain's active filter
   (up to three on iPhone and iPad, up to nine on the Mac, [ADR-0066](adr/0066-three-ios-nine-macos-questions.md)), the hiding probability is
   above that question's threshold (8.3), and names the filter and the question. A threshold or hiding-answer
   change re-applies the cached probabilities without inference. Missing evidence never implies safe
   content or permission to dim.
5. The presentation adapter checks page, content and policy/model/reveal generations
   immediately before applying. Navigation, recycling, editing, reveal or disable
   invalidates older commands. Content remains accessible and revealable.

**Acceptance:** tests reproduce late inference after navigation/reveal/model change,
after a filter is changed, switched off or removed, and after the site or all
filtering is turned off, and show no stale dimming.
Timeouts, process termination and invalid inputs fail open with an observable
degraded status, not a fabricated classification.

## Capture, synchronize and export

Withdrawn for R1–R6 by
[ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md):
in R1–R6 no release captures, syncs, or exports what the user browses or marks.
In **R7** ([ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)),
explicit per-device opt-in (`OFF` by default) captures bounded local pairs in
App Group `Sensitive/` with user-only local self-export (`LCOL-01`) and zero
developer upload. In **R8 (sketch)** ([ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md),
gated by `R8-01`), an optional one-time paid run may upload the previewed R7
export bundle strictly after fresh per-run GDPR Art. 9 transfer consent to an
isolated, **egress-restricted** (default-deny outbound) ephemeral worker executing the pinned public
`unpolar-post-training` R7 pipeline (`PAID-01`) with strictly **local
self-hosted open-weights teacher models** for data labeling (`ATTR-01`) and
fine-tuned model verification (`MEAS-04`) — zero external third-party LLM API
calls — delivering the qualified dense bundle back into `ModelArtifactSource`
and purging all uploaded/intermediate data immediately upon completion
(`EPH-01`). CloudKit/iCloud synchronization stays forbidden in
every release (`CFG-01`).

## Train, validate, activate and roll back

1. **(R6, the project.)** The public framework in
   `github.com/bajor/unpolar-post-training` (canonically renamed from
   `unpolar-training` per
   [ADR-0077](adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md))
   reads only
   approved, openly licensed public datasets at recorded revisions, scrubs
   them with `local-training scrub`
   ([section 31.3](31-privacy-consent-and-legal-notices.md#313-project-training-corpora))
   and sets the test items aside
   ([section 8.8](08-ml-architecture.md#88-open-model-tuning-on-public-datasets),
   [8.9](08-ml-architecture.md#89-measurement-against-the-original)).
   No user data enters a run (REQ-OPEN-TRAINING).
2. It trains a LoRA adapter for the Mac (primary) model using the pinned
   open-source (`LIC-01`-approved permissive OSI) training toolchain
   ([ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)), merges the
   adapter into the weights, exports them to a Q8_0 (or recipe quant) GGUF,
   and refits the temperatures against that GGUF served by
   `unpolar-inference`'s pinned `decisions` CLI on held-out calibration items.
3. Produce a bounded non-executable artifact, its compatibility manifest,
   datasheet, model card, signatures and all provenance digests as one tuple.
   The iPhone and iPad artifact is then derived from the primary
   ([section 8.10](08-ml-architecture.md#810-one-training-derived-ios-model))
   and records the primary's digest.
4. It measures each trained model against its original on the held-out
   dataset items and the retention suite, and compares it on the same items
   with the project's earlier releases, which decides nothing
   ([section 8.9](08-ml-architecture.md#89-measurement-against-the-original)).
   The project publishes a release only when the Mac model and its derived
   iPhone and iPad model both pass the measurement and the device checks;
   otherwise it publishes no release of that starting model and devices
   keep the model they run (8.10 rule 4).
5. The project signs the release with its key (MODEL-06) and publishes it
   with the framework tag, recipe and constants, dataset revisions and
   digests, run report and measurement record on its public Hugging Face
   repository, linked from the website (track D, OPEN-01).
6. **(The device.)** The user downloads the release file and imports it
   through the file picker, AirDrop or the iCloud Drive file picker
   (card `077`, `BYOM-04`); the app downloads nothing. Import treats the
   artifact as hostile until signer trust, size/format limits,
   weights/tokenizer/calibration/runtime/quantization, basal contract and
   lineage pass ([section 32.4](32-secure-training-model-delivery.md#324-signed-release-and-trust)).
   A valid signature from an unknown key is not trusted provenance. Import
   shows a measurement record when the release carries one and never
   requires or judges it.
7. Stage inactive. User activation atomically swaps a complete validated tuple
   against the expected device-local generation. Newer inference work uses it;
   older results are stale. Keep the previous valid tuple recoverable.
8. Rollback is an explicit local transition that restores the earlier compatible
   weights, calibration file and profile together. Revalidate current compatibility;
   an earlier validation is not perpetual authorization after a runtime change.
   A user who wants a release the device no longer holds imports its file
   again; it passes steps 6 and 7 as an explicit choice of that release,
   never as an update.

**Acceptance:** interruption at every stage leaves a usable previous tuple or an
explicit unavailable state; a bad base, contract, calibration file or lineage cannot activate; a failed
project derivation, or a project model that fails the measurement against
its original, publishes nothing; the app makes no network request for a
model; changing or rolling back the Mac model leaves the iPhone and iPad model unchanged,
and the reverse; rollback invalidates caches. Activations are local to the device.

## Settings, erasure and additional sites

1. Filters change only by the user: adding, editing, reordering, switching or
   removing one commits a new filter revision, and results for a changed
   question are stale. Activating another model invalidates older
   probabilities.
2. Erasure is local reset or removal in Settings
   ([section 9](09-data-architecture.md#erasure-retention-and-undo)); in R1–R6
   no collected row exists to remove, and in R7 single-pair delete, clear-all
   and local reset also erase `LocalPairStore` and reset
   `LocalCollectionChoice` to `off`
   ([ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)).
3. In R1 a new bundled site is added in `github.com/bajor/unpolar-sites`, published
   as an immutable release to `github.com/bajor/unpolar-sites`, and
   pinned in `github.com/bajor/unpolar` (`ADR-0038`,
   [ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md)), starting
   on for every user who has not turned that site off, reading nothing until
   Safari allows it ([section 6](06-plugin-architecture.md#choosing-sites)). From
   R2,
   the user adds a site themselves by pasting a site document into the app,
   which validates it and saves it on; nothing is downloaded at run time
   ([section 6](06-plugin-architecture.md#importing-a-site)). Removing an
   imported site reveals what it dimmed.
4. Turning a site off, or all filtering off, commits a new preferences
   revision; each plugin reveals what it dimmed and stops, and older results
   are stale. Turning a site on starts a new page session; no earlier result
   is applied again. How the switch reaches open pages, from the popup and
   from the app: [section 6](06-plugin-architecture.md#activation-on-a-page).

## Configuration sync and restore

Withdrawn: nothing syncs in any release, and every setting stays on its
device (REQ-CONFIG-SYNC,
[ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
