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
Summit AI Edition in June 2027, unpolar is an inference project. R1 ships
filtering: the user's filters asked on the device, with dim and reveal.
Collection, export and training, Premium, model import and imported site
documents are deferred to the release after the talk, and R1 has no iCloud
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

**[user requirement, 2026-12-06 UTC]** All collection and fine-tuning
features are Premium only, in R2 or later after the talk. This includes the
minus controls on posts, OK samples, local storage, capture sync, export,
training and its model history. REQ-PREMIUM-DATA-TRAINING below owns this
boundary; [ADR-0058](adr/0058-premium-collection-and-training.md) records the
change from the earlier free collection and self-hosted training workflow.

### Two independent model choices

1. **Starting model:** stock basal without additional unpolar fine-tuning
   (`basal-omni-pico` on Mac and its derived model on iPhone and iPad), a
   basal model tuned on openly licensed datasets with a public datasheet and
   model card, or a basal-derived model the user fine-tuned or obtained
   themselves and imported. Stock basal is already pretrained; no choice is
   neutral or free of prior assumptions. All are first-class choices, not
   fallback modes. Every model is a basal model or derived from one
   (REQ-BASAL-MODELS).
2. **Personal training:** keep that starting model unchanged, or train a
   personal model from the data the user collected (below), with Premium
   in R2 or later. The free app offers no collection or self-hosted training
   workflow. Neither personal training nor a subscription is required to use
   a starting model or import a compatible model at its scheduled release.

### Collected data, filters and the single feedback action

**Premium only, R2 or later after the talk, 2026-12-06**
([ADR-0058](adr/0058-premium-collection-and-training.md)). Only the
paragraph on asking the filter of a page's domain, near the end of this
subsection, is in R1.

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

**[user requirement, 2026-12-01; amended 2026-12-06]** Collecting is a
Premium user's choice. Only after Premium access and the agreement are
current does Premium onboarding ask whether to collect what the user marks,
with neither answer selected, and the user can change the answer in
Settings at any time. A user who does not collect sees no minus control, and
unpolar keeps nothing they browse. They use the model as it is, with the
filters they write and edit as before, and train no personal model from
marks; they can still choose or import a model. Turning collection off keeps
the rows already collected until the user removes them, and its confirmation
offers to remove them all. Each device asks for the choice and keeps its
own answer; the choice never syncs (REQ-COLLECTION-CHOICE,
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
filter covered it, and the user can reveal it. In Premium, the app explains
its training workflow and the framework it uses. The free app offers neither
collected-data export nor a training guide or launcher.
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

**[user requirement, 2026-11-25; deferred until after the talk, 2026-12-06,
[ADR-0055](adr/0055-inference-only-until-dss-2027.md)]** Besides the sites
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

**Deferred until after the talk, 2026-12-06**
([ADR-0055](adr/0055-inference-only-until-dss-2027.md)): R1 keeps each
device's sites and filters on that device. Filters stay on their device
after the talk too ([ADR-0056](adr/0056-filters-stay-on-their-device.md)).

**[user requirement, 2026-12-07; extended 2026-12-09]** Sites and settings
stay on each device. No setting syncs in any release, including the
collection choice and the retention policy. R1 has no iCloud sync; from R2,
iCloud carries only Premium collected data (REQ-CONFIG-SYNC,
[ADR-0063](adr/0063-icloud-syncs-only-collected-data.md)).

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
- In eligible R2+ Premium builds expose one minus control and undo only
  with active access and collection on; no manual annotation step.
- Ask eligible Premium users after the agreement whether to collect, with neither answer selected,
  and keep the answer changeable in Settings; show the minus control only
  while collection is on, and when it is turned off keep the collected rows
  and offer to remove them (REQ-COLLECTION-CHOICE).
- Show every collected row and how many rows were collected over time; let the
  user remove one row or everything, and see exactly what an export will send
  before it is sent (REQ-DATA-VISIBILITY). With capture sync off, warn before
  an export that it holds only data collected on this device.
- Show Premium capture sync status and let the user turn it off where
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
| REQ-PREMIUM-DATA-TRAINING | In R2 or later, after the June 2027 talk, every product feature for collection or fine-tuning requires active Premium access: collection choice, minus/undo, OK samples, capture redaction, storage, retention, statistics and collected-data screens, capture sync, preview/export/upload, clustering, personal or dataset fine-tuning, trained-model derivation and measurement, suggestions, retraining and delivered-model history. R2 is the earliest eligible release, not a commitment to ship all of them then. The free app has no collection prompt, controls, sample pool, capture store, export, training guide or launcher. Access and consent are independent, checked at activation and immediately before each write or external effect. Missing, expired or revoked access blocks new work, removes collection controls, clears pending samples and sets collection off; renewal does not resume it without a new choice. Viewing and erasing existing data and requesting provider erasure remain available without payment or new collection consent. Filtering and compatible model import remain free. |
| REQ-COLLECTION-CHOICE | Subject to REQ-PREMIUM-DATA-TRAINING, the user chooses whether unpolar collects. The choice starts unanswered. Whenever it is unanswered while the agreement is accepted, the app asks with neither answer selected: in onboarding, and at the next launch after the configuration was erased. The choice is per device: each device asks and keeps its own answer, which never syncs ([ADR-0063](adr/0063-icloud-syncs-only-collected-data.md)). Settings changes the answer at any time. Until the user chooses to collect, and while collection is off, a page shows no minus control, keeps no list of scrolled-past items and sends no capture, and the native store refuses one; without collection: reading, filters, inference, dimming, model choice and model import work the same. On a device that does not collect, rows previously stored locally on that device stay visible and removable (REQ-DATA-VISIBILITY), and the device neither writes nor pulls collection records via CloudKit ([ADR-0064](adr/0064-architecture-review-hardening.md)). Turning collection off keeps the rows already collected, and its confirmation offers to remove them all; kept rows stay visible and removable (REQ-DATA-VISIBILITY) and, from R2, exportable like any row. A mark whose OK sample is still pending when collection is turned off keeps no sample and is never filled later. Without collected rows there is no personal training: the user keeps a starting model or imports one (REQ-MODEL-CHOICE, REQ-USER-MODELS) ([ADR-0051](adr/0051-collection-is-the-users-choice.md)). |
| REQ-REVEAL-PRECEDENCE | Content stays revealable; stale results cannot override later reveal/disable decisions. |
| REQ-SITE-CHOICE | The user chooses which supported sites unpolar filters. Each supported website resolves to one effective plugin: the bundled plugin that matches it, otherwise the one imported document that matches it. Each effective plugin is turned on or off separately, in the extension popup or the app, and is on by default: a bundled site, a site added by an update and a successfully imported site all start on. An explicit choice to turn a site off is kept through updates, and a bundled plugin that replaces an imported site the user turned off starts off on a device that holds that off. A bundled plugin replaces an imported document whole when it matches any of the document's hosts, and the app names the document's hosts that no bundled plugin covers. A site that is on runs only while the agreement is accepted, filtering is on and Safari allows unpolar on that site; a site that is on with no active filter dims nothing. On a site that is off, or while filtering is off, unpolar reads, classifies, dims and captures nothing, and turning a site off reveals its dimmed content on open pages: at once when done in the extension popup, and, when done in the app, before the page next dims or captures anything after Safari returns to the foreground. A bundled site plugin is reviewed code in the signed extension; an imported one is a document the user pastes (REQ-IMPORTED-SITES). The app downloads neither ([section 6](06-plugin-architecture.md#choosing-sites), [ADR-0041](adr/0041-sites-on-by-default.md)). |
| REQ-IMPORTED-SITES | The user can add a site unpolar ships no plugin for by pasting one declarative site document into the app, and in no other way: the app fetches nothing, updates nothing, keeps no index of documents, and no imported text is evaluated, compiled or injected as code; bundled code in the extension interprets it. The app decodes the document strictly, enforces the fields, limits and selector grammar of [section 6](06-plugin-architecture.md#the-site-document), refuses patterns that overlap another plugin's, shows the name, every pattern, every selector and the digest with the statement that the app checked the document's format and not where it came from, and saves it only after the user confirms. The name comes from the document and the user cannot change it; identity is the document's SHA-256, so changed text is a different site. An imported site starts on (REQ-SITE-CHOICE), needs Safari's access for its own hosts, and is then read, filtered and captured exactly like a bundled one. Removing it reveals what it dimmed, removes its filters after saying how many, and leaves its collected rows removable. The project publishes site documents in its sites repository, where the app's link points; publishing one presets no filter, because a document only says which page elements are read ([ADR-0035](adr/0035-imported-site-plugins.md), [ADR-0038](adr/0038-site-plugins-repository.md)). |
| REQ-SYSTEM-LABELING | The system, not a person, turns collected rows into training examples: the training framework clusters the marked rows, drops clusters with too few rows and asks the basal model whether each remaining cluster fits one of the user's filters; a cluster that fits none becomes a suggested filter worded from the cluster's own phrases, and no text is generated. Training uses complete pairs only: each marked row is a yes example for each of its cluster's filters (every filter that asks the matched question, or the suggestion) and its OK sample a no example for the same filters, so yes and no examples are equal in number for every filter. Nobody annotates examples. A suggested filter is active only after the user adds it to a site. |
| REQ-USER-FILTERS | The user writes their own filters for the domains of their sites. A registrable domain, the host's public suffix plus one label (`www.example.com` gives `example.com`), has 0 or 1 filter, on every platform, holding up to **three** questions on iPhone and iPad and up to **nine** on the Mac ([ADR-0066](adr/0066-three-ios-nine-macos-questions.md)), kept on the device that runs it and never synced ([ADR-0056](adr/0056-filters-stay-on-their-device.md)): a second filter for a domain is refused, naming the one it holds, and the user may replace that one after confirming ([section 30.5](30-inference-placement.md#305-filters-at-inference), [ADR-0045](adr/0045-one-filter-per-domain.md)). Each question is written in the user's words with 2 to 5 answer choices the user edits, the answers that hide an item, one or several, and a threshold ([ADR-0042](adr/0042-site-filters-with-answer-choices.md)). Every visible item on a site that is on is asked the questions of its page's domain's filter in order when that filter is on, stopping early as soon as one covers it; an item is covered when, for any question, the probability of its hiding answers is above its threshold, and the app shows which filter and question covered it. The app starts with no filter; the app presets and imposes no filter and offers example filters only as editable templates. A change of the hiding answers or the threshold applies without new inference, a change of the question or of its answer choices is asked again, and reordering the answers keeps the hiding answers ([ADR-0033](adr/0033-user-filters-with-gates.md), [ADR-0042](adr/0042-site-filters-with-answer-choices.md)). |
| REQ-CONFIG-SYNC | No setting syncs, in any release. R1 has no iCloud sync: no CloudKit container, entitlement, subscription, record type or sync setting, and its agreement does not mention iCloud. From R2, when Premium collection ships, unpolar CloudKit sync carries only the collection records of [section 9](09-data-architecture.md#capture-and-synchronization): captures, feedback events and their removal tombstones. The collection choice, the retention policy, site switches, imported site documents, filters, decision settings and model choices stay on the device where they were set. The free tier uses no unpolar CloudKit sync. Choosing a model file from iCloud Drive in the system file picker is not sync ([ADR-0059](adr/0059-r2-capture-sync-and-free-model-import.md), [ADR-0063](adr/0063-icloud-syncs-only-collected-data.md)). |
| REQ-LOCAL-INFERENCE | Runtime inference stays on the user's supported device and fails open when unavailable. |
| REQ-DETERMINISTIC-INFERENCE | From R2, the same bounded post input, model, filter and qualified execution configuration on one device return identical probabilities and cover decisions, including after recomputation, eviction or restart. Different devices/models may differ. Scope and verification: [section 35](35-deterministic-inference.md), [ADR-0061](adr/0061-deterministic-inference-in-r2.md). |
| REQ-ENCRYPTED-TRANSIT | App-controlled training exports, provider traffic and model delivery are encrypted in transit without plaintext fallback; file handoffs disclose the boundary of app control ([section 32](32-secure-training-model-delivery.md)). |
| REQ-TRANSFER-CONSENT | Capture sync through iCloud is not consent to external training; each external destination requires explicit authorization. |
| REQ-PII-REDACTION | Captured content is redacted on the device before it is stored: links, e-mail addresses, phone numbers and postal addresses found by Apple's data detector, handles, and the personal names Apple's name tagger finds are replaced by placeholders, unredacted text exists only in memory, and a capture that cannot be redacted is stored without text. The project's own training corpora pass the same redaction before any run ([section 31](31-privacy-consent-and-legal-notices.md)). |
| REQ-NO-COLLECTION | The developer receives no user data: no account, analytics, telemetry, crash content or captured text, until a user explicitly opts into Premium. |
| REQ-SENSITIVE-BY-DEFAULT | Everything a user marks, the OK samples collected with the marks, the filters the user writes, the site documents they import, and what is trained from them, including the trained and suggested filters of their personal models, is handled as data that can reveal their political opinions: it stays under the user's control, which means on their devices and, for the captures and feedback events only, while Premium capture sync is on, in their own private iCloud database ([ADR-0063](adr/0063-icloud-syncs-only-collected-data.md)); it is excluded from backups, is never summarized for anyone else, and reaches anyone else, or any place outside that boundary, only by a transfer the user confirms each time ([section 31.1](31-privacy-consent-and-legal-notices.md#sensitive-by-default)). |
| REQ-DATA-VISIBILITY | Premium users can view collected rows, remove any row before export, see collection counts and their changes, and set retention on each device ([section 9](09-data-architecture.md#retention-policy)). Automatic retention is off by default; only the user's confirmed policy enables removal after a positive number of days. Premium export sends exactly the rows and filters last confirmed in its preview, in bounded batches without a whole-snapshot cap or forced data loss. After Premium access expires, retained rows stay visible and removable and provider erasure remains available; this grants no new collection, capture sync, export or training (REQ-PREMIUM-DATA-TRAINING). |
| REQ-INFORMED-CONSENT | Before first use the user accepts one mandatory agreement (Terms of Use, Privacy Policy and a plain-language summary) that describes everything the shipped release does, including that the filters they write (and, in R2+ Premium builds, what they mark) can reveal their political views. Missing, outdated or withdrawn acceptance blocks reading, filtering, capture and transfers, not existing-data erasure or retention controls. There is no other agreement; data leaves the user's devices only by a transfer confirmed each time (REQ-TRANSFER-CONSENT). The app shows the license notices and states that model results can be wrong ([section 31.5](31-privacy-consent-and-legal-notices.md#315-notices-and-consent-before-first-use)). |
| REQ-FREE | unpolar is free to download and use, permanently. Local filtering, inference, user filters, dim/reveal, model choice and compatible model import never require payment or an account, at their scheduled releases. All collection and fine-tuning features require Premium (REQ-PREMIUM-DATA-TRAINING); the free app offers no self-hosted training workflow. |
| REQ-MODEL-ATOMIC | Switching or rolling back a model activates a compatible model weights file, tokenizer, calibration file and runtime tuple atomically; a failed activation keeps the previous tuple. |
| REQ-ONE-TRAINING | Each starting model and personal adaptation that unpolar's pipeline produces is trained once, on the Mac model. Every iPhone and iPad model that pipeline produces is derived from a trained Mac model and keeps its architecture: the same decoder weights with a trimmed vocabulary, or a student distilled from the Mac model's answers. It records its parent and is never trained on labels itself. |
| REQ-MEASURED-RELEASE | Every model that unpolar's training pipeline trains (a dataset-tuned starting model, a personal model, and the iPhone and iPad model derived from either) is measured before release against its original: the starting model the run trained from, on the same profile. The measurement uses only labels that exist before the run and that nobody assigns for it: examples kept out of training and calibration (for a personal model, complete pairs of the user's own marks and the OK samples collected with them), and the published labels of an approved public test suite that no model is trained on. The pipeline releases a trained model only when the measurement shows, at a fixed confidence and within a fixed margin, that it is no worse than its original; it writes no release for a model that fails that test or that it could not measure, says which statistic failed, and has no override. This holds for the project's runs, self-hosted runs and Premium alike. Each released model carries its measurement record, which the app shows; importing a model never requires one (REQ-USER-MODELS), and a model's answers remain predictions ([section 8.9](08-ml-architecture.md#89-measurement-against-the-original), [ADR-0047](adr/0047-measured-training-and-premium-model-history.md)). |
| REQ-MODEL-COMPARISON | A training run that is given earlier releases the same pipeline trained for the same user (in Premium, every release it delivered to that user and still keeps; in a self-hosted run, the release files the user passes) measures each of them that qualifies (section 8.9) and the new model on the same test examples and the same public test suite, and reports for each gated statistic whether the new model is better, worse or not distinguishable at a fixed confidence. A release that does not qualify, or cannot be measured, is reported as not compared and never stops the run. It names the previous release and the earlier release that measured best. The comparison is written into the measurement record and the run report, which the app shows. It never decides whether a model is released (REQ-MEASURED-RELEASE), imported (REQ-USER-MODELS) or activated (REQ-PREMIUM-MODEL-HISTORY) ([section 8.9](08-ml-architecture.md#89-measurement-against-the-original), [ADR-0048](adr/0048-compare-with-earlier-releases.md)). |
| REQ-COMMERCIAL-USE | Every model, dataset and corpus that the app ships, or that the project's training or derivation runs read, is usable commercially as published, with nobody's approval, and is approved in the license register ([section 14](14-licensing-strategy.md#commercial-use-register)). Anything that would need a legal opinion, a third party's statement or a conditional statutory exception is excluded. |
| REQ-EFFICIENCY | unpolar does not noticeably drain the battery or slow browsing: per-item latency for the active filters stays within the owner's 5 s at p95 on every required device, and memory, energy and Safari responsiveness within measured per-device budgets ([section 29](29-device-performance.md)); a post undecided when the user's timeout runs out stays visible, the visible posts are asked first, the three posts below the screen right after them and at most the window's posts below the screen in all, every post that went through inference is cached, dimmed or not, and the user sets the timeout, that number of posts and the result cache size within hard limits ([section 29.9.1](29-device-performance.md#2991-per-post-wait-deadline-window-and-decision-cache), [ADR-0057](adr/0057-five-seconds-per-post.md)). |
| REQ-RUNTIME-PROMPTS | No model carries a baked task: every request is built at run time from the active filters in basal's prompt format 2, with the item text as the state and one filter's question and answer options, and the answer is read from the option codes. The item text is bounded only by the capture window, never shortened for speed, and every model that can be activated holds the longest allowed filter's prompt with a state at that window, so no filter is ever cut to fit. When the device is slow, unpolar delays, pauses or leaves items visible; it never skips a filter or shortens a question ([section 30.5](30-inference-placement.md#305-filters-at-inference)). |
| REQ-BASAL-MODELS | unpolar ships, runs, fine-tunes and derives only basal models: basal models as published, and models derived from one with the same architecture, tokenizer family and prompt format (an adapter fused into its weights, a trimmed vocabulary or a distilled student) whose lineage names its basal base. On the device the app runs basal's prompt-format-2 contract in its own Swift runtime, verified against the basal engine; off the device, fine-tuning and calibration use the basal engine's own tools ([ADR-0032](adr/0032-basal-runtime-prompts.md)). |
| REQ-DEVICE-FLOOR | Apple distribution offers unpolar (via TestFlight in R1 and App Store post-R1, [ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md)) only on Apple silicon Macs and on iPhones and iPads at Apple's gaming performance tier (iPhone 15 Pro class and later, M1 and later iPads), with deployment target 26.0. The restriction is made only through distribution settings: the app never checks the device or shows a not-supported message after install. Caps and budgets are measured on the required floor devices (`floor-mobile` — `iPad Air M3` or `iPhone Air`, [ADR-0065](adr/0065-single-mobile-floor-device.md) — plus `floor-mac`, `MacBook Air M4`). |
| REQ-OPEN-SOURCE | All unpolar code is open source under Apache-2.0, in the product, architecture, inference, sites and training (R2+) repositories, except Premium (collection and training product implementations, the service and its in-app package), which is closed. The app built from the product repository and its pinned dependencies is complete without Premium and without the training repository ([ADR-0036](adr/0036-separate-training-repository.md), [ADR-0037](adr/0037-inference-repository.md), [ADR-0038](adr/0038-site-plugins-repository.md), [ADR-0064](adr/0064-architecture-review-hardening.md), [ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md)). |
| REQ-PREMIUM-SAME-TOOLS | Premium trains with the same open-source framework, the same measurement against the original (REQ-MEASURED-RELEASE) and the same device checks as self-hosted training, and delivers the resulting models with their trained and suggested filters and their measurement records; it adds no measurement, margin or model choice of its own. It keeps the data a user uploaded, the releases it delivered to that user and the reports of its runs, until the user asks from the app for their removal; the weights of a model it withheld are deleted when the run ends. |
| REQ-PREMIUM-MODEL-HISTORY | A Premium user sees in the app every model release Premium delivered to them and still keeps, each with its date, trained filters and measurement record, and can activate any of them on each device, including one that measured lower than another or than the model the device runs. The app also shows, from the newest run, how each kept release measured on the same test examples as the newest model, and which earlier release is the previous and which measured best (REQ-MODEL-COMPARISON). Premium neither activates nor withholds a delivered release because of how it measured against another delivered release; activation stays explicit, per device and atomic (REQ-MODEL-ATOMIC). A model withheld under REQ-MEASURED-RELEASE was never delivered and is not in the history. The user can remove one release or all of them; the digest and values that later records hold about a removed release stay until those are removed too ([section 8.10](08-ml-architecture.md#810-one-training-derived-ios-model) rule 8). |
| REQ-USER-MODELS | In R2 any user can import basal-derived models they trained or obtained outside unpolar, without payment, an account or approval from us. The Mac model and iPhone/iPad model are independent choices. Each import passes the versioned model import contract published by the inference repository: basal decision conformance, profile caps, runtime envelope, numerical validity, manifest and signature checks, repeated on the device. No producer, fork or report widens admission. Model import grants no collection or training access; unpolar offers those only in Premium (REQ-PREMIUM-DATA-TRAINING). The open-source training framework remains a reusable dependency, not a free in-app workflow ([section 30](30-inference-placement.md), [section 8.11](08-ml-architecture.md#811-open-source-training-framework)). |

## 2.1 The two operating modes

**[user requirement, 2026-12-06 UTC]** The free app remains complete for
local filtering (REQ-FREE). Collection and fine-tuning belong only to Premium
(REQ-PREMIUM-DATA-TRAINING), first eligible in R2 after the talk, or later.
All Premium product code, including its in-app part, stays closed in
`github.com/bajor/unpolar-premium`. The product, inference, sites and reusable
training framework repositories remain Apache-2.0 (REQ-OPEN-SOURCE); no license
change is implied by moving a product feature behind Premium.

### Mode A: Free local filtering

The user installs the app and extension, writes filters, chooses sites,
runs inference locally and reveals content. Model import, choice and rollback,
and imported site documents follow their free release
schedule in [section 25.4](25-roadmap.md#254-releases-after-bootstrap).
No account with us, commercial backend or subscription is required.
The free app collects no training rows, shows no minus/undo controls and
provides no export or fine-tuning workflow. Users can still import models
obtained elsewhere and share their own artifacts (REQ-USER-MODELS).

### Mode B: Premium collection and training (R2 or later)

Premium adds the complete collection and training workflow, including local
collection that never leaves the device. Buying Premium does not enable
collection or authorize any transfer: the user chooses collection separately
and confirms every export or upload. The closed package owns capture UI,
row storage, capture sync, export and orchestration. It calls the same pinned
open-source training framework and inference checks rather than duplicating
training or measurement.

Premium's models run locally. Every trained model is measured against its
original, delivered only when it passes, and compared with earlier delivered
releases without that comparison deciding activation or release
(REQ-MEASURED-RELEASE, REQ-MODEL-COMPARISON). The user explicitly activates a
release on each device and can return to any delivered release
(REQ-PREMIUM-MODEL-HISTORY). Existing-data visibility and erasure survive
Premium expiry. The exact boundary and loss-of-access behavior are defined
once by REQ-PREMIUM-DATA-TRAINING.

## 2.2 The boundary that lets both modes share one app

**[design choice]** Inference consumes the same model format regardless of
its producer. The free host exposes inert contracts; the closed Premium
package supplies the collection and training implementations only in an
eligible R2+ build. A provider is an execution location, not a free tier.

- `TrainingExportSink`: Premium sends the consented preview to the selected
  file, iCloud Drive or HTTPS destination. Every implementation requires
  Premium access and transfer consent, even for a local file.
- `ModelArtifactSource`: the free model-import path accepts a compatible
  external artifact at its scheduled release; Premium also supplies its
  delivered releases. Import never grants collection or training access.

```text
Legend: --> data flow; [ ] contract; braces name the product tier.

{Premium R2+} collection --> preview --> [TrainingExportSink]
                                              |
                                    training and measurement
                                              |
                                              v
{Free or Premium} local inference <-- [ModelArtifactSource]
```

The inference implementation is shared. **[design choice, amended by
ADR-0064]** Because minus/undo controls and OK-sample pools execute inside
the Safari Web Extension (TypeScript) while storage, capture sync, StoreKit
2 entitlement checks and export orchestration execute in Swift,
`unpolar-premium` composes across a **two-language boundary**: a closed
Swift package (using on-device StoreKit 2 `Transaction.currentEntitlements`
JWS verification cached in App Group for offline native-write checks) plus a
closed TypeScript extension plugin package and private entitlements overlay.
The public open-source build from `github.com/bajor/unpolar` contains zero
StoreKit, CloudKit or collector code; the R2+ App Store freemium binary
assembled in `github.com/bajor/unpolar-premium` runtime-gates all Premium paths
behind entitlement and consent checks (`OSS-01`, `FREE-01`, `REL-01`). The
public host never depends on the closed package
([section 7](07-module-catalog-contracts.md)).

## 2.3 What is V1, an interface, or future-only

V1 denotes the free product, not every feature of R2. Release and tier are
separate dimensions ([section 25.4](25-roadmap.md#254-releases-after-bootstrap)).

| Element | Status |
|---|---|
| Local inference, user filters, dim/reveal, bundled sites and defaults | Free R1 |
| Model import/choice/rollback, imported site documents | Free, deferred to R2 after the talk |
| Collection, minus/undo, OK samples, capture storage/sync, retention and statistics | Premium only, R2 or later |
| Export/upload, clustering, fine-tuning, trained-model derivation and measurement, suggestions and retraining | Premium only, R2 or later |
| Premium billing, access checks, consent UI and delivered-model history | Premium only, R2 or later |
| Reusable training framework and shared contracts | Implementation dependencies, not free collection/training product features |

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

This orchestration is **not** built in R1 or the free product. It is
described here only as R2+ Premium context (where Premium also allows
subscribers to export a confirmed snapshot to a local file for standalone
use with the Apache-2.0 `local-training` CLI) to show that the dataset
revision model already accommodates it with no restructuring.
