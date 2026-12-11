---
id: "021-bdd"
trail: C
repository: github.com/bajor/unpolar
depends_on: []
verifies: "021"
status: Merged
merged_into: "021"
---
# 021-bdd. Behavioral spec for 021: Native bridge

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `021` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `021`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
merged task [021](021-native-bridge.md) transports only its typed operations
and fails predictably under process and lifecycle faults, with no
fabricated success and no sensitive diagnostics, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 021](021-native-bridge.md) and the sources its Read first lists

## Behavior checks

Every behavioral check carries `@task-021`. B1 runs in Safari on task 020a's fixture
route; B2 to B5 also use deterministic fixtures.

- **B1.** Given the containing app is closed, when a fixture page sends a
  synthetic typed operation, then it travels from content to background to
  native, and its reply returns with the same correlation.
- **B2.** Given a message whose self-declared origin differs from the
  trusted sender information, when it reaches the native handler, then it is
  rejected.
- **B3.** Given malformed, over-bound, past-deadline and duplicate messages,
  when each is delivered at each boundary, then each gets its explicit
  outcome, and none reaches a native effect twice.
- **B4.** Given a timeout, a cancellation, a late reply and a background
  restart during an operation, when each occurs, then the caller receives the
  explicit outcome, retries stay within their owner's bound, and a missing
  reply never becomes a saved receipt.
- **B5.** Given a rejected or failed operation that carries synthetic text,
  when its error output is inspected, then it holds no text from the
  message.

## Architecture checks

- **A1.** Given an operation name outside the typed R1 operations, when it is
  sent over the bridge, then it is rejected, so no arbitrary native
  invocation exists.
- **A2.** Given the bridge in use with the containing app closed, when the
  running processes are listed, then no app process serves the transport.
- **A3.** Given the bridge's messages, when they are decoded, then they use
  the `shared/contracts` shapes of task 020, and CON-01 passes on them.

## Seeded deviations

On disposable branches:

- Trust the page's declared origin: B2 fails.
- Report a timed-out operation as saved: B4 fails.
- Put the message text into an error description: B5 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above. A missing trusted-origin signal on a
destination is a recorded platform gap, not a pass of B2.
