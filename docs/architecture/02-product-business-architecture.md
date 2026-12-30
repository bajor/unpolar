---
type: Requirements
---
# 2. Product and Business Architecture

**[design choice]** These are product requirements, not claims of implemented
capability. Section 2.0 is the product owner's text.

## 2.0 Product intent and user control

**[design choice, user requirement] We create our own censor, for ourselves;
the application's authors do not impose theirs.** Each person decides what they
consider polarizing or unwanted and what to limit in their own browsing. Their
choices affect their own view, not other people's access to the same content.
Reducing polarization is a personal goal, not a universal editorial rule.

**[user requirement, 2026-12-06]** R1 and then R2 ship before the mid-2027
milestone. R2 delivers the project's own engine **[user requirement, 2026-12-17]**
([ADR-0075](adr/0075-r2-rust-engine.md)). R1 ships
filtering: the user's filters asked on the device, with dim and reveal.
Apple-first systematic, measurement-driven optimization of the project's Rust
engine using the techniques cataloged in
`github.com/bajor/open-source-inference-engines` (developed/screened on
`linux-opt-host`, authoritatively verified and shipped **only on Apple Mac +
iPad**, zero Windows/Android variants in R3, producing benchmark evidence; gated
by `R3-01`, after `REL-R2-01`,
[ADR-0091](adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md),
[ADR-0094](adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md),
[ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md),
[section 38](38-r4-engine-optimization.md), `OPT-01`, `OPT-GUARD-01`,
`DEV-REACH-01`) ships as dedicated **R3**;
desktop Chrome and Firefox (desktop & Android) cross-platform limits research,
native builds inheriting R3's optimized engine for `Windows 11 x64 ×
Chrome/Firefox`, `macOS (Apple Silicon) × Chrome/Firefox`, `Linux x86_64 ×
Chrome/Firefox`, and `Android arm64 × Firefox` (alongside R1–R3 `iOS/iPadOS ×
Safari` and `macOS × Safari`; `Android × Chrome`, `iOS/iPadOS × Firefox`,
`Edge`, `Windows 10`, other browsers, and Flatpak/Snap Linux Chrome excluded,
gated by `R4-01` with non-blocking Android deferral allowed in `R4-01`), and
Windows/Linux Vulkan + Android `arm64` CPU optimization (`R4-05`) ship in
**R4** (after `R3-08`, closing in `R4-08`,
[ADR-0089](adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md),
[ADR-0093](adr/0093-r3-add-firefox-desktop-and-android-companion.md),
[ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md),
[section 37](37-cross-platform-and-browser-limits.md));
model import (BYOM) and Core ML ANE are deferred to
**R5** (gated by `BYOM-01` and `R4-08`, [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md),
[ADR-0089](adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md),
[ADR-0091](adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md);
imported site documents moved to R1 per [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md));
full CUDA engine builds and the project's open model tuning are **R6**; opt-in
local-only user pair collection, user self-export, strictly local off-app AI
pair-to-question labeling (`ATTR-01`), and strictly local off-app personal
fine-tuning guarded by local generalization & teacher verification (`MEAS-04`,
zero external LLM APIs and zero pipeline uploads) are R7
([ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md));
and R8 sketches an optional **one-time paid** (never subscription) automation
of that exact same R7 export + personalized fine-tuning workflow
([ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md));
the core app and all R1–R7 capabilities stay permanently free and open source,
and no release has subscriptions, background developer data collection, iCloud
sync, or in-app training
([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
[ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)); the requirements below that describe deferred features
stay their intent, and
[section 25.4](25-roadmap.md#254-releases-after-bootstrap) schedules each one
([ADR-0055](adr/0055-inference-only.md)).

**[user requirement, 2026-12-28 UTC]** <https://unpolar.app/> is the main
entry point for downloads. Link to the App Store once the app is published
there and add other stores as their listings become available.

**[user requirement, 2026-12-10 UTC]** R1 ends with an authorized **external
TestFlight beta release** and **testing invitations published on the project
website** (`https://unpolar.app/` via static Apple TestFlight
invitation links without signup forms or email collection), rather than public
App Store submission; public App Store publication moves after R1
([ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md)).

**[user requirement, 2026-11-20]** The user writes their own filters. A
filter is a question for the model in the user's words, the answers it may
give, the answers that hide an item and how sure the model must be (a
threshold): for example "Is this Russian propaganda?" with the answers yes,
no and maybe, hiding the post when the probability of yes is above 0.8. The app
starts with no filter and offers example filters only as templates the user
can add and edit. The user can change, replace, switch off or delete any
filter, turn filtering off and reveal covered content. A model's answers are
predictions, not objective annotations or factual verification.

**[user requirement, 2026-11-27, amended 2026-11-29]** Filters belong to the
domains of the sites they run on. The user adds a website by choosing its plugin, the
bundled default the project ships for that site or a site document they
import, and gives it filters. On a page, inference asks only the filter of
that page's domain
([ADR-0039](adr/0039-filters-attach-to-sites.md)). Until 2026-11-29 this
paragraph also let one filter be attached to several sites and gave a site
up to 10 filters; the two requirements below replace that, and
[ADR-0042](adr/0042-site-filters-with-answer-choices.md) and
[ADR-0045](adr/0045-one-filter-per-domain.md) record why.

**[user requirement, 2026-11-29]** Each question has 2 to 5 answer choices,
which the user can edit; the user edits the question and selects which
answers dim an item, one or several. Changing which answers dim, or the
threshold, reuses the probabilities already computed; changing the question
or its answer choices asks the model again. Reordering the answers keeps the
user's selection
([ADR-0042](adr/0042-site-filters-with-answer-choices.md)).

**[user requirement, 2026-12-07]** The sum-and-threshold rule stays, not
the highest-answer rule. The user sets the threshold for each question in
the editor, beside an information button that explains it. Each question
must have at least one answer switched to dim and at least one not to dim;
an invalid question prevents saving the filter, including on the Mac
([ADR-0060](adr/0060-summed-dim-probability-and-threshold-help.md)).

**[user requirement, 2026-11-29, amended 2026-12-05, 2026-12-06 and 2026-12-10]** A
domain has at most one filter: `www.example.com` and `example.com` are one
domain, `example.com`, and it cannot have two filters. A user who wants a new
filter for a domain that has one replaces it. Every site on that domain asks
that filter. On iPhone and iPad a domain's filter holds up to **three**
questions; on the Mac it holds up to **nine** ([ADR-0066](adr/0066-three-ios-nine-macos-questions.md),
amending [ADR-0045](adr/0045-one-filter-per-domain.md)). An information button
in the editor says why on each platform and that each additional question makes
filtering slower (with early exit as soon as one covers the post). Filters never sync through
iCloud: each device keeps the filters written on it, because the Mac and
the iPhone run models that give one filter different probabilities
([ADR-0056](adr/0056-filters-stay-on-their-device.md)).

**[user requirement, 2026-11-27, amended 2026-12-05 and 2026-12-06]** R1
supports only English and Polish: its filters, limits, vocabulary trim and
measurements are made for these two languages, and for no other. A filter's
question and answers are written in English or Polish and limited by their
number of characters; saving a filter
with a character outside the English and Polish set is refused with the
reason. The storage window and the filter limits are decided at Polish input
lengths, the more costly of the two
([section 33.7](33-r1-experiments.md#337-prompt-fit-for-the-storage-window-and-the-filter-limits)),
and the qualifying run measures the latency targets at them
([section 30.5](30-inference-placement.md#305-filters-at-inference)).
Posts in other languages are not blocked, but they are not supported: no R1
limit or measurement is sized for them.
Until 2026-12-05 R1 was built for English, with Polish a nice-to-have;
[ADR-0053](adr/0053-english-and-polish-filters.md) records the change.

**[user requirement, 2026-12-05]** While the user writes a filter, the
editor shows how many characters are left in the question and in each
answer, with a small information icon beside each counter that explains why
the limit exists: on iPhone and iPad the model reads the post and the
question with its answers together, at most 1,024 tokens, so a longer filter
leaves less of the post, and letters outside English and Polish cost several
times more. **[user requirement, 2026-12-07]** The editor also shows the
post-token allowance left by each draft question and its answers in either
Polish or English. The help explains the supported languages and why the same
character count can cost different numbers of tokens. See
[section 30.5](30-inference-placement.md#305-filters-at-inference).

**[user requirement, 2026-12-06, amended 2026-12-07, 2026-12-09 and 2026-12-30]**
Deciding one post takes at most 5 s at p95 on every supported device at R1
defaults, measured per post in a sustained scroll session. The visible posts go
first (up to `maxVisibleItems`); right after them the nearest `lookaheadItems`
posts below the screen (`3` by default, fewer if `windowItems` is smaller), so
a post scrolls into view already dimmed or not; while the engine is idle it
decides further posts below the screen up to `windowItems` (`10` by default;
`0` disables off-screen prefetch). Every post that went through inference is
remembered, dimmed or not (unless cache is set to `0`), so a post seen again
calls no inference. After the timeout (`5 s` default, `1–60 s`), queued work
for that sighting expires. Under the default `lateDecisionAction`
(`keepVisibleCacheOnly`), a result finishing after a visible post's timeout
enters the cache without dimming the post already visible past the timeout;
users may switch to `dimWhenReady` to dim late in-flight completions while the
sighting stays current. Settings places all seven device-local `DecisionSettings`
controls under **Settings → Advanced** with accessible explanations, a
confirmation-gated **Reset to defaults** button, and zero-overhead local
**Tuning Stats** (`Sensitive/inference-stats-g<N>.json`, aggregate operational
counters with zero browsing content, domains, or timestamps)
([section 29.9.1](29-device-performance.md#2991-per-post-wait-deadline-window-and-decision-cache),
[section 29.10](29-device-performance.md#2910-field-data-without-telemetry-and-local-tuning-statistics),
[ADR-0057](adr/0057-five-seconds-per-post.md),
[ADR-0097](adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)).

**[user requirement, 2026-12-21 UTC; amended 2026-12-26 UTC by ADR-0087 and ADR-0088]**
In **R1–R7**, unpolar has zero paid features and zero developer data
collection: no billing, no telemetry, no iCloud sync, and no in-app training.
In R1–R6 the app keeps no browsed content beyond the decision cache. In R6 the
project itself fine-tunes models on openly licensed public datasets with its
public training framework and publishes every release with what is needed to
repeat it; the user downloads a release file, imports it and chooses in the app
which model each device runs
([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
In **R7** ([ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)),
users who explicitly opt in (`OFF` by default) may collect up to `N` local pairs
`(disliked_post, random_previous_ok_post, active_filters_snapshot)` on their
own device — visible and exportable only by the user — with a readiness
indicator at `>= M_min`, a local "Copy AI instructions" prompt in the Data
Collection UI, strictly local off-app AI pair-to-question labeling on pinned
local open-weights models (`ATTR-01`), and strictly local off-app personal
fine-tuning guarded by a local multi-domain generalization & teacher
verification check (`MEAS-04`, zero external LLM APIs and zero pipeline uploads).
In **R8 (sketch)** ([ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md),
gated by `R8-01`), unpolar lifts the blanket paid-feature ban strictly to offer
an optional **one-time paid** (never a subscription) convenience service that
automates exporting the user's R7 local pair bundle and running the **exact
same public R7 personalized fine-tuning pipeline** (`unpolar-post-training`) in
an isolated, egress-restricted (default-deny outbound) ephemeral run using strictly **local self-hosted
open-weights teacher models** for both data labeling (`ATTR-01`) and
fine-tuned model verification (`MEAS-04`) — zero external third-party LLM API
calls — with explicit per-run GDPR Art. 9 transfer consent
and immediate zero-retention purge (`PAID-01`, `EPH-01`). Every core and R1–R7
DIY capability stays permanently free and open source; no release has
subscriptions, background developer collection/telemetry, iCloud sync, or
in-app training.
From R5, after `R4-08` and `BYOM-01` close, any user can
also plug in **any custom dense model** (not only `basal`) on iOS/iPadOS and
macOS provided it passes the device, memory, file-size, context, latency, safety
and decision-contract criteria of
[section 36](36-custom-model-verification-and-import.md) (gated by the hard R5
pre-implementation design blocker
[BYOM-01](r2-delivery/tasks/BYOM-01-custom-model-verification-architecture.md));
[ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)
records that change. Every model the app runs from R5 (BYOM) is dense: a
mixture-of-experts model is refused at import **[user requirement,
2026-12-24]** ([ADR-0082](adr/0082-dense-models-only-no-moe.md)).

### Model choice

1. **Bundled, project or custom model:** stock basal without unpolar
   fine-tuning (`basal-omni-pico` on Mac and `pico-t` on iPhone and iPad, the
   R1 defaults); from R6, a basal model the project tuned on openly licensed
   public datasets and published with its datasheet, model card, run report
   and measurement record (REQ-OPEN-TRAINING); or, from R5 after `BYOM-01`,
   **any compatible dense model** (basal-derived or non-basal) the user obtained
   elsewhere that passes the qualification criteria of
   [section 36](36-custom-model-verification-and-import.md)
   (`REQ-USER-MODELS`). Stock basal is already pretrained; no choice is
   neutral or free of prior assumptions. All are first-class choices, not
   fallback modes. Project-shipped and project-trained models follow
   `REQ-BASAL-MODELS`.
2. **Choice on each device [user requirement, 2026-12-21]:** the user picks
   in the app which of these models each device runs, activates it
   atomically and can roll back (REQ-MODEL-CHOICE, REQ-MODEL-ATOMIC). The app
   downloads no model: a project release reaches it only as a file the user
   downloads and imports through the file picker, AirDrop or the iCloud Drive
   file picker.

### Open model tuning (R6)

**[user requirement, 2026-12-21 UTC]** The project fine-tunes its models in
the open: only on openly licensed public datasets approved in the
[register](14-licensing-strategy.md#commercial-use-register), only with the
public Apache-2.0 framework `github.com/bajor/unpolar-post-training`, and every
release publishes the framework tag, recipe and constants, dataset
revisions and digests, run report, measurement record, datasheet and model
card, so anyone can repeat the run (REQ-OPEN-TRAINING). Nothing a user does
in the app reaches a training run. Pipeline:
[section 8.8](08-ml-architecture.md#88-open-model-tuning-on-public-datasets).

**[user requirement, 2026-11-30, amended 2026-12-21]** The training pipeline
measures every model it trains against the original, the starting model it
was trained from, with objective metrics, and does not release a model that
degraded over the original. A model is released only when the measurement
shows that it did not, so one the pipeline cannot measure well enough is
not released either. Nobody labels anything for the measurement: it uses
held-out items of the public datasets with their published labels and the
published labels of a public test suite
([section 8.9](08-ml-architecture.md#89-measurement-against-the-original),
[ADR-0047](adr/0047-measured-training-and-premium-model-history.md)). The
user still judges a model by using it.

**[user requirement, 2026-11-30, amended 2026-12-21]** The pipeline also
tests whether a newly trained model performs better than the project's
previous release or its best one, on the same items, and reports for each
statistic whether the new model is better, worse or not distinguishable.
The comparison is reported and never blocks a release
([ADR-0048](adr/0048-compare-with-earlier-releases.md)).

### Filters on a page

<a id="collected-data-filters-and-the-single-feedback-action"></a>

**[user requirement, 2026-11-14, amended 2026-11-20, 2026-11-30 and
2026-12-21]** Nobody labels data for unpolar. The user writes the filters
and their thresholds, and nobody else does
([ADR-0033](adr/0033-user-filters-with-gates.md)).

On a page, the active model is asked, about each visible item, the question
of the filter of that page's domain, when it is on. As soon as the
probability of the filter's hiding answers is above its threshold, unpolar
covers the item (dims or blurs it), says which filter covered it, and the
user can reveal it.

Until 2026-12-21 this section also described a minus control, OK samples,
collected data, retention, self-export, personal training and Premium;
[ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md) removed them.

### Sites the user filters

**[user requirement, 2026-11-13]** unpolar filters a website only through a
site plugin written for it, one plugin each. **[user requirement, 2026-12-08 UTC]**
R1 bundles X and Instagram; YouTube and other sites come later
([ADR-0062](adr/0062-r1-bundles-x-and-instagram.md)). The user chooses which sites are
filtered and turns each one on or off separately, in the Safari extension's
popup or in the app; one more switch
turns all filtering off. Turning a site off is as easy as turning it on and
applies to open pages at once from the popup, and from the app as soon as
Safari returns to the foreground **[amended 2026-11-14, accepted by the
owner: the app cannot push to the extension]**. Design: [section 6](06-plugin-architecture.md#choosing-sites).

**[user requirement, 2026-11-25; deferred to R2, 2026-12-06,
[ADR-0055](adr/0055-inference-only.md); moved to R3, 2026-12-24,
[ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md); R5 since
2026-12-26, [ADR-0089](adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md)]** Besides the sites
unpolar ships a plugin for, the user can add a site themselves. unpolar shows a link to where site
filters are published; the user copies the text and pastes it into the app,
which checks that it meets the format and keeps it. The import is named by the
text itself and cannot be renamed, the user switches it on and off like any
other site, and the app never fetches or updates it. Design:
[section 6](06-plugin-architecture.md#the-site-document),
[ADR-0035](adr/0035-imported-site-plugins.md).

**[user requirement, 2026-11-29]** Each supported website resolves to one
effective plugin, and that plugin is on by default: a bundled site, a site an
update adds and a site the user imports successfully. When the user turns a
site off, it stays off, including when a bundled plugin later replaces an
imported one. The agreement, the switch for all filtering and Safari's
permission for the site still have to allow it, and a site that is on with no
active filter dims nothing. Design:
[section 6](06-plugin-architecture.md#choosing-sites),
[ADR-0041](adr/0041-sites-on-by-default.md).

Acceptance criteria for the extension and the app:

- The popup shows the current tab's site first with its switch, then every
  supported site with its switch, its status and what unpolar reads there; the
  app's Settings shows the same list.
- On a site that is off, or while filtering is off, unpolar reads, classifies
  and dims nothing; turning a site off reveals that site's dimmed content on
  open pages at once from the popup, and from the app before the page next
  dims anything after Safari returns to the foreground.
- Defaults follow REQ-SITE-CHOICE, with the fresh-install, denied-permission
  and upgrade cases in
  [section 6](06-plugin-architecture.md#compatibility-and-resilience); when
  Safari denies a site that is on, or a site has no active filter, the
  popup and the app say so.
- A bundled site plugin is reviewed code in the signed extension; an imported
  one is a declarative document the user pastes. The app downloads neither, and
  no imported text is executed as code.
- Let the user paste, validate, preview, switch on or off and remove an
  imported site document, with its name taken from the document and no rename
  (REQ-IMPORTED-SITES).

### Settings on every device

**No sync in any release ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)):**
R1 keeps each device's sites and filters on that device. Filters and settings
stay on their device in R2, R3, R4, R5, and R6 too
([ADR-0056](adr/0056-filters-stay-on-their-device.md)).

**[user requirement, 2026-12-07; extended 2026-12-09; amended 2026-12-11 and
2026-12-21]** Sites, filters, settings and model choices stay on each device.
Nothing syncs in any release, and no release uses iCloud sync
(REQ-CONFIG-SYNC, [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).

### Apple app acceptance criteria

**[2026-12-06]** In R1 only the first criterion and the mandatory agreement
apply; the rest are deferred with the scope they describe
([ADR-0055](adr/0055-inference-only.md)).

- Let the user write, edit, replace, switch on or off and delete one filter
  for each domain, refuse a second one for that domain, edit each filter's
  question and its 2 to 5 answers,
  choose one or several answers that hide an item, try a filter before saving
  it on text they type or paste, which is kept in memory only, and see which
  filter covered an item (REQ-USER-FILTERS).
- Show each available model's provenance and, when its release carries one,
  its measurement record and model card (REQ-MEASURED-RELEASE,
  REQ-OPEN-TRAINING), including how a project release compares with the
  project's earlier releases (REQ-MODEL-COMPARISON); a model without a
  record is shown as not measured.
- Allow the bundled default model without any account or payment.
- Import a project release or a model the user obtained elsewhere (file
  picker, AirDrop or iCloud Drive file picker), validate it and activate it;
  no account, payment or approval from us, and no download by the app.
- Show the Mac model and the iPhone and iPad model separately, each with its
  provenance, and let the user choose and roll back each one
  (REQ-MODEL-CHOICE, REQ-USER-MODELS).
- Show one mandatory agreement before first use and block reading and
  filtering until accepted (31.5).

### Stable requirement references

**[design choice, 2026-11-20; R1 defaults locked by ADR-0055, ADR-0064, ADR-0067]**
`basal-omni-pico` does not fit the iPhone and iPad handler as published ([section 30.3](30-inference-placement.md#303-ios-and-ipados-profile-ios-decision)).
The product owner chose one training: each starting model the project tunes
is trained once, on the Mac model, and the iPhone and iPad model is derived
from it, keeping pico's architecture: the Mac model's weights (stock or with
the project's adapter fused in) with a trimmed vocabulary, or a student
distilled from the Mac model
([section 8.10](08-ml-architecture.md#810-one-training-derived-ios-model),
[ADR-0025](adr/0025-one-training-derived-ios-model.md),
[ADR-0032](adr/0032-basal-runtime-prompts.md)). REQ-MODEL-CHOICE's "stock
basal" therefore means stock pico on Mac and its derived model on iOS. The
Mac stock model is pico unchanged: the app asks it the user's filters at run
time, so no question, adapter or head is baked into it.

This table is the only definition of requirement IDs. Tests carry these IDs as
tags and the TRACE-01 gate ([section 20](20-enforcement.md)) fails when an ID
has no tagged test or a test uses an unknown ID. They do not claim implemented
behavior. Release order is in [section 25.4](25-roadmap.md#254-releases-after-bootstrap),
and the executable R1 portion-to-owner, gate, and task mapping lives in
[r1-delivery-contract.md](r1-delivery/r1-delivery-contract.md) and
[r1-delivery-contract.yaml](specs/r1-delivery-contract.yaml) without redefining
any ID below.

| ID | Required behavior |
|---|---|
| REQ-AGENCY | The user controls and can disable their own filters; the authors impose no universal censor and preset no filter. |
| REQ-MODEL-CHOICE | The bundled stock defaults, the project's openly tuned releases (R6, REQ-OPEN-TRAINING), compliant imported models (R5/R7, REQ-USER-MODELS), and R8 delivered personalized models (REQ-PAID-AUTO-TRAINING) are complete choices; the user chooses in the app, separately on each device, which one runs. Across R1–R7 a release file reaches the app only as a file the user imports, never by a download the app makes; in R8 the app may additionally retrieve a personalized model bundle strictly from an explicitly purchased, per-run-consented one-time automated training run directly into `ModelArtifactSource` ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md), [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)). |
| REQ-PERSONAL-OPTIN | **Withdrawn** ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): Legacy personal adaptation on a user's data. The ID stays defined only so that earlier records resolve, and no test or current document may cite it as a requirement; in R7, opt-in local-only pair collection and strictly local off-app user fine-tuning are governed by `REQ-LOCAL-PAIR-COLLECTION`, `REQ-AI-PAIR-ATTRIBUTION`, and `REQ-GENERALIZATION-GUARD` ([ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)). |
| REQ-MINUS-UNDO | **Withdrawn** ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): Legacy minus and undo controls and OK samples. The ID stays defined only so that earlier records resolve, and no test or current document may cite it as a requirement; in R7, opt-in dislike-icon pairing is governed by `REQ-LOCAL-PAIR-COLLECTION` ([ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)). |
| REQ-PREMIUM-DATA-TRAINING | **Withdrawn** ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): Legacy subscription-era Premium cloud training, provider upload, billing and delivered-model history. The ID stays defined only so that earlier records resolve, and no test or current document may cite it as a requirement; in R8, optional one-time paid automation of the public R7 pipeline is governed by `REQ-PAID-AUTO-TRAINING`, `REQ-PAID-PARITY-OPEN-PIPELINE`, and `REQ-EPHEMERAL-TRAINING-TRANSFER` ([ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)). |
| REQ-COLLECTION-CHOICE | **Withdrawn** ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): Legacy collection choice. The ID stays defined only so that earlier records resolve, and no test or current document may cite it as a requirement; in R7, per-device opt-in local collection is governed by `REQ-LOCAL-PAIR-COLLECTION` ([ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)). |
| REQ-REVEAL-PRECEDENCE | Content stays revealable; stale results cannot override later reveal/disable decisions. |
| REQ-SITE-CHOICE | The user chooses which supported sites unpolar filters. Across bundled defaults (`x`, `instagram`) and user-pasted site documents, each registrable domain holds at most one active site adapter, and every site on the list — including bundled defaults — can be switched on/off or removed uniformly as a primitive; **Restore defaults** restores bundled defaults (after confirming replacement of any colliding imported site for those default domains without removing other imported sites or any saved domain filters). Each active site is turned on or off separately, in the extension popup or the app, and starts on by default: a bundled site on fresh install, a restored default, and a successfully imported site all start on. An explicit choice to turn a site off is kept through updates. Removing a site frees its registrable domain(s) and drops its stored off choice without deleting the domain's filter questions. A site that is on runs only while the agreement is accepted, filtering is on and Safari allows unpolar on that site; a site that is on with no active filter dims nothing. On a site that is off, removed, or while filtering is off, unpolar reads, classifies and dims nothing, and turning off or removing a site reveals its dimmed content on open pages: at once when done in the extension popup, and, when done in the app, before the page next dims anything after Safari returns to the foreground. A bundled site plugin is reviewed code in the signed extension; an imported one is a declarative JSON document the user pastes (REQ-IMPORTED-SITES). The app downloads neither ([section 6](06-plugin-architecture.md#choosing-sites), [ADR-0041](adr/0041-sites-on-by-default.md), [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)). |
| REQ-IMPORTED-SITES | In **R1+** ([ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)), the user can add or replace a site adapter for any domain (including replacing a removed bundled default) by pasting one declarative JSON site document into the app, and in no other way: the app fetches nothing, updates nothing, keeps no index of documents, and no imported text is evaluated, compiled or injected as code; bundled code in the extension interprets it. An accessible **`(i)`** help sheet provides a one-tap local **"Copy AI instructions"** button (`URL-01`, pointing to pinned repository docs so an AI assistant can generate a valid pasteable document), step-by-step paste and Safari-access setup instructions, and the one-adapter-per-domain rule. The app decodes the document strictly, enforces the fields, limits and selector grammar of [section 6](06-plugin-architecture.md#the-site-document), refuses any document whose resolved `RegistrableDomain` is already owned by an active bundled or imported site (naming the colliding site to remove first), shows the name, every pattern, every selector and the digest with the statement that the app checked the document's format and not where it came from, and saves it only after the user confirms. The name comes from the document and the user cannot change it; identity is the document's SHA-256, so changed text is a different site. An imported site starts on (REQ-SITE-CHOICE), needs Safari's access for its own hosts, and is then read and filtered exactly like a bundled one. Removing any site (bundled or imported) reveals what it dimmed and preserves the domain's saved filter questions (inactive until another adapter covers that domain). The project publishes the format guide and fixture example in its sites repository, where the app's pinned link and AI prompt point; publishing one presets no filter, because a document only says which page elements are read ([ADR-0035](adr/0035-imported-site-plugins.md), [ADR-0038](adr/0038-site-plugins-repository.md), [ADR-0086](adr/0086-in-app-ai-authoring-prompts-and-url-freshness.md), [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)). |
| REQ-SYSTEM-LABELING | **Withdrawn** ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): Turning a user's collected rows into training examples and suggested filters. No release delivers it; the ID stays defined only so that earlier records resolve, and no test or current document may cite it as a requirement. |
| REQ-USER-FILTERS | The user writes their own filters for the domains of their sites. A registrable domain, the host's public suffix plus one label (`www.example.com` gives `example.com`), has 0 or 1 filter, on every platform, holding up to **three** questions on iPhone and iPad and up to **nine** on the Mac ([ADR-0066](adr/0066-three-ios-nine-macos-questions.md)), kept on the device that runs it and never synced ([ADR-0056](adr/0056-filters-stay-on-their-device.md)): a second filter for a domain is refused, naming the one it holds, and the user may replace that one after confirming ([section 30.5](30-inference-placement.md#305-filters-at-inference), [ADR-0045](adr/0045-one-filter-per-domain.md)). Each question is written in the user's words with 2 to 5 answer choices the user edits, the answers that hide an item, one or several, and a threshold ([ADR-0042](adr/0042-site-filters-with-answer-choices.md)). Every visible item on a site that is on is asked the questions of its page's domain's filter in order when that filter is on, stopping early as soon as one covers it; an item is covered when, for any question, the probability of its hiding answers is above its threshold, and the app shows which filter and question covered it. The app starts with no filter; the app presets and imposes no filter and offers example filters only as editable templates. A change of the hiding answers or the threshold applies without new inference, a change of the question or of its answer choices is asked again, and reordering the answers keeps the hiding answers ([ADR-0033](adr/0033-user-filters-with-gates.md), [ADR-0042](adr/0042-site-filters-with-answer-choices.md)). |
| REQ-CONFIG-SYNC | Nothing syncs, in any release: no CloudKit container, entitlement, subscription, record type or sync setting, and no agreement mentions iCloud sync. Site switches, imported site documents, filters, decision settings and model choices stay on the device where they were set. Choosing a model file from iCloud Drive in the system file picker is not sync ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)). |
| REQ-LOCAL-INFERENCE | Runtime inference stays on the user's supported device and fails open when unavailable. |
| REQ-DETERMINISTIC-INFERENCE | **Withdrawn** ([ADR-0083](adr/0083-withdraw-deterministic-inference.md)): Bit-identical repeated inference readouts on one device. No release delivers it; the ID stays defined only so that earlier records resolve, and no test or current document may cite it as a requirement. |
| REQ-ENCRYPTED-TRANSIT | **Withdrawn** ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): Legacy encrypted transit of training exports, provider traffic and app-controlled model delivery. The ID stays defined only so that earlier records resolve, and no test or current document may cite it as a requirement; in R8, encrypted ephemeral transfer for an explicit one-time paid training run is governed by `REQ-EPHEMERAL-TRAINING-TRANSFER` ([ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)). |
| REQ-TRANSFER-CONSENT | **Withdrawn** ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): Legacy consent to transfer collected data to an external provider. The ID stays defined only so that earlier records resolve, and no test or current document may cite it as a requirement; in R7, explicit user confirmation for local self-export (and disclosure to keep exported files strictly local, never uploading them to external APIs or remote servers) is governed by `REQ-LOCAL-PAIR-COLLECTION` ([ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)), and in R8, explicit per-run transfer consent for an optional one-time paid training run is governed by `REQ-EPHEMERAL-TRAINING-TRANSFER` ([ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)). |
| REQ-PII-REDACTION | The project's training corpora pass `local-training scrub` before any project run: links, e-mail addresses, phone numbers and postal addresses found by Apple's data detector, handles, and the personal names Apple's name tagger finds are replaced by placeholders; the training repository owns this configuration. In R1–R6 the app stores no captured content to redact; in R7, opted-in local pairs stay strictly on-device and optional scrubbing runs outside the app in `unpolar-post-training`; in R8, paid automated runs pass `local-training scrub` mandatorily before attribution/training (`REQ-PAID-PARITY-OPEN-PIPELINE`, [section 31.3](31-privacy-consent-and-legal-notices.md#313-project-training-corpora), [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), [ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md), [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)). |
| REQ-NO-COLLECTION | The developer receives zero background or automatic user data in any release: no account, analytics, telemetry, crash content, browsed content, or model feedback. In R1–R6 the app keeps no content the user browses beyond the decision cache; in R7 only an explicit user opt-in stores local pairs on that device, visible and exportable solely by the user with zero developer egress (`REQ-LOCAL-PAIR-COLLECTION`, `Data Not Collected` across R1–R7); in R8, only an explicit user-purchased, per-run-consented automated training run transmits the previewed R7 export bundle for isolated ephemeral execution and immediate zero-retention purge (`REQ-EPHEMERAL-TRAINING-TRANSFER`, [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), [ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md), [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)). |
| REQ-SENSITIVE-BY-DEFAULT | The filters the user writes, the site documents and bundled-site removals they save (R1+, [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)) and any opted-in local pairs and filter snapshots they collect (R7+, `REQ-LOCAL-PAIR-COLLECTION`) are handled as data that can reveal their political opinions: they stay on the device where they were made, are excluded from backups, are never summarized for anyone else, and leave app protection only through an explicit user-confirmed R7 self-export or an explicit user-purchased, per-run-consented R8 ephemeral automated training upload (`REQ-EPHEMERAL-TRAINING-TRANSFER`, [section 31.1](31-privacy-consent-and-legal-notices.md#sensitive-by-default), [ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md), [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)). |
| REQ-DATA-VISIBILITY | **Withdrawn** ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): Legacy viewing, counting, retaining and exporting collected rows. The ID stays defined only so that earlier records resolve, and no test or current document may cite it as a requirement; in R7, user-only pair visibility, counting, readiness indication, deletion, and self-export are governed by `REQ-LOCAL-PAIR-COLLECTION` ([ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)). |
| REQ-INFORMED-CONSENT | Before first use the user accepts one mandatory agreement (Terms of Use, Privacy Policy and a plain-language summary) that describes everything the shipped release does, including that the filters they write can reveal their political views and that unpolar performs zero background collection. Missing, outdated or withdrawn acceptance blocks reading and filtering, not local reset. In R1–R7 there is no other agreement; in R8 an optional paid automated training run additionally requires a fresh, explicit per-run GDPR Art. 9 transfer consent before transmitting any export bundle (`REQ-EPHEMERAL-TRAINING-TRANSFER`, [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)). The app shows the license notices and states that model results can be wrong ([section 31.5](31-privacy-consent-and-legal-notices.md#315-notices-and-consent-before-first-use)). |
| REQ-FREE | unpolar is free to download and use permanently and has zero subscriptions in any release and zero paid features in R1–R7. Local filtering, inference, user filters, imported site documents and removable defaults with Restore defaults (R1+, [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)), dim/reveal, own Rust engine (R2), Apple-first catalog-driven engine optimization (R3 per [section 38](38-r4-engine-optimization.md)), Chrome & Firefox cross-platform builds (`Windows 11 x64`, `macOS Apple Silicon`, `Linux x86_64`, and `Android arm64 × Firefox` companion app) and Vulkan/Android optimization (R4 per [section 37](37-cross-platform-and-browser-limits.md)), model choice, compliant custom dense model import (including non-basal models in R5 per [section 36](36-custom-model-verification-and-import.md)), the project's openly tuned models (R6), and the complete R7 DIY workflow (opt-in local pair collection, local self-export, AI instructions, strictly local off-app labeling/fine-tuning/generalization guard, and offline model import; [ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)) never require payment or an account. R8 sketches an optional one-time pay-per-run paid automation of the exact same R7 personalized training workflow without paywalling any free capability (`REQ-PAID-AUTO-TRAINING`, [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md), [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md), [ADR-0089](adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md), [ADR-0091](adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md), [ADR-0093](adr/0093-r3-add-firefox-desktop-and-android-companion.md), [ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)). |
| REQ-MODEL-ATOMIC | Switching or rolling back a model activates a compatible model weights file, tokenizer, calibration file and runtime tuple atomically; a failed activation keeps the previous tuple. |
| REQ-ONE-TRAINING | Each starting model that unpolar's pipeline produces is trained once, on the Mac model. Every iPhone and iPad model that pipeline produces is derived from a trained Mac model and keeps its architecture: the same decoder weights with a trimmed vocabulary, or a student distilled from the Mac model's answers. It records its parent and is never trained on labels itself. |
| REQ-MEASURED-RELEASE | Every model that unpolar's training pipeline trains (a dataset-tuned starting model and the iPhone and iPad model derived from it) is measured before release against its original: the starting model the run trained from, on the same profile. The measurement uses only labels that exist before the run and that nobody assigns for it: items of the public datasets kept out of training and calibration, with their published labels, and the published labels of an approved public test suite that no model is trained on. The pipeline releases a trained model only when the measurement shows, at a fixed confidence and within a fixed margin, that it is no worse than its original; it writes no release for a model that fails that test or that it could not measure, says which statistic failed, and has no override. Each released model carries its measurement record, which the app shows; importing a model never requires one (REQ-USER-MODELS), and a model's answers remain predictions ([section 8.9](08-ml-architecture.md#89-measurement-against-the-original), [ADR-0047](adr/0047-measured-training-and-premium-model-history.md)). |
| REQ-MODEL-COMPARISON | A training run that is given the project's earlier releases of the same profile measures each of them that qualifies (section 8.9) and the new model on the same test items and the same public test suite, and reports for each gated statistic whether the new model is better, worse or not distinguishable at a fixed confidence. A release that does not qualify, or cannot be measured, is reported as not compared and never stops the run. It names the previous release and the earlier release that measured best. The comparison is written into the measurement record and the run report, which the app shows. It never decides whether a model is released (REQ-MEASURED-RELEASE), imported (REQ-USER-MODELS) or activated (REQ-MODEL-CHOICE) ([section 8.9](08-ml-architecture.md#89-measurement-against-the-original), [ADR-0048](adr/0048-compare-with-earlier-releases.md)). |
| REQ-COMMERCIAL-USE | Every model, dataset and corpus that the app ships, or that the project's training or derivation runs read, is usable commercially as published, with nobody's approval, and is approved in the license register ([section 14](14-licensing-strategy.md#commercial-use-register)). Anything that would need a legal opinion, a third party's statement or a conditional statutory exception is excluded. |
| REQ-EFFICIENCY | unpolar does not noticeably drain the battery or slow browsing: per-item latency for the active filters stays within the owner's 5 s at p95 on every required device at R1 defaults, and memory, energy and Safari responsiveness within measured per-device budgets ([section 29](29-device-performance.md)); a post undecided when the user's timeout runs out stays visible unless `lateDecisionAction == dimWhenReady`, visible posts are asked first (up to `maxVisibleItems`), followed by `lookaheadItems` and idle off-screen prefetch up to `windowItems` (`0` disables prefetch), uncached decodes obey `classificationCapPerMinute`, every post that went through inference is cached (unless cache size is `0`), dimmed or not, and Settings → **Advanced** exposes all seven bounded device-local `DecisionSettings` with confirmation-gated **Reset to defaults** and zero-overhead local **Tuning Stats** ([section 29.9.1](29-device-performance.md#2991-per-post-wait-deadline-window-and-decision-cache), [section 29.10](29-device-performance.md#2910-field-data-without-telemetry-and-local-tuning-statistics), [ADR-0057](adr/0057-five-seconds-per-post.md), [ADR-0097](adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)). |
| REQ-RUNTIME-PROMPTS | No model carries a baked task: every request is built at run time from the active filters via an admitted declarative decision contract (`basal-format-2` for R1–R5 project defaults and `basal`-format models; `declarative-v2` or any `BYOM-01`-approved declarative adapter from R5+, [ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)), with the item text as the state and one filter's question and answer options, and the answer is read from the option codes. The item text is bounded only by the capture window, never shortened for speed, and every model that can be activated holds the longest allowed filter's prompt with a state at that window, so no filter is ever cut to fit. When the device is slow, unpolar delays, pauses or leaves items visible; it never skips a filter or shortens a question ([section 30.5](30-inference-placement.md#305-filters-at-inference)). |
| REQ-BASAL-MODELS | Scoped to **R1–R4** and **R5 project bundled defaults** (plus optional compatibility when a user-chosen starting model uses `basal` format, [ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)): for R1, unpolar ships, runs, and derives basal models (`basal-omni-pico` and `pico-t`, and models derived from a registered basal base with the same architecture, tokenizer family and prompt format). On the device the R1 app runs basal's prompt-format-2 contract in its own Swift runtime, verified against the basal engine ([ADR-0032](adr/0032-basal-runtime-prompts.md)). From **R2** onward, `unpolar-inference` removes `BasalRuntime` and keeps zero runtime/engine coupling to `basal` (`basal-omni-pico`/`pico-t` remain initial bundled defaults through R5); from **R5**, user-imported models may use any compliant dense model (`REQ-USER-MODELS`, [section 36](36-custom-model-verification-and-import.md), [ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md), [ADR-0082](adr/0082-dense-models-only-no-moe.md)); and from **R6**, project-shipped bundled defaults and releases (`github.com/bajor/unpolar-post-training`) also open to any `LIC-01`-approved dense starting model trained with a pinned open-source (`LIC-01`-approved permissive OSI) LoRA/GGUF/calibration toolchain and measured through `unpolar-inference`'s `decisions` CLI rather than requiring `basal` CLI tools ([ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)). |
| REQ-DEVICE-FLOOR | Apple distribution offers unpolar (via TestFlight in R1 and App Store post-R1, [ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md)) only on Apple silicon Macs and on iPhones and iPads at Apple's gaming performance tier (iPhone 15 Pro class and later, M1 and later iPads), with deployment target 26.0. The restriction is made only through distribution settings: the app never checks the device or shows a not-supported message after install. Caps and budgets are measured on the required floor devices (`floor-mobile` — `iPad Air M3` or `iPhone Air`, [ADR-0065](adr/0065-single-mobile-floor-device.md) — plus `floor-mac`, `MacBook Air M4`). |
| REQ-OPEN-SOURCE | All first-party unpolar repositories (`unpolar`, `unpolar-architecture`, `unpolar-inference`, `unpolar-sites`, `unpolar-post-training`, and in R8 the external automation service `unpolar-premium`) are public and open source under Apache-2.0; there is no closed repository. The app built from `github.com/bajor/unpolar` and its pinned public dependencies is complete without the training repository and without `unpolar-premium`, which runs strictly as an external operational service executing the public Apache-2.0 `unpolar-post-training` pipeline and is never a build dependency of `unpolar` (`OSS-01`, [ADR-0036](adr/0036-separate-training-repository.md), [ADR-0037](adr/0037-inference-repository.md), [ADR-0038](adr/0038-site-plugins-repository.md), [ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md), [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)). |
| REQ-PREMIUM-SAME-TOOLS | **Withdrawn** ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): Legacy Premium training with the public framework. The ID stays defined only so that earlier records resolve, and no test or current document may cite it as a requirement; in R8, exact parity between paid automation and the public R7 pipeline is governed by `REQ-PAID-PARITY-OPEN-PIPELINE` ([ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)). |
| REQ-OPEN-TRAINING | From R6, the project trains models only on openly licensed public datasets approved in the [register](14-licensing-strategy.md#commercial-use-register), only with the public framework `github.com/bajor/unpolar-post-training` at a published tag, and never on a user's data. Every release it publishes carries the framework tag, the recipe and constants, the dataset revisions and digests, the run report, the measurement record, a datasheet and a model card, so anyone can repeat the run; a release missing one of them is not published ([section 8.8](08-ml-architecture.md#88-open-model-tuning-on-public-datasets), [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)). |
| REQ-PREMIUM-MODEL-HISTORY | **Withdrawn** ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): The history of models Premium delivered to a user. No release delivers it; the ID stays defined only so that earlier records resolve, and no test or current document may cite it as a requirement. |
| REQ-USER-MODELS | In R5 (after the hard R5 design blocker `BYOM-01` closes, [ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md), [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)), any user can import **any custom dense model** (basal-derived or non-basal) they trained or obtained outside unpolar, without payment, an account or approval from us. Each platform's model choice is independent (Mac, iPhone/iPad, and R4-shipped desktop/Android profiles). Each import passes the multi-layer qualification and admission contract published by `unpolar-inference` and specified in [section 36](36-custom-model-verification-and-import.md): file caps (`<= 572 MiB` iOS / `<= 858 MiB` macOS, and profile caps on R4 platforms), hard handler peak memory (`<= 124 MiB` iOS / `<= 730 MiB` macOS, [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)), read-only `mmap` with no `mlock`/repacking, zero executable code (App Review 2.5.2), context and `PromptFitPort` compliance, vocabulary-size and offline vocabulary-trimming invariants across iOS and other admitted platforms ([section 36.2.1](36-custom-model-verification-and-import.md#3621-vocabulary-size-constraints-and-vocabulary-trimming-ios-and-other-platforms)), declarative decision-contract conformance, numerical validity, latency and crash-safe on-device probing, manifest integrity, explicit provenance disclosure, and a dense architecture: a mixture-of-experts (MoE) model is refused ([ADR-0082](adr/0082-dense-models-only-no-moe.md)). No producer, fork or report widens admission. Project-signed releases retain Ed25519 signature verification (`MODEL-06`); user-imported external models require explicit user confirmation and carry an explicit provenance badge ([section 30](30-inference-placement.md), [section 36](36-custom-model-verification-and-import.md)). |
| REQ-LOCAL-PAIR-COLLECTION | In **R7** ([ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)), an explicit per-device opt-in (`OFF` by default, never synced) enables a small subtle dislike icon (with undo) on posts on active supported sites. Marking a disliked post stores one bounded local pair `(disliked_post, random_previous_ok_post, active_filters_snapshot)` — taking one randomly selected earlier post from the same page holding a final `show` (non-dimmed, never dimmed/revealed, unmarked) decision at draw time (refusing with a brief notice if none exists yet) plus an immutable snapshot of all active filters at capture time — in App Group `Sensitive/` (`NSFileProtectionComplete`, backup-excluded) up to hard cap `N`. Only the user can view the collected pair count, inspect or delete pairs, see the fine-tuning readiness indicator light up at `>= M_min`, self-export their pairs after preview and explicit confirmation (warning that exported files leave app protection and should stay strictly local on the user's machine, never uploaded to external APIs or remote servers), or copy local AI instructions (`URL-01`). The developer receives zero data (`REQ-NO-COLLECTION`). |
| REQ-AI-PAIR-ATTRIBUTION | In **R7** ([ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)), `github.com/bajor/unpolar-post-training` (strictly outside the app, `REL-01`) provides an auditable, strictly offline AI pair-to-question labeling pipeline (`ATTR-01`) running exclusively on pre-staged, SHA-256-verified weights of the pinned local open-weights `labeling_teacher` model (`LIC-01` approved with output-use permission, recording `attribution_model_digest`, with zero external LLM APIs, zero cloud backend flags, and zero outbound network calls during user-data processing — enforced by blocked-socket tests and LLM-SDK import/lockfile denylists) that maps each exported `(disliked_post, random_previous_ok_post, active_filters_snapshot)` pair strictly to the matching filter question(s) available at capture time in its snapshot, outputs structured per-question training pairs with confidence and rationale, and explicitly quarantines ambiguous or conflicting pairs rather than guessing silently. |
| REQ-GENERALIZATION-GUARD | In **R7** ([ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)), strictly local off-app personal fine-tuning on attributed user pairs in `github.com/bajor/unpolar-post-training` (running offline on the user's own machine with zero pipeline uploads to RunPod or external APIs; R8 is the sole optional, per-run GDPR Art. 9 consented upload exception under `REQ-EPHEMERAL-TRAINING-TRANSFER`) — including export-tailored offline vocabulary trimming from the training split only (post-`scrub` when run, with EN+PL-preserving base-model generalization backfill and post-trim per-profile temperature calibration refit on the non-eval calibration split) whenever the user targets `ios-decision` or another platform needing a trimmed vocabulary ([section 36.2.2](36-custom-model-verification-and-import.md#3622-export-tailored-vocabulary-trimming-in-r7r8-personal-fine-tuning)) — measures every emitted fine-tuned dense candidate (primary and every trimmed target profile) strictly offline against its `R7-01`-locked profile starting baseline on both held-out attributed user pairs and a multi-domain, unseen-question EN+PL generalization and retention suite (separation AUROC, balanced decision accuracy, ECE/Brier calibration via paired bootstrap, per-profile `metric_verdict`) **and** verifies each candidate strictly offline (zero external LLM API or cloud option, enforced by blocked-socket tests and LLM-SDK denylists) using a distinct-family pinned open-weights `verification_teacher` model (per-profile `teacher_verdict`, following `R7-01`'s post-ADR-0083 protocol), emits a Generalization & Local-Teacher Verification Report with per-profile verdicts, fail-closed all-profile aggregate verdict, `withholding_reasons[]`, and deterministic `withholding_code` precedence, and refuses to package a run unless every emitted profile achieves both `metric_verdict == noWorse` and `teacher_verdict == pass` (`MEAS-04`). |
| REQ-PAID-AUTO-TRAINING | In **R8 (sketch)** ([ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md), gated by `R8-01`), unpolar offers an optional **one-time pay-per-run** paid service (never a subscription, zero paywalling of core or R1–R7 features) that automates exporting the user's R7 local pair bundle (`r6-local-export.schema.json`) and running personalized dense model fine-tuning on that data, delivering the qualified model bundle and Generalization & Local-Teacher Verification Report back into `ModelArtifactSource` (`BYOM-04` / `077`) alongside the first-class free DIY R7 controls (`PAID-01`). |
| REQ-PAID-PARITY-OPEN-PIPELINE | In **R8 (sketch)** ([ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)), every paid automated personalized-training run executes the exact same published offline, zero-external-LLM-API Apache-2.0 `github.com/bajor/unpolar-post-training` R7 pipeline (zero cloud attribution backend or external LLM API code anywhere in the pipeline, using the same shared release-manifest teacher pins as on-machine R7 DIY, and recording both teacher digests in the report: mandatory `local-training scrub`, `ATTR-01` data labeling/attribution on the pinned `LIC-01` `labeling_teacher`, dense-only primary fine-tuning + calibration + post-`scrub` training-split-only export-tailored vocabulary trimming and post-trim per-profile temperature calibration refit for `ios-decision` and any other requested trimmed target profile per [section 36.2.2](36-custom-model-verification-and-import.md#3622-export-tailored-vocabulary-trimming-in-r7r8-personal-fine-tuning) / `ADR-0082` / `REQ-ONE-TRAINING`, `measure-generalization` `MEAS-04` per-profile metric + offline distinct-family `verification_teacher` check with fail-closed all-profile aggregation, and `decisions qualify` `TOOL-01`) inside R8's network-isolated ephemeral worker — zero proprietary training fork, zero external third-party LLM API calls, and zero bypass of `MEAS-04` or `MODEL-03` (`PAID-01`). |
| REQ-EPHEMERAL-TRAINING-TRANSFER | In **R8 (sketch)** ([ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)), as the sole optional user-consented exception to R7's on-machine no-upload boundary, user data leaves the device for the paid automation service strictly after an exact preview and fresh per-run GDPR Art. 9 transfer consent, travels over TLS 1.3 with SHA-256 digest verification, executes in an isolated single-user ephemeral worker enforcing a default-deny outbound network policy (allowlisting strictly the internal orchestrator callback and any authenticated per-job inter-stage channel — zero public internet access and zero third-party LLM API calls) using strictly self-hosted open-weights teacher models for data labeling and fine-tuned model verification (never mixed with other users' data or R6 project corpora), and enforces bounded-ephemeral deletion: uploaded pairs, filter snapshots, attributed intermediates, intermediate vocabulary-selection/frequency tables, and temporary weights have zero post-run retention (purged immediately on completion, failure, or GDPR Art. 7(3) mid-run cancellation), and the delivered bundle is purged immediately upon verified download or short bounded TTL expiry (`EPH-01`). |
| REQ-CROSS-PLATFORM-LIMITS | In **R4** ([ADR-0089](adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md), [ADR-0093](adr/0093-r3-add-firefox-desktop-and-android-companion.md), [ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md), [section 37](37-cross-platform-and-browser-limits.md), gated by `R4-01`), every non-(Apple+Safari) OS × browser combination targeted for release (`Windows 11 x64 × Chrome/Firefox`, `macOS Apple Silicon × Chrome/Firefox`, `Linux x86_64 × Chrome/Firefox` with native `.deb`/`.rpm` Chrome and `R4-01`-measured Snap/Flatpak Firefox portal behavior, and `Android arm64 × Firefox` via companion app + authenticated `127.0.0.1` loopback HTTP) has empirically measured OS, MV3 extension overhead, Native Messaging IPC (`<= 1,000,000` bytes conservative cap against Chrome/Firefox `1 MB` host-to-extension limit) or Android background-only `fetch` loopback overhead, AMO `data_collection_permissions` disposition, memory, latency (`<= 5 s` p95 at EN+PL `1,200`-char ceiling — currently `[assumption]` on Windows/Linux/Android, measured specifically on owned **no-dGPU floor laptops** across `backend-ggml-cpu`/`backend-ggml-vulkan` and owner-owned **`floor-android`** on `arm64` CPU, with the `R4-05` Vulkan/Android optimization pass whenever budget is approached or exceeded), thermal, and distribution limits recorded in `device_pool` before release sign-off (`PLAT-01`, `PERF-13`, `DEV-REACH-01`); `Android × Chrome`, `iOS/iPadOS × Firefox`, EOL Windows 10, Edge, other browsers, and Flatpak/Snap Linux Chrome are explicitly excluded, and an owner-approved Android deferral in `R4-01` removes `"R4-06"` from `R4-05.depends_on`, `"R4-07"` from `R4-08.depends_on`, and `floor-android` from their `required_devices` so it never blocks desktop R4 closure (`R4-08`). |
| REQ-PLATFORM-FLOOR | In **R4** ([ADR-0089](adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md), [ADR-0093](adr/0093-r3-add-firefox-desktop-and-android-companion.md), [ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md), [section 37](37-cross-platform-and-browser-limits.md)), non-Apple hosts enforce explicit hardware floors and native packaging/signing rules so local inference operates reliably within the 5 s p95 and memory budgets without OOM crashes or unsigned-binary SmartScreen blocks: Windows 11 (`x64`, `backend-ggml-cpu` or `backend-ggml-vulkan`) ships an Authenticode-signed installer (`signtool verify /pa`, writing/cleaning both Chrome and Mozilla Native Messaging registry keys) and signed `unpolar-host.exe` (`[assumption]` SmartScreen reputation is additionally verified on `floor-windows`) enforcing its `R4-01`-locked floor with clean EN/PL startup refusal before mapping weights; Linux (`x86_64`, `backend-ggml-cpu` or `backend-ggml-vulkan`) ships native system `.deb` and `.rpm` packages (installing `/etc/opt/chrome/native-messaging-hosts/` and `/usr/lib{,64}/mozilla/native-messaging-hosts/`, excluding Flatpak/Snap Chrome while resolving Snap/Flatpak Firefox empirically in `R4-01`) enforcing its `R4-01`-locked floor with clean startup refusal; the macOS non-sandboxed Developer ID helper (`unpolar-host`, registering both Chrome and Firefox manifests) enforces Apple silicon via an `arm64`-only build; and the Android companion app (`arm64-v8a`, `backend-ggml-cpu`, `16 KiB` page-aligned ELF & `Alignment::Page16K` arena, `docs/32`-compliant zero-runtime-download model delivery) enforces its `R4-01`-locked Android API/RAM/ISA floor cleanly (`PLAT-01`). Apple's store-only `REQ-DEVICE-FLOOR` remains unchanged. |
| REQ-MULTI-BROWSER-EXTENSION | In **R4** ([ADR-0089](adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md), [ADR-0093](adr/0093-r3-add-firefox-desktop-and-android-companion.md), [ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md), [section 37](37-cross-platform-and-browser-limits.md)), the desktop Google Chrome MV3 (`service_worker`, CWS), desktop Firefox MV3 (`background.scripts`, fixed `gecko.id`, AMO), and Firefox for Android MV3 (`gecko_android`, background-only `fetch` over paired mutually-authenticated `127.0.0.1` loopback HTTP, AMO) extensions reuse one pure filtering core and `@unpolar/sites` plugins (`x`, `instagram`, plus the R1 `site-document-engine` for user-pasted declarative site documents; website required host permissions strictly scoped to bundled `@unpolar/sites` with zero `<all_urls>` in required permissions, inheriting R1's `"optional_host_permissions": ["https://*/*"]` for imported site documents per [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md), while Firefox for Android uses `R4-01`'s choice of exact paired-origin CORS or narrow `http://127.0.0.1/*` loopback access), handle Firefox's ungranted/revoked MV3 `host_permissions` cleanly (fail-open + request flow), resolve AMO `data_collection_permissions` explicitly in `R4-01` (never defaulting blindly to `"none"`), profile and minimize extension + IPC hot-path overhead alongside engine inference, and preserve every core invariant (`REQ-REVEAL-PRECEDENCE`, `REQ-SITE-CHOICE`, `REQ-USER-FILTERS`, `REQ-LOCAL-INFERENCE` fail-open, `REQ-INFORMED-CONSENT`, `REQ-NO-COLLECTION`, `REQ-CONFIG-SYNC`) across host/service disconnect, crash, reboot, battery saver, worker/event-page teardown, and transport boundaries (`PLAT-01`). |
| REQ-ENGINE-OPT-CATALOG | In **R3** (Apple-first Mac + iPad with Linux screening, gated by `R3-01`) and **R4** (`R4-05` Windows/Linux Vulkan & Android `arm64` CPU pass) ([ADR-0091](adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md), [ADR-0093](adr/0093-r3-add-firefox-desktop-and-android-companion.md), [ADR-0094](adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md), [ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md), [section 38](38-r4-engine-optimization.md)), the project systematically optimizes `github.com/bajor/unpolar-inference` using techniques cataloged in `github.com/bajor/open-source-inference-engines` (`iOS/iPadOS` ARM64 CPU + `macOS` Metal/CPU in R3 with zero Windows/Android variants tested; `Windows 11 x64` Vulkan, `Linux x86_64` Vulkan, and `Android arm64` CPU when admitted by `R4-01` in R4 `R4-05`; `Hexagon`, `OpenCL`, and `WebGPU` excluded); every adopted optimization cites its pinned catalog entry and commit SHAs, passes `DEV-REACH-01`, states a pre-run prediction for M1, M2, and M3 (plus M5 where energy/thermal is targeted), demonstrates a qualifying improvement in M1, M2, or M5 beyond noise threshold without regressing any active `(configuration × language)` row in `PERF-13`, preserves `MODEL-05` (`M3 <= 0.01` drift), `TCB-01`, `MOD-01`, `BUILD-01`, and `FORM-02`, and every rejected technique keeps its dated measurement record published on `unpolar-performance` (`OPT-01`). |

## 2.1 Free core product and optional R8 one-time automation

<a id="21-one-free-product"></a>
<a id="21-the-two-operating-modes"></a>

**[user requirement, 2026-12-21 UTC; amended 2026-12-24 UTC by ADR-0083 and ADR-0084, 2026-12-26 UTC by ADR-0087, ADR-0088, and ADR-0089, 2026-12-27 UTC by ADR-0091/ADR-0093/ADR-0094, and 2026-12-28 UTC by ADR-0095]**
The core unpolar app is free and Apache-2.0, built from
`github.com/bajor/unpolar` and its pinned public open-source dependencies. R1
filters on the device with the user's own filters. R2 ships the project's own
Rust engine (replacing llama.cpp before the mid-2027 milestone; deterministic
inference is withdrawn by [ADR-0083](adr/0083-withdraw-deterministic-inference.md)).
R3 dedicates an entire Apple-first release to systematic, measurement-driven
optimization of `github.com/bajor/unpolar-inference` (developed/screened on
`linux-opt-host`, authoritatively verified and shipped on Apple Mac + iPad
only, zero Windows/Android variants in R3) using techniques cataloged in
`github.com/bajor/open-source-inference-engines`
([ADR-0091](adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md),
[ADR-0094](adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md),
[ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md),
[section 38](38-r4-engine-optimization.md), `OPT-01`).
R4 inherits R3's optimized engine to research limits, build native versions for
desktop Google Chrome (`Windows 11 x64`, `macOS Apple Silicon`, `Linux
x86_64`) and Firefox on every platform where Firefox supports extensions
(`Windows 11 x64`, `macOS Apple Silicon`, `Linux x86_64`, and `Android arm64`
via companion app + authenticated `127.0.0.1` loopback; alongside R1–R3
`iOS/iPadOS × Safari` and `macOS × Safari`; `Android × Chrome`, `iOS/iPadOS ×
Firefox`, `Edge`, `Windows 10`, and Flatpak/Snap Linux Chrome excluded), and
execute the Windows/Linux Vulkan + Android `arm64` CPU optimization pass
(`R4-05`,
[ADR-0089](adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md),
[ADR-0093](adr/0093-r3-add-firefox-desktop-and-android-companion.md),
[ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md),
[section 37](37-cross-platform-and-browser-limits.md)).
R5 adds compliant custom dense model import (BYOM), Core ML ANE, and imported
site documents. R6 adds full CUDA builds and the models the project tunes in
the open on public datasets, published as release files the user can import. R7
adds explicit opt-in local-only user pair collection (visible and exportable
only by the user), strictly local off-app AI pair-to-question labeling on
pinned local open-weights models (`ATTR-01`), and strictly local off-app
personal fine-tuning guarded against generalization degradation with local
teacher verification (`MEAS-04`, zero external LLM APIs and zero pipeline uploads)
([ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)).
**R8 (sketch, gated by `R8-01`)** lifts ADR-0081's blanket ban on paid
features strictly to offer an optional **one-time paid** (never a subscription)
convenience automation of the exact same R7 export + personalized model
training pipeline ([ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)).
All core and R1–R7 DIY capabilities remain permanently free without payment or
an account; no release has subscriptions, background developer data
collection/telemetry, iCloud sync, or in-app training
([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
[ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)).

## 2.2 How models reach the app

<a id="22-the-boundary-that-lets-both-modes-share-one-app"></a>

**[design choice, amended by ADR-0081, ADR-0087 and ADR-0088]** The app reads
models from four sources through one admission boundary (`ModelArtifactSource`,
running the same local security, dense-only, and qualification checks on each,
[section 36](36-custom-model-verification-and-import.md),
[section 32.4](32-secure-training-model-delivery.md#324-signed-release-and-trust)):
the bundled defaults (R1/R2), a project release file the user imported (R6), an
external or R7 user-trained dense model the user imported (R5/R7), and (in R8)
a personalized dense model bundle returned by an explicitly purchased,
per-run-consented one-time automated training run (`PAID-01`, `EPH-01`). R1–R7
make zero network requests for a model.

```text
Legend: --> a file or model moves; [ ] contract; { } where it runs.

{project, R6} public datasets --> unpolar-post-training --> signed release
                                                                |
                                   public Hugging Face + website (track D)
                                                                |
                                                the user downloads the file
                                                                |
{device} file picker / AirDrop / R8 paid run --> [ModelArtifactSource + checks]
                                                                |
                                      inference <-- model choice on this device
```

## 2.3 What ships in which release

<a id="24-premium-orchestration-future-context-only"></a>

Release order is owned by
[section 25.4](25-roadmap.md#254-releases-after-bootstrap); this table only
names the product elements.

| Element | Release |
|---|---|
| Local inference, user filters, dim/reveal, removable bundled site defaults with Restore defaults, user-pasted imported site documents with `(i)` AI instructions (`ADR-0098`), and `basal` defaults | R1 |
| Project's own modular Rust engine (`ENG-01`..`ENG-06`, `ENG-02a`, `FV-01`..`FV-03`, `PERF-13`, `OPT-GUARD-R2-01`, `RULESET-R2-01`, `DEV-REACH-R2-01`; unblocked from `BYOM-01`, removing llama.cpp) | R2 (before the mid-2027 milestone) |
| Apple-first systematic, catalog-driven optimization of `github.com/bajor/unpolar-inference` based on `github.com/bajor/open-source-inference-engines` (developed/screened on `linux-opt-host`, authoritatively verified and shipped **only on Apple Mac `floor-mac` + iPad `floor-mobile`**, zero Windows/Android variants in R3, `R3-00a`..`R3-08`, `REQ-ENGINE-OPT-CATALOG`, `OPT-01`, `OPT-GUARD-01`, `DEV-REACH-01`, [ADR-0091](adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md), [ADR-0094](adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md), [ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md), [section 38](38-r4-engine-optimization.md)) | R3 (after R2; performance report) |
| Desktop Chrome and Firefox (desktop & Android) cross-platform limits research (`R4-01`), native builds inheriting R3's optimized engine for `Windows 11 x64 × Chrome/Firefox`, `macOS (Apple Silicon) × Chrome/Firefox`, `Linux x86_64 × Chrome/Firefox`, and `Android arm64 × Firefox` companion app (alongside R1–R3 `iOS/iPadOS × Safari` and `macOS × Safari`; `Android × Chrome`, `iOS/iPadOS × Firefox`, `Edge`, `Windows 10`, and Flatpak/Snap Linux Chrome excluded; non-blocking Android deferral allowed in `R4-01`), and Windows/Linux Vulkan + Android `arm64` CPU optimization pass (`R4-05`, `R4-01`..`R4-08`, `REQ-CROSS-PLATFORM-LIMITS`, `REQ-PLATFORM-FLOOR`, `REQ-MULTI-BROWSER-EXTENSION`, `PLAT-01`, [ADR-0089](adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md), [ADR-0093](adr/0093-r3-add-firefox-desktop-and-android-companion.md), [ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md), [section 37](37-cross-platform-and-browser-limits.md)) | R4 (after R3) |
| Custom dense model verification and import (any compliant basal or non-basal dense model, after `BYOM-01` and `R4-08`), model choice and rollback, and Core ML ANE (`ANE-01`) | R5 (after R4) |
| Full `windows-cuda`/`linux-cuda` engine builds (`ENG-R6-01`) and models the project tunes on openly licensed public datasets with the public framework, published with their run report, measurement record, datasheet and model card, and imported by the user (REQ-OPEN-TRAINING) | R6 |
| Opt-in (`OFF` by default) local-only user pair collection (`(disliked_post, random_previous_ok_post, active_filters_snapshot)` up to cap `N`, Data Collection UI with readiness indicator at `>= M_min`, user-only self-export, and local "Copy AI instructions" button under `URL-01`), strictly local off-app AI pair-to-question labeling (`ATTR-01`, pinned local `labeling_teacher`), and strictly local off-app personal fine-tuning guarded by multi-domain generalization & local `verification_teacher` checks (`MEAS-04`, zero external LLM APIs and zero pipeline uploads) (`REQ-LOCAL-PAIR-COLLECTION`, `REQ-AI-PAIR-ATTRIBUTION`, `REQ-GENERALIZATION-GUARD`, [ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)) | R7 |
| Optional **one-time paid** (never subscription) automation of the exact same R7 export + personalized dense model training pipeline (`unpolar-post-training`) using strictly **local self-hosted open-weights teacher models** for data labeling (`ATTR-01`) and fine-tuned model verification (`MEAS-04`) inside an egress-restricted (default-deny outbound) ephemeral worker (zero third-party LLM API calls), with explicit per-run GDPR Art. 9 transfer consent, TLS 1.3 encrypted transit, and automatic zero-retention purge (`REQ-PAID-AUTO-TRAINING`, `REQ-PAID-PARITY-OPEN-PIPELINE`, `REQ-EPHEMERAL-TRAINING-TRANSFER`, `PAID-01`, `EPH-01`, gated by `R8-01`, [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)) | R8 (sketch) |
| Subscriptions (recurring paywalls), paywalled core or R1–R7 features, background developer telemetry/data collection, iCloud/CloudKit sync, in-app training runtime, suggested filters | None ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), [ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md), [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)) |

The training framework is never bundled inside the Apple app (`REL-01`).
