---
id: "064"
trail: H
repository: github.com/bajor/unpolar
depends_on: ["063", "025", "078c", "P03b", "P03c", "036b", "066d", "066g"]
status: Planned
---
# 064. Verify and independently review the exact release candidate

**[design choice]** Assemble observed readiness for the exact published revision.

## Read first

- [Agent protocol](../agent-protocol.md#verification-and-publication)
- [R1 scope](../../25-roadmap.md#254-releases-after-bootstrap)
- [Requirement-to-merge evidence](../../17-entire-architecture.md#requirement-to-merge-chain)
- [Release acceptance](../../22-apple-verification.md#225-release-evidence-and-acceptance)

## Deliver

1. Produce and verify the exact sealed release candidate (`task 063`) and
   updated release manifest / notes for the candidate, and run all applicable
   local and exact-head CI gates, required physical rows and real user journeys
   against its payload.
2. Review current R1 findings and trace every delivered requirement portion to
   behavior, checks and evidence. Keep unrelated R2 issues outside this release.
3. Obtain independent source/privacy/behavior review of the exact revision. Post
   native findings, fix them in focused changes and regenerate/reverify affected
   payload evidence after source, dependency or environment changes.

## Verification and evidence

Attach full source/payload identities, current build and review URLs, physical
records (on `floor-mobile` + `floor-mac`, ADR-0065) and required owner signoffs.
Verify missing/outdated consent, onboarding/Safari setup, local reset,
on-by-default and explicitly-off sites (`x` and `instagram`), app-not-running
behavior, and the R1 inference scope with the prebuilt defaults active
([ADR-0034](../../adr/0034-inference-ships-in-r1.md),
[ADR-0055](../../adr/0055-inference-only-until-dss-2027.md),
[ADR-0064](../../adr/0064-architecture-review-hardening.md),
[ADR-0066](../../adr/0066-three-ios-nine-macos-questions.md)): filters (up to
3 questions on iOS/iPadOS, up to 9 on macOS), "Try it" on typed text, dim and
reveal naming filter and question, and zero collection/iCloud/model-import/imported-site
controls. (Never verify or ship an un-qualified no-model iOS build.)

## Stop conditions

Unresolved R1 findings, missing hardware/checks, stale evidence or an unavailable
independent reviewer blocks readiness. Do not label a rate-limited session a pass
or change paid-provider settings to evade it.

## Acceptance

The exact R1 TestFlight beta candidate has complete current R1 verification
and independent review, with no unresolved mandatory evidence or approval
prerequisite before task 065 ([ADR-0069](../../adr/0069-r1-testflight-beta-and-website-invitations.md)).
