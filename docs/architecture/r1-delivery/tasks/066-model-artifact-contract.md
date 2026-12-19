---
id: "066"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["066k", "066i", "005"]
status: Done
completed_at: 2026-12-18
completed_commit: "0048f1c5d5c897c674320f18c56f973502daba43"
completed_ref: "https://entire.com/gh/bajor/-/trails/106/changes/unpolar-inference/14"
---
# 066. Define and validate the model artifact contract

**[design choice]** Validation owns the contract before any weights load, so a bad artifact never reaches a runtime.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Release scope](../../25-roadmap.md#254-releases-after-bootstrap), [ADR-0034](../../adr/0034-inference-ships-in-r1.md) and [ADR-0037](../../adr/0037-inference-repository.md)
- [Model contract and lineage](../../30-inference-placement.md#decision-contract-and-user-imported-models)
- [Device checks](../../08-ml-architecture.md#85-device-checks)
- [Caps](../../29-device-performance.md#293-budgets-and-hard-caps)

## Deliver

1. In `DecisionContract`, define the typed artifact manifest matching
   `secure-delivery.schema.json`'s `#/$defs/release` envelope (`release_kind: "bundled-default"`
   for single-platform unsigned R1 defaults with optional `key_id`, alongside
   `"paired"` and `"user-import"`, `release_id`, `sequence`, optional `key_id`
   when `release_kind == "bundled-default"`, `audience: "public"`,
   `stream_id`, `trained_filters: []`, `blobs[]` holding GGUF and provenance
   `bytes`/`sha256`, without requiring R2 `MODEL-06` `release.sig` in R1) and
   profile entry:
   profile, basal directory files, GGUF digest,
   lineage (`basal_base_sha256`, `derived_from`, recipe/derivation record
   digests), artifact bytes, `ledger_load_increment`, `runtime`,
   `input_contract_sha256`, `runtime_envelope_sha256` (both computed by the
   canonical RFC 8785 SHA-256 definitions of
   [section 32.4](../../32-secure-training-model-delivery.md#324-signed-release-and-trust)),
   `min_app_version`, and `min_os_versions` (`["ios", "ipados"]` for
   `ios-decision`, `["macos"]` for `macos-decision` per
   `secure-delivery.schema.json`), binding supported envelope shapes from
   `contract/profiles.yaml` (mapping `contract/profiles.yaml`'s
   `engine_load_increment_bytes` to manifest `ledger_load_increment`, which the
   product translates into `perf/memory-ledger.yaml`'s
   `incremental_load_reservation_bytes` after measuring post-unload handler
   baseline).
2. In `ModelAdmission`, implement `ArtifactValidation` as a pure function over
   the manifest and the files' digests, and the register of basal bases in
   `contract/` that it checks lineage against.
3. Refuse, with a distinct typed reason each: bytes over the profile cap, the
   wrong profile, a missing or contradicting contract field, an option code that
   is not a single token, a calibration file of another format, a category head,
   a baked question list, prompt text of its own, a `runtime` that DecisionKit
   does not contain, a `runtime_envelope_sha256` mismatch, a lineage that does
   not end at a registered base, and any `MODEL-04` violation (`ios-decision`
   that is neither `derivation: none` on a registered base nor `trim`/`student`
   with `derived_from` + recipe and derivation record digests, or carries a
   training dataset or mismatched parent architecture).

## Verification and evidence

The inference repository's MODEL-01, MODEL-03 and MODEL-04 fixtures: a model one byte over its cap fails locally and in a unit test; each refusal reason (including `MODEL-04` derived-lineage and training-dataset checks) has a case; DEC-02's manifest cases pass. No test loads weights.

## Stop conditions

Do not weaken a refusal to admit a fixture, and do not add a cap or a register entry to make one pass.

## Acceptance

`ModelAdmission` validates manifests and lineage with no runtime and no weights, and every refusal is a typed reason with a test.
