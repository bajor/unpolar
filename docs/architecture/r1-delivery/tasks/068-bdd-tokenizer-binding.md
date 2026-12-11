---
id: "068-bdd"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: []
verifies: "068"
status: Merged
merged_into: "068"
---
# 068-bdd. Behavioral spec for 068: Tokenizer binding

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `068` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `068`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
merged task [068](068-tokenizer-binding.md) binds each model to one tokenizer
by digest, and that the Swift and Python tokenizers agree token for token,
under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 068](068-tokenizer-binding.md) and the sources its Read first lists

## Behavior checks

Every behavioral check carries `@task-068`; B3 and B5 also carry
`@REQ-MODEL-ATOMIC`.

- **B1.** Given every shipped tokenizer and the fixture corpus, when the
  TOK-01 parity check runs, then llama.cpp's token IDs in Swift equal the
  Hugging Face tokenizer's in Python for every fixture.
- **B2.** Given a copy of a shipped tokenizer with one vocabulary entry
  changed, and one with one ID changed, when the parity check runs, then
  both the Swift and the Python side fail.
- **B3.** Given a tuple whose tokenizer bytes do not match the manifest
  digest, when it is validated, then it is refused with that reason.
- **B4.** Given every format-2 option code, when it is tokenized with each
  shipped tokenizer, then it is one token.
- **B5.** Given a tuple whose tokenizer file is replaced by another file with
  the same name and path, when the tuple is validated on the host, then it
  is refused, because the tokenizer is bound by digest, not by name or path.

## Architecture checks

- **A1.** Given the tuple of B5, when `ArtifactValidation` checks it and
  when `decisions check` loads it, then both refuse it with the same reason,
  because one digest binding serves both paths.
- **A2.** Given the parity fixture corpus, when it is compared with the
  fixture classes of the
  [gate catalog](../../20-enforcement.md#203-gate-catalog), then it holds the
  longest post, Polish in NFD, emoji and CJK, placeholder text,
  special-token strings and the empty and one-character posts.

## Seeded deviations

On disposable branches:

- Resolve the tokenizer by file name: B5 fails.
- Skip the Python side of the parity check: B2 fails.
- Drop the special-token strings from the corpus: A2 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1, A2 and the deviations above. The same refusal on a device needs the
device harness that task 078 repairs in `bench/`, so 078-bdd checks it and
this handoff records it as having no observation point yet.
