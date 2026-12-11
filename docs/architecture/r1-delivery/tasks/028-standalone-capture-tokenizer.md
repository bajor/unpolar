---
id: "028"
trail: D
repository: github.com/bajor/unpolar-premium
depends_on: ["027-bdd", "P2-01-bdd"]
status: Deferred
tier: Premium
release: R2-or-later
---
# 028. Implement standalone capture tokenization

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for the release after the owner's talk in June 2027 and does not run in R1.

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
