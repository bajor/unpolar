---
id: "028"
trail: D
repository: github.com/bajor/unpolar
depends_on: ["027-bdd", "COL-01"]
status: Withdrawn
release: R2
---
# 028. Implement standalone capture tokenization

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[design choice]** Capture normalization must not require a model load.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Capture window](../../09-data-architecture.md#capture-window)
- [Approved capture contract](005-capture-contract-approval.md)
- [License register](../../14-licensing-strategy.md#commercial-use-register)

## Deliver

1. Select the maintained/native-compatible standalone implementation for the pinned
   capture tokenizer. Package only approved tokenizer assets with exact digests.
2. Implement the approved whole-character prefix cut after redaction, under both
   byte and token limits, with special-token parsing disabled.
3. Register its actual memory/resource dependencies. Missing/corrupt assets produce
   metadata-only outcomes, not uncut stored text or a fallback tokenizer.

## Verification and evidence

Use shared golden fixtures for Polish/English, joined emoji, CJK, empty text,
placeholders and control-token-looking strings. Prove exact boundary behavior,
determinism and whole-character output. Run the real implementation without model
files on every floor platform; record actual memory and load behavior.

## Stop conditions

If it requires weights, an inference runtime or excessive unmeasured resources,
report the R1 blocker before proceeding. Do not change the canonical tokenizer or
cut semantics silently to make qualification easier.

## Acceptance

The same selected text normalizes identically on supported devices without models,
and unavailable tokenization cannot admit over-window content to persistence.
