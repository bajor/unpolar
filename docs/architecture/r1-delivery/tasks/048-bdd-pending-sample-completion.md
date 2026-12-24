---
id: "048-bdd"
trail: F
repository: github.com/bajor/unpolar
depends_on: ["048"]
verifies: "048"
status: Withdrawn
release: R2
---
# 048-bdd. Gherkin scenarios for 048: Pending-sample completion

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [048](048-pending-sample-completion.md) completes each pending
pair at most once through the same path as an initial capture, survives a
lost reply, and leaves a pair honestly incomplete when completion is no
longer permitted, under the [follow-up protocol](../bdd-follow-ups.md).

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 048](048-pending-sample-completion.md) and the sources its Read first
  lists

## Behavior scenarios

Every scenario carries `@task-048`; B1 to B5 also carry `@REQ-MINUS-UNDO`,
B6 `@REQ-INFORMED-CONSENT` and B7 `@REQ-COLLECTION-CHOICE`.

- **B1.** Given a pending mark and an eligible item that later leaves the
  viewport unmarked, when the completion commits, then the pair holds
  exactly one sample, redacted and cut like an initial capture.
- **B2.** Given a completion whose reply is lost and which is replayed, and
  in another run a handler killed around the acknowledgment, when the store
  reopens, then exactly one sample is attached to the mark.
- **B3.** Given two pending marks and competing fills, when both fills
  arrive, then each mark holds at most one sample, as task 004's ownership
  rule assigns them.
- **B4.** Given a pending mark that is undone, and in another run removed by
  remove-all, while its fill is in flight, when the fill arrives, then it
  commits nothing and the removed pair stays removed.
- **B5.** Given a pending mark whose session ended, when items pass in a
  later session on the same site, then none completes the earlier mark, and
  a store query reports that pair as incomplete.
- **B6.** Given the site turned off, and in another run the agreement
  withdrawn, before a fill commits, when the fill arrives, then no sample is
  stored.
- **B7.** Given a pending mark, when collection is turned off and then on
  again in the same page session and an eligible item leaves the viewport,
  then no sample is stored, and a store query reports that pair as
  incomplete.

## Architecture scenarios

- **A1.** Given a mark waiting for its sample, when the store files are
  searched, then they hold no candidate text, because only the selected
  sample enters the capture path.
- **A2.** Given a fill whose redaction fails, when the completion commits,
  then the sample is stored metadata-only, exactly as an initial capture
  would be, because both use one capture transaction.
- **A3.** Given a pending mark and no open page of its site, when the
  injected clock advances, then nothing completes the mark, because only a
  page's viewport events complete pairs and no background scheduler exists.

## Seeded deviations

On disposable branches:

- Accept a second fill for a completed pair: B3 fails.
- Let a fill commit after the mark is undone: B4 fails.
- Let a later session complete an earlier mark: B5 fails.
- Skip the authorization recheck for a completion: B6 fails.
- Fill a pending sample after collection was turned off and on: B7 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B7, A1 to A3 and the deviations above.
