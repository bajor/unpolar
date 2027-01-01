---
id: "066a-bdd"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: []
verifies: "066a"
status: Merged
merged_into: "066a"
---
# 066a-bdd. Behavioral spec for 066a: Published and tagged model import contract

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `066a` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `066a`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
merged task [066a](066a-published-model-import-contract.md) made the import
contract one versioned, protected package that this repository tags on its
own, and that no change to it merges without raising its version, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 066a](066a-published-model-import-contract.md) and the sources its
  Read first lists

## Behavior checks

Every behavioral check carries `@task-066a`; B5 also carries `@REQ-MODEL-CHOICE` and `@REQ-MODEL-ATOMIC`.

- **B1.** Given a change that edits a file under `contract/` without raising
  `contract/VERSION`, when `check-contract-version` runs, then it fails
  naming the path (MODEL-08).
- **B2.** Given a change that lowers a profile's model artifact cap without
  raising `VERSION`, when the check runs, then it fails; given the same
  change with the raise, then it passes.
- **B3.** Given a fixture history in which a `VERSION` raise merges to
  `main`, when the pipeline's tagging step runs, then it creates the next
  MAJOR release tag `vMAJOR.0.0` with no product step involved; given a
  shipped-path merge that keeps `contract/VERSION` unchanged, then it
  creates the next MINOR release tag `vMAJOR.MINOR.0`; given a docs-only
  merge that touches no shipped path, then it creates no tag (reconciled
  with task [078b](078b-release-from-every-green-main.md),
  [ADR-0064](../../adr/0064-architecture-review-hardening.md)).
- **B4.** Given `contract/profiles.yaml`, when it is read, then every
  profile has a model artifact cap, and each `{value, cites}` envelope
  value, engine ledger entry and engine peak is either `null` or names a
  measurement record.
- **B5.** Given a checkout of a contract tag, when `decisions check` runs on
  a valid and on an invalid fixture manifest, then it passes the first and
  fails the second with its refusal reason.

## Architecture checks

- **A1.** Given a change under `contract/`, when this repository's
  protected-path policy runs on it, then the build waits for a maintainer
  ([section 20.8](../../20-enforcement.md#208-the-inference-repository)).
- **A2.** Given a clean checkout of this repository alone, when the contract
  package is built and `decisions check` runs, then both succeed with no
  product or training checkout present.
- **A3.** Given a fixture manifest and its files, when `decisions check`
  runs on them offline, then it needs no producer report, account or tool
  beyond them (`@REQ-MODEL-CHOICE`, `@REQ-BASAL-MODELS`).

## Seeded deviations

On disposable branches:

- Leave `profiles.yaml` out of the version check: B2 fails.
- Tag on a docs-only merge to `main`: B3 fails.
- Remove `contract/**` from the protected paths: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above.
