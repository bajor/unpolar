---
id: "063-bdd"
trail: H
repository: github.com/bajor/unpolar
depends_on: []
verifies: "063"
status: Merged
merged_into: "063"
---
# 063-bdd. Behavioral spec for 063: R1 release-scope validation

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `063` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `063`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
release validation the merged task [063](063-sealed-release-pipeline.md)
added is bound to one immutable R1 payload, and rejects a mismatched,
incomplete or out-of-scope candidate before external TestFlight beta publication
is authorized ([ADR-0069](../../adr/0069-r1-testflight-beta-and-website-invitations.md)),
under the [inline test protocol](../bdd-follow-ups.md). Signing access through
task 017c's isolated release worker is a precondition for release runs.

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 063](063-sealed-release-pipeline.md) and the sources its Read first
  lists
- [Release payload](../../24-github-actions-automation.md#241-workflows)

## Behavior checks

Every behavioral check carries `@task-063`; B4 also carries
`@REQ-CONFIG-SYNC` and `@REQ-MODEL-CHOICE`, and A2 carries `@REQ-FREE` and
`@REQ-OPEN-SOURCE`.

- **B1.** Given a payload whose `target_release` differs from the
  registry's, and separately one whose value differs from `UNPOLAR_RELEASE`,
  when `make release-verify` runs on each, then it fails naming both values.
- **B2.** Given a device result that names another payload's digest, when
  `perf-summary` runs, then it fails naming the result.
- **B3.** Given a registry shortened so that a mandatory R1 capability has
  no module, and separately a catalog or sealed extension missing `x` or
  `instagram`, when release validation runs, then it fails naming the missing
  R1 case or plugin instead of selecting no work.
- **B4.** Given a payload that holds a `feedback-collection`,
  `training-export`, `device-sync`, training or Premium dependency, a CloudKit
  framework or an iCloud entitlement, an `optional_host_permissions` manifest
  entry other than the exact single `"https://*/*"` (or missing it, per
  [ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)),
  or a model asset other than the platform's scheduled
  prebuilt default, when `tools/repo check-release` and
  `make check-security MODE=r1-release PAYLOAD=...` inspect it, then each fails
  naming the module, entitlement, manifest key or asset, while the decision
  runtime and the prebuilt defaults pass (REL-01, SEC-01, SITE-01,
  [ADR-0055](../../adr/0055-inference-only.md),
  [ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
  [ADR-0064](../../adr/0064-architecture-review-hardening.md)).
- **B5.** Given the sealed payload, and a copy with a fixture host added to
  its manifest, when task 020a's fixture-host and resource exclusion runs on
  both, then the payload passes and the copy fails naming the host.

## Architecture checks

- **A1.** Given the repository's `.github/workflows/` pipeline files, when they are
  listed, then R1 release validation runs inside task P17's
  `unpolar-ios-delivery` and `unpolar-macos-delivery` pipelines, includes every
  required R1 Stage-`R` gate from `docs/architecture/20-enforcement.md`
  (`APP-01`, `LEGAL-01`, `WEB-01`, `LIC-01`, `MODEL-02`/`04`/`05`/`08`, `DEC-01`/`02`,
  `BUDGET-03`/`04`, `TOK-01`, `DEV-01`, `SEC-01`, `REL-01`, `PERF-01`/`02`/`09`/`10`,
  `BDD-01`), and no second release pipeline or upload route exists.
- **A2.** Given the sealed payload's dependencies and build inputs, when
  FREE-01 and OSS-01 run on them, then they find no StoreKit or Premium API,
  no private Premium reference and no input from the training repository
  (`@REQ-FREE`, `@REQ-OPEN-SOURCE`).
- **A3.** Given PERF-09's release cases run against the sealed candidate,
  when their results are checked, then every result names the sealed
  payload's digest, and a result from task 020a's test build is rejected
  (`@device`, `@release`).

## Seeded deviations

On disposable branches:

- Let `perf-summary` accept a result with another digest: B2 fails.
- Let release validation pass when a module is missing: B3 fails.
- Let `tools/repo check-release` ignore training dependencies: B4 fails.
- Let `tools/repo check-release` accept `feedback-collection`, `device-sync`,
  an iCloud entitlement, or an invalid `optional_host_permissions` entry (other
  than exact `["https://*/*"]`): B4 fails.
- Skip the fixture-host exclusion for the sealed payload: B5 fails.

- Omit any required Stage-`R` gate (`APP-01`, `LEGAL-01`, `WEB-01`, `LIC-01`,
  `MODEL-04`/`05`/`08`, `DEC-02`, `BUDGET-03`/`04`, `TOK-01`, `PERF-01`/`02`/`10`)
  from `.github/workflows/release.yml`: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above. The check that a later step fetches
only the sealed payload is P17-bdd B1's, which the handoff cites.
