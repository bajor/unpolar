---
id: "033-bdd"
trail: D
repository: github.com/bajor/unpolar
depends_on: ["033"]
verifies: "033"
status: Withdrawn
release: R2
---
# 033-bdd. Gherkin scenarios for 033: Feedback and pair transitions

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [033](033-feedback-and-pair-transitions.md) gives each mark at
most one sample and rejects every stale or unauthorized command without
changing state, and that its local-capture formal model is registered with
FORM-01, under the [follow-up protocol](../bdd-follow-ups.md).

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 033](033-feedback-and-pair-transitions.md) and the sources its Read
  first lists
- [Pure transitions](../../27-functional-core-verification.md#271-pure-transitions-and-explicit-effects)

## Behavior scenarios

Every scenario carries `@task-033`; B1 to B4 also carry `@REQ-MINUS-UNDO`,
and B6 carries `@REQ-DATA-VISIBILITY`. Time, identifiers, random draws,
consent and generations are inputs to the feature's public transitions.

- **B1.** Given a mark and an injected sample draw, when the sample fills,
  then the pair is complete with exactly one sample.
- **B2.** Given a complete pair, when a second fill arrives, then it is
  rejected and the state is unchanged.
- **B3.** Given a mark undone before its sample fills, when the late fill
  arrives, then it is rejected and no sample attaches.
- **B4.** Given the same mark delivered twice, and two marks delivered in
  reverse order, when they are applied, then each mark exists once with its
  own pair.
- **B5.** Given a command carrying outdated consent or an old generation,
  when it is applied, then it is rejected, the prior state is unchanged and
  no effect is described.
- **B6.** Given the default `KeepForever` retention policy and a later
  injected time, when retention is evaluated, then no row is due for expiry.

## Architecture scenarios

- **A1.** Given the generated `steps.yml`, when its steps are listed, then a
  FORM-01 step checks the model task 033 registered and MUT-01 steps name
  the transition targets (GEN-01).
- **A2.** Given the commit under test, when PURE-01 runs, then the transitions
  read no clock, randomness or IO.
- **A3.** Given the transitions task 033 adds, when their states are
  listed, then none is a sync, model, training, rhetoric-label or category
  state, as task 033 excludes them.

## Seeded deviations

On disposable branches:

- Remove the one-sample guard from the transition: B2 fails.
- Accept a fill after undo: B3 fails.
- Read the clock inside a transition: A2 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1 to A3 and the deviations above. Only the GitHub Actions run shows the
FORM-01 and MUT-01 runs on the merge commit, so the handoff records that run
once.
