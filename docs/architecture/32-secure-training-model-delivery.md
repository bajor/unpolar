---
type: Architecture View
status: Proposed
---
# 32. Secure training transfer and Apple model delivery

**[user requirement, 2026-12-21 UTC]** No release exports, uploads or
downloads anything: the app makes no network request for a dataset or a
model, and a release file reaches it only when the user imports it
([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)). R1 has no import path; import ships in R2, which ships after R1
and before the talk **[user requirement, 2026-12-17]**
([ADR-0055](adr/0055-inference-only-until-dss-2027.md),
[ADR-0075](adr/0075-r2-before-the-talk-and-one-rust-engine.md),
[release scope](25-roadmap.md#254-releases-after-bootstrap)).

**[design choice]** This is the authoritative release-file authentication
and installation protocol for REQ-MODEL-ATOMIC and REQ-USER-MODELS. It
refines the [contracts](07-module-catalog-contracts.md), not the
[product intent](02-product-business-architecture.md#20-product-intent-and-user-control).
From R3 (after `BYOM-01`), the public host (`github.com/bajor/unpolar`,
Apache-2.0) owns model import (`model-management`, including non-basal dense
models per [section 36](36-custom-model-verification-and-import.md));
from R4, `local-training` in `github.com/bajor/unpolar-training` trains,
signs and publishes the project's releases
([ADR-0036](adr/0036-separate-training-repository.md)); `unpolar-inference`
publishes the versioned import/qualification contract and DecisionKit
([ADR-0037](adr/0037-inference-repository.md)).
Gates below refer to [section 20](20-enforcement.md); none is implemented here.

**[status, 2026-11-14, updated 2026-11-20, 2026-11-30 and 2026-12-21]**
These later decisions take precedence where they meet this section:

- measurement of every trained model against its original before release
  ([ADR-0047](adr/0047-measured-training-and-premium-model-history.md));
- only basal decision models in GGUF for project releases, asked at run
  time, with no category head or request budget, and project models fused
  from adapters with refit calibration
  ([ADR-0032](adr/0032-basal-runtime-prompts.md));
- no Premium, no collection and no personal training ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).

## 32.1 Apple constraints and evidence

**[verified, Apple documentation checked 2026-11-11 UTC]**

| Source | Documented capability or restriction |
|---|---|
| [Core ML runtime distribution](https://developer.apple.com/documentation/coreml/downloading-and-compiling-a-model-on-the-user-s-device) | Download models, compile on-device, load them; explicitly supports model updates over the network. Compilation output is temporary; retain reusable models in permanent storage and consider backup size. |
| [Async compilation](https://developer.apple.com/documentation/coreml/mlmodel/compilemodel(at:)-45ao6) and [async loading](https://developer.apple.com/documentation/coreml/mlmodel/load(contentsof:configuration:)) | Compile and load without blocking the caller; prefer these over the deprecated synchronous compilation overload. |
| [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/) | Sections 2.5.2 and 2.4.5(iv) restrict downloaded code and changes to reviewed functionality; 2.4.5(vii) requires Mac App Store app updates through that store; 2.3.1 requires specific review notes; 5.1.1 and 5.1.2 cover consent, minimization, purposes, recipients, withdrawal and deletion. Third-party AI sharing requires explicit permission. |
| [App Privacy](https://developer.apple.com/app-store/app-privacy-details/) | Retained off-device data is collected. Identity-linked personalized training does not meet the optional Product Improvement Programs disclosure conditions. |

**[design choice]** Ship all executable runtimes, supported operators, extraction
and policy logic in the reviewed app. An imported release file contains only
allowlisted model assets and declarative metadata for the existing filtering
feature. Reject scripts, libraries, custom runtime layers and runtime or
plugin files. New app
functionality or runtime support requires an app release, not a model update.
Since 2026-11-20 every model is GGUF read by the bundled pinned llama.cpp; the
Core ML rows above are kept as platform evidence, not as a runtime choice.
These constraints support review; Apple's documentation does not preapprove the app.

## 32.2 Consent, transport and storage

Withdrawn by [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md): the app exports, uploads and downloads nothing, so it
holds no transfer grant, endpoint credential or provider session. Imported
models and model choices are protected like every sensitive store
([section 31.1](31-privacy-consent-and-legal-notices.md#sensitive-by-default)).

## 32.3 Version 1 dataset and provider protocol

Withdrawn by [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md): there is no dataset export, snapshot, batch or provider
protocol. The [wire schema](specs/secure-delivery.schema.json) keeps only
the release definitions of [section 32.4](#324-signed-release-and-trust).

## 32.4 Signed release and trust

**[design choice; reconciled by ADR-0067]** [The wire schema](specs/secure-delivery.schema.json)
in `unpolar-architecture` owns field names and types (synced read-only into
`docs/architecture/specs/secure-delivery.schema.json` in `github.com/bajor/unpolar`
via `tools/repo sync-architecture`); there is no second authoritative schema.
UTF-8 JSON rejects duplicate keys, unknown fields and nonfinite numbers.
Digests are lowercase SHA-256 of exact file bytes, without reserialization.
A release manifest is at most 256 KiB and lists at most 1,024 blobs; model
limits come from [section 29](29-device-performance.md). JSON Schema string
length counts characters, not UTF-8 bytes. CON-02 validates release files
against the schema.

**[design choice]** The project publishes `release.json` and detached `release.sig`: a 64-byte
Ed25519 signature over UTF-8 `unpolar-model-release-v1\0` followed by the exact
manifest bytes (the suffix is one NUL byte). Verify using
[CryptoKit signing keys](https://developer.apple.com/documentation/cryptokit/curve25519/signing/publickey).
Bound parsing may read `key_id` to find an enrolled key; no manifest field is
authority until verification. Hashes alone do not authenticate a publisher.

**Trust.** Trust is scoped by publisher and allowed profiles. The project's
public keys ship in the app, and a release they sign is a project release
(MODEL-06); no key is ever enrolled from an imported manifest. Rotate only
through an app release; never trust a replacement because it accompanies new
weights. A file that no project key signs is an external model, admitted
only under [section 36](36-custom-model-verification-and-import.md) with the
user's explicit confirmation and a provenance badge, never as project
provenance (REQ-USER-MODELS). Key
removal/revocation blocks new imports and activation, including rollback;
active revoked releases become unavailable until a trusted tuple is selected.
Offline clients cannot know an unreceived revocation; disclose that limit
instead of promising immediate recall.

**OS version metadata.** `min_os_versions` describes the minimum target OS on which the artifact executes (never the CI host OS): `ios-decision` requires `["ios", "ipados"]` and `macos-decision` requires `["macos"]` (matching `secure-delivery.schema.json`).

**What the manifest binds.** The schema binds all blobs, the basal decision
contract (`basal.json` format 2, tokenizer, chat template and calibration file,
[section 30.4](30-inference-placement.md#decision-contract-and-user-imported-models)),
runtime envelopes, the tuned questions (`trained_filters`), provenance,
licenses, the
basal lineage and Mac/derived lineage, and, for a model the pipeline trained,
its measurement record. A profile's known app-side input/output contract and
runtime envelope must match, not be redefined by the imported file. Canonical SHA-256 definitions (`RFC 8785` canonical JSON, UTF-8):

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

**Blobs and formats.** Resolve blob paths only inside the imported release
file. Verify exact size/digest before
unpacking or invoking a parser. Reject absolute/traversing/duplicate paths,
links, nested archives, unexpected files, over-expansion and unsupported
operators. Models are complete GGUF files, with any adapter fused in before
export, read only by the bundled pinned runtime; the basal directory files are
bounded JSON, Jinja and tokenizer files, never executed beyond the runtime's
own template rendering.

**Audience.** Every release is public: `audience` is always `public` and no
release names an owner, tenant or account
([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
The field stays in the schema so that the R1 manifests of card `066` still
validate. No unpolar account is required for imports.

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

**Replay.** Persist the highest sequence per signer and stream; reject
replay of an older release as an update and same-sequence equivocation.
Explicit rollback may select a retained trusted older release but never
lowers that high-water mark. An older project release the user imports
again is accepted the same way: only as the user's explicit choice of that
release digest, never as an update, and without lowering the mark.

**Artifact pipeline.** In R3 (`MODEL-06`), `tools/repo fetch-artifact --release-url
URL --release-sha256 DIGEST --trust-scope project --profile PROFILE --out
DIRECTORY` implements this section's Ed25519 signature verification before
exposing candidate files to later tools; it runs in the repository's
pipelines, never in the app. (In R1 builds, task `071a` invokes
`tools/repo fetch-artifact --from-lock perf/bundled-models.lock.json` to fetch
digest-pinned stock `pico` and `pico-t` with `SHA-256` and `LIC-01` checks
without `MODEL-06`.) Public CI accepts only project `paired` public or
synthetic releases.

MODEL-06 covers this section.

## 32.5 Preparation and recoverable activation

**[design choice]** The containing app is the sole installer/writer. The extension
never imports or prepares models, and neither downloads one.

1. Stage the verified files of the release the user imported in an immutable
   version directory in App Group
   `Library/Application Support/Models/{release_digest}/`. Materialize only the
   current platform's blobs; iOS verifies signed primary provenance without
   needing the Mac weights.
2. Prepare without compiling: GGUF weights are mapped as they are. Load the
   tuple once through DecisionKit's `ModelPreparation` and the pinned
   `BasalRuntime` off the main thread, run the option-code
   check and synthetic finite-readout fixtures, then check that the longest
   prompt of the saved filters fits the profile's context (DEC-02), with disk
   and memory admission checks. A failed load or check does not activate.
3. Keep selected/previous releases outside purgeable Caches and exclude
   them from backup (PRIV-03); disclose that a release lost with the device
   is imported again from its file. A runtime or model change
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
   change to another model. Garbage collection keeps active/previous
   versions and deletes older immutable version directories on containing-app
   launch after observing no active handler PID or tombstone grace period (no
   persistent cross-process `flock` leases).

The preparation stamp in [section 30.2](30-inference-placement.md#302-shared-design)
is the newer rule for whether the handler may map a prepared version.
MODEL-07, FORM-01 and PERF-08 enforce this lifecycle. Project training
publishes only `paired` releases; failed derivation keeps the old pair
([section 8.10](08-ml-architecture.md#810-one-training-derived-ios-model)
rule 4).
This does not prevent explicit user imports. User imports have the same local security/cap checks but no
project license-register approval requirement (REQ-USER-MODELS).

## 32.6 Release acceptance

**[design choice]** `APP-01` blocks beta publication / store submission without a privacy policy and App
Privacy answers matching observed fields/uses, accessible consent withdrawal and
local reset/deletion controls, and review notes identifying runtime formats and
the boundary between bundled model assets and app updates:

- **R1 (TestFlight external beta per [ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md)):**
  local bundled inference only (`bundled-default`), working Beta App Review
  instructions without login, and zero mention of collection, model
  download/import/rollback, training, iCloud sync, or Premium
  ([ADR-0055](adr/0055-inference-only-until-dss-2027.md),
  [ADR-0064](adr/0064-architecture-review-hardening.md),
  [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
- **R3+ additions:** review notes showing model import, switch and rollback,
  and that the app downloads no model and collects nothing ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
  Submission approval belongs to the app release, not each imported model.
  Every import passes the same local security and compatibility gates
  without an account.

**Acceptance:** a seeded untrusted or tampered artifact, replay, interrupted install and stale-generation presentation
fail the mapped gates; the previous release is preserved. No Apple approval,
device security result or runtime implementation is claimed by these documents.
