---
type: Issue
id: "BMB-R5-01"
trail: J
release: R5
repository: github.com/bajor/unpolar-architecture
depends_on: ["BMB-R2-01", "R4-08"]
owner_gate: false
status: Deferred
---
# BMB-R5-01. Check Bombadil's Safari support again and plan its R5 tests (R5)

**[user requirement, 2026-12-22 UTC; moved to R5 2026-12-24 UTC; Deferred to start of R5]**
At the beginning of R5, when R2–R4 have shipped and as BYOM (`BYOM-02`..`077`)
begins, repeat the check of
[BMB-R2-01](BMB-R2-01-bombadil-safari-check-and-test-plan.md):
can [Bombadil](https://github.com/antithesishq/bombadil) drive Safari, and
where in this project do its tests fit? No other card waits for this one.
(Imported site documents `080`–`082a` already shipped in R1 per
[ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md),
and remain good Bombadil candidates alongside R5 custom models.)

## Read first

- [BMB-R2-01](BMB-R2-01-bombadil-safari-check-and-test-plan.md) and its
  recorded result
- [R4-08](R4-08-r4-release-signoff-multi-platform-closure-and-r5-unlock.md) (R4 release
  closure unlocking R5)
- [R2 delivery README](../README.md) (R5 section and track J)
- [080](../../r1-delivery/tasks/080-site-document-contract.md) and
  [082a](../../r1-delivery/tasks/082a-run-imported-sites.md) (imported site
  documents)

## Deliver

1. **Check support** with step 1 of `BMB-R2-01` on the current Bombadil and
   Safari releases, and record the versions, command and result.
2. **If Safari is not supported,** record the evidence in the R5 handoff and
   this card, mark the card Done with the result "not supported" and stop.
3. **If Safari is supported:**
   - When `BMB-R2-01` found no support, write its full test plan now (its
     step 3).
   - When `BMB-R2-01` already planned tests, check that they still run on
     the current releases, and record any that broke.
   - Judge the R5 candidates **[design choice]**: imported site documents
     (`080`–`082a`) in `github.com/bajor/unpolar-sites` and
     `github.com/bajor/unpolar` on their fixture pages, where extraction
     never throws and never changes the page the user sees; and the content
     script with a custom model imported in R5 (`BYOM-04`, `077`), where
     hidden posts keep their reveal control as in R2. The app's import and
     model-choice screens are SwiftUI and stay with XCUITest; website pages
     of R6 track D (`D-02`) can follow later if Bombadil tests are adopted.
4. Planned tests become cards with gates as in step 4 of `BMB-R2-01`.

## Stop conditions

Do not start before R2 ships. The stop conditions of `BMB-R2-01` apply.
