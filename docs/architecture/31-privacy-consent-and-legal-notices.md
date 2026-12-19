---
type: Architecture View
status: Proposed
---
# 31. Privacy, consent and legal notices

**[design choice]** Keep local inference, on-device cleaning and the agreement
in 31.5. Cleaning reduces exposure. It does not prove anonymity or lawfulness.
**[verified]** GDPR requires lawful processing, data minimisation and appropriate
safeguards, not a particular PII detector or universally anonymous training data
([Articles 5, 6, 9, 25 and 32](https://eur-lex.europa.eu/eli/reg/2016/679/oj)).
This chapter owns the privacy rules. Section 9 owns storage and sync, section 32
owns secure transfer, and section 20 owns the gates. This is a proposed design,
not legal clearance.

## 31.1 What the developer receives

**Nothing in the free product**, in any release (REQ-NO-COLLECTION). No account, analytics,
telemetry, advertising identifier, crash payload with content, model upload or
captured text reaches the developer. Every byte unpolar reads or stores stays on
the user's devices. R1 has no iCloud sync; from R2 Free, when the user
explicitly opts into collection, only collected records can also reach the
user's own private iCloud account through optional capture sync, which the user
can turn off ([ADR-0063](adr/0063-icloud-syncs-only-collected-data.md),
[ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).
In R2 Free, users can also preview, confirm and self-export their own data
locally (file, AirDrop or iCloud Drive — never sent to the developer). All
Premium features (managed cloud personal training and delivered-model history)
move to **R3 or later**; Premium receives only uploads the user explicitly
authorizes, and active access never substitutes for transfer consent. Local
filtering, custom model import, opt-in collection, capture sync, local
self-export and provider erasure remain available without Premium
(REQ-PREMIUM-DATA-TRAINING,
[ADR-0058](adr/0058-premium-collection-and-training.md),
[ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).

**[assumption]** The developer's controller role needs an operation-specific
assessment. No developer receipt does not itself settle that role. The user's
household exemption is not a blanket developer exemption. Redaction does not
settle either question. Section 31.9 defines the processing-authority check.

**[design choice]** Use "Data Not Collected" only while the shipped edition meets
[Apple's collection definition](https://developer.apple.com/app-store/app-privacy-details/),
including SDK behavior. This label is not a GDPR exemption.
Premium (section 25.4) changes it and needs its own privacy design, label and
consent before it is built, including why it keeps a user's uploaded data,
the releases it delivered (the model history) and the reports of its runs
until the user asks for their removal (8.10 rule 8), which
its DPIA must justify under storage limitation (GDPR art. 5(1)(e))
**[assumption]**. The DPIA also has to cover measuring those kept releases
again in each later run, on data Premium already keeps (8.9), and the digest
and measured values that later records keep about a release the user
removed. SEC-01 observes network, filesystem and diagnostics for
egress; LEGAL-01 checks the label against that egress inventory.

### Sensitive by default

**[user requirement, 2026-11-12, extended 2026-11-20]** What a user marks with
minus, the OK samples collected with the marks (section 2.0), the filters the
user writes (a question such as "Is this Russian propaganda?" says what they
want to avoid), the site documents they import (which sites they chose to
filter), the filters and suggestions trained from their marks, and the
personal model trained from them can reveal their political views, and unpolar
cannot know in advance what a user will mark or write (REQ-SENSITIVE-BY-DEFAULT,
gate PRIV-03). All of it is therefore handled as special-category data
(political opinions, GDPR art. 9) wherever it is: captures, feedback events,
training snapshots, filter revisions, imported-site revisions, trained and suggested filter
lists,
personal models and their calibration files, the two model-choice records and
the performance and measurement records of personal models (8.7).

1. **Stays under the user's control.** The boundary is who can read the
   data, not which device holds it: the user's devices and, for the
   collection records only, while R2 opt-in capture sync is on, the user's own
   private iCloud database. Nobody else
   can read it there, including the developer, because sync stores the
   sensitive fields as CloudKit encrypted values
   **[assumption: `CKRecord.encryptedValues` covers every field; verify before
   R2 capture sync ships. If CloudKit refuses an encrypted value, the sync
   adapter refuses the write]**.
   - **iPhone and iPad:** the App Group container, with iOS Data Protection
     `complete` (readable only while the device is unlocked). Capture happens
     while the user browses, so the device is unlocked; sync and re-redaction
     run only then.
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
   Only the [collection records of section 9](09-data-architecture.md#capture-and-synchronization)
   can reach the user's iCloud, through R2 opt-in capture sync; no filter,
   site document or setting does
   ([ADR-0063](adr/0063-icloud-syncs-only-collected-data.md),
   [ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).
3. **Leaves that boundary only by a confirmed transfer.** R1 has no iCloud
   sync, so its agreement does not mention iCloud. From R2 when opt-in
   collection ships, the confirmed act covering capture sync is the
   user's choice to collect (31.5 item 6): the question names iCloud, states
   that the data can reveal political views and says where it will be
   stored, and nothing is captured or synced until the user chooses to
   collect. **[design choice]** Capture sync is on by default once the user
   chooses to collect, keeping the owner's 2026-11-28 default for the only
   data that still syncs. The capture sync setting turns it off at any
   time. Any transfer to someone else, an
   export or a Premium upload, asks for confirmation each time, naming the
   destination and stating the same (REQ-TRANSFER-CONSENT). When Article 9
   consent is the established condition for the customer's data, the confirmation
   records explicit consent for that purpose. It does not authorise another
   person's sensitive data (31.9). Sync alone never authorises an external destination.
4. **Never summarized for anyone else.** No statistics, counts or summaries of
   it leave the app. Logs, diagnostics and crash reports never contain it:
   these types have no printable description.
5. **Deletable.** "Delete all collected data" removes captures, events,
   labels and snapshots together (section 9), and offers to delete personal
   models and the user's device-local filters and sites
   ([section 9](09-data-architecture.md#erasure-retention-and-undo)).
6. **Premium** (R3 or later) makes the developer a recipient of sensitive data.
   Section 31.9 owns the processing assessment required before that use.

## 31.2 Redaction on the device before storage

**[design choice]** PII means personally identifiable information here, not a
separate GDPR exemption. REQ-PII-REDACTION and PRIV-01 require the chosen cleaning
step before storage. Classification reads item text only in memory. Captures
pass through the redactor before the first write; raw input has no storage,
sync, export or diagnostic path. `RedactedText` proves that the redactor ran,
not that all personal data was removed. The limitations below still apply.

```text
Legend: --> data flow   [ ] component   { } in memory only, never stored

page --> [site plugin] --> {item text} --> [classifier] --> dim or show
                                 |
                                 | minus mark
                                 v
                          [redactor] --+--> RedactedText --> [capture store]
                                       |                         |
                                       |                         v
                                       |                iCloud (R2 Free, opt-in)
                                       |                export (R2, consent)
                                       |
                                       +--> cannot redact --> mark stored
                                                              without text
```

1. **Extract less.** The site plugin extracts only the item's body text:
   never the author's name, handle, avatar, profile link, reply target,
   timestamps or engagement counts. Each plugin's golden fixtures assert the
   extracted fields. Extraction and redacted storage obey the
   [capture window](09-data-architecture.md#capture-window) (BUDGET-04), without
   requiring a model. The capture path ships with R2 Free opt-in collection
   ([ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).
2. **Remove what Apple's data detector and name tagger find, and handles.**
   **[user decision, 2026-11-12; handles and names added on 2026-11-29,
   [ADR-0046](adr/0046-redact-handles-and-names.md)]** Three finders run over
   the item text, each created once per process and reused:
   - One `NSDataDetector` with the `.link`, `.phoneNumber` and `.address`
     types finds URLs (`[URL]`), e-mail addresses, which it returns as
     `mailto:` links (`[EMAIL]`), phone numbers (`[PHONE]`) and postal
     addresses (`[ADDRESS]`)
     (**[verified]** [NSDataDetector](https://developer.apple.com/documentation/foundation/nsdatadetector),
     [email as mailto](https://nshipster.com/nsdatadetector/)).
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
     app never calls `requestAssets`, so the tagger finds names only in a
     language whose scheme the device already holds. **[verified, floor
     Mac, a command-line process outside the handler]** English had a
     scheme; Polish had none, and none arrived within 300 seconds of a
     request. The tagger found English names in running text and on their
     own, missed lowercase ones such as `elon musk`, found nothing in Polish
     and did not tag `[NAME]`
     ([M-2026-11-29](measurements/2026-11-29-name-tagger-probe/index.md)).
     **[assumption: unmeasured]** The Safari handler and iOS and iPadOS see
     the English scheme too; the 33.18 re-run reads it in the handler on
     the floor devices.

   The pure redactor merges overlapping ranges into their union, which takes
   the placeholder of the first of its classes in the order data detector,
   handle, name, so no part of an overlapping match survives: in
   `@John Smith` the handle `@John` and the name `John Smith` become one
   `[HANDLE]` **[design choice]**. It writes the placeholders in one pass.
   Nothing else is removed: ID numbers, names in Polish text and names the
   tagger misses stay, and the stored text is still handled as sensitive
   data (31.1).
   **[measured]** How well the data detector finds Polish phone numbers and
   postal addresses is now known: 47 of 47 planted values were replaced on
   all three floor devices, including ten Polish phone formats, ten addresses
   without diacritics and four rewritten with them, with no remainder after
   the rescan
   ([M-2026-11-26](measurements/2026-11-26-33-18-redaction/index.md),
   [M-2026-11-27](measurements/2026-11-27-floor-iphone/index.md)). PRIV-01's
   fixtures keep measuring every class, per language.
3. **Budget.** Redaction runs only when the user taps minus, on the marked
   item and its OK sample, never on the other items scrolled past, so it is
   off the classify path. **[design choice]** p95 at most 1 ms per item of up
   to 2,000 characters on the floor iPhone, no model shipped by the app, and
   at most 1 MB steady in the handler (ledger entry `redactor`). **The 1 ms
   target is not feasible; for R2 the owner moved redaction off the tap path
   (end of this step).** **[measured, data
   detector only]** p95 for one 2,000-character item is 8.24 ms on the floor
   iPhone, which this budget names, 2.3 to 10.4 ms on the floor iPad and 2.0
   to 9.1 ms on the floor Mac, and an item with **no** personal data still
   costs about 2 ms because the rescan runs regardless
   ([M-2026-11-26](measurements/2026-11-26-33-18-redaction/index.md),
   [M-2026-11-27](measurements/2026-11-27-floor-iphone/index.md)). The data
   detector alone fits the footprint target: 573,464 bytes on the iPhone and
   704,560 on the iPad. **With the name tagger it probably does not
   [assumption].** **[measured, floor Mac, outside the handler]** A probe
   process grew by
   1.54 to 1.56 MB over its first tagging calls and by 2.08 to 2.11 MB after
   400 more, and the tagger cost 0.25 to 0.30 ms p95 per 2,000-character
   English item
   ([M-2026-11-29](measurements/2026-11-29-name-tagger-probe/index.md)).
   Those readings include the probe's own language recognizer, strings and
   unreleased objects, so they are not a ledger value.
   Experiment [33.18](33-r1-experiments.md#3318-redaction-speed-and-what-it-finds-in-polish)
   runs again with all three finders in the handler. The 20 ms timeout
   the measurement harness used for step 4 is above every p95 measured but
   below the 22.75 ms worst single call seen on the iPhone, so a first call
   can hit it. **[user requirement, 2026-12-06]** The owner moved
   redaction off the tap path for R2, which ships after R1 and before the
   talk **[user requirement, 2026-12-17]**
   ([ADR-0075](adr/0075-r2-before-the-talk-and-one-rust-engine.md)): a
   background queue redacts and the store writes only redacted text
   ([ADR-0046](adr/0046-redact-handles-and-names.md), amendment of
   2026-12-06). The queue's bound, step 4's timeout and the `redactor`
   entry are decided on that run.
   [Task 026c](r1-delivery/tasks/026c-collection-decisions.md) locks R1 storage
   window bounds (`storage_char_limit: 1,200`, `item_text_byte_cap: 2,400`,
   [ADR-0067](adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md));
   its earlier redaction queue/timeout items (steps 1–2) stay deferred to R2
   Free opt-in collection.
4. **Fail closed.** All three finders scan the result again. A remaining
   match, a finder error or a timeout stores the mark without text, the
   metadata-only mark section 9 already allows. The name tagger reads
   context, so replacing one name can let it find another; such a result is
   never stored, which also keeps redaction idempotent. The timeout is a
   per-call deadline whose value the owner decides with the step 3 budget
   (task 026c); only the measurement harness's 20 ms exists today.
5. **Only redacted text is storable.** Raw extracted text is a type with no
   persistence encoding. `CapturedContent` holds `RedactedText`, which only the
   redactor constructs, together with the redaction configuration version: the
   detector types, the handle pattern, the name scheme with its options, and,
   because the name tagger is a model the OS supplies, the OS build and the
   languages whose name scheme the device held. Logs, diagnostics and crash
   reports contain neither type.
6. **A new redaction configuration**, including a new OS build or a newly
   available name scheme, re-redacts stored captures at the next launch.
   Redaction only ever removes more; it never restores text.

Kept out on purpose, to stay simple: patterns for ID numbers, name lists,
capitalization rules, loading other languages' name schemes, Foundation
Models, custom models and server-side tools
([ADR-0046](adr/0046-redact-handles-and-names.md) gives the reasons for
names). Any of them can be added later through PRIV-01's fixtures and the
same budget. The DataDetection framework added in iOS 26 may replace
`NSDataDetector` if it passes the same fixtures and budget **[assumption:
unmeasured]**.

Consequences: personal training (R2), the basal model it runs and every export
see placeholders for links, e-mail addresses, phone numbers, postal addresses,
handles and the names the tagger finds, including the names of public figures.
Classification reads the unredacted text in memory, so the model still sees
names when it decides, but personal training sees only `[NAME]` and cannot
learn which person a post names. Names in Polish text, names the tagger misses
and ID numbers remain; author fields are never extracted (step 1).

## 31.3 Project training corpora

The project's own corpora pass the same redaction configuration (31.2 step 2)
through `local-training scrub`, a small Swift helper that the Python toolkit builds from
its pinned product commit and calls on macOS ([ADR-0036](adr/0036-separate-training-repository.md)),
before any training or derivation run
(PRIV-01; LIC-01 fails a corpus manifest without the scrub record). Civil
Comments is the only real-world text (section 14).

**[assumption]** Article 6(1)(f) is a candidate, not established permission.
The project must substantiate this proposed legitimate-interest assessment:
1. *Interest:* train a filter that each user runs on their own device for
   their own browsing.
2. *Necessity:* real comments teach the derived model the language of real
   pages, which synthetic text alone does not; only Civil Comments is used,
   and only after the scrub.
3. *Balancing:* the platform's operator published the texts openly, without
   usernames; nothing is redistributed or shipped; the models output scores,
   not text.

**[design choice, 2026-12-01]** The project's GPU runs on these corpora
happen on rented RunPod machines
([ADR-0050](adr/0050-runpod-training-and-device-tests.md)), and the run
outputs derived from them are stored in private Hugging Face repositories.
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

**[user requirement, 2026-11-12]** One agreement, mandatory, before the app is
used (REQ-INFORMED-CONSENT, gate LEGAL-01).

1. **R1 agreement vs R2 Free opt-in & R3+ Premium consents [amended by ADR-0064 and ADR-0071].**
   The first launch of the containing app shows the agreement matching the
   shipped edition: a plain-language summary followed by the full Terms of
   Use and Privacy Policy (31.6).
   - **R1 (Free):** pure local-inference notice and Terms acknowledgement
     (one unticked box: "I have read the Terms of Use and Privacy Policy. I
     understand that the filters I write can reveal my political views and
     stay only on this device, and I agree to use unpolar on my device as
     described."). It makes **zero mention** of collection, marks, OK
     samples, personal models, imported sites (in R1), exports, iCloud or
     Premium.
   - **R2 (Free) and R3+ (Premium):** separates Terms/Privacy acknowledgement
     from granular, unbundled, freely given GDPR Article 7(2)/(4) opt-in
     choices for local collection (item 6), optional private iCloud capture
     sync (item 6), local self-export (R2 Free) and each R3+ Premium cloud
     upload (REQ-TRANSFER-CONSENT), so Terms acceptance is never bundled with
     special-category collection or cloud consent.
   Until the user accepts the edition's initial agreement, the app shows only
   that screen and the Safari extension does nothing: it reads, classifies
   and stores nothing, and pages stay unchanged.
2. **The summary states at least:**
   - **In R1 / Free:**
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
       browse and syncs nothing through iCloud; every site switch, filter and
       setting stays on this device
       ([ADR-0063](adr/0063-icloud-syncs-only-collected-data.md));
     - filters are excluded from device backups; on a Mac files are
       protected by FileVault only if turned on;
     - model results can be wrong and any item can be revealed;
     - how to delete local settings/filters and how to withdraw.
   - **Added in R2 Free (imported sites, BYOM, and separate opt-in
     collection/sync/local-export screens, never in R1):** the user may paste a
     site document or import any compliant custom model (`section 36`), both
     user-controlled without developer review; collecting is optional and asked
     separately; marks and OK samples are redacted locally before storage and
     kept until manual removal unless automatic retention is enabled; optional
     capture sync copies only collected records to the user's private iCloud
     when enabled; local self-exports (R2 Free) and R3+ Premium uploads ask for
     explicit confirmation each time.
3. **No other agreement.** Everything the agreement describes works without
   another agreement: the settings work at once, capture once the user
   chooses to collect (item 6), and personal training starts when the user
   chooses it (REQ-PERSONAL-OPTIN). R1's agreement does not mention iCloud,
   because R1 has nothing to sync. R2 opt-in capture sync is a setting that
   the collection question discloses (item 6), not another agreement. An
   export or R3+ Premium upload names the
   destination and asks for confirmation each time, because REQ-TRANSFER-CONSENT
   requires it and the data can reveal
   political views (31.1). Destructive retention changes also need confirmation
   (31.7). These confirmations are not additional agreements.
4. **Consent record.** The `consent` module ([section 4](04-component-architecture.md#ownership-and-volatility))
   owns it. The app stores, on the device only, the agreement
   version, the SHA-256 of each document, the time and the app version. A
   changed document shows the agreement again at the next launch; the app and
   extension wait until the user accepts before reading, filtering, capture or
   transfer. Existing-data erasure and retention controls remain reachable, and
   an already confirmed retention policy still authorizes expiry. These operations
   do not grant collection consent.
5. **Withdrawal.** Withdrawing the agreement in Settings immediately revokes
   consent in the shared App Group store so every subsequent native handler
   `beginRequest` / inference call refuses processing at once without silently
   erasing device-local filters or site settings (`041`/`041-bdd` B5); already-dimmed
   open Safari pages reveal when Safari returns to the foreground / focus / visibility
   refresh (since the containing app cannot push directly to open extension pages,
   [section 2](02-product-business-architecture.md#20-product-intent-and-user-control));
   Settings keeps task `041a`'s confirmed reset control (and from R2 Free also
   offers to delete all collected data, 31.1 item 5) reachable even after withdrawal.
6. **Collection, sites and Safari access.** In R1 onboarding skips collection
   entirely. From R2 Free, after the agreement, every user is asked whether
   unpolar should collect what they mark
   (REQ-COLLECTION-CHOICE), with neither answer selected and both explained:
   collecting shows the minus control and keeps each marked item with its
   OK sample for local export or later personal training; not collecting shows
   no minus control and keeps nothing. The answer is a setting, not another
   agreement, and the app asks again whenever it is unanswered, such as at
   the next launch after a configuration erasure. The choice is per device:
   each device asks and keeps its own answer
   ([ADR-0063](adr/0063-icloud-syncs-only-collected-data.md)). The
   question also discloses capture sync (31.1 item 3): that collected
   records are copied to the user's own private iCloud database while
   capture sync is on, which it is by default once the user chooses to
   collect, that turning collection off on this device disables both writes
   and CloudKit pulls on it ([ADR-0064](adr/0064-architecture-review-hardening.md)),
   and that the user can turn capture sync off in Settings. Onboarding
   then shows every
   site plugin, all on, with what unpolar reads on each, and the user turns
   off any site they do not want. An imported site (R2+) is shown the same way,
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
     settings, withdrawal and the acknowledgements (zero collection, capture
     sync or Collected data controls in R1;
     [ADR-0064](adr/0064-architecture-review-hardening.md)).
   - **R2 Free (in addition):** the collection switch (whose turning off
     keeps locally stored rows and offers to remove them all), the capture
     sync setting (section 9), the Collected data screen (31.7, including
     retention policy, local self-export and its cross-device tombstone
     disclosure), and "delete all collected data".
   - **R3+ Premium (in addition):** managed cloud upload controls, delivered
     model history and provider erasure request.

## 31.6 Documents and store declarations

The project writes the texts; they are versioned Markdown in
`platform/apple/shared/legal/`, rendered in the app and on the project website. They
are drafted by the project under the owner's no-lawyer decision. That decision
is not evidence of lawfulness. LEGAL-01 and SEC-01 check behavior and declarations;
the processing assessment in 31.9 addresses authority, not technical tests alone.

| Document | Must state (split by shipped edition, [ADR-0064](adr/0064-architecture-review-hardening.md)) |
|---|---|
| Terms of Use | **R1 / Free:** unpolar is free; it is provided as is to the extent applicable law allows, and consumers keep the mandatory rights of their country; the user writes their own filters and thresholds; model results are probabilities, can be wrong and are not judgments about facts or people; any item can be revealed; unpolar is not a parental-control, safety or moderation tool; the code is Apache-2.0; Apple's TestFlight terms govern R1 external beta distribution (and Apple's standard EULA governs post-R1 App Store distribution, [ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md)); how to contact the developer (zero mention of collection, imported models, imported sites, iCloud or Premium in R1). **Added in R2+:** imported models and imported site documents are the user's responsibility |
| Privacy Policy | **R1 / Free:** who the developer is and how to contact them; that the developer collects no data (31.1); what the app reads and processes strictly on the device (for each item only the first part of its text, up to a fixed limit) and that nothing browsed is stored or synced through iCloud; that it reads only on bundled supported sites (`X` and `Instagram`) that are on, every one on until the user turns it off, with the list of site plugins and what each reads shown in the app from the site catalog; that filters and settings stay only on this device, excluded from device backups (and on Mac protected by FileVault only if enabled); how to delete all local filters/settings and withdraw the agreement; the user's rights; no tracking, advertising or sale of data; how changes are announced (zero mention of collection, redaction, iCloud sync, exports or Premium in R1). **Added in R2 Free:** on-device redaction (31.2), optional capture sync of collected records only to the user's private iCloud account (section 9), and user-confirmed local self-exports. **Added in R3+ Premium:** user-confirmed uploads to the Premium training service and provider erasure |
| Acknowledgements | license texts and notices of the actual shipped assets and dependencies, including the bundled model, Public Suffix List and runtime assets in R1 (no standalone capture tokenizer is shipped, [ADR-0064](adr/0064-architecture-review-hardening.md)), generated from root `licenses.yaml` and the lock files; model-specific notices follow section 14 |
| AI notice | from R1 ([ADR-0034](adr/0034-inference-ships-in-r1.md)), in onboarding and Settings: unpolar uses machine-learning models on the device; they make mistakes; dimming is a suggestion the user controls. Platforms without a qualified R1 model do not ship R1 ([section 25.4](25-roadmap.md#254-releases-after-bootstrap)) |

Store declarations, checked at release (for TestFlight External Beta in R1 per [ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md), and for App Store publication post-R1):

- **Privacy policy link** in App Store Connect (Beta App Information / Store listing) and inside the app
  (**[verified]** [App Review Guidelines 5.1.1(i)](https://developer.apple.com/app-store/review/guidelines/)).
- **Privacy label** matching the shipped edition under 31.1, recorded in
  `platform/apple/shared/legal/app-privacy.yaml` (31.1).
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
- **R1 Free release assessment record (`LEGAL-01`):** stored at
  `platform/apple/shared/legal/r1-free-release-assessment.yaml` with required fields `schema`,
  `release` (`R1`), `edition` (`Free`), `owner_signoff_date_utc`,
  `owner_legal_identity`, `eu_dsa_trader_status` (`deferred_until_app_store` in R1 beta or confirmed status), `scope_confirmation`
  (zero collection, zero imported models/sites, zero iCloud sync, TestFlight external beta distribution), and
  `checklists` (`gdpr_r1_free`, `eprivacy`, `ai_act_minimal_risk`, `eu_dsa_art30_31`).

**[assumption]** Under the EU AI Act, unpolar's models are a minimal-risk
system: not a prohibited practice or an Annex III high-risk use, and not a
chatbot, content generator or emotion-recognition system that article 50
covers. The AI notice is therefore voluntary.

## 31.7 Collected data: see, remove and count

**[user requirement, 2026-11-12; moved to R2 Free by ADR-0071]**
(REQ-DATA-VISIBILITY, gate VIEW-01). Opt-in collection and local self-export
ship in **R2 Free** (absent in R1); the screen below exists from R2 for every
user (and stays reachable for viewing/erasure even if collection is turned off
or after R3+ Premium access expires). The containing
app has one Collected data screen, reachable from Settings:

1. **Rows.** Every collected row, newest first: the redacted text exactly as
   stored, the site, the date, whether it is a marked row or the OK sample
   shown next to its mark, and its status (eligible for training, undone,
   metadata-only, removed or exported). Nothing stored is left out of the list.
2. **Remove.** The user removes any row, one at a time or by selection, or
   everything at once after a confirmation. Automatic removal follows only the
   user's [retention policy](09-data-architecture.md#retention-policy).
   Removing erases the row's text everywhere it is stored (the device, and
   iCloud when capture sync is on), keeps only a non-content tombstone, and keeps the
   row out of every later export and training run
   ([section 9](09-data-architecture.md#erasure-retention-and-undo)).
   A pair with one row removed is no longer used for training; the other row
   stays visible until manual removal or expiry under that policy.
   **[design choice]** Removal is the only action, so the screen stays simple;
   there is no separate "exclude but keep". The screen also has **Keep forever**
   (default) or **Remove after N days**, with an editable positive day count.
   Confirm enabling or shortening retention with the due-row preview. Show the
   next expiry time and pending removals. Explain suspended execution, offline
   replicas and that disabling retention cannot restore deleted data. These
   controls and manual erasure remain reachable after agreement withdrawal.
   The retention policy applies on the device where it is set; with capture
   sync on, a pair it removes is removed on every device, so the shortest
   retention on any device applies to synced rows
   ([section 9](09-data-architecture.md#retention-policy)).
3. **Export preview.** Before any export — to a local file/AirDrop/iCloud Drive
   (R2 Free) or to R3+ Premium — the app shows exactly the rows and fields the
   export will write or send, rendered from the snapshot bytes, with the destination. This
   preview is the per-transfer confirmation (31.5 item 3). The user can remove
   rows there with the same action, and the preview updates. The export sends
   only the snapshot of the preview the user confirmed, bound by its digest.
   **[user requirement, 2026-11-14]** With capture sync off, the preview first
   warns: sync is off, so this export holds only data collected on this
   device. Before rendering, the export hashes the rows and removes every OK
   sample whose text hash matches a marked row (section 10), and the preview
   states how many it removed and why.
4. **Statistics.** The number of rows collected (marked rows and OK samples
   counted separately), eligible, undone, manually removed, expired and exported,
   and a chart of rows collected per week since the first capture, so the user sees how
   collection grows over time. The device computes them
   from the event log when the screen opens. They are shown only to the user
   and never leave the app ("Sensitive by default", item 4).
5. **Premium removal.** A Premium user asks Premium from this screen to remove
   everything they uploaded; Premium deletes that data, the releases it
   delivered to them and the reports of its runs (REQ-PREMIUM-SAME-TOOLS). A
   single release can also be removed from the model history
   (REQ-PREMIUM-MODEL-HISTORY); the records of later releases and runs keep
   its digest and the values they measured for it until they are removed
   too, and removing everything removes them. Premium starts in R3 or later.

Rows, optional retention, statistics and local export preview ship in R2 Free;
Premium provider upload and removal controls ship in R3 or later, and
existing-row visibility, local self-export and erasure remain usable after
Premium expires
([section 25.4](25-roadmap.md#254-releases-after-bootstrap)).

## 31.8 Acceptance

The rules of this section are accepted when their gates pass as defined in
the [gate catalog](20-enforcement.md#203-gate-catalog):

| Gate | Covers |
|---|---|
| PRIV-01 | Redaction fixtures and recall per class and language, idempotence, the redaction budget (31.2 step 3), the smoke journey that finds no fixture link, e-mail address, phone number, handle or English name in any store, no call that loads language assets, and types that make storing raw text uncompilable |
| PRIV-03 | Protection `complete`, exclusion from backups, and no export or upload without a per-transfer confirmation |
| CFG-01 | From R2 Free when opt-in collection ships, only eligible collection records, and no setting, can use the private iCloud database |
| VIEW-01 | The Collected data screen, removal, statistics and the export preview (31.7) |
| LEGAL-01 | One agreement before first use, shown again when a document changes, and every document and store declaration of 31.6 |
| SEC-01 | No egress: computing statistics and every other local action sends nothing |
| DATA-01 | Processing authority and external admission under 31.9, separately from detector results and transfer confirmation |

## 31.9 Processing authority and external admission

**[verified]** Where GDPR applies, processing special-category personal data
needs both an Article 6 basis and an Article 9 condition. The subscriber cannot consent
on behalf of people mentioned in posts. Article 9(2)(e) concerns information
manifestly made public by that same subject, not anything available online
([GDPR Articles 6 and 9](https://eur-lex.europa.eu/eli/reg/2016/679/oj)).
A political topic is not automatically a person's political opinion. Conversely,
names, distinctive quotations, feedback, filters and models can reveal personal
or sensitive information after cleaning. Treat them under 31.1's safeguards.

**[design choice]** Before project corpus use or release of an affected feature,
the privacy owner records the operation's roles, subjects, purpose,
fields, Article 6 basis and any Article 9 condition or Article 10 authority.
The record covers earlier local processing where the developer is a controller,
not only upload. It also covers notices, rights, recipients, subprocessors,
international access and justified retention. Article 28 contracts and any
Chapter V transfer safeguards must match actual access, not only the hosting region.
Premium requires formal GDPR legal counsel and a completed DPIA before any
personal-data cloud experiments, `Civil Comments` corpus use or R3+ Premium
cloud launch (removing the "no-lawyer" assumption for R3+ provider transfers
that include third-party post text, given 0% Polish `NLTagger` name recall;
[ADR-0064](adr/0064-architecture-review-hardening.md)), while R2 free personal
training runs solely on user-owned hardware with zero upload of third-party
text to developer-controlled servers. Assess Article 36
consultation if high residual risk remains.

Keep the single onboarding agreement and per-transfer confirmation in 31.5.
Where consent is relied on, assess whether the actual choice is specific,
informed, freely given and withdrawable. Terms acceptance is not that assessment.
No detector result, licence or subscriber assurance replaces processing authority.

DATA-01 binds the approved processing record to the corpus or destination policy
revision. Before transfer, the app checks the snapshot's fields and provenance
against the approved input classes. Detector output cannot establish whose
information remains or supply a legal basis. Missing or uncertain admission denies
upload, with no raw-text fallback. The backend checks the current policy before
training or publication. Restrict eligible material or postpone the affected
processing when authority is unresolved. Premium training remains on the backend;
runtime inference remains local. Embeddings and derived features are not assumed
anonymous.

**Acceptance:** LEGAL-01 checks the R1 Free release assessment at
`platform/apple/shared/legal/r1-free-release-assessment.yaml` (and later R2+ release assessments when
scoped). DATA-01 is excluded in R1 Free (no collection,
no corpus, no export, `section 20.3`); starting in R2 Free (local self-export)
and R3+ Premium (provider upload), DATA-01 checks that admission and revocation
rules are enforced. Free needs no live Premium
backend; passing Free checks cannot authorise Premium processing.
