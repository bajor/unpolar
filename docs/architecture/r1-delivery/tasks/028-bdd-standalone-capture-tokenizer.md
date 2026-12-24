---
id: "028-bdd"
trail: D
repository: github.com/bajor/unpolar
depends_on: ["028"]
verifies: "028"
status: Withdrawn
release: R2
---
# 028-bdd. Gherkin scenarios for 028: Standalone capture tokenizer

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [028](028-standalone-capture-tokenizer.md) cuts redacted text to
the storage window identically on every floor device without loading a
model, and that an unavailable tokenizer can never admit over-window text,
under the [follow-up protocol](../bdd-follow-ups.md).

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 028](028-standalone-capture-tokenizer.md) and the sources its Read
  first lists
- [Capture window](../../09-data-architecture.md#capture-window)

## Behavior scenarios

Every scenario carries `@task-028`; B1, B3 and B4 also carry
`@REQ-RUNTIME-PROMPTS`. Each drives the capture normalization through the
feature's public API.

- **B1.** Given the shared golden fixtures in Polish and English, with
  joined emoji, CJK, empty text and placeholders, when each is normalized,
  then the output equals its golden prefix, ends on a whole character and is
  within both the byte limit and the token limit.
- **B2.** Given text that looks like a special token, when it is
  normalized, then it is counted and kept as ordinary text, because
  special-token parsing is disabled.
- **B3.** Given fixtures just below, exactly at and just above each limit,
  when each is normalized, then only those above a limit are shortened, to
  the last whole character within both limits.
- **B4.** Given a missing tokenizer asset, and separately one whose digest
  differs from the pinned digest, when an item is normalized, then the
  outcome is metadata-only, with no uncut text and no fallback tokenizer.
- **B5.** Given one fixture on the floor iPhone, iPad and Mac with no model
  file installed, when it is normalized, then the output bytes are identical
  on all three and no model file is opened (`@device`).

## Architecture scenarios

- **A1.** Given the built app and extension, when their resources and the
  capture tokenizer's closure are listed, then every tokenizer asset is
  approved, matches its recorded digest and is in the license register, the
  capture tokenizer's closure holds no model weights or inference runtime,
  and no model asset other than a scheduled prebuilt default is bundled
  (LIC-01, HYG-01, REL-01).
- **A2.** Given the commit under test, when DEP-01 and PURE-01 run, then the
  tokenizer is reached only from an adapter of its owning feature and the
  cut rule itself is pure.
- **A3.** Given the import data DEP-01 reads, when the callers of the prefix
  cut are listed, then every capture path uses the same cut and the same
  capture tokenizer.

## Seeded deviations

On disposable branches:

- Enable special-token parsing: B2 fails.
- Cut by bytes only: B3 fails.
- Keep the uncut text when the asset is missing: B4 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above.
