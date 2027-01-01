---
id: "041"
trail: E
repository: github.com/bajor/unpolar
depends_on: ["038", "P12"]
owner_gate: true
status: Done
completed_at: 2027-01-01
completed_commit: "26965f3d2c2f123e24a7eaa36e0a761507d26b18"
completed_ref: "https://entire.com/gh/bajor/-/trails/361/changes/unpolar/63"
---
# 041. Implement agreement and withdrawal UI

**[design choice]** Present one current agreement and the approved privacy controls.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Agreement flow](../../31-privacy-consent-and-legal-notices.md#315-notices-and-consent-before-first-use)
- [Document declarations](../../31-privacy-consent-and-legal-notices.md#316-documents-and-store-declarations)
- [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 15: R1/Free legal split)

## Deliver

1. Author and bundle the canonical versioned English and Polish R1 legal texts
   (Privacy Policy, Terms of Use, local-inference AI Notice, and the **EN/PL
   plain-language summary**, incorporating owner-supplied legal identity and
   contact details plus `docs/31.5`'s explicit disclosures that filters can
   reveal political views and that model results are probabilities that can be
   wrong) under `platform/apple/shared/legal/` with generated exact digests,
   and render the full texts accessibly with one initially unticked acceptance
   control bound to their exact digests.
2. Compose existing consent transitions for first use, changed documents and
   withdrawal. Withdrawal erases nothing implicitly; local settings/filter reset
   is handled separately in task `041a`. In R1, no collected rows exist to
   delete because R1–R6 store no browsed or marked content
   ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
   [ADR-0087](../../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)).
3. Ask no collection question in R1 (R1–R6 have none,
   [ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
   [ADR-0087](../../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)). Show the
   plain-language summary (including that filters can reveal political views,
   model results can be wrong, and all supported sites start on until turned
   off), the generated all-on site onboarding, where the user turns off any
   site, and qualified Safari access guidance. Explain that filters, settings,
   and aggregate device-local performance tuning counters (containing zero
   browsing text, domains, filter names, or timestamps,
   [ADR-0097](../../adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md))
   stay on the device and are sensitive/erased by local reset, and what device
   backups contain, without anonymity claims.
4. State plainly, in both languages, that this R1 release collects no user
   data, has no paid features, account, or subscription, and that unpolar
   never syncs through iCloud or runs subscriptions or background developer
   collection (REQ-NO-COLLECTION, REQ-CONFIG-SYNC, REQ-FREE,
   [ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
   [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)). Describe
   no marks, OK samples, redaction, personal models, exports or paid automation
   as R1 features, and leave out later-release features such as model
   import/rollback ([ADR-0064](../../adr/0064-architecture-review-hardening.md)
   decision 15, [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)),
   while accurately describing R1's bundled defaults plus user-pasted
   declarative site documents
   ([ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)).
   Task 062 audits the completed texts.

## Verification and evidence

Run fresh-install, decline, accept, outdated-document and withdrawal journeys.
Assert observable local-filtering authorization and durable consent identity,
not checkbox styling. Verify withdrawal immediately refuses subsequent native
handler `beginRequest` / inference calls (and reveals already-dimmed open Safari
pages when Safari returns to the foreground / focus / visibility refresh,
matching `003`/`023`/`040`) without silently erasing local filters or settings
(task 041a adds and verifies the separate confirmed local-reset control).

## Stop conditions

Missing document identity, contradictory withdrawal rules or unavailable accessible
rendering blocks acceptance. Never auto-check, bundle extra agreements or fake consent.

## Acceptance

The app exposes the one required R1 local-inference agreement and withdrawal
flow, whose texts state that unpolar collects nothing and has no paid
features in any release and describe no R2–R8 feature, and nothing reads or filters under
missing, declined, outdated or withdrawn authorization.
