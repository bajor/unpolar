---
id: "020-bdd"
trail: C
repository: github.com/bajor/unpolar
depends_on: []
verifies: "020"
status: Merged
merged_into: "020"
---
# 020-bdd. Behavioral spec for 020: Message contracts

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `020` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `020`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that
[020](020-r1-message-contracts.md) makes Swift and TypeScript agree on every
allowed R1 message, and reject invalid or incompatible input explicitly, under
the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 020](020-r1-message-contracts.md) and the sources its Read first lists

## Behavior checks

Every behavioral check carries `@task-020` and runs CON-01's two consumers of
`shared/contracts` on fixture messages.

- **B1.** Given each golden fixture, when the Swift and TypeScript decoders
  decode and re-encode it, then both yield the same values and the same
  bytes (CON-01).
- **B2.** Given a fixture whose field was renamed in an isolated candidate,
  when CON-01 runs, then both consumers reject it as incompatible.
- **B3.** Given a malformed enum value, a malformed number, a string over its
  UTF-8 byte bound and a string cut inside a multi-byte character, when each
  language decodes them, then both return the same explicit rejection.
- **B4.** Given a message that requires an unknown capability, and one with
  an unsupported version, when each language decodes it, then both reject it
  explicitly, with no permissive fallback.
- **B5.** Given a limit marked fixture-only, when a release build
  configuration resolves it, then the build fails naming the limit.

## Architecture checks

- **A1.** Given the R1 message shapes, when their fields are listed, then
  none is an export-provider or a training field (REL-01).
- **A2.** Given a fixture that wraps an operation in a generic command
  envelope, when both decoders read it, then both reject it, because only
  the typed R1 operations decode.
- **A3.** Given each message shape, when it is looked up, then it is defined
  once in `shared/contracts`, and both languages read the same golden
  fixtures.

## Seeded deviations

On disposable branches:

- Let the TypeScript decoder coerce a numeric string: B3 fails.
- Accept an unknown required capability: B4 fails.
- Add an export-provider, capture, or sync field to an R1 message: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above.
