---
id: "BMB-R3-01"
trail: L0
release: R3
repository: github.com/bajor/unpolar-architecture
depends_on: ["BMB-R2-01"]
owner_gate: false
status: Deferred
---
# BMB-R3-01. Check Bombadil's Safari support again and plan its R3 tests (R3)

**[user requirement, 2026-12-22 UTC; Deferred to start of R3]**
At the beginning of R3, when R2 has shipped and before `L0-01` starts, repeat
the check of [BMB-R2-01](BMB-R2-01-bombadil-safari-check-and-test-plan.md):
can [Bombadil](https://github.com/antithesishq/bombadil) drive Safari, and
where in this project do its tests fit? No other card waits for this one.
The card carries trail `L0` only because R3's Linear milestones are per loop
and it runs at the start of loop L0; it is not part of L0's training work.

## Read first

- [BMB-R2-01](BMB-R2-01-bombadil-safari-check-and-test-plan.md) and its
  recorded result
- [R2 delivery README](../README.md) (R3 section and track D)
- [D-02](D-02-link-public-models.md) (release links on the website)

## Deliver

1. **Check support** with step 1 of `BMB-R2-01` on the current Bombadil and
   Safari releases, and record the versions, command and result.
2. **If Safari is not supported,** record the evidence in the R3 handoff and
   this card, mark the card Done with the result "not supported" and stop.
3. **If Safari is supported:**
   - When `BMB-R2-01` found no support, write its full test plan now (its
     step 3).
   - When `BMB-R2-01` already planned tests, check that they still run on
     the current releases, and record any that broke.
   - Judge the R3 candidates **[design choice]**: the website pages of track
     D, built in `github.com/bajor/unpolar` (`061a`, `D-02`) and published
     to `github.com/bajor/unpolar-website`, where every listed release links
     to its model card, run report and measurement record (`D-02`,
     `OPEN-01`); and the content script with a model imported from a project
     release, where hidden posts keep their reveal control as in R2. The
     app's model choice is a SwiftUI screen and stays with XCUITest.
4. Planned tests become cards with gates as in step 4 of `BMB-R2-01`.

## Stop conditions

Do not start before R2 ships. The stop conditions of `BMB-R2-01` apply.
