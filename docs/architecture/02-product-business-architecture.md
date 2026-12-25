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
Model import (BYOM), Core ML ANE, and imported site documents are deferred to
R3 (gated by `BYOM-01`, after the talk or earlier if R2 finishes ahead of
schedule, [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md));
full CUDA engine builds and the project's open model tuning are R4; and no
release has Premium, data collection or iCloud sync
([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)); the requirements below that describe deferred features
stay their intent, and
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

**[user requirement, 2026-12-21 UTC]** unpolar has no Premium features and
collects no data from its users, in any release: no paid tier, no
collection of what the user browses or marks, no export, no iCloud sync and
no training on a user's data. In R4 the project itself fine-tunes models on
openly licensed public datasets with its public training framework and
publishes every release with what is needed to repeat it; the user downloads
a release file, imports it and chooses in the app which model each device
runs ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
From R3 (after `BYOM-01` closes and `ENG-05` replaces llama.cpp; scheduled after
the June 2027 talk, or earlier if R2 finishes ahead of schedule per
[ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)), any user can
also plug in **any custom dense model** (not only `basal`) on iOS/iPadOS and
macOS provided it passes the device, memory, file-size, context, latency, safety
and decision-contract criteria of
[section 36](36-custom-model-verification-and-import.md) (gated by the hard R3
pre-implementation design blocker
[BYOM-01](r2-delivery/tasks/BYOM-01-custom-model-verification-architecture.md));
[ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)
records that change. Every model the app runs from R3 (BYOM) is dense: a
mixture-of-experts model is refused at import **[user requirement,
2026-12-24]** ([ADR-0082](adr/0082-dense-models-only-no-moe.md)).

### Model choice

1. **Bundled, project or custom model:** stock basal without unpolar
   fine-tuning (`basal-omni-pico` on Mac and `pico-t` on iPhone and iPad, the
   R1 defaults); from R4, a basal model the project tuned on openly licensed
   public datasets and published with its datasheet, model card, run report
   and measurement record (REQ-OPEN-TRAINING); or, from R3 after `BYOM-01`,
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

### Open model tuning (R4)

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
[ADR-0055](adr/0055-inference-only-until-dss-2027.md); moved to R3, 2026-12-24,
[ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)]** Besides the sites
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
stay on their device in R2, R3, and R4 too
([ADR-0056](adr/0056-filters-stay-on-their-device.md)).

**[user requirement, 2026-12-07; extended 2026-12-09; amended 2026-12-11 and
2026-12-21]** Sites, filters, settings and model choices stay on each device.
Nothing syncs in any release, and no release uses iCloud sync
(REQ-CONFIG-SYNC, [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).

### Apple app acceptance criteria

**[2026-12-06]** In R1 only the first criterion and the mandatory agreement
apply; the rest are deferred with the scope they describe
([ADR-0055](adr/0055-inference-only-until-dss-2027.md)).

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
| REQ-MODEL-CHOICE | The bundled stock defaults, the project's openly tuned releases (R4, REQ-OPEN-TRAINING) and compliant imported models (R3, REQ-USER-MODELS) are complete choices; the user chooses in the app, separately on each device, which one runs, and a project release reaches the app only as a file the user imports, never by a download the app makes ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)). |
| REQ-PERSONAL-OPTIN | **Withdrawn** ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): Personal adaptation on a user's data. No release delivers it; the ID stays defined only so that earlier records resolve, and no test or current document may cite it as a requirement. |
| REQ-MINUS-UNDO | **Withdrawn** ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): The minus and undo controls and OK samples. No release delivers it; the ID stays defined only so that earlier records resolve, and no test or current document may cite it as a requirement. |
| REQ-PREMIUM-DATA-TRAINING | **Withdrawn** ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): Premium managed cloud personal training, provider upload, billing and delivered-model history. No release delivers it; the ID stays defined only so that earlier records resolve, and no test or current document may cite it as a requirement. |
| REQ-COLLECTION-CHOICE | **Withdrawn** ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): The choice to collect what the user marks. No release delivers it; the ID stays defined only so that earlier records resolve, and no test or current document may cite it as a requirement. |
| REQ-REVEAL-PRECEDENCE | Content stays revealable; stale results cannot override later reveal/disable decisions. |
| REQ-SITE-CHOICE | The user chooses which supported sites unpolar filters. Each supported website resolves to one effective plugin: the bundled plugin that matches it, otherwise the one imported document that matches it. Each effective plugin is turned on or off separately, in the extension popup or the app, and is on by default: a bundled site, a site added by an update and a successfully imported site all start on. An explicit choice to turn a site off is kept through updates, and a bundled plugin that replaces an imported site the user turned off starts off on a device that holds that off. A bundled plugin replaces an imported document whole when it matches any of the document's hosts, and the app names the document's hosts that no bundled plugin covers. A site that is on runs only while the agreement is accepted, filtering is on and Safari allows unpolar on that site; a site that is on with no active filter dims nothing. On a site that is off, or while filtering is off, unpolar reads, classifies and dims nothing, and turning a site off reveals its dimmed content on open pages: at once when done in the extension popup, and, when done in the app, before the page next dims anything after Safari returns to the foreground. A bundled site plugin is reviewed code in the signed extension; an imported one is a document the user pastes (REQ-IMPORTED-SITES). The app downloads neither ([section 6](06-plugin-architecture.md#choosing-sites), [ADR-0041](adr/0041-sites-on-by-default.md)). |
| REQ-IMPORTED-SITES | The user can add a site unpolar ships no plugin for by pasting one declarative site document into the app, and in no other way: the app fetches nothing, updates nothing, keeps no index of documents, and no imported text is evaluated, compiled or injected as code; bundled code in the extension interprets it. The app decodes the document strictly, enforces the fields, limits and selector grammar of [section 6](06-plugin-architecture.md#the-site-document), refuses patterns that overlap another plugin's, shows the name, every pattern, every selector and the digest with the statement that the app checked the document's format and not where it came from, and saves it only after the user confirms. The name comes from the document and the user cannot change it; identity is the document's SHA-256, so changed text is a different site. An imported site starts on (REQ-SITE-CHOICE), needs Safari's access for its own hosts, and is then read and filtered exactly like a bundled one. Removing it reveals what it dimmed and removes its filters after saying how many. The project publishes site documents in its sites repository, where the app's link points; publishing one presets no filter, because a document only says which page elements are read ([ADR-0035](adr/0035-imported-site-plugins.md), [ADR-0038](adr/0038-site-plugins-repository.md)). |
| REQ-SYSTEM-LABELING | **Withdrawn** ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): Turning a user's collected rows into training examples and suggested filters. No release delivers it; the ID stays defined only so that earlier records resolve, and no test or current document may cite it as a requirement. |
| REQ-USER-FILTERS | The user writes their own filters for the domains of their sites. A registrable domain, the host's public suffix plus one label (`www.example.com` gives `example.com`), has 0 or 1 filter, on every platform, holding up to **three** questions on iPhone and iPad and up to **nine** on the Mac ([ADR-0066](adr/0066-three-ios-nine-macos-questions.md)), kept on the device that runs it and never synced ([ADR-0056](adr/0056-filters-stay-on-their-device.md)): a second filter for a domain is refused, naming the one it holds, and the user may replace that one after confirming ([section 30.5](30-inference-placement.md#305-filters-at-inference), [ADR-0045](adr/0045-one-filter-per-domain.md)). Each question is written in the user's words with 2 to 5 answer choices the user edits, the answers that hide an item, one or several, and a threshold ([ADR-0042](adr/0042-site-filters-with-answer-choices.md)). Every visible item on a site that is on is asked the questions of its page's domain's filter in order when that filter is on, stopping early as soon as one covers it; an item is covered when, for any question, the probability of its hiding answers is above its threshold, and the app shows which filter and question covered it. The app starts with no filter; the app presets and imposes no filter and offers example filters only as editable templates. A change of the hiding answers or the threshold applies without new inference, a change of the question or of its answer choices is asked again, and reordering the answers keeps the hiding answers ([ADR-0033](adr/0033-user-filters-with-gates.md), [ADR-0042](adr/0042-site-filters-with-answer-choices.md)). |
| REQ-CONFIG-SYNC | Nothing syncs, in any release: no CloudKit container, entitlement, subscription, record type or sync setting, and no agreement mentions iCloud sync. Site switches, imported site documents, filters, decision settings and model choices stay on the device where they were set. Choosing a model file from iCloud Drive in the system file picker is not sync ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)). |
| REQ-LOCAL-INFERENCE | Runtime inference stays on the user's supported device and fails open when unavailable. |
| REQ-DETERMINISTIC-INFERENCE | **Withdrawn** ([ADR-0083](adr/0083-withdraw-deterministic-inference.md)): Bit-identical repeated inference readouts on one device. No release delivers it; the ID stays defined only so that earlier records resolve, and no test or current document may cite it as a requirement. |
| REQ-ENCRYPTED-TRANSIT | **Withdrawn** ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): Encrypted transit of training exports, provider traffic and app-controlled model delivery; the app transfers none of them. No release delivers it; the ID stays defined only so that earlier records resolve, and no test or current document may cite it as a requirement. |
| REQ-TRANSFER-CONSENT | **Withdrawn** ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): Consent to transfer collected data to an external destination. No release delivers it; the ID stays defined only so that earlier records resolve, and no test or current document may cite it as a requirement. |
| REQ-PII-REDACTION | The project's training corpora pass `local-training scrub` before any run: links, e-mail addresses, phone numbers and postal addresses found by Apple's data detector, handles, and the personal names Apple's name tagger finds are replaced by placeholders; the training repository owns this configuration. The app stores no captured content to redact ([section 31.3](31-privacy-consent-and-legal-notices.md#313-project-training-corpora), [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)). |
| REQ-NO-COLLECTION | The developer receives no user data, in any release: no account, analytics, telemetry, crash content, browsed or marked content and no model feedback. The app keeps no content the user browses beyond the decision cache ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)). |
| REQ-SENSITIVE-BY-DEFAULT | The filters the user writes and the site documents they import are handled as data that can reveal their political opinions: they stay on the device where they were made, are excluded from backups, are never summarized for anyone else and never leave the device ([section 31.1](31-privacy-consent-and-legal-notices.md#sensitive-by-default)). |
| REQ-DATA-VISIBILITY | **Withdrawn** ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): Viewing, counting, retaining and exporting collected rows. No release delivers it; the ID stays defined only so that earlier records resolve, and no test or current document may cite it as a requirement. |
| REQ-INFORMED-CONSENT | Before first use the user accepts one mandatory agreement (Terms of Use, Privacy Policy and a plain-language summary) that describes everything the shipped release does, including that the filters they write can reveal their political views and that unpolar collects nothing. Missing, outdated or withdrawn acceptance blocks reading and filtering, not local reset. There is no other agreement. The app shows the license notices and states that model results can be wrong ([section 31.5](31-privacy-consent-and-legal-notices.md#315-notices-and-consent-before-first-use)). |
| REQ-FREE | unpolar is free to download and use, permanently, and has no paid tier, subscription or account in any release. Local filtering, inference, user filters, dim/reveal, own Rust engine (R2), model choice, compliant custom dense model import (including non-basal models in R3 per [section 36](36-custom-model-verification-and-import.md)) and the project's openly tuned models (R4) never require payment or an account ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)). |
| REQ-MODEL-ATOMIC | Switching or rolling back a model activates a compatible model weights file, tokenizer, calibration file and runtime tuple atomically; a failed activation keeps the previous tuple. |
| REQ-ONE-TRAINING | Each starting model that unpolar's pipeline produces is trained once, on the Mac model. Every iPhone and iPad model that pipeline produces is derived from a trained Mac model and keeps its architecture: the same decoder weights with a trimmed vocabulary, or a student distilled from the Mac model's answers. It records its parent and is never trained on labels itself. |
| REQ-MEASURED-RELEASE | Every model that unpolar's training pipeline trains (a dataset-tuned starting model and the iPhone and iPad model derived from it) is measured before release against its original: the starting model the run trained from, on the same profile. The measurement uses only labels that exist before the run and that nobody assigns for it: items of the public datasets kept out of training and calibration, with their published labels, and the published labels of an approved public test suite that no model is trained on. The pipeline releases a trained model only when the measurement shows, at a fixed confidence and within a fixed margin, that it is no worse than its original; it writes no release for a model that fails that test or that it could not measure, says which statistic failed, and has no override. Each released model carries its measurement record, which the app shows; importing a model never requires one (REQ-USER-MODELS), and a model's answers remain predictions ([section 8.9](08-ml-architecture.md#89-measurement-against-the-original), [ADR-0047](adr/0047-measured-training-and-premium-model-history.md)). |
| REQ-MODEL-COMPARISON | A training run that is given the project's earlier releases of the same profile measures each of them that qualifies (section 8.9) and the new model on the same test items and the same public test suite, and reports for each gated statistic whether the new model is better, worse or not distinguishable at a fixed confidence. A release that does not qualify, or cannot be measured, is reported as not compared and never stops the run. It names the previous release and the earlier release that measured best. The comparison is written into the measurement record and the run report, which the app shows. It never decides whether a model is released (REQ-MEASURED-RELEASE), imported (REQ-USER-MODELS) or activated (REQ-MODEL-CHOICE) ([section 8.9](08-ml-architecture.md#89-measurement-against-the-original), [ADR-0048](adr/0048-compare-with-earlier-releases.md)). |
| REQ-COMMERCIAL-USE | Every model, dataset and corpus that the app ships, or that the project's training or derivation runs read, is usable commercially as published, with nobody's approval, and is approved in the license register ([section 14](14-licensing-strategy.md#commercial-use-register)). Anything that would need a legal opinion, a third party's statement or a conditional statutory exception is excluded. |
| REQ-EFFICIENCY | unpolar does not noticeably drain the battery or slow browsing: per-item latency for the active filters stays within the owner's 5 s at p95 on every required device, and memory, energy and Safari responsiveness within measured per-device budgets ([section 29](29-device-performance.md)); a post undecided when the user's timeout runs out stays visible, the visible posts are asked first, the three posts below the screen right after them and at most the window's posts below the screen in all, every post that went through inference is cached, dimmed or not, and the user sets the timeout, that number of posts and the result cache size within hard limits ([section 29.9.1](29-device-performance.md#2991-per-post-wait-deadline-window-and-decision-cache), [ADR-0057](adr/0057-five-seconds-per-post.md)). |
| REQ-RUNTIME-PROMPTS | No model carries a baked task: every request is built at run time from the active filters in basal's prompt format 2, with the item text as the state and one filter's question and answer options, and the answer is read from the option codes. The item text is bounded only by the capture window, never shortened for speed, and every model that can be activated holds the longest allowed filter's prompt with a state at that window, so no filter is ever cut to fit. When the device is slow, unpolar delays, pauses or leaves items visible; it never skips a filter or shortens a question ([section 30.5](30-inference-placement.md#305-filters-at-inference)). |
| REQ-BASAL-MODELS | For R1 and for project-shipped or project-trained defaults, unpolar ships, runs, fine-tunes and derives basal models (`basal-omni-pico` and `pico-t`, and models derived from a registered basal base with the same architecture, tokenizer family and prompt format). On the device the app runs basal's prompt-format-2 contract in its own Swift runtime, verified against the basal engine; off the device, project fine-tuning and calibration use the basal engine's own tools ([ADR-0032](adr/0032-basal-runtime-prompts.md)). From R3, user-imported models are no longer restricted to basal lineage and may use any dense model passing the qualification criteria of [section 36](36-custom-model-verification-and-import.md) (`REQ-USER-MODELS`, [ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md), [ADR-0082](adr/0082-dense-models-only-no-moe.md), [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)). |
| REQ-DEVICE-FLOOR | Apple distribution offers unpolar (via TestFlight in R1 and App Store post-R1, [ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md)) only on Apple silicon Macs and on iPhones and iPads at Apple's gaming performance tier (iPhone 15 Pro class and later, M1 and later iPads), with deployment target 26.0. The restriction is made only through distribution settings: the app never checks the device or shows a not-supported message after install. Caps and budgets are measured on the required floor devices (`floor-mobile` — `iPad Air M3` or `iPhone Air`, [ADR-0065](adr/0065-single-mobile-floor-device.md) — plus `floor-mac`, `MacBook Air M4`). |
| REQ-OPEN-SOURCE | All unpolar code is open source under Apache-2.0, in the product, architecture, inference, sites and training (R4) repositories; there is no closed repository. The app built from the product repository and its pinned dependencies is complete without the training repository ([ADR-0036](adr/0036-separate-training-repository.md), [ADR-0037](adr/0037-inference-repository.md), [ADR-0038](adr/0038-site-plugins-repository.md), [ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md), [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)). |
| REQ-PREMIUM-SAME-TOOLS | **Withdrawn** ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): Premium training with the public framework. No release delivers it; the ID stays defined only so that earlier records resolve, and no test or current document may cite it as a requirement. |
| REQ-OPEN-TRAINING | From R4, the project trains models only on openly licensed public datasets approved in the [register](14-licensing-strategy.md#commercial-use-register), only with the public framework `github.com/bajor/unpolar-post-training` at a published tag, and never on a user's data. Every release it publishes carries the framework tag, the recipe and constants, the dataset revisions and digests, the run report, the measurement record, a datasheet and a model card, so anyone can repeat the run; a release missing one of them is not published ([section 8.8](08-ml-architecture.md#88-open-model-tuning-on-public-datasets), [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)). |
| REQ-PREMIUM-MODEL-HISTORY | **Withdrawn** ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): The history of models Premium delivered to a user. No release delivers it; the ID stays defined only so that earlier records resolve, and no test or current document may cite it as a requirement. |
| REQ-USER-MODELS | In R3 (after the hard R3 design blocker `BYOM-01` closes, [ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md), [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)), any user can import **any custom dense model** (basal-derived or non-basal) they trained or obtained outside unpolar, without payment, an account or approval from us. The Mac model and iPhone/iPad model are independent choices. Each import passes the multi-layer qualification and admission contract published by `unpolar-inference` and specified in [section 36](36-custom-model-verification-and-import.md): file caps (`<= 572 MiB` iOS / `<= 858 MiB` macOS), hard handler peak memory (`<= 124 MiB` iOS / `<= 730 MiB` macOS, [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)), read-only `mmap` with no `mlock`/repacking, zero executable code (App Review 2.5.2), context and `PromptFitPort` compliance, declarative decision-contract conformance, numerical validity, latency and crash-safe on-device probing, manifest integrity, explicit provenance disclosure, and a dense architecture: a mixture-of-experts (MoE) model is refused ([ADR-0082](adr/0082-dense-models-only-no-moe.md)). No producer, fork or report widens admission. Project-signed releases retain Ed25519 signature verification (`MODEL-06`); user-imported external models require explicit user confirmation and carry an explicit provenance badge ([section 30](30-inference-placement.md), [section 36](36-custom-model-verification-and-import.md)). |

## 2.1 One free product

<a id="21-the-two-operating-modes"></a>

**[user requirement, 2026-12-21 UTC; amended 2026-12-24 UTC by ADR-0083 and ADR-0084]**
unpolar has one mode: the free, Apache-2.0 app built from
`github.com/bajor/unpolar` and its pinned open-source dependencies. R1 filters
on the device with the user's own filters. R2 ships the project's own Rust
engine (replacing llama.cpp before the June 2027 talk; deterministic inference
is withdrawn by [ADR-0083](adr/0083-withdraw-deterministic-inference.md)). R3
adds compliant custom dense model import (BYOM), Core ML ANE, and imported site
documents. R4 adds full CUDA builds and the models the project tunes in the
open on public datasets, published as release files the user can import. No
release has a paid tier, an account, a closed repository, data collection,
export or iCloud sync
([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)). Until 2026-12-21 this section described a free mode and a
Premium mode.

## 2.2 How models reach the app

<a id="22-the-boundary-that-lets-both-modes-share-one-app"></a>

**[design choice, amended by ADR-0081]** The app reads models from three
places: the bundled defaults, a project release file the user imported and
an external model the user imported. `ModelArtifactSource` is the one import
path for both kinds of file; it runs the same checks on each
([section 36](36-custom-model-verification-and-import.md),
[section 32.4](32-secure-training-model-delivery.md#324-signed-release-and-trust)).
The app makes no network request for a model.

```text
Legend: --> a file or model moves; [ ] contract; { } where it runs.

{project, R4} public datasets --> unpolar-post-training --> signed release
                                                                |
                                   public Hugging Face + website (track D)
                                                                |
                                                the user downloads the file
                                                                |
{device} file picker or AirDrop --> [ModelArtifactSource + checks]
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
| Local inference, user filters, dim/reveal, bundled sites and `basal` defaults | R1 |
| Project's own modular Rust engine (`ENG-01`..`ENG-06`, `ENG-02a`, `FV-01`..`FV-03`, `PERF-13`; unblocked from `BYOM-01`, removing llama.cpp) | R2 (before the talk) |
| Custom dense model verification and import (any compliant basal or non-basal dense model, after `BYOM-01`), model choice and rollback, Core ML ANE (`ANE-01`), and imported site documents | R3 (after the talk, or earlier if R2 finishes ahead of schedule) |
| Full `windows-cuda`/`linux-cuda` engine builds (`ENG-R4-01`) and models the project tunes on openly licensed public datasets with the public framework, published with their run report, measurement record, datasheet and model card, and imported by the user (REQ-OPEN-TRAINING) | R4 |
| Premium, paid features, accounts, data collection, minus/undo, OK samples, collected-data screens, export, iCloud sync, personal training, suggested filters | None ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)) |

The training framework is never bundled inside the Apple app (`REL-01`).
