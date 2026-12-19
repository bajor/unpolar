---
id: "041"
trail: E
repository: github.com/bajor/unpolar
depends_on: ["038", "P12"]
owner_gate: true
status: Planned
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
   is handled separately in task `041a`, while R2+ collected-row deletion waits
   with collection ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)).
3. Ask no collection question: collection waits for R2
   ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md),
   [ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)). Show the
   plain-language summary (including that filters can reveal political views,
   model results can be wrong, and all supported sites start on until turned
   off), the generated all-on site onboarding, where the user turns off any
   site, and qualified Safari access guidance. Explain that the filters stay on
   the device and are sensitive, and what device backups contain, without
   anonymity claims.
4. Leave out any mention of collection, marks, OK samples, redaction, personal
   models, imported sites, model import/rollback, exports, iCloud sync or
   Premium ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md),
   [ADR-0063](../../adr/0063-icloud-syncs-only-collected-data.md),
   [ADR-0064](../../adr/0064-architecture-review-hardening.md) decision 15).
   R1's agreement and AI notice truthfully describe local inference on bundled
   defaults only; task 062 audits the completed texts.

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
flow with zero deferred R2/Premium wording, and nothing reads or filters under
missing, declined, outdated or withdrawn authorization.
