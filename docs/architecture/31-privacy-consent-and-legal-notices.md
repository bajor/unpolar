---
type: Architecture View
status: Proposed
---
# 31. Privacy, consent and legal notices

**[design choice]** Keep local inference and the agreement in 31.5; the
developer collects zero background data in any release, and receives zero user
data at all across R1–R7
([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
[ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md),
[ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)).
In R1–R6 the app stores no browsed or marked content; in R7 an explicit
per-device opt-in (`OFF` by default) stores user-marked pairs strictly locally
on the device, visible and exportable only by the user; and in R8 (sketch,
gated by `R8-01`), only an explicit user-purchased, per-run-consented one-time
automated training run transmits the previewed R7 export bundle over TLS 1.3
to an isolated ephemeral worker that executes the public R7 pipeline and
purges all uploaded and intermediate data immediately upon completion (`EPH-01`). The project's own corpora are cleaned before any
training run (31.3). Cleaning reduces exposure. It does not prove anonymity
or lawfulness.
**[verified]** GDPR requires lawful processing, data minimisation and appropriate
safeguards, not a particular PII detector or universally anonymous training data
([Articles 5, 6, 9, 25 and 32](https://eur-lex.europa.eu/eli/reg/2016/679/oj)).
This chapter owns the privacy rules. Section 9 owns storage, section 32 owns
release files, and section 20 owns the gates. This is a proposed design,
not legal clearance.

## 31.1 What the developer receives

**Zero background data in any release; zero user data at all across R1–R7**
(REQ-NO-COLLECTION, [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
[ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md),
[ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)).
No account, analytics, telemetry, advertising identifier, crash payload with
content, or background browsing/model feedback reaches the developer in any
release. In R1–R7 every byte unpolar reads or stores stays on the device where
it was made: nothing syncs (REQ-CONFIG-SYNC), R1–R6 export nothing, R7 exports
only via user-confirmed local self-export to a user-chosen destination, and
R1–R7 download no model
([section 32.4](32-secure-training-model-delivery.md#324-signed-release-and-trust)).
In **R8 (sketch)**, users who never buy an optional one-time paid training run
still transmit zero bytes to the developer; only an explicit user-purchased,
per-run-consented run transmits the previewed `r6-local-export.schema.json`
bundle for isolated ephemeral execution and immediate zero-retention purge
(`REQ-EPHEMERAL-TRAINING-TRANSFER`, `EPH-01`).

**[design choice]** Site plugins extract only an item's body text, never the
author's name, handle, avatar, profile link, reply target, timestamps or
engagement counts, within the
[capture window](09-data-architecture.md#capture-window) (BUDGET-04), and
hold it in memory only. Each plugin's golden fixtures assert the extracted
fields.

**[assumption]** The developer's controller role needs an operation-specific
assessment. No developer receipt does not itself settle that role. The user's
household exemption is not a blanket developer exemption. Section 31.9
defines the processing-authority check for the project's corpora.

**[user requirement, 2026-12-21 UTC; amended 2026-12-26 UTC by ADR-0088; design choice for the check]**
The App Privacy answer is **"Data Not Collected" across R1–R7**
([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
[ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)).
It holds only while the shipped app meets
[Apple's collection definition](https://developer.apple.com/app-store/app-privacy-details/),
including SDK behavior. When **R8** introduces optional one-time paid
automated training (`R8-01`, [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)),
`platform/apple/shared/legal/app-privacy.yaml` and `r7-release-assessment.yaml`
must be updated to disclose the optional user-initiated paid transfer and
payment verification accurately rather than claiming `"Data Not Collected"` for
R8. This label is not a GDPR exemption. SEC-01 observes network, filesystem
and diagnostics for egress; LEGAL-01 checks the label against that egress
inventory.

### Sensitive by default

**[user requirement, 2026-11-12, extended 2026-11-20, amended 2026-12-21 and 2026-12-26]**
The filters the user writes (a question such as "Is this Russian
propaganda?" says what they want to avoid), the site documents they
import (R5+, which sites they chose to filter), and any opted-in local pairs
and filter snapshots they collect (R7, `REQ-LOCAL-PAIR-COLLECTION`) can reveal
their political views, and unpolar cannot know in advance what a user will
write (REQ-SENSITIVE-BY-DEFAULT, gate PRIV-03). They are therefore handled as
special-category data (political opinions, GDPR art. 9), together with the
imported models, the two model-choice records, (R7+) `LocalCollectionChoice`
and `LocalPairStore`, and (R8) `PaidJobSession`, `PerRunTransferConsent`,
staged downloaded bundles, and personalized models: filter revisions,
imported-site revisions, imported models, model choices, R7 local pairs, and
R8 job/consent state.

1. **Stays on the device.** The boundary is who can read the data: only the
   user, on the device where it was made.
   - **iPhone and iPad:** the App Group container, with iOS Data Protection
     `complete` (readable only while the device is unlocked).
   - **Mac:** the App Group container too, never the app's private sandbox
     container: the Safari extension is a separate sandboxed process and can
     reach only the shared container. `complete` exists only on iOS. On Mac
     the volume's protection is FileVault if the user enabled it, which the
     app cannot enforce, so the agreement says so (31.5). **[assumption]** The
     Mac group identifier format (a team ID prefix) and
     `isExcludedFromBackup` for Time Machine need checking with the
     entitlements; PRIV-03 runs the journey on a Mac.
2. **Not in backups.** Every such file is excluded from iCloud Backup and
   computer backups (`isExcludedFromBackup`), because backups are on by
   default and would otherwise copy it off the device without the user acting.
3. **Stays under app protection until user-initiated R7 self-export or R8
   per-run-consented paid upload.** No release syncs or sends background
   sensitive data (`REQ-CONFIG-SYNC`, `REQ-NO-COLLECTION`). In R1–R6 nothing
   is exported; in R7, user-initiated self-export requires an exact preview
   and explicit user confirmation disclosing that exported files leave app
   protection and should stay strictly local on the user's machine for the
   offline local-only pipeline (never uploaded to external APIs or remote
   servers); in R8 (sketch), an optional one-time paid run
   requires a fresh explicit per-run GDPR Art. 9 transfer consent matching the
   exact preview digest before encrypted upload and immediate zero-retention
   purge (`EPH-01`, [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)).
4. **Never summarized for anyone else.** No statistics, counts or summaries of
   sensitive data ever leave the app (in R1+ Settings → **Advanced** renders
   aggregate device-local operational tuning counters from
   `Sensitive/inference-stats-g<N>.json` — zero browsing text, domains, filter
   names, or wall-clock timestamps — solely for the user on this device per
   [ADR-0097](adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md);
   in R7 the local pair counter and readiness indicator are rendered on-device
   exclusively for the user). Logs, diagnostics and crash reports never contain
   it: these types have no printable description.
5. **Deletable.** Local reset and removal in Settings delete the user's
   filters, sites, settings, local tuning statistics
   (incrementing `statsResetGeneration` in `DecisionSettings` and unlinking
   `Sensitive/inference-stats-g*.json`),
   (in R7+) opted-in `LocalPairStore` records and
   `LocalCollectionChoice`, and (in R8) `PaidJobSession`,
   `PerRunTransferConsent`, and staged R8 downloads on the device
   ([section 9](09-data-architecture.md#erasure-retention-and-undo)).

## 31.2 Redaction on the device before storage

Withdrawn for R1–R6 by [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md):
in R1–R6 the app stores no captured content, so nothing is redacted on the
device. Classification reads item text only in memory. In **R7**
([ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)),
opted-in local pairs stay strictly on the device in App Group `Sensitive/`
(never sent to the developer), and R7 personal pair labeling, fine-tuning, and
evaluation run strictly locally on the user's own machine with pinned local
open-weights models (zero external LLM APIs and zero pipeline uploads; users may
still optionally run `local-training scrub` locally for defense-in-depth). The
project's corpora are redacted as
[section 31.3](#313-project-training-corpora) describes, which holds the
redaction configuration.

## 31.3 Project training corpora

**[design choice, amended by [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)]** From R6 the project's corpora, openly
licensed public datasets approved in the
[register](14-licensing-strategy.md#commercial-use-register)
(REQ-OPEN-TRAINING), pass `local-training scrub`, a small Swift helper of
the training repository that its Python toolkit builds and calls on macOS
([ADR-0036](adr/0036-separate-training-repository.md)), before any training
or derivation run (REQ-PII-REDACTION, PRIV-01; LIC-01 fails a corpus
manifest without the scrub record). The training repository owns the
redaction configuration below; it waits for no app redactor. Civil Comments
is the only real-world text (section 14).

**Redaction configuration [user decision, 2026-11-12; handles and names added
on 2026-11-29, [ADR-0046](adr/0046-redact-handles-and-names.md)].** Three
finders run over each item's text, each created once per process and reused:

- One `NSDataDetector` with the `.link`, `.phoneNumber` and `.address`
  types finds URLs (`[URL]`), e-mail addresses, which it returns as
  `mailto:` links (`[EMAIL]`), phone numbers (`[PHONE]`) and postal
  addresses (`[ADDRESS]`)
  (**[verified]** [NSDataDetector](https://developer.apple.com/documentation/foundation/nsdatadetector),
  [email as mailto](https://nshipster.com/nsdatadetector/)).
  **[measured]** It replaced 47 of 47 planted values on all three floor
  devices, including ten Polish phone formats, ten addresses without
  diacritics and four rewritten with them, with no remainder after the
  rescan
  ([M-2026-11-26](measurements/2026-11-26-33-18-redaction/index.md),
  [M-2026-11-27](measurements/2026-11-27-floor-iphone/index.md)).
- One pattern finds handles (`[HANDLE]`): an `@` that does not follow a
  letter, digit or `_`, then letters, digits and `_`, with single `.` or
  `-` between them, written
  `(?<![\p{L}\p{N}_])@[\p{L}\p{N}_]+(?:[.\-][\p{L}\p{N}_]+)*`
  **[design choice]**. It matches `@jan_kowalski`, `@Ola.Nowak-1`,
  `@Zażółć` and the `@jack` of `.@jack`, and nothing in
  `jan@example.com` (**[verified]**
  [M-2026-11-29](measurements/2026-11-29-name-tagger-probe/index.md)).
- One `NLTagger` with the `.nameType` scheme and the `.omitWhitespace`,
  `.omitPunctuation` and `.joinNames` options finds personal names
  (`[NAME]`); organization and place names stay **[design choice]**. The
  helper never calls `requestAssets` (PRIV-01's lint rejects the call), so
  the tagger finds names only in a language whose scheme the Mac already
  holds. **[verified, floor Mac, a command-line process]** English had a
  scheme; Polish had none, and none arrived within 300 seconds of a
  request. The tagger found English names in running text and on their
  own, missed lowercase ones such as `elon musk`, found nothing in Polish
  and did not tag `[NAME]`
  ([M-2026-11-29](measurements/2026-11-29-name-tagger-probe/index.md)).
  **Names in Polish text therefore stay in the scrubbed corpus;** PRIV-01
  reports recall per class and language so that they stay visible.

The scrub merges overlapping ranges into their union, which takes the
placeholder of the first of its classes in the order data detector, handle,
name, so no part of an overlapping match survives: in `@John Smith` the
handle `@John` and the name `John Smith` become one `[HANDLE]`
**[design choice]**. It writes the placeholders in one pass, and its result
holds no match of any finder (PRIV-01's property test). Nothing else is
removed: ID numbers, names in Polish text and names the tagger misses stay.
The scrub record names the configuration (the detector types, the handle
pattern, the name scheme with its options) and the macOS build, because the
OS supplies the tagger's model, and holds counts of each kind of finding,
never text.

Kept out on purpose, to stay simple: patterns for ID numbers, name lists,
capitalization rules, loading other languages' name schemes, Foundation
Models, custom models and server-side tools
([ADR-0046](adr/0046-redact-handles-and-names.md) gives the reasons for
names). Any of them can be added later through PRIV-01's fixtures. The
DataDetection framework added in iOS 26 may replace `NSDataDetector` if it
is available on macOS and passes the same fixtures **[assumption:
unmeasured]**.

Consequence: a project model sees placeholders for links, e-mail addresses,
phone numbers, postal addresses, handles and the names the tagger finds,
including the names of public figures, and cannot learn which person a post
names; at run time it reads the unredacted text in memory on the user's
device.

**[assumption]** Article 6(1)(f) is a candidate, not established permission.
The project must substantiate this proposed legitimate-interest assessment:
1. *Interest:* train a filter that each user runs on their own device for
   their own browsing.
2. *Necessity:* real comments teach the derived model the language of real
   pages, which synthetic text alone does not; only Civil Comments is used,
   and only after the scrub.
3. *Balancing:* the platform's operator published the texts openly, without
   usernames; the corpus is not redistributed or shipped; the models output
   scores, not text.

**[design choice, 2026-12-01]** The project's GPU runs on these corpora
happen on rented RunPod machines
([ADR-0050](adr/0050-runpod-training-and-device-tests.md)), and the run
outputs derived from them are stored in private Hugging Face repositories
until a release is published to the project's public one (OPEN-01).
Both are processors: the 31.9 record names them, their Article 28 terms and
their international access before the first upload (DATA-01, RUN-01).

Publication, a licence and a scrub do not establish an Article 9 condition.
Synthetic text must avoid actual identifiable people; its name alone does not
establish that fact. Section 31.9 governs admission independently of LIC-01.

## 31.4 Annotators

Removed on 2026-11-14: nobody labels data, so the project has no annotators
and records no annotator data
([ADR-0029](adr/0029-llm-named-clusters-no-evaluation.md)).

## 31.5 Notices and consent before first use

**[user requirement, 2026-11-12, amended 2026-12-21 and 2026-12-26]** One
mandatory agreement before first use (REQ-INFORMED-CONSENT, gate LEGAL-01,
[ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
[ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md),
[ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md));
in R1–R7 there is no other agreement, and in R8 an optional paid automated
training run additionally requires a fresh, explicit per-run GDPR Art. 9
transfer consent (`EPH-01`) only if the user chooses to buy one.

1. **The agreement.** The first launch of the containing app shows a
   plain-language summary followed by the full Terms of Use and Privacy
   Policy (31.6), with one unticked box: "I have read the Terms of Use and
   Privacy Policy. I understand that the filters I write can reveal my
   political views and stay only on this device, and I agree to use unpolar
   on my device as described." The R1 agreement states that unpolar collects
   nothing and describes no collection, marks, personal models, custom model
   imports, exports, iCloud sync or Premium as a feature (while accurately
   describing R1's user-pasted declarative site documents per
   [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md);
   [ADR-0064](adr/0064-architecture-review-hardening.md)). Until the user
   accepts, the app shows only that screen and the Safari extension does
   nothing: it reads, classifies and stores nothing, and pages stay
   unchanged.
2. **The summary states at least:**
   - **In R1:**
     - unpolar reads item text only on active supported sites (bundled `X` and
       `Instagram` defaults, which the user can remove or restore, and any
       declarative JSON site document the user pastes into the app) that are on
       and allowed in Safari; unpolar does not review, fetch, or auto-update
       pasted site documents; every active site is on until the user turns it
       off, and a site turned off stays off
       ([section 6](06-plugin-architecture.md#choosing-sites),
       [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md));
       unpolar classifies text on the device, and on a site with no active
       filter it dims nothing;
     - the user writes the filters; unpolar sets none, filters can reveal
       political views and are protected as sensitive data (31.1), and each
       covered item shows which filter covered it;
     - the developer receives nothing (31.1); unpolar stores nothing you
       browse, and every site switch, filter and setting stays on this
       device;
     - filters are excluded from device backups; on a Mac files are
       protected by FileVault only if turned on;
     - model results can be wrong and any item can be revealed;
     - how to delete local settings/filters and how to withdraw.
   - **Added in R2–R6:** unpolar collects nothing; from R5 the user may import
     any compliant custom dense model
     ([section 36](36-custom-model-verification-and-import.md)), and from R6
     a release file the project published, all user-controlled without
     developer review; the app downloads no model.
   - **Added in R7:** the developer still collects nothing; an optional
     per-device toggle (`OFF` by default) lets the user save local pairs
     `(disliked_post, random_previous_ok_post, active_filters_snapshot)` up to
     cap `N` strictly on this device, inspect or delete them anytime, and
     self-export them locally after preview and explicit confirmation (warning
     that exported files leave app protection and should stay strictly local on
     the user's machine for offline local-only fine-tuning rather than being
     uploaded to external APIs or remote servers; [ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)).
   - **Added in R8 (sketch):** zero background collection and zero
     subscriptions; all R1–R7 features (including local DIY self-export and
     strictly local off-app fine-tuning) remain permanently free; only if the
     user buys an optional
     one-time paid automated training run and signs a fresh per-run GDPR Art. 9
     transfer consent does the app upload the previewed R7 export bundle over
     TLS 1.3 for isolated ephemeral execution and immediate zero-retention
     purge (`PAID-01`, `EPH-01`, [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)).
3. **Consent scope.** In R1–R7 everything the agreement describes works
   without another agreement because nothing is ever sent to the developer. An
   import (sections 6 and 36) or an R7 user-initiated local self-export (31.7)
   shows an exact preview and asks the user to confirm it; that confirmation is
   not a separate agreement. In R8, buying an optional one-time automated
   training run requires a separate, explicit per-run GDPR Art. 9 transfer
   consent (`EPH-01`) covering that single run's previewed bundle, named
   processors, and zero-retention purge.
4. **Consent record.** The `consent` module ([section 4](04-component-architecture.md#ownership-and-volatility))
   owns it. The app stores, on the device only, the agreement
   version, the SHA-256 of each document, the time and the app version. A
   changed document shows the agreement again at the next launch; the app and
   extension wait until the user accepts before reading or filtering. Local
   reset remains reachable.
5. **Withdrawal.** Withdrawing the agreement in Settings immediately revokes
   consent in the shared App Group store so every subsequent native handler
   `beginRequest` / inference call refuses processing at once without silently
   erasing device-local filters or site settings (`041`/`041-bdd` B5); already-dimmed
   open Safari pages reveal when Safari returns to the foreground / focus / visibility
   refresh (since the containing app cannot push directly to open extension pages,
   [section 2](02-product-business-architecture.md#20-product-intent-and-user-control));
   Settings keeps task `041a`'s confirmed reset control reachable even after
   withdrawal.
6. **Sites and Safari access.** After the agreement, onboarding shows every
   site plugin, all on, with what unpolar reads on each, and the user turns
   off any site they do not want. An imported site (R1+, [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md))
   is shown the same way,
   with its patterns and selectors instead of a description, and the popup's
   Allow button asks Safari for its hosts. Before guiding the user to Safari's
   extension settings (via `SFSafariApplication.showPreferencesForExtension` on
   macOS, or inline step-by-step instructions on iOS/iPadOS without private
   `App-Prefs:` URL schemes), the app explains that Safari will warn that the
   extension can read and change pages on the supported sites, that unpolar
   acts only on the sites left on, and that the user can allow just those
   sites in Safari.
7. **Always reachable in Settings:**
   - **R1:** the agreement and its version, the consent record, the
     unified Sites list with switches, removal, **Restore defaults**, and
     Import Site + `(i)` AI authoring sheet (section 6, [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)),
     filter and decision-wait settings, withdrawal and the acknowledgements.
   - **R5 (in addition):** imported dense models and
     the model choice of this device with rollback.
   - **R6 (in addition):** imported project releases with their measurement
     record and model card.
   - **R7 (in addition):** the opt-in (`OFF` by default) **Data Collection**
     screen (local pair counter up to cap `N`, readiness indicator at
     `>= M_min`, pair inspector, delete controls, user-only local self-export,
     and local "Copy AI instructions" button; [ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)).
   - **R8 (sketch, in addition):** optional one-time paid (never subscription)
     **"Automated personalized training"** action beside free self-export in
     Data Collection, with per-run preview, GDPR Art. 9 transfer consent, job
     status, and **Generalization & Local-Teacher Verification Report** /
     `ModelArtifactSource` handoff
     ([ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)).
   No release has subscriptions, background developer telemetry/collection, or
   iCloud sync ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
   [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)).

## 31.6 Documents and store declarations

The project writes the texts; they are versioned Markdown in
`platform/apple/shared/legal/`, rendered in the app and on the project website. They
are drafted by the project under the owner's no-lawyer decision. That decision
is not evidence of lawfulness. LEGAL-01 and SEC-01 check behavior and declarations;
the processing assessment in 31.9 addresses authority, not technical tests alone.

| Document | Must state (split by shipped edition, [ADR-0064](adr/0064-architecture-review-hardening.md)) |
|---|---|
| Terms of Use | **R1:** unpolar is free; it is provided as is to the extent applicable law allows, and consumers keep the mandatory rights of their country; the user writes their own filters and thresholds; model results are probabilities, can be wrong and are not judgments about facts or people; any item can be revealed; unpolar is not a parental-control, safety or moderation tool; the code is Apache-2.0; Apple's TestFlight terms govern R1 external beta distribution (and Apple's standard EULA governs post-R1 App Store distribution, [ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md)); user-pasted declarative site documents are the user's responsibility and are not reviewed, fetched, or auto-updated by unpolar ([ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)); how to contact the developer (zero mention of collection, imported models, iCloud or Premium in R1). **Added in R5+:** imported models are the user's responsibility. **Added in R8 (sketch):** terms for the optional one-time paid automated training run (never a subscription), exact parity with free DIY R7, withholding/refund rules when `MEAS-04` blocks a model (`R8-01`, [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)) |
| Privacy Policy | **R1:** who the developer is and how to contact them; that the developer collects no data (31.1); what the app reads and processes strictly on the device (for each item only the first part of its text, up to a fixed limit) and that nothing browsed is stored and nothing leaves the device; that it reads only on active supported sites (bundled `X` and `Instagram` defaults plus any user-pasted declarative site document, [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)) that are on and allowed in Safari, every active one on until the user turns it off, with the list of active sites and what each reads shown in the app; that filters, imported site documents, settings, and aggregate device-local performance tuning counters (containing zero browsing text, domains, filter names, or timestamps, [ADR-0097](adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)) stay only on this device, excluded from device backups (and on Mac protected by FileVault only if enabled); how to delete all local filters/settings/tuning stats and withdraw the agreement; the user's rights; no tracking, advertising or sale of data; how changes are announced (zero mention of collection, redaction, iCloud sync, exports or Premium in R1). **Added in R5 and later:** that the developer collects nothing in R1–R7, that imported models stay on the device where they were imported, and that R1–R7 download no model. **Added in R7:** that optional local pair collection starts off by default, stores opted-in pairs and active filter snapshots exclusively on this device (never sent to the developer and never synced), can reveal political or personal views, and can be inspected, deleted or exported locally solely by the user (explicitly noting that exported files leave app protection and should stay strictly local on the user's machine for the offline local-only pipeline rather than being uploaded to external APIs or remote servers; [ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)). **Added in R8 (sketch):** zero background collection; only an explicit user-purchased, per-run-consented one-time automated training run transmits the previewed R7 export bundle (GDPR Art. 9 special-category data) to named ephemeral compute infrastructure and payment processors for single-user execution using strictly local self-hosted open-weights teacher models for data labeling and fine-tuned model verification (zero external third-party AI/LLM API processors and default-deny outbound worker egress) and immediate zero-retention deletion (`EPH-01`, `R8-01`, [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)) |
| Acknowledgements | license texts and notices of the actual shipped assets and dependencies, including the bundled model, Public Suffix List and runtime assets in R1 (no standalone capture tokenizer is shipped, [ADR-0064](adr/0064-architecture-review-hardening.md)), generated from root `licenses.yaml` and the lock files; model-specific notices follow section 14 |
| AI notice | from R1 ([ADR-0034](adr/0034-inference-ships-in-r1.md)), in onboarding and Settings: unpolar uses machine-learning models on the device; they make mistakes; dimming is a suggestion the user controls. Platforms without a qualified R1 model do not ship R1 ([section 25.4](25-roadmap.md#254-releases-after-bootstrap)) |

Store declarations, checked at release (for TestFlight External Beta in R1 per [ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md), and for App Store publication post-R1):

- **Privacy policy link** in App Store Connect (Beta App Information / Store listing) and inside the app
  (**[verified]** [App Review Guidelines 5.1.1(i)](https://developer.apple.com/app-store/review/guidelines/)).
- **Privacy label** `"Data Not Collected"` across **R1–R7** (31.1,
  [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
  [ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)),
  recorded in `platform/apple/shared/legal/app-privacy.yaml`; updated in **R8**
  (`R8-01`, [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md))
  to declare optional user-purchased ephemeral training transfer and payment
  verification accurately.
- **Privacy manifests** (`PrivacyInfo.xcprivacy`) in the app and the
  extension: no tracking or tracking domains, accurate data declarations, and an
  approved reason for every required-reason API the code uses. **[verified]**
  Uploads have needed those reasons since 2024-05-01
  ([Apple](https://developer.apple.com/news/?id=r1henawx)).
- **Age rating / Beta App Information** answered from the shipped features.
- **EU Digital Services Act (DSA, Articles 30–31) trader status:** App Store Connect
  declaration of trader vs non-trader status (and verified contact details if
  classified as a trader) is required prior to later public EU App Store
  storefront publication; in R1 TestFlight external beta, `eu_dsa_trader_status`
  is recorded as `deferred_until_app_store` (or owner-supplied early status).
- **R1 release assessment record (`LEGAL-01`):** stored at
  `platform/apple/shared/legal/r1-release-assessment.yaml` with required fields `schema`,
  `release` (`R1`), `owner_signoff_date_utc`,
  `owner_legal_identity`, `eu_dsa_trader_status` (`deferred_until_app_store` in R1 beta or confirmed status), `scope_confirmation`
  (zero collection, zero imported models, user-pasted declarative site documents only per ADR-0098, zero iCloud sync, TestFlight external beta distribution), and
  `checklists` (`gdpr_r1`, `eprivacy`, `ai_act_minimal_risk`, `eu_dsa_art30_31`).

**[assumption]** Under the EU AI Act, unpolar's models are a minimal-risk
system: not a prohibited practice or an Annex III high-risk use, and not a
chatbot, content generator or emotion-recognition system that article 50
covers. The AI notice is therefore voluntary.

## 31.7 Collected data: see, remove and count

Withdrawn for R1–R6 by [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md):
in R1–R6 no release collects data, so there is no Collected data screen,
retention policy, statistics or export preview.

**Re-opened strictly in R7 ([ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md), `REQ-LOCAL-PAIR-COLLECTION`, `LCOL-01`):**
only when the user explicitly opts in (`LocalCollectionChoice == on`, `OFF` by
default), Settings exposes the user-only **Data Collection** screen showing
`count / M_min` progress and cap `N`, a highlighted fine-tuning readiness
indicator at `>= M_min`, full pair inspection (disliked post, paired random
earlier visible non-dimmed post, captured active filter snapshot), single-pair
and clear-all deletion, user-initiated local self-export with exact preview,
SHA-256 digest, and local-only privacy warning (keep exported files local; do
not upload to external APIs or remote servers), and a local "Copy AI
instructions" button
(`URL-01`, cards `R7-02`..`R7-04`). Zero data ever reaches the developer or
iCloud.

## 31.8 Acceptance

The rules of this section are accepted when their gates pass as defined in
the [gate catalog](20-enforcement.md#203-gate-catalog):

| Gate | Covers |
|---|---|
| PRIV-01 | The project corpus scrub of 31.3: fixtures and recall per class and language, idempotence, no match of any finder after the scrub and no call that loads language assets |
| PRIV-03 | Protection `complete` and exclusion from backups of every sensitive store (31.1), including R7 `LocalCollectionChoice` and `LocalPairStore` |
| LCOL-01 | R7 opt-in local-only pair capture (`OFF` by default), cap `N`, readiness indicator (`>= M_min`), inspection, deletion, and preview-confirmed local self-export with zero developer egress (31.7) |
| CFG-01 | Nothing syncs and no release uses CloudKit |
| LEGAL-01 | One agreement before first use, shown again when a document changes, and every document and store declaration of 31.6 |
| SEC-01 | Zero background developer egress in any release, no model download in R1–R7, and no browsing-data persistence beyond the decision cache (R1–R6), opted-in `LCOL-01` stores + user-confirmed local self-export (R7), or explicit per-run-consented `EPH-01` transfer (R8) |
| DATA-01 | Processing authority for the project's corpora under 31.9, separately from detector results |
| PAID-01 | R8 optional one-time paid automation (zero subscriptions, free R1–R7 DIY parity with public `unpolar-post-training`, `MEAS-04` withholding/refund handling) |
| EPH-01 | R8 fresh per-run GDPR Art. 9 transfer consent, TLS 1.3 + digest verification, isolated single-user ephemeral compute, and verified automatic zero-retention purge |

## 31.9 Processing authority and external admission

**[verified]** Where GDPR applies, processing special-category personal data
needs both an Article 6 basis and an Article 9 condition. Nobody can consent
on behalf of people mentioned in posts. Article 9(2)(e) concerns information
manifestly made public by that same subject, not anything available online
([GDPR Articles 6 and 9](https://eur-lex.europa.eu/eli/reg/2016/679/oj)).
A political topic is not automatically a person's political opinion. Conversely,
names, distinctive quotations, filters and models can reveal personal
or sensitive information after cleaning. Treat them under 31.1's safeguards.

**[design choice, amended by [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), [ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md) and [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)]**
Processing authority is needed for the project's corpora in R6 and for optional
user-initiated paid automated training runs in R8. Across R1–R7 the app sends
no user data to the developer (31.1), so R1–R7 need no processor contract for
developer-held user data. Before **R7** ships opt-in local storage of
third-party post text (`LocalPairStore`, `R7-01` step 5), an explicit **R7
release assessment** (`platform/apple/shared/legal/r5-release-assessment.yaml`,
checked by `LEGAL-01`) must record the developer's controller/non-controller
role and user household-exemption boundaries for device-local user-controlled
storage and self-export. Before **R8** ships optional one-time paid automated
personalized training (`R8-01` step 4, `R8-05`), an explicit **R8 release
assessment** (`platform/apple/shared/legal/r7-release-assessment.yaml`,
checked by `LEGAL-01` and `APP-01`) signed by the privacy/product owner must
document a completed DPIA and lawful GDPR Art. 6 + Art. 9 processing authority
for **both** (a) the uploading user's own filters and marks (explicit per-run
consent, plus GDPR Art. 7(3) mid-run withdrawal/cancellation purge) and (b)
**third-party post-author personal/political data** inside `disliked_post` and
`random_previous_ok_post` (for which the uploading user cannot consent on
behalf of third parties, requiring mandatory `local-training scrub` for
Art. 5(1)(c) data minimization, recording whether external GDPR legal counsel
is retained as in ADR-0064's Civil Comments precedent), name every compute
infrastructure and payment processor with Article 28 contracts and Chapter V
transfer safeguards (explicitly certifying **zero** external third-party AI/LLM
API processors, since both data labeling/attribution and fine-tuned model
verification run exclusively on local self-hosted open-weights teacher models
inside a default-deny egress-restricted ephemeral worker allowlisting only the
internal orchestrator/inter-stage channels), verify immediate post-job/cancellation
deletion + bounded delivery TTL (`EPH-01`), and reconcile Apple App Privacy
and App Review 3.1.1 / 5.1.1
disclosures. Before a project corpus is used, the privacy
owner records the operation's roles, subjects, purpose, fields, Article 6
basis and any Article 9 condition or Article 10 authority. The record also
covers notices, rights, recipients, processors (31.3), international access
and justified retention. Article 28 contracts and any Chapter V transfer
safeguards must match actual access, not only the hosting region.
[ADR-0064](adr/0064-architecture-review-hardening.md) requires formal GDPR
legal counsel and a completed DPIA before the `Civil Comments` corpus is
used, because the scrub finds no Polish names. Assess Article 36
consultation if high residual risk remains. No detector result or licence
replaces processing authority.

DATA-01 binds the approved processing record to each corpus and to every
place it and what is derived from it are held. Detector output cannot
establish whose information remains or supply a legal basis. Missing or
uncertain authority denies training and publication; restrict eligible
material or postpone the run when authority is unresolved. Embeddings and
derived features are not assumed anonymous.

**Acceptance:** LEGAL-01 checks the R1 release assessment at
`platform/apple/shared/legal/r1-release-assessment.yaml` (and
`r5-release-assessment.yaml` / `r7-release-assessment.yaml` when R7 / R8 are
scoped). DATA-01 runs in the training repository and applies from the first
corpus run in R6; R1–R7 app releases hold no corpus and no developer upload
destination, and R8 uploads strictly after fresh per-run `EPH-01` consent.
