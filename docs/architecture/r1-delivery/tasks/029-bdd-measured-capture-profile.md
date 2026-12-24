---
id: "029-bdd"
trail: D
repository: github.com/bajor/unpolar
depends_on: ["029"]
verifies: "029"
status: Withdrawn
release: R2
---
# 029-bdd. Gherkin scenarios for 029: Measured capture profile

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [029](029-measured-capture-profile.md) pinned a capture profile
whose every value is measured on the floor devices, protected and usable
without any model-budget decision, and that the checks reject unmeasured or
inconsistent values, under the [follow-up protocol](../bdd-follow-ups.md).

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 029](029-measured-capture-profile.md) and the sources its Read first
  lists
- [Capture window](../../09-data-architecture.md#capture-window)

## Behavior scenarios

Every scenario carries `@task-029`; B1, B2 and B6 also carry
`@REQ-EFFICIENCY`, and B3 and B4 carry `@REQ-RUNTIME-PROMPTS`.

- **B1.** Given the capture profile at the commit under test, when each value is
  read, then the tokenizer digest, the storage token and byte limits and each
  collection budget has a value that cites an existing floor-device record,
  inside the bounds and counting rule card 026c recorded.
- **B2.** Given a profile value whose citation is removed, when BUDGET-03
  runs, then it fails naming the value.
- **B3.** Given the profile's tokenizer digest changed without a new
  measurement, when BUDGET-04 runs, then it fails naming the digest.
- **B4.** Given a storage limit raised above the bound card 026c recorded,
  when BUDGET-04 runs, then it fails naming the limit.
- **B5.** Given a release build whose profile holds a fixture value marked
  `unmeasured: true`, when BUDGET-04 runs in release mode, then it fails.
- **B6.** Given the records the profile cites, when they are read, then each
  floor device has the repeated fresh-process results the validation
  protocol requires, with exact input and tool identities.

## Architecture scenarios

- **A1.** Given `perf/memory-ledger.yaml`, when PERF-03 runs, then the
  capture tokenizer, the `redactor` with all three of its finders and the
  buffers have their own measured entries, and no inference total stands in
  for them.
- **A2.** Given a change to the capture profile, when the protected-path
  policy check runs on it, then the build waits for a maintainer (POL-01).
- **A3.** Given every inference budget left `null`, when BUDGET-04 runs,
  then it passes, because no capture value depends on a model budget
  (REL-01).

## Seeded deviations

On disposable branches:

- Make BUDGET-03 accept a `capture_profile` value with no citation: B2 fails.
- Make BUDGET-04 skip the bound card 026c recorded: B4 fails.
- Charge the tokenizer from an inference ledger total: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1 to A3 and the deviations above.
