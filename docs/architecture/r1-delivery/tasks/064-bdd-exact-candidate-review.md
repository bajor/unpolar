---
id: "064-bdd"
trail: H
repository: github.com/bajor/unpolar
depends_on: []
verifies: "064"
status: Merged
merged_into: "064"
---
# 064-bdd. Behavioral spec for 064: Exact-candidate review

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `064` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `064`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC; amended 2026-12-10]** Verify that the exact
sealed R1 candidate verified by [064](064-exact-candidate-review.md) passes
the R1 inference journeys with prebuilt defaults active on `floor-mobile` +
`floor-mac` ([ADR-0065](../../adr/0065-single-mobile-floor-device.md)), traces
every delivered requirement portion to evidence (`TRACE-01`), and fails on
stale evidence or unscheduled R2 features, under the
[inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 064](064-exact-candidate-review.md) and the sources its Read first
  lists
- [Requirement-to-merge chain](../../17-entire-architecture.md#requirement-to-merge-chain)

## Behavior checks

Every behavioral check carries `@task-064`; B1 also carries
`@REQ-INFORMED-CONSENT`, B2 and B8 `@REQ-SITE-CHOICE`, B5 and B6
`@REQ-USER-FILTERS`, B7 `@REQ-MODEL-CHOICE`, and B9 `@REQ-CONFIG-SYNC`.
Sealed-candidate journeys run on the two required floor devices (`@device`,
`@release`) with the prebuilt R1 platform default model active (`pico-t` on
iOS/iPadOS, `basal-omni-pico-Q8_0` on macOS — never an unqualified no-model
iOS build).

- **B1.** Given a missing and then an outdated agreement, when a journey
  starts, then nothing is read or filtered.
- **B2.** Given a fresh install, when the agreement is accepted and onboarding
  completes, then filtering and both bundled sites (`x` and `instagram`) are
  on, no collection prompt appears, and Safari access guidance matches the
  platform.
- **B3.** Given every delivered R1 requirement portion, when TRACE-01 runs
  on the candidate's exact commit, then each portion has tagged coverage
  (including `@REQ-CONFIG-SYNC` and `@REQ-MODEL-CHOICE`), zero R2 portions
  count as delivered, and no test is tagged with a requirement ADR-0081
  withdrew.
- **B4.** Given the candidate's evidence records, when their source and
  payload identities and GitHub Actions run URLs are compared with the sealed
  candidate, then every record names it, and a record from an earlier revision
  is reported stale.
- **B5.** Given a filter (up to 3 questions on `floor-mobile`, up to 9 on
  `floor-mac`) written or loaded from the starter library, when the user runs
  "Try it" on typed text and saves it, then each answer shows probabilities
  and the filter persists atomically without touching consent or iCloud.
- **B6.** Given that filter active for its canonical domain (`x.com` via
  `x.com` or `twitter.com`, `instagram.com`), when a matching post loads,
  then it is dimmed naming both filter and question, and revealing it
  restores visibility (`@REQ-REVEAL-PRECEDENCE`).
- **B7.** Given the sealed candidate's `UnpolarBundledModel.framework`, when
  inspected, then iOS/iPadOS holds only `pico-t`, macOS holds only
  `basal-omni-pico-Q8_0`, zero user-model import UI or no-model iOS fallback
  exists (`@REQ-MODEL-CHOICE`).
- **B8.** Given a bundled site the user turned off, when its page loads
  before and after a restart, then nothing is read there and it stays off.
- **B9.** Given confirmed local filter/settings reset, when invoked, then
  device-local preferences/filters clear while consent persists and zero
  CloudKit entitlements or network traffic exist (`@REQ-CONFIG-SYNC`).

## Architecture checks

- **A1.** Given a source, dependency or environment change after the
  candidate was sealed, when the release evidence is checked, then the
  affected payload evidence is stale until it is regenerated for one new
  sealed payload.
- **A2.** Given the evidence the journeys produce, when its screenshots,
  logs and uploads are scanned for the synthetic text, then they hold no
  user text and no private identifier.

## Seeded deviations

On disposable branches:

- Untag the only test of one delivered R1 portion: B3 fails.
- Run one journey on a build other than the sealed candidate: B4 fails.
- Add a collection control or an iCloud CloudKit entitlement and let the
  checks pass silently: B3/B9 fail.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B9, A1, A2 and the deviations above. The independent review itself stays a
recorded review of the exact revision; a behavioral test does not replace it.
