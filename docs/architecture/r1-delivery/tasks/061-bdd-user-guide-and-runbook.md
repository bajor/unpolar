---
id: "061-bdd"
trail: H
repository: github.com/bajor/unpolar
depends_on: []
verifies: "061"
status: Merged
merged_into: "061"
---
# 061-bdd. Behavioral spec for 061: User guide and verification runbook

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `061` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral checks directly inside card `061`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC; amended 2026-12-10]** Verify that a
reader can reproduce the shipped R1 controls from the user guide finished in
[061](061-user-guide-and-runbook.md) without hidden setup, and that the guide
and the `verify-unpolar` runbook claim nothing R1 does not ship (no R2
imported sites or model import, and no collection, redaction or iCloud sync,
which no release has), under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 061](061-user-guide-and-runbook.md) and the sources its Read first
  lists
- [Local verification skill](../../23-feature-maps-and-formal-verification.md#232-local-verification-skill)

## Behavior checks

Every behavioral check carries `@task-061`.

- **B1.** Given a clean installation on `floor-mobile` and `floor-mac` whose
  Safari already runs the extension and allows it on the supported sites (`x`,
  `instagram`), when a fresh session follows every step of the user guide in
  order, then every R1 journey — from the local-inference agreement and Safari
  onboarding through site switches, filter creation/starter library/"Try it",
  dimming and reveal, local reset, and withdrawal — reaches the result the
  guide states (`@agent`, `@device`).
- **B2.** Given the guide, when it is searched for collection, export,
  redaction, imported sites, model import, training or paid features, then
  none is presented as active in R1, and collection, export, redaction,
  training on user data and paid features are not presented as coming in a
  later release either (ADR-0081).
- **B3.** Given the `verify-unpolar` skill, when a fresh session runs it for
  each active R1 module, then each section uses an explicit destination,
  synthetic fixtures and its reset procedure, and observes the result it
  states (`@agent`).
- **B4.** Given the examples in the guide and in the runbook, when they are
  scanned, then they hold no private account, identifier or real user text.
- **B5.** Given the guide, when its site-choice steps are read, then they say
  that every bundled supported site (`x`, `instagram`) is on until the user
  turns it off, and reads nothing until Safari allows it.
- **B6.** Given the guide, when its filter steps are read, then they describe
  one filter for each registrable domain, up to 3 questions on iOS/iPadOS and
  up to 9 on macOS ([ADR-0066](../../adr/0066-three-ios-nine-macos-questions.md)),
  each with 2 to 5 editable answers and dim switches, and replacement
  confirming before overwriting an existing domain filter.
- **B7.** Given the guide, when its storage steps are read, then they say
  that this R1 release collects no user data and has no paid features, that
  unpolar never syncs through iCloud or runs subscriptions, and that the
  agreement, Safari settings, site switches, filters and decision settings
  stay on each device
  ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
  [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)).

## Architecture checks

- **A1.** Given a diff that edits `verify-unpolar` alongside product files,
  when GitHub Actions `policy-gate` runs (`POL-01`, `SKL-02`), then it flags the
  protected verification skill path for maintainer review without blocking
  local `pre-commit` (`ADR-0064`).
- **A2.** Given the commit under test, when documentation link checks run,
  then the guide and the runbook have zero broken relative links or anchors.

## Seeded deviations

On disposable branches:

- Remove the guide's step that writes a site's first filter: B1 fails.
- Claim R1 supports pasting custom imported site documents or iCloud sync:
  B2/B7 fail.
- Announce collection or a paid feature as shipped in R1: B2 fails.
- Add a real account name to an example: B4 fails.
- Tell the reader to turn each site on before use: B5 fails.
- Describe two active filters on one domain simultaneously: B6 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B7, A1, A2 and the deviations above. The guide's manual Safari enablement and
website-access steps are recorded once by a human actor from a clean
installation.
