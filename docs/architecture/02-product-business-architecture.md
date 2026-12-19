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

**[user requirement, 2026-12-06]** Until the owner's talk at Data Science
Summit AI Edition in June 2027, unpolar ships R1 and then R2, and the talk
shows the project's own engine **[user requirement, 2026-12-17]**
([ADR-0075](adr/0075-r2-before-the-talk-and-one-rust-engine.md)). R1 ships
filtering: the user's filters asked on the device, with dim and reveal.
Collection, export and training, model import and imported site documents
are deferred to R2, which ships after R1 and before the talk; Premium is
deferred to R3 or later; and R1 has no iCloud
sync ([ADR-0063](adr/0063-icloud-syncs-only-collected-data.md)); the
requirements below that describe them stay the deferred intent, and
[section 25.4](25-roadmap.md#254-releases-after-bootstrap) schedules each one
([ADR-0055](adr/0055-inference-only-until-dss-2027.md)).

**[user requirement, 2026-12-10 UTC]** R1 ends with an authorized **external
TestFlight beta release** and **testing invitations published on the project
website** (`https://bajor.github.io/unpolar-website/` via static Apple TestFlight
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

**[user requirement, 2026-12-06, amended 2026-12-07 and 2026-12-09]**
Deciding one post takes at most 5 s at p95 on every supported device,
measured per post in a sustained scroll session. The visible posts go
first; right after them the three posts just below the screen (fewer if the
window is smaller), so a post scrolls into view already dimmed or not;
while the engine is idle it decides further posts below the screen, up to
the configurable window, 10 by default and at most.
Every post that went through inference is remembered, dimmed or not, so a
post seen again calls no inference. After the timeout, queued work for
that sighting expires. A result that finishes after a visible post's timeout
enters the cache for scroll-back or re-entry, and does not dim the post already
visible past the timeout. Settings shows the timeout, window
and cache size with the reason and cost of each limit
([section 29.9.1](29-device-performance.md#2991-per-post-wait-deadline-window-and-decision-cache),
[ADR-0057](adr/0057-five-seconds-per-post.md)).

**[user requirement, 2026-12-06 UTC; amended 2026-12-11 UTC by ADR-0071 and
2026-12-17 UTC by ADR-0075]**
In R2 (after R1 and before the June 2027 talk), explicit opt-in data collection (minus/undo
controls, OK samples, on-device PII redaction, local storage, viewing/removal,
retention, optional private-iCloud capture sync of collected records only) and
previewed **local self-export** are **free for everyone** in the open-source
app (`github.com/bajor/unpolar`, Apache-2.0). **All Premium features**
(managed cloud personal training, consented upload to the Premium service,
managed fine-tuning and derivation, delivered-model history and billing) move
to **R3 or later**. Also from R2, any user can plug in **any custom model**
(not only `basal`) on iOS/iPadOS and macOS provided it passes the device,
memory, file-size, context, latency, safety and decision-contract criteria of
[section 36](36-custom-model-verification-and-import.md) (gated by the hard
pre-implementation design blocker
[BYOM-01](r2-delivery/tasks/BYOM-01-custom-model-verification-architecture.md));
[ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)
records these changes.

### Two independent model choices

1. **Starting or custom model:** stock basal without additional unpolar
   fine-tuning (`basal-omni-pico` on Mac and `pico-t` on iPhone and iPad — R1
   defaults), a basal model tuned on openly licensed datasets with a public
   datasheet and model card, or — from R2, free for everyone after `BYOM-01` —
   **any compatible model** (basal-derived or non-basal) the user fine-tuned or
   obtained themselves that passes the qualification criteria of
   [section 36](36-custom-model-verification-and-import.md) (`REQ-USER-MODELS`).
   Stock basal is already pretrained; no choice is neutral or free of prior
   assumptions. All are first-class choices, not fallback modes.
   Project-shipped and project-trained defaults follow `REQ-BASAL-MODELS`.
2. **Personal training:** keep that starting or imported model unchanged, export
   opted-in collected data locally in R2 Free to train on the user's own
   hardware (e.g., with Apache-2.0 `unpolar-training` or another tool), or use
   optional paid **Premium** managed cloud training in **R3 or later**. Neither
   personal training nor a subscription is required to filter, import a
   compliant model, or collect and self-export one's own data in R2.

### Collected data, filters and the single feedback action

**Deferred to R2, 2026-12-06; free opt-in collection, private iCloud capture
sync and local self-export from R2, 2026-12-11; R2 before the talk,
2026-12-17**
([ADR-0055](adr/0055-inference-only-until-dss-2027.md),
[ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).
Only the paragraph on asking the filter of a page's domain, near the end of
this subsection, is in R1. All Premium managed cloud training features move to
**R3 or later**.

**[user requirement, 2026-11-14, amended 2026-11-20 and 2026-11-30]** Nobody
labels collected data. The user writes the filters and their thresholds, and
nobody else does
([ADR-0029](adr/0029-llm-named-clusters-no-evaluation.md),
[ADR-0033](adr/0033-user-filters-with-gates.md)).

**[user requirement, 2026-11-30]** The training pipeline measures every model
it trains against the original, the starting model it was trained from, with
objective metrics, and does not release a model that degraded over the
original. A model is released only when the measurement shows that it did
not, so one the pipeline cannot measure well enough is not released either.
This holds for a run on the user's own hardware and for Premium. A
Premium user can change to any model Premium trained and delivered to them in
the past, including one whose metrics are lower than another's. Until
2026-11-30 no model was evaluated or compared;
[ADR-0047](adr/0047-measured-training-and-premium-model-history.md) records
the change. Nobody labels anything for the measurement: it uses the user's
own marks, on pairs kept out of training, and the published labels of a
public test suite
([section 8.9](08-ml-architecture.md#89-measurement-against-the-original)).
The user still judges a model by using it.

**[user requirement, 2026-11-30]** The pipeline also tests whether a newly
trained model performs better than the user's previous one or their best
one. It measures the earlier models and the new one on the same test pairs
and reports, for each statistic, whether the new model is better, worse or
not distinguishable. The owner chose on 2026-11-30 that this comparison is
reported and never blocks a release: the release rule stays the comparison
with the original, and a model that measured lower than an earlier one stays
available
([ADR-0048](adr/0048-compare-with-earlier-releases.md),
[section 8.9](08-ml-architecture.md#89-measurement-against-the-original)).

The only content-feedback button is **minus (−), meaning "less of this"**.
There is no plus button. The user can undo a mark. A minus never creates or
changes a filter. **[user requirement,
2026-11-14]** A minus collects the marked item and one OK sample: a random
item the user scrolled past on the same site without marking it. Both are
redacted on the device (section 31.2), and undo removes both. No other
unmarked content is collected. **[user requirement, 2026-11-14]** Every row
is stored cut to one window, the most the model reads, so equal items have
equal text. An item taken as an OK sample may later be marked by the user, so
every export hashes the rows and removes each OK sample whose hash matches a
marked row; nothing is hashed at capture.

**[user requirement, 2026-12-01; amended 2026-12-06 and 2026-12-11]**
From R2, collecting is **every user's explicit choice** (free tier and Premium
alike; [ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).
Only after the mandatory agreement is current does R2 onboarding ask whether
to collect what the user marks, with neither answer selected, and the user can
change the answer in Settings at any time. A user who does not collect sees no
minus control, and unpolar keeps nothing they browse. They use the model as it
is, with the filters they write and edit as before, and can still choose or
import any compliant model. Turning collection off keeps the rows already
collected until the user removes them, and its confirmation offers to remove
them all. Each device asks for the choice and keeps its own answer; the choice
never syncs (REQ-COLLECTION-CHOICE,
[ADR-0051](adr/0051-collection-is-the-users-choice.md),
[ADR-0063](adr/0063-icloud-syncs-only-collected-data.md)).

**[user requirement, 2026-11-18]** Automatic retention is disabled by default:
collected data stays until the user removes it. The Collected data screen shows
every row and lets the user remove one row or everything. The user can instead
enable automatic removal and choose how many days to keep collected data, or turn
it off again. Expiry and its limits are defined in
[section 9](09-data-architecture.md#retention-policy).
A Premium user can separately ask Premium, from the app, to remove uploaded data.

A personal model comes from the open-source training framework, which the
user runs on their own hardware or Premium runs for them:

1. It sets a share of the pairs aside as test pairs, clusters the other
   marked rows and drops clusters with too few rows. There is no limit on
   the number of clusters.
2. The basal model decides, for each remaining cluster, which of the user's
   filters it fits. A cluster that fits none becomes a suggested filter,
   worded from the cluster's own phrases. No model writes text.
3. It fine-tunes the Mac model with basal's tools on complete pairs, with
   the filter's question in every prompt: each marked row is a yes example
   for its cluster's filter, and its OK sample is a no example for the same
   filter, so yes and no examples are equal in number. Then it derives the
   iPhone and iPad model from the Mac model.
4. It measures each trained model against the original on pairs it kept out
   of training, and releases a model only when the measurement shows it is no
   worse. On the same pairs it compares the new model with the user's earlier
   releases, which decides nothing.
5. The user receives the models, their measurement records with that
   comparison, the filters they were trained on and the suggested filters. A suggestion is active only
   after the user adds it.

On a page, the active model is asked, about each visible item, the question
of the filter of that page's domain, when it is on. As soon as the probability of the filter's hiding answers
is above its threshold, unpolar covers the item (dims or blurs it), says which
filter covered it, and the user can reveal it. From R2, the free app lets users
who opted into collection preview and self-export their own dataset locally
(and explains how it pairs with the open-source training framework or external
tools); managed cloud training stays in Premium.
Pipeline: [section 8.8](08-ml-architecture.md#88-personal-training-from-clustered-marks).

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
[ADR-0055](adr/0055-inference-only-until-dss-2027.md); R2 before the talk,
2026-12-17]** Besides the sites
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
- On a site that is off, or while filtering is off, unpolar reads, classifies,
  dims and captures nothing; turning a site off reveals that site's dimmed
  content on open pages at once from the popup, and from the app before the
  page next dims or captures anything after Safari returns to the foreground.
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

**Deferred to R2, 2026-12-06**
([ADR-0055](adr/0055-inference-only-until-dss-2027.md)): R1 keeps each
device's sites and filters on that device. Filters stay on their device
in R2 and later releases too ([ADR-0056](adr/0056-filters-stay-on-their-device.md)).

**[user requirement, 2026-12-07; extended 2026-12-09; amended 2026-12-11]**
Sites and settings stay on each device. No setting syncs in any release,
including the collection choice and the retention policy. R1 has no iCloud sync;
from R2, optional private iCloud sync carries only collected data for users who
opt in (Free, REQ-CONFIG-SYNC,
[ADR-0063](adr/0063-icloud-syncs-only-collected-data.md),
[ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).

### Apple app acceptance criteria

**[2026-12-06]** In R1 only the first criterion and the mandatory agreement
apply; the rest are deferred with the scope they describe
([ADR-0055](adr/0055-inference-only-until-dss-2027.md)).

- Let the user write, edit, replace, switch on or off and delete one filter
  for each domain, refuse a second one for that domain, edit each filter's
  question and its 2 to 5 answers,
  choose one or several answers that hide an item, try a filter before saving
  it on text they type or paste, which is kept in memory only (on their own
  collected rows once collection ships), and see which filter covered an item
  (REQ-USER-FILTERS).
- Show each active model's provenance, the filters it was trained on and,
  when its release carries one, its measurement record
  (REQ-MEASURED-RELEASE), including how the model compares with the user's
  earlier releases (REQ-MODEL-COMPARISON); a model without a record is shown
  as not measured.
- Allow either starting model without personal training or a Premium account.
- Import a model the user trained or obtained (file, AirDrop, iCloud Drive or
  URL), validate it and activate it; no account, payment or approval from us.
- Show the Mac model and the iPhone and iPad model separately, each with its
  provenance and trained filters, and let the user choose and roll back each
  one (REQ-USER-MODELS).
- Explain the training framework and its guide only in Premium's training
  workflow; the free app offers model import without a training workflow.
- Allow disabling personal adaptation, returning to the selected starting
  model, and switching models without applying an incompatible adapter.
- Show one mandatory agreement before first use and block reading, filtering,
  capture and transfers until accepted; keep existing-data erasure controls
  available without new collection consent. Confirm each export or upload (31.5).
- Require explicit consent before external training uploads; capture sync
  alone never authorizes them. A personal model is never imposed on another user.
- From R2 (free tier and Premium alike, [ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)) expose one minus control and undo only
  while collection is on; no manual annotation step.
- Ask every R2 user after the agreement whether to collect, with neither answer selected,
  and keep the answer changeable in Settings; show the minus control only
  while collection is on, and when it is turned off keep the collected rows
  and offer to remove them (REQ-COLLECTION-CHOICE).
- Show every collected row and how many rows were collected over time; let the
  user remove one row or everything, and see exactly what an export will write
  or send before it runs (REQ-DATA-VISIBILITY). With capture sync off, warn
  before an export that it holds only data collected on this device.
- Show R2 opt-in capture sync status and let the user turn it off where
  collection ships ([section 9](09-data-architecture.md#capture-and-synchronization)).

### Stable requirement references

**[design choice, 2026-11-20; R1 defaults locked by ADR-0055, ADR-0064, ADR-0067]**
`basal-omni-pico` does not fit the iPhone and iPad handler as published ([section 30.3](30-inference-placement.md#303-ios-and-ipados-profile-ios-decision)).
The product owner chose one training: each starting model and each personal
adaptation is trained once, on the Mac model, and the iPhone and iPad model
is derived from it, keeping pico's architecture: the Mac model's weights
(stock or with the personal adapter fused in) with a trimmed vocabulary, or a
student distilled from the Mac model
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
| REQ-MODEL-CHOICE | Stock and approved dataset-tuned basal starting models are complete choices without personal training. |
| REQ-PERSONAL-OPTIN | Personal adaptation is optional and reversible. An adapter changes how the model answers, never which filters exist or are active, and it records the filters it was trained on. |
| REQ-MINUS-UNDO | Minus/undo only, shown while collection is on (REQ-COLLECTION-CHOICE); minus is a collection preference, never a supplied rhetoric label, and it never creates or changes a filter. Each minus also collects one OK sample, a random item the user scrolled past on the same site without marking it; undo removes both. An export never contains an OK sample whose text hash matches a marked row's; hashes are computed only during the export. |
| REQ-PREMIUM-DATA-TRAINING | All Premium product features move to **R3 or later** ([ADR-0058](adr/0058-premium-collection-and-training.md) as amended by [ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)). In R3 or later, **managed cloud personal training** requires active Premium access: consented HTTPS upload of a confirmed export snapshot to the Premium provider, managed clustering/fine-tuning/derivation/measurement orchestration, retraining triggers, delivered-model history and billing. R3 is the earliest eligible release, not a commitment to ship all of Premium then; **R2 has no paid Premium features**. Opt-in local data collection, minus/undo, OK samples, on-device PII redaction, viewing/removal/retention, optional private-iCloud capture sync (collected records only), previewed local self-export and compliant custom model import (including non-basal models) are **free in R2** and never require Premium. Premium access and per-transfer upload consent are independent, checked immediately before every provider upload or managed job. Missing, expired or revoked Premium access blocks only new provider uploads and managed training jobs; local filtering, custom model import, opt-in collection, capture sync, local self-export, viewing/erasing existing data and requesting provider erasure remain available without payment. |
| REQ-COLLECTION-CHOICE | In R2 (free tier and Premium alike; deferred out of R1 by [ADR-0055](adr/0055-inference-only-until-dss-2027.md), freed in R2 by [ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)), the user chooses whether unpolar collects. The choice starts unanswered. Whenever it is unanswered while the agreement is accepted, the app asks with neither answer selected: in onboarding, and at the next launch after the configuration was erased. The choice is per device: each device asks and keeps its own answer, which never syncs ([ADR-0063](adr/0063-icloud-syncs-only-collected-data.md)). Settings changes the answer at any time. Until the user chooses to collect, and while collection is off, a page shows no minus control, keeps no list of scrolled-past items and sends no capture, and the native store refuses one; without collection: reading, filters, inference, dimming, model choice and model import work the same. On a device that does not collect, rows previously stored locally on that device stay visible and removable (REQ-DATA-VISIBILITY), and the device neither writes nor pulls collection records via CloudKit ([ADR-0064](adr/0064-architecture-review-hardening.md)). Turning collection off keeps the rows already collected, and its confirmation offers to remove them all; kept rows stay visible, removable (REQ-DATA-VISIBILITY) and locally self-exportable like any row. A mark whose OK sample is still pending when collection is turned off keeps no sample and is never filled later. Without collected rows there is no personal training: the user keeps a starting model or imports one (REQ-MODEL-CHOICE, REQ-USER-MODELS) ([ADR-0051](adr/0051-collection-is-the-users-choice.md)). |
| REQ-REVEAL-PRECEDENCE | Content stays revealable; stale results cannot override later reveal/disable decisions. |
| REQ-SITE-CHOICE | The user chooses which supported sites unpolar filters. Each supported website resolves to one effective plugin: the bundled plugin that matches it, otherwise the one imported document that matches it. Each effective plugin is turned on or off separately, in the extension popup or the app, and is on by default: a bundled site, a site added by an update and a successfully imported site all start on. An explicit choice to turn a site off is kept through updates, and a bundled plugin that replaces an imported site the user turned off starts off on a device that holds that off. A bundled plugin replaces an imported document whole when it matches any of the document's hosts, and the app names the document's hosts that no bundled plugin covers. A site that is on runs only while the agreement is accepted, filtering is on and Safari allows unpolar on that site; a site that is on with no active filter dims nothing. On a site that is off, or while filtering is off, unpolar reads, classifies, dims and captures nothing, and turning a site off reveals its dimmed content on open pages: at once when done in the extension popup, and, when done in the app, before the page next dims or captures anything after Safari returns to the foreground. A bundled site plugin is reviewed code in the signed extension; an imported one is a document the user pastes (REQ-IMPORTED-SITES). The app downloads neither ([section 6](06-plugin-architecture.md#choosing-sites), [ADR-0041](adr/0041-sites-on-by-default.md)). |
| REQ-IMPORTED-SITES | The user can add a site unpolar ships no plugin for by pasting one declarative site document into the app, and in no other way: the app fetches nothing, updates nothing, keeps no index of documents, and no imported text is evaluated, compiled or injected as code; bundled code in the extension interprets it. The app decodes the document strictly, enforces the fields, limits and selector grammar of [section 6](06-plugin-architecture.md#the-site-document), refuses patterns that overlap another plugin's, shows the name, every pattern, every selector and the digest with the statement that the app checked the document's format and not where it came from, and saves it only after the user confirms. The name comes from the document and the user cannot change it; identity is the document's SHA-256, so changed text is a different site. An imported site starts on (REQ-SITE-CHOICE), needs Safari's access for its own hosts, and is then read, filtered and captured exactly like a bundled one. Removing it reveals what it dimmed, removes its filters after saying how many, and leaves its collected rows removable. The project publishes site documents in its sites repository, where the app's link points; publishing one presets no filter, because a document only says which page elements are read ([ADR-0035](adr/0035-imported-site-plugins.md), [ADR-0038](adr/0038-site-plugins-repository.md)). |
| REQ-SYSTEM-LABELING | The system, not a person, turns collected rows into training examples: the training framework clusters the marked rows, drops clusters with too few rows and asks the basal model whether each remaining cluster fits one of the user's filters; a cluster that fits none becomes a suggested filter worded from the cluster's own phrases, and no text is generated. Training uses complete pairs only: each marked row is a yes example for each of its cluster's filters (every filter that asks the matched question, or the suggestion) and its OK sample a no example for the same filters, so yes and no examples are equal in number for every filter. Nobody annotates examples. A suggested filter is active only after the user adds it to a site. |
| REQ-USER-FILTERS | The user writes their own filters for the domains of their sites. A registrable domain, the host's public suffix plus one label (`www.example.com` gives `example.com`), has 0 or 1 filter, on every platform, holding up to **three** questions on iPhone and iPad and up to **nine** on the Mac ([ADR-0066](adr/0066-three-ios-nine-macos-questions.md)), kept on the device that runs it and never synced ([ADR-0056](adr/0056-filters-stay-on-their-device.md)): a second filter for a domain is refused, naming the one it holds, and the user may replace that one after confirming ([section 30.5](30-inference-placement.md#305-filters-at-inference), [ADR-0045](adr/0045-one-filter-per-domain.md)). Each question is written in the user's words with 2 to 5 answer choices the user edits, the answers that hide an item, one or several, and a threshold ([ADR-0042](adr/0042-site-filters-with-answer-choices.md)). Every visible item on a site that is on is asked the questions of its page's domain's filter in order when that filter is on, stopping early as soon as one covers it; an item is covered when, for any question, the probability of its hiding answers is above its threshold, and the app shows which filter and question covered it. The app starts with no filter; the app presets and imposes no filter and offers example filters only as editable templates. A change of the hiding answers or the threshold applies without new inference, a change of the question or of its answer choices is asked again, and reordering the answers keeps the hiding answers ([ADR-0033](adr/0033-user-filters-with-gates.md), [ADR-0042](adr/0042-site-filters-with-answer-choices.md)). |
| REQ-CONFIG-SYNC | No setting syncs, in any release. R1 has no iCloud sync: no CloudKit container, entitlement, subscription, record type or sync setting, and its agreement does not mention iCloud. From R2, when opt-in collection ships in the free tier ([ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)), optional unpolar CloudKit capture sync carries only the collection records of [section 9](09-data-architecture.md#capture-and-synchronization) in the user's own private iCloud database: redacted captures, OK samples, feedback events and their removal tombstones. The collection choice, the retention policy, site switches, imported site documents, filters, decision settings and model choices stay on the device where they were set. Choosing a model file from iCloud Drive in the system file picker is not sync ([ADR-0059](adr/0059-r2-capture-sync-and-free-model-import.md), [ADR-0063](adr/0063-icloud-syncs-only-collected-data.md)). |
| REQ-LOCAL-INFERENCE | Runtime inference stays on the user's supported device and fails open when unavailable. |
| REQ-DETERMINISTIC-INFERENCE | From R2, the same bounded post input, model, filter and qualified execution configuration on one device return identical probabilities and cover decisions, including after recomputation, eviction or restart. Different devices/models may differ. Scope and verification: [section 35](35-deterministic-inference.md), [ADR-0061](adr/0061-deterministic-inference-in-r2.md). |
| REQ-ENCRYPTED-TRANSIT | App-controlled training exports, provider traffic and model delivery are encrypted in transit without plaintext fallback; file handoffs disclose the boundary of app control ([section 32](32-secure-training-model-delivery.md)). |
| REQ-TRANSFER-CONSENT | Capture sync through iCloud is not consent to external training; each external destination requires explicit authorization. |
| REQ-PII-REDACTION | Captured content is redacted on the device before it is stored: links, e-mail addresses, phone numbers and postal addresses found by Apple's data detector, handles, and the personal names Apple's name tagger finds are replaced by placeholders, unredacted text exists only in memory, and a capture that cannot be redacted is stored without text. The project's own training corpora pass the same redaction before any run ([section 31](31-privacy-consent-and-legal-notices.md)). |
| REQ-NO-COLLECTION | The developer receives no user data: no account, analytics, telemetry, crash content or captured text, until a user explicitly opts into Premium. |
| REQ-SENSITIVE-BY-DEFAULT | Everything a user marks, the OK samples collected with the marks, the filters the user writes, the site documents they import, and what is trained from them, including the trained and suggested filters of their personal models, is handled as data that can reveal their political opinions: it stays under the user's control, which means on their devices and, for the captures and feedback events only, while R2 opt-in capture sync is on, in their own private iCloud database ([ADR-0063](adr/0063-icloud-syncs-only-collected-data.md), [ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)); it is excluded from backups, is never summarized for anyone else, and reaches anyone else, or any place outside that boundary, only by a transfer the user confirms each time ([section 31.1](31-privacy-consent-and-legal-notices.md#sensitive-by-default)). |
| REQ-DATA-VISIBILITY | From R2 (free tier and Premium alike, [ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)), users who collect can view every collected row, remove any row before export, see collection counts and their changes, and set retention on each device ([section 9](09-data-architecture.md#retention-policy)). Automatic retention is off by default; only the user's confirmed policy enables removal after a positive number of days. Export (free local self-export and Premium provider upload alike) sends or writes exactly the rows and filters last confirmed in its preview, in bounded batches without a whole-snapshot cap or forced data loss. After Premium access expires, local collection, local self-export, retained-row viewing/removal and provider erasure requests all remain available (REQ-PREMIUM-DATA-TRAINING). |
| REQ-INFORMED-CONSENT | Before first use the user accepts one mandatory agreement (Terms of Use, Privacy Policy and a plain-language summary) that describes everything the shipped release does, including that the filters they write (and, from R2 if they opt into collection, what they mark) can reveal their political views. Missing, outdated or withdrawn acceptance blocks reading, filtering, capture and transfers, not existing-data erasure or retention controls. There is no other agreement; data leaves the user's devices only by a transfer confirmed each time (REQ-TRANSFER-CONSENT). The app shows the license notices and states that model results can be wrong ([section 31.5](31-privacy-consent-and-legal-notices.md#315-notices-and-consent-before-first-use)). |
| REQ-FREE | unpolar is free to download and use, permanently. Local filtering, inference, user filters, dim/reveal, model choice, compliant custom model import (including non-basal models in R2 per [section 36](36-custom-model-verification-and-import.md)), and R2 opt-in local data collection, private iCloud capture sync and local self-export never require payment or an account, at their scheduled releases ([ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)). Managed cloud personal training and delivered-model history require Premium (REQ-PREMIUM-DATA-TRAINING). |
| REQ-MODEL-ATOMIC | Switching or rolling back a model activates a compatible model weights file, tokenizer, calibration file and runtime tuple atomically; a failed activation keeps the previous tuple. |
| REQ-ONE-TRAINING | Each starting model and personal adaptation that unpolar's pipeline produces is trained once, on the Mac model. Every iPhone and iPad model that pipeline produces is derived from a trained Mac model and keeps its architecture: the same decoder weights with a trimmed vocabulary, or a student distilled from the Mac model's answers. It records its parent and is never trained on labels itself. |
| REQ-MEASURED-RELEASE | Every model that unpolar's training pipeline trains (a dataset-tuned starting model, a personal model, and the iPhone and iPad model derived from either) is measured before release against its original: the starting model the run trained from, on the same profile. The measurement uses only labels that exist before the run and that nobody assigns for it: examples kept out of training and calibration (for a personal model, complete pairs of the user's own marks and the OK samples collected with them), and the published labels of an approved public test suite that no model is trained on. The pipeline releases a trained model only when the measurement shows, at a fixed confidence and within a fixed margin, that it is no worse than its original; it writes no release for a model that fails that test or that it could not measure, says which statistic failed, and has no override. This holds for the project's runs, self-hosted runs and Premium alike. Each released model carries its measurement record, which the app shows; importing a model never requires one (REQ-USER-MODELS), and a model's answers remain predictions ([section 8.9](08-ml-architecture.md#89-measurement-against-the-original), [ADR-0047](adr/0047-measured-training-and-premium-model-history.md)). |
| REQ-MODEL-COMPARISON | A training run that is given earlier releases the same pipeline trained for the same user (in Premium, every release it delivered to that user and still keeps; in a self-hosted run, the release files the user passes) measures each of them that qualifies (section 8.9) and the new model on the same test examples and the same public test suite, and reports for each gated statistic whether the new model is better, worse or not distinguishable at a fixed confidence. A release that does not qualify, or cannot be measured, is reported as not compared and never stops the run. It names the previous release and the earlier release that measured best. The comparison is written into the measurement record and the run report, which the app shows. It never decides whether a model is released (REQ-MEASURED-RELEASE), imported (REQ-USER-MODELS) or activated (REQ-PREMIUM-MODEL-HISTORY) ([section 8.9](08-ml-architecture.md#89-measurement-against-the-original), [ADR-0048](adr/0048-compare-with-earlier-releases.md)). |
| REQ-COMMERCIAL-USE | Every model, dataset and corpus that the app ships, or that the project's training or derivation runs read, is usable commercially as published, with nobody's approval, and is approved in the license register ([section 14](14-licensing-strategy.md#commercial-use-register)). Anything that would need a legal opinion, a third party's statement or a conditional statutory exception is excluded. |
| REQ-EFFICIENCY | unpolar does not noticeably drain the battery or slow browsing: per-item latency for the active filters stays within the owner's 5 s at p95 on every required device, and memory, energy and Safari responsiveness within measured per-device budgets ([section 29](29-device-performance.md)); a post undecided when the user's timeout runs out stays visible, the visible posts are asked first, the three posts below the screen right after them and at most the window's posts below the screen in all, every post that went through inference is cached, dimmed or not, and the user sets the timeout, that number of posts and the result cache size within hard limits ([section 29.9.1](29-device-performance.md#2991-per-post-wait-deadline-window-and-decision-cache), [ADR-0057](adr/0057-five-seconds-per-post.md)). |
| REQ-RUNTIME-PROMPTS | No model carries a baked task: every request is built at run time from the active filters in basal's prompt format 2, with the item text as the state and one filter's question and answer options, and the answer is read from the option codes. The item text is bounded only by the capture window, never shortened for speed, and every model that can be activated holds the longest allowed filter's prompt with a state at that window, so no filter is ever cut to fit. When the device is slow, unpolar delays, pauses or leaves items visible; it never skips a filter or shortens a question ([section 30.5](30-inference-placement.md#305-filters-at-inference)). |
| REQ-BASAL-MODELS | For R1 and for project-shipped or project-trained defaults, unpolar ships, runs, fine-tunes and derives basal models (`basal-omni-pico` and `pico-t`, and models derived from a registered basal base with the same architecture, tokenizer family and prompt format). On the device the app runs basal's prompt-format-2 contract in its own Swift runtime, verified against the basal engine; off the device, project fine-tuning and calibration use the basal engine's own tools ([ADR-0032](adr/0032-basal-runtime-prompts.md)). From R2, user-imported models are no longer restricted to basal lineage and may use any model passing the qualification criteria of [section 36](36-custom-model-verification-and-import.md) (`REQ-USER-MODELS`, [ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)). |
| REQ-DEVICE-FLOOR | Apple distribution offers unpolar (via TestFlight in R1 and App Store post-R1, [ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md)) only on Apple silicon Macs and on iPhones and iPads at Apple's gaming performance tier (iPhone 15 Pro class and later, M1 and later iPads), with deployment target 26.0. The restriction is made only through distribution settings: the app never checks the device or shows a not-supported message after install. Caps and budgets are measured on the required floor devices (`floor-mobile` — `iPad Air M3` or `iPhone Air`, [ADR-0065](adr/0065-single-mobile-floor-device.md) — plus `floor-mac`, `MacBook Air M4`). |
| REQ-OPEN-SOURCE | All unpolar code is open source under Apache-2.0, in the product (including R2 opt-in collection, capture sync, local self-export and BYOM model import), architecture, inference, sites and training (R2+) repositories, except Premium (closed managed cloud training service, provider upload/billing/orchestration and delivered-model history in `unpolar-premium`). The app built from the product repository and its pinned dependencies is complete without Premium and without the training repository ([ADR-0036](adr/0036-separate-training-repository.md), [ADR-0037](adr/0037-inference-repository.md), [ADR-0038](adr/0038-site-plugins-repository.md), [ADR-0064](adr/0064-architecture-review-hardening.md), [ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md), [ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)). |
| REQ-PREMIUM-SAME-TOOLS | Premium trains with the same open-source framework, the same measurement against the original (REQ-MEASURED-RELEASE) and the same device checks as self-hosted training, and delivers the resulting models with their trained and suggested filters and their measurement records; it adds no measurement, margin or model choice of its own. It keeps the data a user uploaded, the releases it delivered to that user and the reports of its runs, until the user asks from the app for their removal; the weights of a model it withheld are deleted when the run ends. |
| REQ-PREMIUM-MODEL-HISTORY | A Premium user sees in the app every model release Premium delivered to them and still keeps, each with its date, trained filters and measurement record, and can activate any of them on each device, including one that measured lower than another or than the model the device runs. The app also shows, from the newest run, how each kept release measured on the same test examples as the newest model, and which earlier release is the previous and which measured best (REQ-MODEL-COMPARISON). Premium neither activates nor withholds a delivered release because of how it measured against another delivered release; activation stays explicit, per device and atomic (REQ-MODEL-ATOMIC). A model withheld under REQ-MEASURED-RELEASE was never delivered and is not in the history. The user can remove one release or all of them; the digest and values that later records hold about a removed release stay until those are removed too ([section 8.10](08-ml-architecture.md#810-one-training-derived-ios-model) rule 8). |
| REQ-USER-MODELS | In R2 (after the hard design blocker `BYOM-01` closes, [ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)), any user can import **any custom model** (basal-derived or non-basal) they trained or obtained outside unpolar, without payment, an account or approval from us. The Mac model and iPhone/iPad model are independent choices. Each import passes the multi-layer qualification and admission contract published by `unpolar-inference` and specified in [section 36](36-custom-model-verification-and-import.md): file caps (`<= 600 MB` iOS / `<= 900 MB` macOS), hard handler peak memory (`<= 130 MB` iOS / `<= 730 MB` macOS), read-only `mmap` with no `mlock`/repacking, zero executable code (App Review 2.5.2), context and `PromptFitPort` compliance, declarative decision-contract conformance, numerical validity, latency and crash-safe on-device probing, manifest integrity and explicit provenance disclosure. No producer, fork or report widens admission. Project-signed releases retain Ed25519 signature verification (`MODEL-06`); user-imported external models require explicit user confirmation and carry an explicit provenance badge ([section 30](30-inference-placement.md), [section 36](36-custom-model-verification-and-import.md)). |

## 2.1 The two operating modes

**[user requirement, 2026-12-06 UTC; amended 2026-12-11 UTC by ADR-0071]**
The free app remains complete for local filtering (REQ-FREE), and R2 is **100%
free and open source**, adding compliant custom model import (including
non-basal models), opt-in local data collection, optional private-iCloud
capture sync and local self-export. **All Premium features** (managed cloud
personal training and delivered-model history, REQ-PREMIUM-DATA-TRAINING) move
to **R3 or later**. Closed Premium product code stays in
`github.com/bajor/unpolar-premium`. The product (including R2 opt-in
collection, capture sync, local self-export and BYOM import), inference, sites
and reusable training framework repositories remain Apache-2.0
(REQ-OPEN-SOURCE).

### Mode A: Free local filtering, custom models and user-owned data (R1 + R2)

The user installs the app and extension, writes filters, chooses sites,
runs inference locally and reveals content (R1). From R2 (after R1 and
`BYOM-01`, before the June 2027 talk), any user can also import **any compliant custom model**
(basal or non-basal), paste imported site documents, and — if they explicitly
opt in — collect their own examples on device (minus/undo + OK samples with
on-device PII redaction), optionally sync those collected records via their
private iCloud database, and preview/export their dataset locally for
themselves (e.g., for standalone use with Apache-2.0 `unpolar-training` or any
other tool). No account with us, commercial backend or subscription is required.

### Mode B: Premium managed cloud training (R3 or later)

Starting in **R3 or later**, Premium adds optional **managed cloud personal
training** on top of the free R2 collection and export contracts: consented HTTPS upload of a confirmed
snapshot to the Premium service, managed fine-tuning/derivation orchestration
using the same pinned Apache-2.0 `unpolar-training` framework and device
checks, delivered-model history (`REQ-PREMIUM-MODEL-HISTORY`), and provider
erasure requests. Buying Premium does not enable collection or authorize any
upload: the user chooses collection separately and previews/confirms every
provider upload. Existing-data visibility, local collection, local self-export,
custom model import and provider erasure survive Premium expiry.

## 2.2 The boundary that lets both modes share one app

**[design choice; amended by ADR-0071]** Inference and local collection/export
consume the same open contracts regardless of whether the user trains locally
or uses Premium. The public host (`github.com/bajor/unpolar`) owns filtering,
BYOM model import (`BYOM-02`..`BYOM-04`), and (from R2) opt-in collection,
private iCloud capture sync and local `TrainingExportSink` self-export; closed
`github.com/bajor/unpolar-premium` (R3 or later) supplies only StoreKit 2
entitlements, the HTTPS Premium provider `TrainingExportSink`, managed training
orchestration and delivered-model history.

- `TrainingExportSink`: in R2 Free, writes the previewed, confirmed snapshot
  to a user-chosen local file, AirDrop or iCloud Drive destination without
  Premium; in R3+ Premium, an additional provider sink uploads a confirmed
  snapshot over HTTPS to the Premium training service behind active Premium
  access and explicit transfer consent.
- `ModelArtifactSource`: the free R2 model-import path accepts any compliant
  external model (basal or non-basal, [section 36](36-custom-model-verification-and-import.md));
  R3+ Premium also supplies its delivered releases.

```text
Legend: --> data flow; [ ] contract; braces name the product tier.

{Free R2+} opt-in collection --> preview --> [TrainingExportSink]
                                               |              |
                                      (local file)      {Premium R3+} HTTPS
                                               |              |
                                       user's own tools   Premium training
                                               |              |
                                               v              v
{Free or Premium} local inference <-- [ModelArtifactSource + BYOM checks]
```

The public open-source build from `github.com/bajor/unpolar` contains zero
StoreKit, billing or Premium provider code; the R3+ freemium binary assembled
in `github.com/bajor/unpolar-premium` adds the closed Swift/service managed
training integration behind StoreKit 2 JWS entitlement and transfer-consent
checks (`OSS-01`, `FREE-01`, `REL-01`). The public host never depends on the
closed package ([section 7](07-module-catalog-contracts.md)).

## 2.3 What is V1, an interface, or future-only

V1 denotes the free product, not every feature of R2. Release and tier are
separate dimensions ([section 25.4](25-roadmap.md#254-releases-after-bootstrap)).

| Element | Status |
|---|---|
| Local inference, user filters, dim/reveal, bundled sites and `basal` defaults | Free R1 |
| Custom model verification & import (any compliant non-basal or basal model, blocked by `BYOM-01`), choice/rollback, imported site documents, deterministic inference | Free R2 (before the talk) |
| Explicit opt-in collection (minus/undo, OK samples, on-device PII redaction, viewing/removal/retention), optional private iCloud capture sync (collected records only), previewed local self-export | Free R2 (before the talk; `ADR-0071`, `ADR-0075`) |
| Managed cloud personal training (consented HTTPS provider upload, hosted fine-tuning/derivation orchestration, suggestions/retraining triggers, Premium billing and delivered-model history) | Premium only, **R3 or later** (`ADR-0071`) |
| Reusable training framework (`unpolar-training`) and shared contracts | Apache-2.0 standalone toolkit (R2+) and R3+ Premium implementation dependency; never bundled inside the Apple app (`REL-01`) |

No collection or training implementation is built for R1. A Premium purchase
never authorizes collection or transfer by itself; the user's separate choices
and confirmations remain required (REQ-PREMIUM-DATA-TRAINING).

## 2.4 Premium orchestration (future context only)

When Premium exists, it adds an orchestration policy on top of the same contracts:

- **Automatic trigger**: export + retrain when enough new rows were collected
  since the last training.
- **Manual trigger**: up to N times per month.
- **Dataset revision**: each fine-tune pins the **dataset revision** it used
  ([section 11](11-versioning-architecture.md)); the next round trains on the
  provider's retained eligible uploads, excluding provider-confirmed deletions.
  Local retention does not recall completed uploads
  ([section 9](09-data-architecture.md#retention-policy)).
- **Same tools, measured releases**: each model is measured against the
  original and withheld when it fails that measurement
  (REQ-MEASURED-RELEASE); a release is delivered with its trained and
  suggested filters and its measurement records; uploaded data, delivered
  releases and run reports are kept until the user asks for their removal
  (REQ-PREMIUM-SAME-TOOLS).
- **Model history**: the app lists every release Premium delivered and still
  keeps, and the user can activate any of them on each device
  (REQ-PREMIUM-MODEL-HISTORY).
- **Comparison with earlier releases**: each run reports whether the new
  model is better, worse or not distinguishable from the previous release
  and from the one that measured best, on the same test pairs
  (REQ-MODEL-COMPARISON).

This orchestration is **not** built in R1 or R2. It is described here only as
**R3+ Premium** context (whereas R2 Free already allows every user who opts
into collection to export a confirmed snapshot locally for standalone use with
the Apache-2.0 `local-training` CLI or any external tool) to show that the
dataset revision model already accommodates it with no restructuring.
