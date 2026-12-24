---
id: "026-bdd"
trail: C
repository: github.com/bajor/unpolar
depends_on: ["026"]
verifies: "026"
status: Withdrawn
release: R2
---
# 026-bdd. Gherkin scenarios for 026: Collection measurement harness

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [026](026-collection-measurement-harness.md) makes collection
experiments repeatable and attributable to exact inputs and processes,
without loading models, training code or private content, under the
[follow-up protocol](../bdd-follow-ups.md).

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 026](026-collection-measurement-harness.md) and the sources its Read
  first lists

## Behavior scenarios

Every scenario carries `@task-026`; B1 also carries `@REQ-EFFICIENCY`.

- **B1.** Given a nonempty synthetic canary, when the harness runs it on each
  floor device, then the record names the source, the OS and tool versions,
  the workload and profile identity, the timing, the kernel peak and the
  process lifetime (`@device`).
- **B2.** Given a case that fails, and one whose process is terminated, when
  the harness records them, then neither outcome is a pass (`@device`).
- **B3.** Given a record set without one device's row, and a record whose
  source identity differs from the tested commit, when
  `make check-r1-performance` runs, then each fails naming the device or the
  identity.
- **B4.** Given a record whose only memory figure is a sampled peak, when the
  check reads it, then it fails for lack of the kernel reading.
- **B5.** Given two runs started at once for one device, when the harness
  schedules them, then they run one after the other under task 017a's
  per-device lock (`@device`).

## Architecture scenarios

- **A1.** Given a collection case run by the harness, when its record is
  written, then it lands in `performance/measurements/` in task P09's record
  format, and `make check-r1-performance` reads it, so no second runner or
  record store exists.
- **A2.** Given the harness's collection workloads, when they are listed,
  then none loads a model or training code, and every input is a synthetic
  fixture (REL-01).
- **A3.** Given a harness run on a simulator, when its record is read, then
  it carries no energy value.

## Seeded deviations

On disposable branches:

- Record a terminated case as passed: B2 fails.
- Accept a record whose source identity is another commit: B3 fails.
- Write an energy value into a simulator record: A3 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above. Missing kernel-log access is a
recorded blocker, not a pass of B1.
