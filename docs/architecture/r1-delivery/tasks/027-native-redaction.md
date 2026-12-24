---
id: "027"
trail: D
repository: github.com/bajor/unpolar
depends_on: ["026c-bdd", "COL-01"]
status: Withdrawn
release: R2
---
# 027. Implement native redaction and the storable-text type

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[design choice]** Redact selected text before any persistence boundary.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Redaction contract](../../31-privacy-consent-and-legal-notices.md#312-redaction-on-the-device-before-storage)
- [PRIV-01](../../20-enforcement.md#203-gate-catalog)
- [Feature ownership](../../04-component-architecture.md#ownership-and-volatility)

## Deliver

1. Implement the specified reusable `NSDataDetector` adapter, the handle
   pattern and the `NLTagger` name adapter under feedback-collection, and the
   native replacement pipeline for the approved classes only (section 31.2
   step 2, [ADR-0046](../../adr/0046-redact-handles-and-names.md)).
2. Make raw text non-persistable; only the redactor constructs the restricted
   storable text. Sensitive types have no accidental logging/debug descriptions.
3. Rescan the output with all three finders, and store a remaining match, a
   finder error or a deadline failure as an explicit metadata-only capture.
   Bound work without unbounded workers or extension timers.

## Verification and evidence

Use focused English/Polish fixtures for each class, handles and names included,
placeholders and idempotence; report actual coverage per class and language,
including the Polish names the tagger does not find, without claiming
anonymity. Inject errors/deadlines deterministically. Compile a negative
raw-persistence fixture and measure native performance separately through task
026's harness.

## Stop conditions

Do not add ID-number patterns, name lists, capitalization rules, a classifier,
a call that loads language assets, an external service or a new agreement.
Failed redaction never falls back to storing raw text.

## Acceptance

Only approved redacted text or explicit metadata-only content can reach the store
contract, and error paths cannot persist or log the original text.
