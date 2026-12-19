---
id: "066a"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["066m"]
status: Done
completed_at: 2026-12-19
completed_commit: "68f23fb65e684bca9b9de9fd500f476e5f744403"
completed_ref: "https://entire.com/gh/bajor/-/trails/116/changes/unpolar-inference/20"
---
# 066a. Publish and tag the model import contract

**[design choice]** What a device may run is published as one versioned package, tagged by the repository that owns the engine, so no producer can drift from it and no app release has to come first.

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0036](../../adr/0036-separate-training-repository.md) and [ADR-0037](../../adr/0037-inference-repository.md)
- [Model contract and user imports](../../30-inference-placement.md#decision-contract-and-user-imported-models)
- [Device checks](../../08-ml-architecture.md#85-device-checks)
- [MODEL-08 and the inference repository's gates](../../20-enforcement.md#208-the-inference-repository)
- [Decision profiles example](../../specs/decision-profiles.example.yaml)

## Deliver

1. Assemble `contract/` from what task 066 defined: the manifest and release
   schema (`input_contract_sha256`, `runtime_envelope_sha256`, and
   `derivation_recipe_sha256` computed per
   [section 32.4](../../32-secure-training-model-delivery.md#324-signed-release-and-trust);
   `ios-decision` `min_os_versions` requiring `["ios", "ipados"]`),
   the allowed derivations, the basal register, the pointers to the
   format-2 conformance fixtures and `profiles.yaml` with each profile's model
   artifact cap in binary MiB (`572 MiB` iOS / `858 MiB` macOS, `ADR-0072`) and, still `null`, its envelope values (`flash_attn_type: disabled`,
   `lazy_mode: "off"` fixed alongside `load_mode`/`use_extra_bufts`/`kv_unified`;
   measured shape/model values `null` until `078`), engine ledger and
   `engine_peak_mib`, with a `VERSION` file.
2. Implement `check-contract-version`, which fails a change under `contract/`
   or to a format-2 rule that does not raise `VERSION`, and protect those
   paths.
3. Make the pipeline tag the next MAJOR DecisionKit release, `vMAJOR.MINOR.0`,
   when a `VERSION` raise merges to `main`, and publish the `decisions check`
   entry point that the product and the training repository will call. Task
   [078b](078b-release-from-every-green-main.md) replaces this step with a
   release from every green merge
   ([ADR-0052](../../adr/0052-engine-releases-flow-into-the-app.md)).

## Verification and evidence

MODEL-08's inference-side fixtures: an edited contract path without a `VERSION` raise fails; a lowered cap without a `VERSION` raise fails; a merged raise produces a tag with no app release involved; the protected-path block holds a contract change for a maintainer.

## Stop conditions

Do not generate any contract value from a product file, and do not add a producer report, account or tool as a precondition of import.

## Acceptance

The contract is one versioned, protected package that this repository tags on its own, and a change to it cannot merge without raising its version.
