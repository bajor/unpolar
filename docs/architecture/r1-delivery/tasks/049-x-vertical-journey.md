---
id: "049"
trail: F
repository: github.com/bajor/unpolar
depends_on: ["048-bdd", "COL-01"]
status: Withdrawn
release: R2
---
# 049. Prove the X vertical collection journey

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[design choice]** Verify the user-visible path through actual browser/native boundaries.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Capture flow](../../10-critical-data-flows.md#capture-synchronize-and-export)
- [Observable smoke](../../22-apple-verification.md#223-debugging-and-observable-smoke-verification)
- [Stored content](../../09-data-architecture.md#capture-window)

## Deliver

1. Add a Safari journey using approved synthetic X fixtures: accept the agreement,
   enable access/site collection, then close the containing app and mark an item.
2. Verify a paired sample passes native redaction/cutting and is durably visible
   when the app is reopened; use a minimal test/query surface until the final data UI.
3. Undo through the real control, restart and inspect the store. Extend the local
   verification runbook with exact steps and expected visible/durable outcomes.
4. Qualify task 020a's declared release-compatible fixture access for X without
   altering Release permissions or routing. If it cannot be demonstrated, report
   the release journey blocked; test-configuration success is not release evidence.

## Verification and evidence

Run on the declared supported platform destinations, including physical checks
required by the gate. Record exact source and test identities, paired stored text
and removal assertions without uploading sensitive content. No model is installed.

## Stop conditions

A mocked native bridge or screenshot-only check is not this vertical journey.
Do not claim the future collected-data interface complete from a temporary test view.

## Acceptance

The complete X mark/sample/undo path works across Safari and durable native storage
with the app closed during browsing and no model or external service dependency.
