---
type: Architecture View
status: Proposed
---
# 10. Critical flows and failure behavior

**[design choice]** Actors execute effects; domain functions only return immutable
state transitions and effect descriptions. All flows use the typed outcomes in
[section 7](07-module-catalog-contracts.md). There is no product implementation yet.
**[user requirement, 2026-12-06 UTC; amended 2026-12-11 UTC by ADR-0071]**
R1 only infers and presents local filtering. R2 (after `BYOM-01` and the
June 2027 talk) is 100% free and open source: explicit opt-in collection,
optional private-iCloud capture sync (collected records only), previewed
**local self-export** and compliant custom model import (including non-basal
models). All Premium features (consented HTTPS upload to the Premium service,
managed cloud training and delivered-model history) move to **R3 or later**
(`REQ-PREMIUM-DATA-TRAINING`,
[ADR-0058](adr/0058-premium-collection-and-training.md),
[ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).
Before any R3+ Premium provider upload or managed job, recheck Premium access
as well as transfer consent; loss of Premium access leaves local filtering,
custom model import, opt-in collection, capture sync, local self-export and
erasure fully usable.


```text
Legend: --> device-local flow; ==> authorized external transfer
        R2 Free: opt-in capture, private CloudKit sync, self-export, BYOM.
        Premium (R3+): optional managed cloud training and model history.

[user's filters] ----------------------------------+
                                                   v
[site observation] --> [bounded bridge] --> [local inference + pure policy]
                                                   |
                                      [generation-checked dim/reveal]

[opt-in minus/undo] --> [local capture + outbox] ==> [private CloudKit]
                                                        |
                                            [confirmed snapshot + preview]
                                               |                      |
                                     (local self-export)      (R3+ Premium)
                                               |                      |
                                      user's own tools     [Premium training]
                                               |                      |
                                  compliant custom model    trained artifacts
                                               |                      |
                                               +----------+-----------+
                                                          v
                                  [BYOM verify/probe --> stage --> activate]

[sites, imported documents, filters] --> [device-local configuration]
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
   From R2, successful recomputation follows the
   [deterministic pipeline](35-deterministic-inference.md), including after
   cache eviction and handler restart (REQ-DETERMINISTIC-INFERENCE).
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

1. The user marks minus or undo. The adapter snapshots bounded content, adds
   one OK sample picked at random from the items scrolled past
   ([section 6](06-plugin-architecture.md#siteplugin-contract)), and sends one
   stable operation ID; undo removes the mark and its OK sample; the redactor
   removes personal data in memory before the commit (section 31.2). Capture
   never waits for inference or model loading.
2. The persistence adapter validates then commits capture, causal event and outbox
   transactionally. Only then return saved-locally. A lost response retries the
   same ID; different bytes under an existing ID are rejected.
3. Optional private iCloud `device-sync` (Free R2, [ADR-0063](adr/0063-icloud-syncs-only-collected-data.md), [ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)) resumes during supported lifecycle opportunities. Cloud receipt
   confirms both content and event. Account change suspends the old partition.
4. Other devices fetch and merge deterministically. Reordering/duplicates/clock
   skew cannot change the projection. Unresolved causal conflicts and undone marks
   are excluded from effective training input.
5. The user exports a snapshot (R2, `training-export`):
   - **Which rows.** Exclude pairs due under the [retention policy](09-data-architecture.md#retention-policy).
     Expiry invalidates any affected confirmed snapshot before another batch is
     sent; rebuild and confirm again rather than silently shrinking the set.
     With capture sync on (the default), the snapshot is cloud-confirmed,
     with exact membership and sync boundary. Unsynced offline devices are
     disclosed, and unavailable iCloud keeps that export pending. With sync
     turned off by the user, the export falls back to device-local: a
     snapshot of the rows committed on this device only.
     **[user requirement, 2026-11-14]** Before
     a device-local export the app warns that sync is off and the export
     holds only data collected on this device (accepted risk, section 18).
     The app never switches between the two silently.
   - **OK-sample check [user requirement, 2026-11-14].** An item taken as an
     OK sample may later be marked by the user, so every export, and only the
     export, removes such OK samples before anything else. Every row is
     already cut to the one storage window
     ([capture window](09-data-architecture.md#capture-window)), so equal
     items have equal text. The export computes SHA-256 over each row's site ID and
     stored text, removes every OK sample whose hash equals any marked row's
     hash, including marks synced from other devices, and keeps none of these
     hashes afterwards. Nothing is hashed or removed at capture. Rows whose
     redaction differs, because they were captured under another redaction
     configuration, which includes another OS build or another set of name
     schemes on a different device (31.2 step 5), do not match, and such an OK
     sample stays in the export **[assumption: rare on one device, unmeasured
     across devices]**. A pair that loses its OK sample to the hash match is
     not used for training (8.8).
   - **Filters.** The snapshot carries the current filter revision, because
     personal training asks the user's own questions (8.8). The preview shows
     every filter it sends, and the user can leave filters out.
   - **Preview.** The export preview shows exactly the rows, filters and
     fields that will be sent; the user can remove rows, and only the confirmed
     preview's snapshot is exported (section 31.7).
   - **Large snapshots.** Apply the OK-sample check globally, then stream the
     complete indexed batch set ([32.3](32-secure-training-model-delivery.md#323-version-1-dataset-and-provider-protocol)).
     Confirmation binds the index digest. Retry identical missing batches, never
     truncate history or train on a partial set. File export uses the same set.
6. Before file/user-endpoint delivery, recheck consent, destination and generation.
   At-least-once transfer deduplicates event IDs and validates compressed and
   decompressed limits. A receipt means durable ingest, not completed training.
   [Section 32](32-secure-training-model-delivery.md) defines the encrypted
   provider protocol, signed release format and recoverable device installation.

Manual export is the V1 baseline; an automatic endpoint queue is not part of
V1. Nothing guarantees immediate delivery while every Apple process is
suspended.

**Acceptance:** crash after acknowledgement loses no committed mark; overlapping
two-device exports do not duplicate supervision; withdrawing consent stops unsent
transfer; cloud/account failure does not upload to a different account or endpoint.

## Train, validate, activate and roll back

1. The framework verifies snapshot lineage and sets the test pairs aside.
   Then it clusters the remaining marked rows, drops small clusters, matches
   the rest to the user's filters or turns them into suggested filters by
   basal decisions
   ([section 8.8](08-ml-architecture.md#88-personal-training-from-clustered-marks)).
   Too few rows means no release, never a request to annotate.
2. It trains a LoRA adapter for the Mac (primary) model on the remaining yes
   and no decisions with `basal-finetune`, which also writes the merged
   weights, exports them to a Q8_0 GGUF with `basal-export-gguf`, and refits
   the temperatures with `basal-calibrate` against that GGUF on the held-out
   quarter.
3. Produce a bounded non-executable artifact, its trained and suggested
   filters, compatibility manifest, model card, signatures and all provenance
   digests as one tuple.
   The iPhone and iPad artifact is then derived from the primary
   ([section 8.10](08-ml-architecture.md#810-one-training-derived-ios-model))
   and records the primary's digest.
4. It measures each trained model against its original on the test pairs and
   the retention suite, and compares it on the same items with the earlier
   releases it was given, which decides nothing
   ([section 8.9](08-ml-architecture.md#89-measurement-against-the-original)).
   A release holds the models that pass the measurement and the device
   checks. When the Mac model fails either there is no release. When only
   the iPhone and iPad model fails the measurement, or its derivation fails,
   a self-hosted run writes a release with only the Mac model and iPhone and
   iPad keep theirs (8.10 rules 4 to 6).
5. Import treats the artifact as hostile until signer trust, size/format limits,
   weights/tokenizer/calibration/runtime/quantization, basal contract and
   lineage pass.
   A valid signature from an unknown key is not trusted provenance. Import
   shows a measurement record when the release carries one and never
   requires or judges it.
6. Stage inactive. User activation atomically swaps a complete validated tuple
   against the expected device-local generation. Newer inference work uses it;
   older results are stale. Keep the previous valid tuple recoverable.
7. Rollback is an explicit local transition that restores the earlier compatible
   weights, calibration file and profile together. Revalidate current compatibility;
   an earlier validation is not perpetual authorization after a runtime change.
8. A Premium user who picks an older release from the model history
   ([section 8.10](08-ml-architecture.md#810-one-training-derived-ios-model)
   rule 8) downloads it again when the device no longer holds it; it then
   passes steps 5 and 6 like any release, as an explicit choice of that release
   and never as an update.

**Acceptance:** interruption at every stage leaves a usable previous tuple or an
explicit unavailable state; a bad base, contract, calibration file or lineage cannot activate; a failed
project derivation, or a project model that fails the measurement against
its original, publishes nothing and leaves the previous release active;
changing or rolling back the Mac model leaves the iPhone and iPad model unchanged,
and the reverse; rollback invalidates caches. Activations are local to the device.

## Settings, erasure and additional sites

1. Filters change only by the user: adding, editing, reordering, switching or
   removing one commits a new filter revision, and results for a changed
   question are stale. A personal model's trained filters change only when the
   framework trains again; activating the new release invalidates older
   probabilities. A suggested filter becomes active only when the user adds it.
2. Undo changes preference projection. Erasure separately removes captured payloads
   and propagates tombstones through known stores/receipts. Report uncontrolled
   exported-copy and trained-model limitations from section 9.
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
   imported site reveals what it dimmed and leaves its collected rows for the
   Collected data screen to remove.
4. Turning a site off, or all filtering off, commits a new preferences
   revision; each plugin reveals what it dimmed and stops, and older results
   are stale. Turning a site on starts a new page session; no earlier result
   is applied again. How the switch reaches open pages, from the popup and
   from the app: [section 6](06-plugin-architecture.md#activation-on-a-page).

## Configuration sync and restore

[ADR-0059](adr/0059-r2-capture-sync-and-free-model-import.md) withdrew this
flow, and [ADR-0063](adr/0063-icloud-syncs-only-collected-data.md) keeps every setting on its device. For the R2
Premium path, which syncs only collected data, see
[capture, synchronize and export](#capture-synchronize-and-export).
