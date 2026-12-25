---
type: Architecture View
status: Proposed
---
# 31. Privacy, consent and legal notices

**[design choice]** Keep local inference and the agreement in 31.5; the app
collects nothing ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)). The project's own corpora are cleaned before any
training run (31.3). Cleaning reduces exposure. It does not prove anonymity
or lawfulness.
**[verified]** GDPR requires lawful processing, data minimisation and appropriate
safeguards, not a particular PII detector or universally anonymous training data
([Articles 5, 6, 9, 25 and 32](https://eur-lex.europa.eu/eli/reg/2016/679/oj)).
This chapter owns the privacy rules. Section 9 owns storage, section 32 owns
release files, and section 20 owns the gates. This is a proposed design,
not legal clearance.

## 31.1 What the developer receives

**Nothing, in any release** (REQ-NO-COLLECTION, [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)). No account,
analytics, telemetry, advertising identifier, crash payload with content,
model upload, browsed or marked content or model feedback reaches the
developer. Every byte unpolar reads or stores stays on the device where it
was made: nothing syncs (REQ-CONFIG-SYNC) and nothing is exported. The app
downloads no model; a release file reaches it only when the user imports it
([section 32.4](32-secure-training-model-delivery.md#324-signed-release-and-trust)).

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

**[user requirement, 2026-12-21 UTC; design choice for the check]** The App
Privacy answer is "Data Not Collected" in every release ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)). It
holds only while the shipped app meets
[Apple's collection definition](https://developer.apple.com/app-store/app-privacy-details/),
including SDK behavior. This label is not a GDPR exemption. SEC-01 observes
network, filesystem and diagnostics for egress; LEGAL-01 checks the label
against that egress inventory.

### Sensitive by default

**[user requirement, 2026-11-12, extended 2026-11-20, amended 2026-12-21]**
The filters the user writes (a question such as "Is this Russian
propaganda?" says what they want to avoid) and the site documents they
import (which sites they chose to filter) can reveal their political views,
and unpolar cannot know in advance what a user will write
(REQ-SENSITIVE-BY-DEFAULT, gate PRIV-03). They are therefore handled as
special-category data (political opinions, GDPR art. 9), together with the
imported models and the two model-choice records: filter revisions,
imported-site revisions, imported models and model choices.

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
3. **Never leaves the device.** No release syncs, exports or uploads it, so
   no release asks for a transfer confirmation (REQ-CONFIG-SYNC,
   REQ-NO-COLLECTION).
4. **Never summarized for anyone else.** No statistics, counts or summaries of
   it leave the app. Logs, diagnostics and crash reports never contain it:
   these types have no printable description.
5. **Deletable.** Local reset and removal in Settings delete the user's
   filters, sites and settings on the device
   ([section 9](09-data-architecture.md#erasure-retention-and-undo)).

## 31.2 Redaction on the device before storage

Withdrawn by [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md): the app stores no captured content, so nothing is redacted
on the device. Classification reads item text only in memory. The project's
corpora are redacted as [section 31.3](#313-project-training-corpora)
describes, which now holds the redaction configuration.

## 31.3 Project training corpora

**[design choice, amended by [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)]** From R4 the project's corpora, openly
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

**[user requirement, 2026-11-12, amended 2026-12-21]** One agreement,
mandatory, before the app is used, and no other agreement or transfer
confirmation in any release (REQ-INFORMED-CONSENT, gate LEGAL-01, [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).

1. **The agreement.** The first launch of the containing app shows a
   plain-language summary followed by the full Terms of Use and Privacy
   Policy (31.6), with one unticked box: "I have read the Terms of Use and
   Privacy Policy. I understand that the filters I write can reveal my
   political views and stay only on this device, and I agree to use unpolar
   on my device as described." The R1 agreement states that unpolar collects
   nothing and describes no collection, marks, personal models, imported
   sites, exports, iCloud sync or Premium as a feature
   ([ADR-0064](adr/0064-architecture-review-hardening.md)). Until the user
   accepts, the app shows only that screen and the Safari extension does
   nothing: it reads, classifies and stores nothing, and pages stay
   unchanged.
2. **The summary states at least:**
   - **In R1:**
     - unpolar reads item text only on bundled supported sites (`X` and
       `Instagram` in R1) that are on and allowed in Safari; every supported
       site is on until the user turns it off, and a site turned off stays
       off ([section 6](06-plugin-architecture.md#choosing-sites)); unpolar
       classifies text on the device, and on a site with no active filter it
       dims nothing;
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
   - **Added in R2 and later:** unpolar collects nothing; the user may paste
     a site document or import any compliant custom model
     ([section 36](36-custom-model-verification-and-import.md)), and from R4
     a release file the project published, all user-controlled without
     developer review; the app downloads no model.
3. **No other agreement.** Everything the agreement describes works without
   another agreement or confirmation: nothing leaves the device, so nothing
   needs a transfer confirmation. An import shows what it imports and asks
   the user to confirm it (sections 6 and 36); that confirmation is not an
   agreement.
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
   off any site they do not want. An imported site (R3+) is shown the same way,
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
     site list with its switches (section 6), filter and decision-wait
     settings, withdrawal and the acknowledgements.
   - **R3 (in addition):** imported site documents, imported dense models and
     the model choice of this device with rollback.
   - **R4 (in addition):** imported project releases with their measurement
     record and model card.
   No release has a collection, sync or export control ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).

## 31.6 Documents and store declarations

The project writes the texts; they are versioned Markdown in
`platform/apple/shared/legal/`, rendered in the app and on the project website. They
are drafted by the project under the owner's no-lawyer decision. That decision
is not evidence of lawfulness. LEGAL-01 and SEC-01 check behavior and declarations;
the processing assessment in 31.9 addresses authority, not technical tests alone.

| Document | Must state (split by shipped edition, [ADR-0064](adr/0064-architecture-review-hardening.md)) |
|---|---|
| Terms of Use | **R1:** unpolar is free; it is provided as is to the extent applicable law allows, and consumers keep the mandatory rights of their country; the user writes their own filters and thresholds; model results are probabilities, can be wrong and are not judgments about facts or people; any item can be revealed; unpolar is not a parental-control, safety or moderation tool; the code is Apache-2.0; Apple's TestFlight terms govern R1 external beta distribution (and Apple's standard EULA governs post-R1 App Store distribution, [ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md)); how to contact the developer (zero mention of collection, imported models, imported sites, iCloud or Premium in R1). **Added in R3+:** imported models and imported site documents are the user's responsibility |
| Privacy Policy | **R1:** who the developer is and how to contact them; that the developer collects no data (31.1); what the app reads and processes strictly on the device (for each item only the first part of its text, up to a fixed limit) and that nothing browsed is stored and nothing leaves the device; that it reads only on bundled supported sites (`X` and `Instagram`) that are on, every one on until the user turns it off, with the list of site plugins and what each reads shown in the app from the site catalog; that filters and settings stay only on this device, excluded from device backups (and on Mac protected by FileVault only if enabled); how to delete all local filters/settings and withdraw the agreement; the user's rights; no tracking, advertising or sale of data; how changes are announced (zero mention of collection, redaction, iCloud sync, exports or Premium in R1). **Added in R3 and later:** that the developer collects nothing in any release, that imported site documents and models stay on the device where they were imported, and that the app downloads no model |
| Acknowledgements | license texts and notices of the actual shipped assets and dependencies, including the bundled model, Public Suffix List and runtime assets in R1 (no standalone capture tokenizer is shipped, [ADR-0064](adr/0064-architecture-review-hardening.md)), generated from root `licenses.yaml` and the lock files; model-specific notices follow section 14 |
| AI notice | from R1 ([ADR-0034](adr/0034-inference-ships-in-r1.md)), in onboarding and Settings: unpolar uses machine-learning models on the device; they make mistakes; dimming is a suggestion the user controls. Platforms without a qualified R1 model do not ship R1 ([section 25.4](25-roadmap.md#254-releases-after-bootstrap)) |

Store declarations, checked at release (for TestFlight External Beta in R1 per [ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md), and for App Store publication post-R1):

- **Privacy policy link** in App Store Connect (Beta App Information / Store listing) and inside the app
  (**[verified]** [App Review Guidelines 5.1.1(i)](https://developer.apple.com/app-store/review/guidelines/)).
- **Privacy label** "Data Not Collected" in every release (31.1, [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)),
  recorded in `platform/apple/shared/legal/app-privacy.yaml`.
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
  (zero collection, zero imported models/sites, zero iCloud sync, TestFlight external beta distribution), and
  `checklists` (`gdpr_r1`, `eprivacy`, `ai_act_minimal_risk`, `eu_dsa_art30_31`).

**[assumption]** Under the EU AI Act, unpolar's models are a minimal-risk
system: not a prohibited practice or an Annex III high-risk use, and not a
chatbot, content generator or emotion-recognition system that article 50
covers. The AI notice is therefore voluntary.

## 31.7 Collected data: see, remove and count

Withdrawn by [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md): no release collects data, so there is no Collected data
screen, retention policy, statistics or export preview.

## 31.8 Acceptance

The rules of this section are accepted when their gates pass as defined in
the [gate catalog](20-enforcement.md#203-gate-catalog):

| Gate | Covers |
|---|---|
| PRIV-01 | The project corpus scrub of 31.3: fixtures and recall per class and language, idempotence, no match of any finder after the scrub and no call that loads language assets |
| PRIV-03 | Protection `complete` and exclusion from backups of every sensitive store (31.1) |
| CFG-01 | Nothing syncs and no release uses CloudKit |
| LEGAL-01 | One agreement before first use, shown again when a document changes, and every document and store declaration of 31.6 |
| SEC-01 | No egress of user data and no model download from any local action |
| DATA-01 | Processing authority for the project's corpora under 31.9, separately from detector results |

## 31.9 Processing authority and external admission

**[verified]** Where GDPR applies, processing special-category personal data
needs both an Article 6 basis and an Article 9 condition. Nobody can consent
on behalf of people mentioned in posts. Article 9(2)(e) concerns information
manifestly made public by that same subject, not anything available online
([GDPR Articles 6 and 9](https://eur-lex.europa.eu/eli/reg/2016/679/oj)).
A political topic is not automatically a person's political opinion. Conversely,
names, distinctive quotations, filters and models can reveal personal
or sensitive information after cleaning. Treat them under 31.1's safeguards.

**[design choice, amended by [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)]** Processing authority is needed only for
the project's corpora. The app processes no user data off the device and the
developer receives none (31.1), so no release needs a DPIA for collection or
a processor contract for user data. Before a corpus is used, the privacy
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
`platform/apple/shared/legal/r1-release-assessment.yaml` (and later
release assessments when scoped). DATA-01 runs in the training repository
and applies from the first corpus run in R4; no app release holds a corpus
or a destination for user data.
