---
id: "043-bdd"
trail: E
repository: github.com/bajor/unpolar
depends_on: ["043"]
verifies: "043"
status: Withdrawn
release: R2
---
# 043-bdd. Gherkin scenarios for 043: Native write authorization

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [043](043-native-write-authorization.md) commits no collected
content after authority is lost, even when page or background state is stale
or another process changed consent, under the
[follow-up protocol](../bdd-follow-ups.md).

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 043](043-native-write-authorization.md) and the sources its Read
  first lists
- [Capture transaction](034-durable-capture-transaction.md)

## Behavior scenarios

Every scenario carries `@task-043`; B1 to B4 also carry
`@REQ-INFORMED-CONSENT` and `@REQ-SITE-CHOICE`, and B6
`@REQ-COLLECTION-CHOICE`. Requests reach the real
native handler and store, and the app runs in its own process.

- **B1.** Given a capture request delayed until after the app records a
  withdrawal, when the request reaches its commit, then it is rejected and
  the store holds no row of it after a restart.
- **B2.** Given a delayed pending fill whose site is turned off meanwhile,
  when the fill reaches its commit, then it is rejected.
- **B3.** Given a request with an old generation, when it reaches its
  commit, then it is rejected with the state the page needs to deactivate.
- **B4.** Given the macOS side-by-side and cached-background cases of task
  003, when each is reproduced, then no forbidden write commits (`@device`).
- **B5.** Given a rejected request, when it is replayed, then it keeps its
  operation identity and still cannot commit, and a removal issued meanwhile
  keeps precedence.
- **B6.** Given a capture request delayed until after the user turns
  collection off in the app, and separately one on a store whose collection
  choice is `unanswered`, when each reaches its commit, then it is rejected
  with `CaptureError.collectionOff` and the store holds no row of it after a
  restart.

## Architecture scenarios

- **A1.** Given the rejection of B3, when its payload is read, then it holds
  state identifiers only and no page text.
- **A2.** Given a rejected request, when the store's journal and side files
  are read, then no row of it was ever written, so nothing is persisted and
  then erased.
- **A3.** Given a request sent straight to the real native handler with the
  content script's state check bypassed, when its generation is stale, then
  the handler rejects it, because the final write boundary does not trust
  page or background state.

## Seeded deviations

On disposable branches:

- Remove the authorization guard: B1 fails.
- Check authorization against an in-memory copy of the state: B4 fails.
- Write the row and erase it after the rejection: A2 fails.
- Leave the collection choice out of the authorization check: B6 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1 to A3 and the deviations above. Passing them does not show that page
extraction stopped; task 042's scenarios cover that.
