---
id: "071c-bdd"
trail: I
repository: github.com/bajor/unpolar-post-training
depends_on: []
verifies: "071c"
status: Merged
merged_into: "071c"
---
# 071c-bdd. Behavioral spec for 071c: `unpolar-post-training` repository and RunPod runner

**[inline behavioral spec]** Implement the `B*`/`A*` behavioral tests directly
inside card `071c`'s PR under the [inline test protocol](../bdd-follow-ups.md).

## Behavior checks

Every behavioral check carries `@task-071c`; B1–B4 also carry
`@REQ-OPEN-SOURCE`, `@REQ-COMMERCIAL-USE`, and `@REQ-ONE-TRAINING`.

- **B1.** Given `ops/runpod/` with a fake RunPod API and a valid run manifest
  referencing an approved image digest from `ops/runpod/image.lock.json`, when
  a run succeeds, fails, hits its budget limit, or receives an interrupt, then
  the runner always issues a pod **terminate** call (never stop-only) and
  writes a schema-valid run-ledger row recording digests, compute type, and
  outcome.
- **B2.** Given a run manifest that (a) passes `HF_TOKEN` / write credentials,
  (b) names an image digest missing from `ops/runpod/image.lock.json`, (c)
  omits a compute budget, or (d) requests an unlisted input file, when
  `ops/runpod/` validates the run, then it refuses before launching any pod.
- **B3.** Given `model-import.lock.json` pointing to a tagged
  `github.com/bajor/unpolar-inference` contract, when `MODEL-08` runs on a
  tampered hash or untagged revision, then `make check` fails.
- **B4.** Given `datasets/picot-golden-pl-en.jsonl`, when schema and `LIC-01`
  checks run, then it contains `200–300` valid Apache-2.0 PL+EN records
  matching `picot-benchmark-golden.schema.json` with SHA-256 parity against
  `071b`.

## Architecture checks

- **A1.** Zero model weight blobs enter git (`HYG-01`), zero fine-tuning
  modules (`scrub`, `cluster`, `train`, `measure`) exist in R1 (`ADR-0055`,
  `ADR-0077`; R3's open tuning has no `cluster` step, ADR-0081), and pure recipe/validation modules do not import HTTP or
  subprocess adapters.

## Seeded deviations

- Allow `HF_TOKEN` through the pod env allowlist or replace `terminate` with
  `stop` on timeout: **B1** / **B2** fails.
- Tamper 1 byte in `model-import.lock.json` contract hash: **B3** fails.

## Acceptance

All `B1`–`B4`, `A1`, and seeded deviations pass under `make check` and GitHub
Actions `ci-gate`.
