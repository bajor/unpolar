---
type: ADR
status: Proposed
amends: "0035 (redaction leaves names, so an imported document can store one)"
amended_by: "0055 (inference-only R1 until mid-2027), 0058 (Premium-only collection and training in R2+), 0064 (deferred until after the mid-2027 milestone with Premium collection; section 31.2), 0081 (redaction applies only to the project's corpora)"
---
# ADR-0046: Redaction also removes handles and the names Apple's tagger finds

**Amended on 2026-12-06–09 by [ADR-0055](0055-inference-only.md), [ADR-0058](0058-premium-collection-and-training.md), and [ADR-0064](0064-architecture-review-hardening.md):**
all collection and on-device redaction wait for R2+ Premium after mid-2027 (`R1` performs inference only with zero redaction or stored post text).

## Context

[Section 31.2](../31-privacy-consent-and-legal-notices.md#312-redaction-on-the-device-before-storage)
redacts a capture on the device before its first write. Under the owner's
decision of 2026-11-12 only one `NSDataDetector` runs, and it replaces links,
e-mail addresses, phone numbers and postal addresses. Handles and names in
the post text stay: patterns for handles, name rules and `NLTagger` were kept
out to stay simple. Site plugins never extract the author's name or handle
(step 1), so what stays is what the post text itself contains.

**[user requirement, 2026-11-29]** The owner asked that redaction also
remove names and handles.

**[verified, floor Mac, macOS 26.5.2, a command-line process outside the
handler, 2026-11-29 UTC]** Apple's `NLTagger` has a name scheme for English
without any request. It found `John Smith` and `Mary Johnson` in running
text and on their own, missed the lowercase `elon musk`, and did not tag
the `[NAME]` placeholder. It had no name scheme for Polish, and a request
for one got no answer, neither available nor not available, within 300
seconds, while German and French gained the scheme on request. The tagger
cost 0.25 to 0.30 ms p95 per 2,000-character English item, and the probe
process grew by 1.5 to 2.1 MB while using it
([M-2026-11-29](../measurements/2026-11-29-name-tagger-probe/index.md)).

## Decision

**[user requirement, 2026-11-29; design choice where marked]**

1. **Handles.** One pattern, defined in
   [section 31.2](../31-privacy-consent-and-legal-notices.md#312-redaction-on-the-device-before-storage)
   step 2, replaces each `@` handle with `[HANDLE]` **[design choice]**. It
   covers X and YouTube mentions and X's `.@name`, leaves e-mail addresses to
   the data detector, and works in every language.
2. **Names.** One `NLTagger` with the `.nameType` scheme and the options
   section 31.2 step 2 lists, created once per process and reused, replaces
   each `.personalName` range with `[NAME]`. Organization and place names stay
   **[design choice]**: they rarely identify a private person, and the data
   detector already removes postal addresses.
3. **Only the schemes the device already has [design choice].** The app
   never calls `NLTagger.requestAssets`, which asks the framework to load
   missing assets onto the device. **[assumption]** Loading them is a
   transfer from Apple that the agreement does not describe, and Polish, the
   language it would matter for, gained no scheme on request. Names are
   therefore removed in English, and in any other language whose scheme the
   device holds, and **stay in Polish text** while the device holds no
   Polish scheme.
4. **One pass, one configuration.** The redactor collects the ranges of the
   data detector, the handle pattern and the name tagger, merges overlapping
   ranges into their union under the first class's placeholder, and writes
   the placeholders in one pass; the fail-closed rescan runs all three
   (31.2 steps 2 and 4). The redaction configuration version stored with
   each capture covers the three finders and, because the tagger is a model
   the OS supplies, the OS build and the device's name schemes, so a change
   to any of them re-redacts stored captures (31.2 steps 5 and 6).
5. **The same configuration in the scrub.** `local-training scrub` runs all
   three on the project's corpora (31.3).

Rejected:

- **A list of Polish first names and surnames.** Polish inflects names
  (`Anna`, `Annie`, `Anną`), many surnames are also ordinary words, and a
  list is a dataset that needs the licence check of section 14. It can be
  added later through PRIV-01's fixtures and the same budget.
- **Treat capitalized words as names.** That removes places, brands and
  every sentence start, and still misses lowercase names.
- **Foundation Models or a custom model.** A language model in the handler
  costs far more time and memory than the redaction budget and the
  `redactor` entry allow **[assumption: unmeasured]**, and the 2026-11-12
  decision kept them out to stay simple.
- **Load the missing language assets.** Rejected in decision 3.
- **One handle pattern per site.** An imported site is a document without
  code ([ADR-0035](0035-imported-site-plugins.md)), and one pattern covers
  the bundled sites.

## Consequences

- REQ-PII-REDACTION changes in section 2. Section 31.2 is the rule's single
  home. PRIV-01 adds handle and name fixtures with recall per class and
  language, the smoke journey checks handles and an English name, and lint
  rejects `requestAssets` ([section 20](../20-enforcement.md#203-gate-catalog)).
- **Personal training loses names.** Training rows, suggestions and exports
  see `[NAME]` and `[HANDLE]`, including for public figures, while
  classification still reads the unredacted text in memory. A personal model
  therefore cannot learn which person a post names (31.2, consequences;
  risk row in [section 18](../18-risks-and-unknowns.md)).
- **The 33.18 numbers cover the data detector alone.** Experiment 33.18 runs
  again with the full redactor before task 026c decides the budget, the
  timeout and the `redactor` entry, which the Mac probe suggests the tagger
  does not fit **[assumption]**
  ([section 33](../33-r1-experiments.md#3318-redaction-speed-and-what-it-finds-in-polish)).
- **[assumption: unmeasured]** The Safari handler, iOS and iPadOS have the
  English name scheme without a request, as a command-line process on macOS
  does; the 33.18 re-run reads it in the handler on the floor devices.
- Captures redacted on devices with different OS builds or name schemes can
  differ, so an export's OK-sample hash match can miss across devices
  ([section 10](../10-critical-data-flows.md#capture-synchronize-and-export)).
- Polish names stay in stored captures. The owner either accepts that or
  approves another source (risk row in [section 18](../18-risks-and-unknowns.md)).
- An imported document can still put a person's name in a stored row, and a
  handle written without its `@`
  ([section 6](../06-plugin-architecture.md#importing-a-site)).
- R1 tasks 026c and 027 change.

## Verification

PRIV-01 in [section 20](../20-enforcement.md#203-gate-catalog) and the 33.18
re-run in [section 33](../33-r1-experiments.md#3318-redaction-speed-and-what-it-finds-in-polish).

## Amendment of 2026-12-06: redaction runs in the background, after the mid-2027 milestone

**[user requirement, 2026-12-06]** Redaction left R1 with collection
([ADR-0055](0055-inference-only.md)). Reviewing the answers of
2026-12-05 on the iPad, the owner chose the second of the two options that
[section 31.2](../31-privacy-consent-and-legal-notices.md#312-redaction-on-the-device-before-storage)
step 3 left open, for the release after the mid-2027 milestone: "W R2 – redagowane w tle –
queue, zapis już zredagowanego" (in R2, redacted in the background, a queue,
the already redacted text is written).

1. **Off the tap path, without dropping `NSExtensionContext` [amended by
   ADR-0064].** The content script shows optimistic "Marked" feedback
   immediately while keeping the `sendNativeMessage` / `NSExtensionContext`
   request open (~10 ms p95 on a dedicated high-priority redaction queue
   alongside the inference executor) until the three finders finish and the
   redacted mark commits durably. Returning `completeRequest` while holding
   unredacted text in an in-memory background queue is rejected because iOS
   may suspend the extension immediately after `completeRequest`. The 1 ms
   tap budget of step 3 no longer applies.
2. **Fail closed, unchanged.** When redaction times out, fails, leaves a
   match after the rescan, or the process ends before it finishes, the mark
   stays without text, as step 4 already does. The unredacted text exists
   only in memory while it waits in the queue.
3. **Still open.** The queue's bound, the timeout and the `redactor` ledger
   entry are set from the 33.18 re-run with all three finders, when the
   release after the mid-2027 milestone schedules collection (task 026c steps 1 and 2).
   Then the `Capture` contract of section 7 takes the mark first and its
   text after, and PRIV-01's `redaction_p95_ms_per_item` becomes the
   queue's bound.

Rejected: a tap budget that the floor devices meet (option A of 2026-12-05),
because the tap would wait for redaction.
