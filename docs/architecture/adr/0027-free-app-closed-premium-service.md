---
type: ADR
status: Superseded
amended_by: "0047, 0048, 0058, 0064 (two-language Swift+TS Premium seam, offline StoreKit 2 JWS, App Store freemium vs OSS build distinction, honest moat), 0071 (moves opt-in collection/capture sync/self-export to R2 Free and all Premium features to R3)"
superseded_by: "0081 (no Premium in any release)"
---
# ADR-0027: Free app, open source except all Premium code

**Amended on 2026-12-09 by [ADR-0064](0064-architecture-review-hardening.md):**
Premium composes via both a closed Swift package (with on-device StoreKit 2
`Transaction.currentEntitlements` JWS verification cached in App Group for
offline write checks) and a closed TypeScript Safari Web-Extension package;
the R2+ App Store freemium binary is distinct from the public open-source
build; and the commercial moat is managed compute, UX and distribution rather
than code secrecy (since the core app, engine, plugins, training framework
and wire specs are Apache-2.0).

**Amended on 2026-12-06 UTC by [ADR-0058](0058-premium-collection-and-training.md):**
collection and fine-tuning are Premium-only product features in R2 or later.
Earlier free collection/self-hosted product scope and Premium-after-R2 timing
below are historical; other decisions stand.

**Changed on 2026-11-30 by [ADR-0047](0047-measured-training-and-premium-model-history.md):**
Premium no longer delivers a release "without comparing it". It runs the
open framework's measurement of each trained model against its original,
delivers only a model that passes it, and lists every release it
delivered so the user can activate any of them again
(REQ-PREMIUM-MODEL-HISTORY). Since
[ADR-0048](0048-compare-with-earlier-releases.md) it also reports how each
new model compares with every release it keeps, with the open framework's
own comparison. The rule that Premium adds no model capability that
self-hosting lacks stands.

## Context

Section 2.1 said the entire codebase, including the future managed training
backend, would be open source. On 2026-11-11 the product owner set three
rules: the application is free at all times and a user can use it without
ever paying; only Premium (managed fine-tuning and adjustment to the user's
needs) is paid; and all code is open source except the Premium features, so
the paid service cannot be copied and exploited. Users must be able to
fine-tune models themselves and import them. On 2026-11-12 the owner added
that every Premium feature is closed source, including its in-app part, and
that Premium comes last, only after everything else is done.

## Decision

**[design choice]**

- The public monorepo `et/unpolar/unpolar` stays Apache-2.0 and contains
  everything the free product needs: the app, the extension, inference, the
  training and derivation tools users run themselves, and model import. It
  contains no Premium code and no StoreKit use.
- A private repository `et/unpolar/unpolar-premium` holds all Premium code:
  the service (ingest, orchestration, managed compute, delivery, billing) and
  a closed Swift package with the in-app part (purchase, Premium consent,
  upload and download). The package plugs into the public app only through the
  provider contracts `TrainingExportSink` and `ModelArtifactSource`
  (section 2.2), so the public code never names it.
- The App Store build that offers Premium is assembled by a pipeline in the
  private repository: a public release tag plus the closed package. Builds
  from the public repository are complete without it.
- The service runs the open training and derivation pipeline pinned by tag;
  Premium adds managed compute and convenience, no model capability that
  self-hosting lacks. Access is checked by the service against the App Store
  purchase.
- Premium is built only after releases R1 to R3 are complete (section 25.4).

## Consequences

- REQ-FREE, REQ-OPEN-SOURCE and REQ-USER-MODELS in section 2. Gates FREE-01
  and OSS-01 in section 20.
- REQ-PREMIUM-SAME-TOOLS: Premium runs the open framework with the same
  device checks, delivers each release with its categories without comparing
  it, and keeps uploaded data and produced models until the user asks for
  their removal (section 8.10 rule 8, gate TOOL-01;
  [ADR-0029](0029-llm-named-clusters-no-evaluation.md)).
- Premium is the only exception to the one-repository rule
  ([ADR-0019](0019-product-monorepo.md)); it depends on the public code,
  never the reverse. Until Premium exists, the public release pipeline ships
  the App Store build.
- A user whose device runs unpolar poorly has lost no money, because the app
  is free.
- Premium is a digital service used in the app, so it is sold through Apple's
  in-app purchase **[assumption: App Review guideline 3.1.1 applies]**.

## Verification

FREE-01, OSS-01 and MODEL-03 in [section 20](../20-enforcement.md); SMK-01
journeys run on a fresh install with no purchase and no Premium package.
