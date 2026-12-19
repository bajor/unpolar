---
type: Architecture View
status: Proposed
---
# 9. Data, privacy and explicit state ownership

**[user requirement, 2026-12-06 UTC; amended 2026-12-11 UTC by ADR-0071 and
2026-12-17 UTC by [ADR-0075](adr/0075-r2-before-the-talk-and-one-rust-engine.md)]**
From R2 (after R1 and `BYOM-01`, before the June 2027 talk), opt-in captured rows,
`CollectionChoice`, optional private-iCloud capture sync (collected records
only), retention, local statistics and previewed **local self-export** belong
to **R2 Free** (`github.com/bajor/unpolar`, Apache-2.0). All Premium features
(managed cloud upload, personal fine-tuning and delivered-model history) move
to **R3 or later** (`REQ-PREMIUM-DATA-TRAINING`,
[ADR-0058](adr/0058-premium-collection-and-training.md),
[ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).

**Partly deferred, 2026-12-06.** R1 stores no collected rows: the capture,
retention, removal, export and sync of this section wait for R2. R1 persists the agreement, the site switches, the filters,
`DecisionSettings`, `DeviceSiteState` and the preparation stamp (the
probability cache is memory-only, below), all on the device as small atomic
revisioned files (no SQLite WAL in the R1 extension handler, preventing iOS
`0xdead10cc` suspension kills under `NSFileProtectionComplete`;
[ADR-0055](adr/0055-inference-only-until-dss-2027.md),
[ADR-0063](adr/0063-icloud-syncs-only-collected-data.md),
[ADR-0064](adr/0064-architecture-review-hardening.md)).

**[design choice]** Persistent state is immutable input/output data for pure domain
transitions. Only named effect adapters persist it. There are no global mutable
stores, shared singleton state or implicit preference/model reads in the core.
The [contract catalog](07-module-catalog-contracts.md) owns API semantics.

| Entity | Single authoritative owner | Required identity/provenance |
|---|---|---|
| Ephemeral content observation | content-filtering | Page/session, native content key or scoped fallback, text revision, selected representation and bounded input digest |
| CapturedContent | feedback-collection | Capture ID, bounded `RedactedText` (cut to the model-independent [capture window](#capture-window)) or none (metadata-only), redaction configuration version ([section 31.2](31-privacy-consent-and-legal-notices.md#312-redaction-on-the-device-before-storage)), Unicode/UTF-8 capture profile, source identity, truncation/reason, time, representation hash, kind (marked or OK sample, with its pair), and storage window (`storage_char_limit`, `item_text_byte_cap`; no standalone capture tokenizer digest, [ADR-0064](adr/0064-architecture-review-hardening.md)); the export's text hash is not stored (section 10) |
| CollectionChoice | feedback-collection (R2 Free) | `unanswered`, `on` or `off`; per device and never synced; turning off keeps local rows and stops new capture/sync (REQ-COLLECTION-CHOICE, [ADR-0063](adr/0063-icloud-syncs-only-collected-data.md), [ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)) |
| FeedbackEvent | feedback-collection | Event/device/account namespace, capture ref, mark/undo operation, causal predecessor IDs |
| RetentionPolicy | feedback-collection, per device and never synced | Revisioned `KeepForever` (default) or `DeleteAfter(days: PositiveDays)`; [expiry authority](#retention-policy) |
| FilterObservation | content-filtering | Exact weights/tokenizer/calibration/runtime/profile revisions, item input digest, filter question digest and context revision; answered with probabilities or unavailable ([section 7](07-module-catalog-contracts.md)) |
| ConsentRecord | consent, per device and never synced | Monotonic `consentRevision` (incremented on both `Accept` and `Withdraw`), accepted document version, SHA-256 digests and consent timestamp in `Sensitive/` App Group store (`CompleteFileProtection`, never synced) |
| UserPreferences | filter-settings, per device and never synced | Immutable revision, enable/reveal settings, filtering on/off, the user's explicit on/off per `SiteId` (a site without one is on) ([section 6](06-plugin-architecture.md#choosing-sites)) |
| FilterRevision | filter-settings, per device and never synced | Immutable revision of the user's filters on this device: for each `RegistrableDomain`, at most one filter (displayed using the canonical `RegistrableDomain` as filter name and `QuestionDefinition.question` as question name), with its `FilterId`, its questions (one to three on iPhone and iPad, one to nine on the Mac, in order, [ADR-0066](adr/0066-three-ios-nine-macos-questions.md)), each with 2 to 5 answers (each an `AnswerId` and its text, in order), hiding `AnswerId`s and threshold, and the filter's active flag and origin (written by the user, added from an example, or R2+ added from a suggestion with its release digest); a filter whose domain no site of this app version covers is kept unchanged and inactive ([ADR-0033](adr/0033-user-filters-with-gates.md), [ADR-0042](adr/0042-site-filters-with-answer-choices.md), [ADR-0045](adr/0045-one-filter-per-domain.md), [ADR-0056](adr/0056-filters-stay-on-their-device.md)) |
| DecisionSettings | filter-settings, per device and never synced | The per-post timeout, the window of posts below the screen and the result cache's number of entries, each within the bounds of [section 29.9.1](29-device-performance.md#2991-per-post-wait-deadline-window-and-decision-cache) ([ADR-0057](adr/0057-five-seconds-per-post.md)) |
| ImportedSiteRevision | filter-settings, per device and never synced | Immutable revision of the site documents the user pasted: each document's exact bytes, its SHA-256 (which is its `SiteId`), and the name, patterns, each pattern's `RegistrableDomain` and selectors decoded from it, with the time of the import; at most 32 ([section 6](06-plugin-architecture.md#the-site-document)) |
| DeviceSiteState | filter-settings, per device and never synced | The supersession pairs (imported document, bundled plugin) `AdoptCatalog` recorded on this device and the `SiteId`s the user has seen listed ([section 6](06-plugin-architecture.md#choosing-sites)) |
| Sync state and delivery receipts | device-sync | Account partition, cloud change state, exact acknowledged IDs/digests, retry/consent scope |
| DatasetSnapshot | training-export (R2), from the sync boundary device-sync reports | Exact eligible event IDs/digests, causal projection, schema/profile versions, sync boundary and the complete [batch index](32-secure-training-model-delivery.md#323-version-1-dataset-and-provider-protocol) digest |
| Labelled decisions and filter lists | local-training, outside the product repository ([ADR-0036](adr/0036-separate-training-repository.md)) | Cluster constants, the Mac model tuple digest, the filter revision used, each kept cluster's size and its matched filter or suggestion, dropped-cluster count, the yes and no example IDs, which pairs are test pairs and which pairs are kept out with them ([section 8.8](08-ml-architecture.md#88-personal-training-from-clustered-marks), [8.9](08-ml-architecture.md#89-measurement-against-the-original)) |
| ModelArtifact | model-management consumes trainer output | Starting model, purpose, basal lineage (base and any fused adapter), runtime/tokenizer/quantization, calibration file, trained and suggested filters, dataset/license manifest, signer and content digests; for a derived artifact, `derived_from`, recipe and derivation record digests instead of a training dataset; performance record digest and, for a model the pipeline trained, measurement record digest ([section 8.7](08-ml-architecture.md#87-model-release-record)) |
| PreparationStamp | model-management, per device and never synced | 5-field stamp (`artifactDigest`, `ArtifactValidation` version, runtime binary digest, tokenizer digest, `n_ubatch`) written atomically in App Group `Sensitive/` so the handler maps read-only GGUF weights from `UnpolarBundledModel.framework` |
| Device activation | model-management | Device-local generation and validated complete artifact tuple; user authorization and previous tuple |

## Capture and synchronization

The sequence of steps is in
[section 10](10-critical-data-flows.md#capture-synchronize-and-export). The
data rules it relies on:

1. **Durable receipt.** The capture adapter commits content, event and outbox
   in one transaction, and a saved receipt means durable local persistence.
   Inference is optional independent enrichment. Missing text creates an
   explicit metadata-only mark, never invented labels.
2. **Merge.** Event IDs merge idempotently, and reuse of an ID with a
   different digest is rejected. Causal supersession represents undo; wall
   clocks never choose a winner. Concurrent contradictory heads remain
   unresolved and excluded until an explicit resolution.
3. **Sync boundary.** R1 has no iCloud sync. From R2, when opt-in collection
   ships in the free tier ([ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)),
   optional private-iCloud capture sync carries only the collection records
   listed [below](#configuration-sync-and-restorable-history), partitioned
   by the user's account
   ([ADR-0059](adr/0059-r2-capture-sync-and-free-model-import.md),
   [ADR-0063](adr/0063-icloud-syncs-only-collected-data.md)). Its default
   and disclosure are set in the collection choice question, and the user
   can turn it off in Settings
   ([section 31.5](31-privacy-consent-and-legal-notices.md#315-notices-and-consent-before-first-use)
   item 6). An event and its content must be
   cloud-confirmed before inclusion in a cross-device export. The R2 export
   reads the cloud-confirmed snapshot, covering every synced device; with
   sync turned off, export falls back to device-local and holds only this
   device's committed rows.
4. **Snapshot.** Export exactly the recorded snapshot across all indexed batches,
   without a whole-snapshot size cap. A partial receipt never authorizes training.
   Offline devices may still hold unsynced marks; the UI cannot call the snapshot
   complete for those devices. iCloud unavailable means local pending, with an explicit
   status and foreground retry.

Shared App Group storage requires transaction and crash-recovery evidence from
the app and the native extension. **[design choice, ADR-0064]** In R1, small
immutable revisioned files written atomically via temp-file + POSIX `rename(2)`
(`.completeFileProtection`) replace SQLite WAL in the extension handler so
zero persistent file locks survive between `beginRequest` calls (preventing
iOS `0xdead10cc` crashes on suspend/lock). Because APFS `rename(2)` is atomic
for readers, the extension handler performs lock-free `open`/`read`/`close`
with zero `NSFileCoordinator` XPC calls on the hot read path; containing-app
writes use temp-file + `rename(2)` with `expectedRevision` compare-and-retry
(and if `NSFileCoordinator` is used on a write path, it runs inside
`ProcessInfo.performExpiringActivity`). When R2 Free opt-in collection
([ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md))
adds SQLite capture storage, the extension opens, transacts and closes per
message with no persistent connection pool and tests lock/suspend cycles
explicitly.
Background scheduling is a platform opportunity, not a deadline guarantee.

## Configuration sync and restorable history

No configuration syncs, and there is no configuration history or restore
([ADR-0059](adr/0059-r2-capture-sync-and-free-model-import.md),
[ADR-0063](adr/0063-icloud-syncs-only-collected-data.md)). Site switches,
imported site documents, filters, decision settings, model choices, the
collection choice and the retention policy stay on the device where they
were set. The R2 Free opt-in capture sync record allowlist is redacted captures
and their OK samples, feedback events, and the removal tombstones of both,
including those that retention writes. Cloud receipts and retry state
identify those records. **[design choice, ADR-0064]** A device whose
`CollectionChoice` is `off` neither writes nor pulls collection records from
CloudKit (satisfying `PRIV-03`, `31.1 item 3` and `CFG-01` without
contradiction); rows previously stored locally on that device stay visible
and removable. Because filters stay device-local (`ADR-0056`), the R2 export
preview warns when marks synced from other devices are paired with only the
exporting device's filters. The capture sync admission rules above and CFG-01
cover this boundary.

## Capture window

**[design choice, amended by ADR-0064]** R1 pins a versioned `capture_profile`
in `perf/budgets.yaml` using model-independent Unicode character and UTF-8
byte limits (`storage_char_limit`, `item_text_byte_cap`) instead of a
standalone capture tokenizer (retiring experiment 33.5 and removing the
`docs/09` vs `docs/30` tokenizer conflict). In R1 inference, `DecisionKit`
cuts extracted state text to the profile's character/byte window
(`storage_char_limit: 1200`, `item_text_byte_cap: 2400`; **[user requirement,
2026-12-19 UTC]** the owner confirmed both values unchanged in card `026c`,
citing [M-2026-12-09](measurements/2026-12-09-review-measurements/index.md))
and, only when dense
non-EN/PL Unicode (such as CJK or emoji sequences) exceeds remaining `n_ctx`
room, deterministically caps rendered state tokens to fit the active model's
`n_ctx`. When R2 Free opt-in collection ships (`ADR-0071`), capture redacts first
and cuts to the same character/byte window identically for marks and OK samples
on every device;
rows record the profile version and model choice never rewrites rows. **[user
requirement, 2026-11-20]** R1 inference and R2 training use the stored window's
text as the format-2 state without cutting EN/PL prose below the storage window
for speed (REQ-RUNTIME-PROMPTS, BUDGET-04); each model counts its own tokens only
to check that a prompt fits its context
([section 30.5](30-inference-placement.md#305-filters-at-inference)).
Filter construction enforces an exact token fit check against the device's active tokenizer (`pico-t` / `n_ctx = 1,024` on iOS/iPadOS; `basal-omni-pico` / `n_ctx = 2,048` on macOS) leaving at least
`min_post_token_allowance` (`600` tokens) so no saved filter can crowd out
normal Polish/English posts (DEC-02, FILTER-01).

## Cache identity and lifetime

Training dedup identity is distinct from inference-cache identity. The latter
includes the exact bounded input (the stored-window text and site), context,
normalization, the filter's question digest (the question and the answer
texts in their order, as rendered), language, and
weights/tokenizer/calibration/runtime/quantization revisions. Its value is the
calibrated probabilities, never a cover decision: hiding answers and
thresholds are applied by policy and are not part of the key, so changing
them needs no inference, while a changed question, answer text, answer count
or answer order is a new key and is asked again
([ADR-0042](adr/0042-site-filters-with-answer-choices.md)). Policy instructions additionally bind
filter/policy/reveal/page generations and are not reused as model results. Changing a model, rollback or context cannot reuse obsolete
classifications. Every decode enters the cache, whether its post is
dimmed or not. Cache is memory-only, bounded by the user's number of
entries and the 2.0 MB of its ledger entry, evicts the least recently used
entry first
([section 29.9.1](29-device-performance.md#2991-per-post-wait-deadline-window-and-decision-cache)),
and is cleared when its ownership scope ends. No cache dump of raw text or filter text enters CI.

**[design choice, R2]** Bind the qualified execution-policy identity into
the runtime/context revisions above; [section 35](35-deterministic-inference.md)
owns its fields and repeatability checks. Cache warmth and prior requests
must not change the probabilities recomputed for the same key.

## Persistence and egress policy

| Data | Device persistence | User iCloud | External trainer | Development evidence |
|---|---|---|---|---|
| Unmarked browsing text, except OK samples | No; bounded transient memory/IPC only | No | No | Synthetic fixtures only |
| OK sample (one per minus mark, redacted, linked to its mark) | Yes | Yes when enabled/account available | Explicit authorized snapshot only | Synthetic/redacted reproduction only |
| Marked capture (redacted text only, 31.2) + event | Yes | Yes when enabled/account available | Explicit authorized snapshot only | Synthetic/redacted reproduction only |
| Settings/revisions (filtering, collection choice, retention policy and site switches) | Yes, per device | No ([ADR-0063](adr/0063-icloud-syncs-only-collected-data.md)) | No | Synthetic only |
| Filters (each domain's filter, its questions, answers, filter gates and origin) | Yes, on the device that wrote them | No ([ADR-0056](adr/0056-filters-stay-on-their-device.md)) | Explicit authorized snapshot only, shown in its preview | Synthetic only |
| `DecisionSettings` (timeout, window, cache size) | Yes, per device | No | No | Synthetic only |
| Session reveal LRU (`(siteId, itemId)` opaque keys per tab/origin) | No; bounded ephemeral `browser.storage.session` only (zero text) | No | No | Synthetic only |
| Imported site documents | Yes | No | No | Published or synthetic documents only |
| Safari website access, consent record | Safari and the device store, per device | No | No | Synthetic only |
| Endpoint secrets and trust keys | Platform secure storage | No content-record copying | Protocol-scoped authentication only | Never |
| Model choices, one for Mac and one for iPhone and iPad: release digest, model tuple hash, generation ([section 8.10](08-ml-architecture.md#810-one-training-derived-ios-model) rule 6) | Yes | No | No | Synthetic only |
| Model performance records (device cost only) and trained and suggested filter lists | Yes, in the model history | No | Premium keeps the releases it delivered until the user asks for removal ([section 8.10](08-ml-architecture.md#810-one-training-derived-ios-model) rule 8) | Synthetic only |
| Measurement records (numbers and digests, no row text) | Yes, with the release they belong to | No: a record travels inside its release | Premium keeps them with the releases it delivered and in the reports of its runs until the user asks for removal (8.10 rule 8) | Synthetic only |
| Model weights | Local artifact store | Only an explicit file transfer | Trainer owns authorized input/output | Approved public/synthetic artifacts only |
| Logs, screenshots, crash dumps, traces | Bounded diagnostic policy | No automatic upload | No automatic upload | Private access, redaction and retention policy |

Captures, events, snapshots, filters, imported site documents, the
trained and suggested filter lists, measurement
records, personal models and the model choice are special-category data by default: protection `complete`, excluded
from backups, and off the device only by a confirmed transfer (R3+ Premium
provider upload) or, for captures and events, by optional R2 Free private iCloud
capture sync ([ADR-0063](adr/0063-icloud-syncs-only-collected-data.md),
[ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md),
[section 31.1](31-privacy-consent-and-legal-notices.md#sensitive-by-default)).

Device-local IPC is transmission between processes; it is not off-device egress.
No statement that unmarked content is never transmitted should conceal that IPC.
The privacy gate observes network, filesystem and diagnostics, not only HTTP code.
Transport, consent grants, protected staging and provider retention are owned by
the [secure delivery protocol](32-secure-training-model-delivery.md#322-consent-transport-and-storage).

## Erasure, retention and undo

Undo changes the effective preference; it is not erasure. Removing a row on the
Collected data screen ([section 31.7](31-privacy-consent-and-legal-notices.md#317-collected-data-see-remove-and-count))
erases that row; removing everything erases every row the same way. Store
sensitive captured text separately from the append-only metadata log so an
authorized erasure can
remove the payload and retain a minimal non-content tombstone. Propagate deletion
through device/iCloud and known endpoint receipts, purge local caches/snapshots,
and prevent stale replicas restoring erased content. Account and erasure epochs
participate in projection.

Local reset (task `041a`) atomically overwrites each `Sensitive/` entity file
(`FilterRevision`, `DecisionSettings`, `UserPreferences`, `DeviceSiteState`) with
a clean empty default state whose persisted revision counter is
`previousRevision + 1` (removing prior sensitive data via atomic rename while
preserving monotonic revision watermarks across app and extension restarts).
Deleting filters and site configuration in Settings removes the device-local
records. Erasing collection settings returns the choice to `unanswered` and
requires a new answer before collection can resume (REQ-COLLECTION-CHOICE,
[ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).

### Retention policy

**[user requirement, 2026-11-18; design choice for execution]** Automatic removal
is off by default (REQ-DATA-VISIBILITY). `feedback-collection` owns the policy,
expiry decisions and erasure. The policy is per device and never syncs
([ADR-0063](adr/0063-icloud-syncs-only-collected-data.md)). With optional R2
Free private iCloud capture sync on (`ADR-0071`), `device-sync` transports the
tombstones that expiry writes, within the same account, like any other removal;
with sync off they stay on the device. **[design choice, amended by ADR-0064]** A pair that one
device's policy expires is therefore removed on every device of the account
that participates in capture sync, so the shortest retention set on any
collecting device applies to the synced rows. For example, with 30 days on
the Mac and 7 days on the iPhone, a synced pair is removed everywhere 7 days
after its mark; the Retention settings screen discloses this cross-device
tombstone effect explicitly so users on a `KeepForever` device are never
surprised by another device's shorter policy. No other account's policy
applies, and an unresolved concurrent change of this device's policy pauses
expiry.

1. Store `KeepForever` or `DeleteAfter(days: PositiveDays)`, not a separate flag
   and nullable duration. Fresh installs and upgrades without a policy use
   `KeepForever`. Reject zero, negative, fractional and overflowing durations.
   Unreadable policy state pauses expiry with an error, never a guessed duration.
   Enabling removal or shortening its duration previews how many existing rows
   are due and requires confirmation against the current policy revision.
2. A day is 24 hours in UTC. The native mark's original commit time anchors its
   whole pair, including a pending or later-filled OK sample. The pair is due
   when `now >= marked_at + days * 24 hours`, using checked arithmetic and an
   injected current time. Retries, sync arrival and sample fill never reset age.
   For example, a mark at 2026-11-01 12:00 UTC with 7 days expires at
   2026-11-08 12:00 UTC, with its sample, not a day after the sample arrives.
3. Run indexed, bounded expiry work on app launch or foreground, protected-data
   availability and native collection operations. No always-running process or
   exact background deadline is assumed. Show due rows as pending removal until
   erased; missing execution, locked storage or offline replicas can delay erasure.
   Never include due rows in a new export, even while physical removal is pending.
4. Recheck policy and erasure generations in the deletion transaction. Remove the
   pair's retained payloads and invalidate pending fills and affected staged
   snapshots through the existing tombstone path. Sync propagates these tombstones;
   old replicas and retries cannot restore content. Disabling retention or extending
   its duration stops newly unauthorized expiry, never restores deleted rows.
5. Expiry remains authorized after agreement withdrawal; erasure controls remain
   reachable without authorizing collection. Record expiry separately from manual
   removal in protected, non-content statistics. Local retention does not change
   completed external copies or Premium retention, or untrain a model. Invalidated
   partial transfers follow [32.3](32-secure-training-model-delivery.md#323-version-1-dataset-and-provider-protocol).

No design can recall an exported copy outside its controlled destination or claim
that deleting examples removes their influence from an already trained model.
Disclose those limits; allow model deletion/rollback and require retraining without
erased data where that is the agreed remedy. Backup and offline-device erasure
latency and endpoint deletion receipts remain acceptance gates,
not verified product behavior.

**Acceptance:** VIEW-01 covers default-off retention, cutoff boundaries, policy
changes, suspended catch-up and expiry races. Properties also cover duplicate,
reordered and undo-before-mark delivery, clock skew, account change, crash after
commit, missing inference, lost endpoint
acknowledgement and erasure replay. Privacy tests detect unintended persistence,
logs and egress. No successful receipt is returned before durable commit.
