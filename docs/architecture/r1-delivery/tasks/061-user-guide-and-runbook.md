---
id: "061"
trail: H
repository: github.com/bajor/unpolar
depends_on: ["057", "058", "060", "079", "074b", "082a"]
status: Planned
---
# 061. Finish the user guide and agent verification runbook

**[design choice]** Document the actual R1 behavior and a reproducible access path.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Local verification skill](../../23-feature-maps-and-formal-verification.md#232-local-verification-skill)
- [Application-specific skills](../../21-skills.md#215-application-specific-skills-monorepo-only)
- [R1 scope](../../25-roadmap.md#254-releases-after-bootstrap)

## Deliver

1. Document clean installation, agreement, Safari enablement/access, site
   choice (X and Instagram, on by default), withdrawal, local reset and the R1
   inference scope as shipped ([ADR-0034](../../adr/0034-inference-ships-in-r1.md),
   [ADR-0055](../../adr/0055-inference-only.md),
   [ADR-0062](../../adr/0062-r1-bundles-x-and-instagram.md),
   [ADR-0066](../../adr/0066-three-ios-nine-macos-questions.md)): writing the
   one filter of each canonical domain (`x.com`, `instagram.com`), with up to 3
   questions on iPhone/iPad and up to 9 on Mac, 2 to 5 answers each, hiding
   answers, thresholds, character/token counters, replacing a filter, "Try it"
   on typed text, starter templates, dim and reveal naming the covering filter
   and question, the statement that results can be wrong, and supported vs
   unsupported X/Instagram views (Instagram caption-only Home feed and
   single-post permalinks), plus R1 primitive imported site documents, removing
   and restoring default sites, the one-adapter-per-domain rule, and the `(i)`
   AI authoring prompt sheet ([ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)).
   Leave out the R5 feature custom model import/rollback.
2. Explain device storage, backup exclusion, platform protection limits,
   and `uninstall/reinstall` behavior accurately (including macOS App Group
   persistence in `~/Library/Group Containers/` and running `041a`'s local
   reset before uninstalling when a clean slate is desired). State that this
   R1 release collects no user data and has no paid features, and that unpolar
   never syncs through iCloud or runs subscriptions or background developer
   collection (REQ-NO-COLLECTION, REQ-CONFIG-SYNC, REQ-FREE,
   [ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
   [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)).
   Do not present R1 as the full future V1.
3. Consolidate the existing feature runbook into the local `verify-unpolar`
   skill (initially created in task 022): explicit destinations, synthetic
   fixtures, reset procedure, observable results, and the local-only `pre-push`
   `npx e2e` app E2E entry points (`make check-e2e`, `make check-e2e-ios`,
   `make check-e2e-macos`; gate `SMK-02`, [ADR-0079](../../adr/0079-local-pre-push-app-e2e-tests-with-npx-e2e.md)),
   reviewed via protected paths (`POL-01`, ADR-0064).

## Verification and evidence

Have an independent actor follow the guide from a clean installation. Record
every missing step, repair it and repeat the affected journey. Run documentation
link/format checks; use no private accounts, identifiers or user text in examples.

## Stop conditions

Do not let a bot rewrite expected behavior to match a failure. Unsupported
functionality must be labeled unsupported, not documented as an available control.

## Acceptance

A reader can reproduce the shipped R1 privacy and filtering controls,
bundled sites and default models from the guide without hidden setup.
