---
id: "O15"
trail: O
repository: github.com/bajor/unpolar-inference
depends_on: ["O14"]
status: Planned
week: "after O14, before the talk; the owner sets the week (ADR-0075)"
---
# O15. Run the final comparison with B0 and freeze the evidence

**Question.** From B0 to the final adopted state, what changed in M1 to M5 on
the required floor devices (`floor-mobile` — iPad or iPhone,
[ADR-0065](../../adr/0065-single-mobile-floor-device.md) — plus `floor-mac`),
and which step caused each change?

## Read first

- [Section 34.7](../../34-inference-optimization.md#347-what-the-talk-shows): what the talk shows

## Deliver

1. The full protocol of card 078 on the final adopted build, on the two
   required floor devices (`floor-mobile` + `floor-mac`, ADR-0065), including
   the `floor-mac` Metal vs. CPU reference comparison ([section
   30.4](../../30-inference-placement.md#the-metal-build-in-the-safari-handler))
   with `DEC-03` bit-repeatability, beside B0 with the same fixtures.
2. The trajectory: every step from O01 to O14, adopted or rejected, with its
   M1, M2 and M3 and its record, as the progress page of `unpolar-performance`
   shows it.
3. A list of the numbers the talk uses, each with its record, frozen: a
   later change gets a new record and does not rewrite these.

## Acceptance

A record that the talk can cite for every number, and the progress page at
the same state.
