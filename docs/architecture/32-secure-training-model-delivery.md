---
type: Architecture View
status: Proposed
---
# 32. Secure training transfer and Apple model delivery

**Deferred, 2026-12-06.** R1 has no export, upload or model download; this
protocol waits for R2, which ships after R1 and before the talk
**[user requirement, 2026-12-17]**
([ADR-0055](adr/0055-inference-only-until-dss-2027.md),
[ADR-0075](adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and its
Premium parts wait for R3 or later.

**[design choice; amended 2026-12-11 by ADR-0071]** This is the authoritative
transfer, artifact-authentication and installation protocol for
REQ-TRANSFER-CONSENT, REQ-ENCRYPTED-TRANSIT and REQ-MODEL-ATOMIC. It refines
the [contracts](07-module-catalog-contracts.md), not the
[product intent](02-product-business-architecture.md#20-product-intent-and-user-control).
From R2 (after `BYOM-01`), the public host (`github.com/bajor/unpolar`,
Apache-2.0) owns opt-in local self-export (file, AirDrop, iCloud Drive) and
custom model import (`model-management`, including non-basal models per
[section 36](36-custom-model-verification-and-import.md)), `local-training`
owns standalone computation and publication in `github.com/bajor/unpolar-training`
([ADR-0036](adr/0036-separate-training-repository.md)), `unpolar-inference`
publishes the versioned import/qualification contract and DecisionKit
([ADR-0037](adr/0037-inference-repository.md)), and closed
`github.com/bajor/unpolar-premium` owns consented HTTPS provider upload and
managed cloud training (`REQ-PREMIUM-DATA-TRAINING`,
[ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).
Gates below refer to [section 20](20-enforcement.md); none is implemented here.
**[design choice]** Model import/trust/install, download security and local
self-export apply in R2 Free after R1 and `BYOM-01`, before the talk; all Premium features
(managed provider HTTPS upload, cloud training and delivered-model history)
move to **R3 or later**. R1 has no dataset or import path
([release scope](25-roadmap.md#254-releases-after-bootstrap)).

**[status, 2026-11-14, updated 2026-11-20 and 2026-11-30]** These later
decisions take precedence where they meet this section:

- no annotation of collected rows
  ([ADR-0029](adr/0029-llm-named-clusters-no-evaluation.md));
- measurement of every trained model against its original before release,
  and the Premium model history
  ([ADR-0047](adr/0047-measured-training-and-premium-model-history.md));
- user-written filters, which an export carries and its preview shows, and
  clusters matched to them by basal decisions
  ([ADR-0033](adr/0033-user-filters-with-gates.md));
- only basal decision models in GGUF, asked at run time, with no category
  head or request budget, and personal models fused from adapters with
  refit calibration
  ([ADR-0032](adr/0032-basal-runtime-prompts.md));
- marked rows paired with OK samples, stored cut to one window, and the
  export's OK-sample check
  ([section 10](10-critical-data-flows.md#capture-synchronize-and-export));
- Premium keeping uploaded data until the user asks (REQ-PREMIUM-SAME-TOOLS).

## 32.1 Apple constraints and evidence

**[verified, Apple documentation checked 2026-11-11 UTC]**

| Source | Documented capability or restriction |
|---|---|
| [Core ML runtime distribution](https://developer.apple.com/documentation/coreml/downloading-and-compiling-a-model-on-the-user-s-device) | Download models, compile on-device, load them; explicitly supports model updates over the network. Compilation output is temporary; retain reusable models in permanent storage and consider backup size. |
| [Async compilation](https://developer.apple.com/documentation/coreml/mlmodel/compilemodel(at:)-45ao6) and [async loading](https://developer.apple.com/documentation/coreml/mlmodel/load(contentsof:configuration:)) | Compile and load without blocking the caller; prefer these over the deprecated synchronous compilation overload. |
| [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/) | Sections 2.5.2 and 2.4.5(iv) restrict downloaded code and changes to reviewed functionality; 2.4.5(vii) requires Mac App Store app updates through that store; 2.3.1 requires specific review notes; 5.1.1 and 5.1.2 cover consent, minimization, purposes, recipients, withdrawal and deletion. Third-party AI sharing requires explicit permission. |
| [App Transport Security](https://developer.apple.com/documentation/security/preventing-insecure-network-connections) | `URLSession` receives ATS protection and default server-trust evaluation; ATS requires TLS 1.2 or later. Lower-level networking does not automatically receive ATS protection. |
| [Background transfers](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background) | Background redirects are always followed without a redirect-decision callback; persistent background uploads must be file-backed. Scheduling is not immediate delivery. |
| [App Privacy](https://developer.apple.com/app-store/app-privacy-details/) | Retained off-device data is collected. Identity-linked personalized training does not meet the optional Product Improvement Programs disclosure conditions. |

**[design choice]** Ship all executable runtimes, supported operators, extraction
and policy logic in the reviewed app. Downloads contain only allowlisted model
assets and declarative metadata for the existing filtering feature. Reject
scripts, libraries, custom runtime layers and runtime/plugin downloads. New app
functionality or runtime support requires an app release, not a model update.
Since 2026-11-20 every model is GGUF read by the bundled pinned llama.cpp; the
Core ML rows above are kept as platform evidence, not as a runtime choice.
These constraints support review; Apple's documentation does not preapprove the app.

## 32.2 Consent, transport and storage

**[design choice]** Before each Premium export, the containing app previews selected
fields, destination HTTPS origin/recipient, personal-training purpose, who can
read plaintext, retention/deletion terms and the exact snapshot. Record a local
grant bound to account, snapshot digest, recipient, policy revision and
consent generation. Minus, website permission, capture sync, model
selection and a subscription never create this grant. No shared-model training,
advertising or unrelated use is authorized. New recipients/purposes need new consent.
The recipient list includes subprocessors; provider workers cannot forward
examples to an unapproved recipient.

The processing-authority and admission rules in
[section 31.9](31-privacy-consent-and-legal-notices.md#319-processing-authority-and-external-admission)
apply before this transfer grant. A grant records what the user authorised;
it does not prove that every included person's data can lawfully be processed.
The authenticated destination policy revision binds the approved processing
record. There is no second authoritative list of lawful inputs in this protocol.

1. Use `URLSession` and HTTPS for dataset, status, receipt, manifest, signature
   and model requests. Require TLS 1.2 minimum, negotiate TLS 1.3 when available,
   retain certificate/hostname validation and forbid weakening ATS exceptions.
   Self-hosted servers need a system-trusted certificate; do not add trust bypasses.
2. R2+ uses foreground/default sessions, with redirects rejected before following,
   cookies and shared credential caches disabled, and bounded file streaming.
   Foreground here means user-initiated, not a background execution guarantee.
   Suspension interrupts work; resume by an explicit retry with the same bytes.
   A private Hugging Face source needs a resolved, explicitly authorized HTTPS
   origin; do not forward a repository token to another origin or URL query.
3. Pair an endpoint-scoped bearer credential out of band; store it in Keychain,
   accessible only to the containing app. Never put credentials or text
   in URLs/logs. The server derives tenant identity from the credential, checks
   ownership on every resource and encrypts retained data and backups at rest.
4. Recheck consent/account/erasure generation immediately before each upload or
   retry. Withdrawal stops queued work and cancels in-flight tasks best-effort;
   already delivered bytes need a separate deletion request. Mark uncertain
   outcomes explicitly. Revocation must not require granting new upload consent.
5. Protect captures, export staging and personal model files with iOS Complete
   Data Protection; stop transfer/inference when protected data is unavailable.
   Keep bearer credentials `WhenUnlockedThisDeviceOnly` in Keychain. Use private
   app/App Group storage and platform access controls on macOS; do not promise
   iOS lock semantics there. Delete acknowledged staging immediately; abandoned
   staging expires after 24 hours. No raw data in diagnostics or development CI.
6. File export uses the system picker and explicit destination approval; local
   files have no network leg. App-provided remote delivery is HTTPS, AirDrop or
   iCloud Drive, not an arbitrary cloud-provider upload. Apple documents
   [AirDrop TLS](https://support.apple.com/guide/security/airdrop-security-sec2261183f4/web)
   and [iCloud transit encryption](https://support.apple.com/en-us/102651).
   Disclose that later user-controlled copies are outside app enforcement.

TLS encrypts transit to the trainer, which reads the examples. Do not call this
end-to-end encryption against the trainer or claim all iCloud storage is end-to-end
encrypted. The [erasure limits](09-data-architecture.md#erasure-retention-and-undo)
also apply to trained weights. SEC-02 and DATA-01 enforce this section.

## 32.3 Version 1 dataset and provider protocol

**[design choice; reconciled by ADR-0067]** [The wire schema](specs/secure-delivery.schema.json)
in `unpolar-architecture` owns field names and types (synced read-only into
`docs/architecture/specs/secure-delivery.schema.json` in `github.com/bajor/unpolar`
via `tools/repo sync-architecture`, with R2+ consumer validation living in the
product and training repositories);
there is no second authoritative schema. UTF-8 JSON rejects duplicate keys, unknown fields and nonfinite
numbers. Digests are lowercase SHA-256 of exact file bytes, without reserialization.
Each example's content digest covers its exact UTF-8 text and travels with it
as an integrity check; it is not the export's OK-sample check, whose hash is
neither stored nor exported. Export only effective pairs, a marked row and its
OK sample, excluding undone, conflicting and erased captures, cut to the
storage window and after the OK-sample check
([section 10](10-critical-data-flows.md#capture-synchronize-and-export)); with
sync on (the default) they are cloud-confirmed, with sync turned off they are
this device's rows.
There are no labels. The `dataset-index` header names the filter revision the
export was taken from and how many filters it carries; one `dataset-filter`
record per filter the user kept in the preview follows the part records, with
its canonical registrable domain, active flag, origin (a suggestion also
names its release digest), and its ordered `questions` array (1 to 3 questions
on iPhone/iPad, 1 to 9 questions on Mac; each question carrying its question
text, answers in order, hiding answers and threshold;
[ADR-0056](adr/0056-filters-stay-on-their-device.md),
[ADR-0064](adr/0064-architecture-review-hardening.md),
[ADR-0066](adr/0066-three-ios-nine-macos-questions.md)). Answers travel as their texts and hiding answers as the
texts of the hiding `AnswerId`s: a filter's answer texts are distinct under
the bounded-text Unicode rule, so each text names exactly one answer, and a
release's suggestion is mapped back the same way by `AddSuggestion`
([section 7](07-module-catalog-contracts.md#important-boundaries)). The framework clusters, matches clusters to these filters and trains under
[section 8.8](08-ml-architecture.md#88-personal-training-from-clustered-marks).
`group_id` is a destination-scoped opaque grouping key, not an author or URL.

**Large snapshots [user requirement, 2026-11-18; design choice for framing].**
There is no whole-snapshot row or byte cap. Keep the decoder limits of 16 MiB
and 4,096 examples **per batch**, and 64 KiB UTF-8 per text field or index line.
These are resource limits, not measured throughput limits; smaller capture caps
still apply. Split at complete-pair boundaries before either batch limit is hit.
The OK-sample check covers the entire snapshot before batching, not each batch
separately. Never truncate, sample away rows or require deletion to fit an export.

1. Write `snapshot.jsonl`: one `dataset-index` header followed by one
   `dataset-part` record per batch, in zero-based `batch_index` order, then one
   `dataset-filter` record per exported filter, ordered by canonical
   `domain` in ASCII lexicographical order
   ([ADR-0045](adr/0045-one-filter-per-domain.md),
   [ADR-0064](adr/0064-architecture-review-hardening.md)). The wire
   schema defines both records. Each part binds its batch ID, exact encoded byte
   count, example count and SHA-256. Indices are contiguous; IDs are unique; header
   counts equal the actual totals. The snapshot digest hashes the exact index
   bytes, including LF after every record. Batch JSON names the same snapshot,
   index and count, with `batch_index < batch_count`; its capture/sync metadata is
   preserved. Batch IDs belong to one snapshot. No batch embeds the
   index digest, so hashing is not circular.
2. Preview the indexed snapshot through paged reads, with all rows reachable;
   confirmation binds the index digest, destination and consent generation. An
   interrupted transfer resumes only missing/unacknowledged batches with identical
   bytes. Changed membership or erasure invalidates the snapshot and confirmation.
   Before each batch, recheck [retention eligibility](09-data-architecture.md#retention-policy)
   as well as consent and generations, even if the physical expiry sweep is pending.
3. Stream the index and batches with bounded buffers and protected disk-backed
   staging/indexes, including deduplication and the global OK-sample check. Neither
   app nor receiver loads the complete history or index into memory. Check available
   storage and recipient capacity; a resource failure is explicit, never permission
   to drop rows. Training is permitted only after every indexed batch verifies and
   the complete snapshot is `ready`; receipt of one batch is not snapshot completion.
4. File export is one streamed, uncompressed tar: `snapshot.jsonl` first, then
   `batches/{batch_id}.json` in index order. Validate exact membership/digests;
   reject links, traversal, duplicate or unlisted entries. The file may exceed
   16 MiB and contain more than 1,024 entries. The framework reads the same complete
   snapshot, whether received as a file or through HTTPS.

The separate limits of 256 KiB per release manifest and 1,024 model-archive entries
do not apply to datasets. Model limits come from [section 29](29-device-performance.md).
JSON Schema string length counts characters, not UTF-8 bytes. IDs/grouping keys
stay stable across overlapping exports to one destination and differ across destinations.

| Operation, relative to paired HTTPS origin | Request and durable outcome |
|---|---|
| `GET /v1/policy` | Authenticated policy: `schema: 1`, `revision`, `recipients`, `purpose: personal-training`, `post_completion_days`, `unfinished_days`, `backup_days`, privacy/deletion terms. Validate limits below and bind its revision to consent. This is a provider commitment, not proof of remote conduct. |
| `PUT /v1/snapshots/{snapshot_id}` | Exact index bytes, `Content-Type: application/x-ndjson`, bearer authorization and the snapshot ID as idempotency key. Persist the validated index before accepting batches; same ID/digest resumes, changed bytes give `409`. Capacity failure rejects explicitly. |
| `PUT /v1/batches/{batch_id}` | Exact dataset bytes; `Authorization: Bearer`, `Content-Type: application/json`, `Idempotency-Key: {batch_id}`. `201` receipt only after validation and durable storage. Same tenant/key and bytes returns the same `200` receipt; different bytes is `409`. |
| `GET /v1/batches/{batch_id}` | Receipt: `schema: 1`, `batch_id`, `batch_sha256`, `snapshot_sha256`, `accepted_at` and `delete_after` (UTC RFC 3339). Compare both digests/ID with the confirmed index before acknowledging locally. `404` does not authorize a changed upload. |
| `GET /v1/snapshots/{snapshot_id}` | Receipt binds the index digest, accepted batch/example counts and `incomplete` or `ready`. `ready` requires all indexed bytes and global identity/pair checks; retries never duplicate examples. |
| `DELETE /v1/snapshots/{snapshot_id}` | Idempotent deletion operation covering every indexed batch and controlled derived output, with the completion/backup rules below. Tombstone the snapshot against late batches. Local invalidation cancels unsent work and requests deletion of already delivered batches. |
| `DELETE /v1/batches/{batch_id}` | Idempotent `202` deletion operation; `GET` on its same-origin `Location` returns `pending` or `complete` with batch ID and completion time. Completion means controlled datasets, cluster names, derived scores and outputs deleted; backup expiry is separately reported. A tombstone prevents late uploads restarting work. |
| Manual self-hosted run | The user starts the pinned recipe with the accepted snapshot or exported file. App ingestion never starts training implicitly. The same schema and release validation apply without a service account. |
| `GET /v1/releases/{release_sha256}/{path}` | Immutable `release.json`, `release.sig` or a manifest-listed blob under that release root. Personal releases require tenant authorization; public releases need no credential. Download is staged, never activation. Manual file sources use the same directory layout. |
| Future `PUT /v1/jobs/{job_id}` | Pins the complete ready snapshot's index digest, starting release and recipe digests, and the digests of the delivered releases the run compares the new model with (REQ-MODEL-COMPARISON). Idempotent within tenant; changed inputs give `409`. A pinned release that is removed before the job measures is reported as not compared. Not implemented for V1. |
| Future `GET /v1/jobs/{job_id}` and `DELETE` | States: `queued`, `clustering`, `training`, `deriving`, `measuring`, `checking`, then exactly one of `ready`, `withheld`, `skipped`, `failed`, `canceled`. Responses bind job/input digests and monotonic revision; `ready` alone names a signed release digest. `withheld` means the Mac model failed the measurement against its original ([section 8.9](08-ml-architecture.md#89-measurement-against-the-original)): no release exists and the withheld weights are deleted when the job ends. `skipped` covers a run that ended as too little data, including too few test pairs. Every terminal state except `canceled` carries the run report; a report that holds a measurement record names the delivered releases the job compared the new model with (REQ-MODEL-COMPARISON). Deletion cancels publication and requests output erasure; a completed publication is reported, never concealed. |
| Future `GET /v1/releases` and `DELETE /v1/releases/{release_sha256}` | The model history (REQ-PREMIUM-MODEL-HISTORY): every release delivered to the tenant that the provider still keeps, newest first, each with its release digest, sequence, creation time and signed manifest, from which the app reads the trained filters and fetches the measurement records. It lists no withheld model and takes no ordering or filter by measurement or comparison. It also names the newest job whose run report holds a measurement record, and the app reads the comparison from that report. `DELETE` is an idempotent removal of one release and its blobs. Not implemented for V1. |

Errors have `schema: 1`, `code`, `request_id`, no input text. `401/403` stop;
`413/422` reject; only network/`429/5xx` errors permit bounded backoff (at most
three automatic attempts per user action, honoring `Retry-After`). After response
loss, query status or retry identical bytes. Never replace the active model on
any provider error. Premium keeps raw and derived training data until the user
asks for its removal (REQ-PREMIUM-SAME-TOOLS), and deleted backup copies for at
most 30 days; a self-hosted provider states its own retention in its policy.
Display the actual policy and block export if it is missing. Trained releases retained for the user
are separate from training data; deletion requests include those outputs and
the reports of the provider's runs.
CON-02 and DATA-01 cover schemas, ownership, races, receipts and retention.

## 32.4 Signed release and trust

**[design choice]** Publish `release.json` and detached `release.sig`: a 64-byte
Ed25519 signature over UTF-8 `unpolar-model-release-v1\0` followed by the exact
manifest bytes (the suffix is one NUL byte). Verify using
[CryptoKit signing keys](https://developer.apple.com/documentation/cryptokit/curve25519/signing/publickey).
Bound parsing may read `key_id` to find an enrolled key; no manifest field is
authority until verification. Hashes alone do not authenticate a publisher.

**Trust.** Trust is scoped by publisher, public/personal audience and allowed
profiles. Project public keys ship in the app. Self-hosted keys require
explicit pairing and out-of-band fingerprint comparison, never enrollment from
a downloaded manifest. Rotate through the app or explicit verified re-pairing;
never trust a replacement because it accompanies new weights. Key
removal/revocation blocks new imports and activation, including rollback;
active revoked releases become unavailable until a trusted tuple is selected.
Offline clients cannot know an unreceived revocation; disclose that limit
instead of promising immediate recall.

**OS version metadata.** `min_os_versions` describes the minimum target OS on which the artifact executes (never the CI host OS): `ios-decision` requires `["ios", "ipados"]` and `macos-decision` requires `["macos"]` (matching `secure-delivery.schema.json`).

**What the manifest binds.** The schema binds all blobs, the basal decision
contract (`basal.json` format 2, tokenizer, chat template and calibration file,
[section 30.4](30-inference-placement.md#decision-contract-and-user-imported-models)),
runtime envelopes, the trained and suggested filters, provenance, licenses, the
basal lineage and Mac/derived lineage, and, for a model the pipeline trained,
its measurement record. A profile's known app-side input/output contract and
runtime envelope must match, not be redefined by the download. Canonical SHA-256 definitions (`RFC 8785` canonical JSON, UTF-8):

- `input_contract_sha256`: SHA-256 of RFC 8785 JSON `{contract_version, profile, format, prompt_schema_version, min_post_token_allowance, max_empty_state_prompt_tokens, answer_count_range}` from `contract/VERSION` and `contract/profiles.yaml`.
- `runtime_envelope_sha256`: SHA-256 of RFC 8785 JSON of the profile's `envelope` block in `contract/profiles.yaml` (`build.binary_sha256`, `backend`, `metal`, `gpu_offload` when present, `load_mode`, `use_extra_bufts`, `kv_unified`, `flash_attn_type`, `lazy_mode`, `sequences_per_decode`, `n_rs_seq`, `n_seq_max`, `n_ctx`, `n_batch`, `n_ubatch`, `n_outputs_max`, `n_threads`, `state_reuse`).
- `derivation_recipe_sha256`: SHA-256 of RFC 8785 JSON `{script_sha256, recipe_version, en_pl_quota_params, protected_tokens_sha256}` used by `decisions derive`.

Every `*_path` names one unique listed blob; the provenance blob contains the
[release record](08-ml-architecture.md#87-model-release-record) without
example text. A profile's optional `measurement_record_sha256` is the digest
of the measurement record in that blob. Import validates that digest and the
record's shape like any listed blob, and the app shows the record; whether a
release is admitted never depends on the record's values or on its presence
(MEAS-02). A release of either kind may list one.

**Blobs and formats.** Resolve blob paths only under the selected source, with
no redirects or manifest-selected credentials. Verify exact size/digest before
unpacking or invoking a parser. Reject absolute/traversing/duplicate paths,
links, nested archives, unexpected files, over-expansion and unsupported
operators. Models are complete GGUF files, with any adapter fused in before
export, read only by the bundled pinned runtime; the basal directory files are
bounded JSON, Jinja and tokenizer files, never executed beyond the runtime's
own template rendering.

**Audience and ownership.** `audience: public` names no owner; any other
audience is the paired opaque owner subject. Personal releases must match the
local owner and release stream (`stream_id`); an account scope is checked only when that source uses
one. No unpolar account is required for imports. An unsigned user model can be
packaged locally with the open-source tools and a user-owned signing key after
explicitly accepting its source/hash; that signature asserts local selection,
not publisher identity.

**Release kinds.** A `paired` release has one profile of each kind (`key_id`
required). A `bundled-default` release carries one unsigned platform profile
(`ios-decision` or `macos-decision`) with its platform `blobs[]` and optional
`key_id` for R1 bundled defaults (`071a`/`078`). A `user-import` may instead
contain only one profile with `key_id`
([section 8.10](08-ml-architecture.md#810-one-training-derived-ios-model) rule 5).

**Tuple hash and lineage.** A profile's `tuple_sha256` hashes the
[RFC 8785](https://www.rfc-editor.org/rfc/rfc8785) canonical JSON array of that
profile with `tuple_sha256` omitted as the first element, and the array of its
directly referenced blob entries sorted by path as the second element.
Provenance must not reference this hash recursively. `derived_from` equals the
Mac tuple hash, including any fused adapter, not only base weights. In R1 (`071`
-> `078`), `071` writes a pre-qualification derivation record referencing
`basal_base_sha256` and the stock `basal` files (since `078` has not yet
finalized Mac `runtime_envelope_sha256` or `tuple_sha256`), and once `078`
qualifies the envelopes, `078` writes and publishes the final
`pico-t-derivation-record.json` (with `parent_tuple_sha256` equal to the
qualified Mac `tuple_sha256`) alongside the final `ios-decision` and
`macos-decision` manifests under a new immutable release tag (`-r2` /
`bundled-manifests-r1-c<ver>-r1`). Signed primary metadata suffices to validate
lineage on iOS.

**Replay.** Persist the highest sequence per signer/audience/stream; reject
network replay and same-sequence equivocation. Explicit rollback may select a
retained trusted older release but never lowers that high-water mark. An
older release that a Premium user picks from the model history and downloads
again is accepted the same way: only as the user's explicit choice of that
release digest, never as an update, and without lowering the mark.

**Artifact pipeline.** In R2 (`MODEL-06`), `tools/repo fetch-artifact --release-url
URL --release-sha256 DIGEST --trust-scope project --profile PROFILE --out
DIRECTORY` implements this section's Ed25519 signature verification before
exposing candidate files to later tools. (In R1 Free builds, task `071a` invokes
`tools/repo fetch-artifact --from-lock perf/bundled-models.lock.json` to fetch
digest-pinned stock `pico` and `pico-t` with `SHA-256` and `LIC-01` checks
without `MODEL-06`.) Public CI accepts only project `paired` public/synthetic releases,
never personal artifacts; self-hosted private validation runs the same checks
without uploading user data.

MODEL-06 covers this section.

## 32.5 Preparation and recoverable activation

**[design choice]** The containing app is the sole installer/writer. The extension
has no training credentials and never downloads or prepares models.

1. Stage verified source files in an immutable version directory in App Group
   `Library/Application Support/Models/{release_digest}/`. Materialize only the
   current platform's blobs; iOS verifies signed primary provenance without
   downloading Mac weights.
2. Prepare without compiling: GGUF weights are mapped as they are. Load the
   tuple once through DecisionKit's `ModelPreparation` and the pinned
   `BasalRuntime` off the main thread, run the option-code
   check and synthetic finite-readout fixtures, then check that the longest
   prompt of the saved filters fits the profile's context (DEC-02), with disk
   and memory admission checks. A failed load or check does not activate.
3. Keep selected/previous releases outside purgeable Caches. Exclude reproducible
   downloads from backup; disclose this and retain a verified source/re-download
   path for OS/runtime re-preparation. Do not exclude the only copy of a personal
   source without a recoverable user export. A runtime or model change
   requires revalidation through the preparation stamp (routine OS patch
   updates do not invalidate it, [ADR-0064](adr/0064-architecture-review-hardening.md)
   decision 11).
4. For an explicit user activation, coordinate app/extension access using
   atomic versioned state files in the App Group container via temp-file + POSIX
   `rename(2)` with `expectedRevision` compare-and-retry (wrapping optional
   app-side `NSFileCoordinator` inside `ProcessInfo.performExpiringActivity`,
   `.completeFileProtection`, and strictly lock-free `open`/`read`/`close` reads
   with zero `NSFileCoordinator` XPC, zero persistent SQLite WAL, and zero
   `flock` locks on the `.appex` hot path, preventing iOS `0xdead10cc`
   suspension crashes; [ADR-0064](adr/0064-architecture-review-hardening.md)). Version files are
   immutable and durable before committing `active_release`,
   `previous_release` and the new monotonic generation; no overwriting active
   files. A crash before commit keeps the old state; after commit startup
   revalidates the selected files.
5. Each handler batch pins one generation. To change it, finish/cancel the old
   batch, unload the old model, then load the new tuple on the serial executor;
   never keep two generations resident beyond the memory cap. Stale results
   cannot present. A load failure records `unavailable`; the app offers explicit
   rollback, which uses the same atomic commit with a new generation. No silent
   change to another personal model. Garbage collection keeps active/previous
   versions and deletes older immutable version directories on containing-app
   launch after observing no active handler PID or tombstone grace period (no
   persistent cross-process `flock` leases).

The preparation stamp in [section 30.2](30-inference-placement.md#302-shared-design)
is the newer rule for whether the handler may map a prepared version.
MODEL-07, FORM-01 and PERF-08 enforce this lifecycle. Project training and future
Premium publish only `paired` releases; failed derivation keeps the old pair.
This does not prevent explicit user imports. User imports have the same local security/cap checks but no
project license-register approval requirement (REQ-USER-MODELS).

## 32.6 Release acceptance

**[design choice]** `APP-01` blocks beta publication / store submission without a privacy policy and App
Privacy answers matching observed fields/uses, accessible consent withdrawal and
local reset/deletion controls, and review notes identifying runtime formats and
the boundary between bundled model assets and app updates:

- **R1 / Free (TestFlight external beta per [ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md)):**
  local bundled inference only (`bundled-default`), working Beta App Review
  instructions without login, and zero mention of collection, model
  download/import/rollback, training, iCloud sync, or Premium
  ([ADR-0055](adr/0055-inference-only-until-dss-2027.md),
  [ADR-0058](adr/0058-premium-collection-and-training.md),
  [ADR-0064](adr/0064-architecture-review-hardening.md)).
- **R2+ additions:** recorded rights/processor compliance for collected
  content, and review notes showing model download/switch/rollback and optional
  training. Submission approval belongs to the app release, not each private
  adaptation. Self-hosted imports pass the same local security and compatibility
  gates without a maintainer account or a Premium service.

**Acceptance:** seeded insecure transport, unauthorized transfer, wrong-user or
untrusted artifact, replay, interrupted install and stale-generation presentation
fail the mapped gates; the previous release is preserved. No Apple approval,
device security result or runtime implementation is claimed by these documents.
