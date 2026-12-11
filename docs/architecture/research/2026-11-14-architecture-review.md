---
type: Review
status: Open; every item is also posted as an Entire finding on this review's trail
---
# Architecture review: inconsistencies and blocking gaps (2026-11-14)

**Links updated on 2026-11-20.** Sections that
[ADR-0032](../adr/0032-basal-runtime-prompts.md) and
[ADR-0033](../adr/0033-user-filters-with-gates.md) replaced are linked to
their successor, or to [ADR-0031](../adr/0031-baked-classifier-no-prompt.md),
which records the replaced design. The findings themselves are unchanged.

**Scope.** The whole architecture on `main` at commit `289e84a`: every
document under `docs/`, the ADRs and the drafts under `docs/specs/`. The
question was where the documents contradict each other, and where an
implementer following them would be blocked ("hit a wall") because a
required step, field or rule is missing.

**Method.** Two passes on 2026-11-14 UTC by AI agents. The first pass read
every document and cross-checked the spec drafts with a script. The second
pass re-read each cited passage, corrected line numbers, and confirmed or
dropped each claim. Entire Graph returns Markdown as plain text chunks only,
with no structural model of the documents, so cross-references were checked
by reading the source.

**Limits.** No product code exists, so nothing here was executed against an
implementation. Each finding is **[verified]** in the sense of AGENTS.md
rule 5: the cited text was read at commit `289e84a`. Statements about
consequences are reasoning from that text, not measurements. Suggested
resolutions are **[recommendation]**; none changes a requirement, and the
owner decides every item that touches section 2.0.

**Fixed since (2026-11-16 UTC).** C01, C03 and C09 are fixed on this review's
branch, and so is the first part of C05 (docs/17 no longer asks for commit
confirmation). F01 to F15, C02, C04, C06 to C08 and the second part of C05
(comments and CMT-01) remain open, except the F06 architecture resolution below.
The findings below keep their original
text and cite lines at commit `289e84a`; later edits moved those lines.

**[user requirement, 2026-11-17 UTC]** The [new release matrix](../25-roadmap.md#254-releases-after-bootstrap)
supersedes this review's old delivery order. F03's R1 model-production premise
no longer applies; prebuilt-default availability now blocks R2. The historical
findings below remain unchanged, not evidence that the proposed gates ran.

**Severity.** High: no implementation can satisfy the documents as written,
or a product requirement in section 2.0 is broken. Medium: a gap that blocks
a release or a component until someone decides it. Low: cleanup that
misleads readers or tools.

## Summary

| ID | Severity | Area | Finding |
|---|---|---|---|
| F01 | High | Data | Undo removes both rows (2.0, PAIR-01) versus undo is not erasure (section 9, VIEW-01, 31.7) |
| F02 | High | Sites, consent | A site switch or agreement withdrawal made in the app can miss open pages and new page loads |
| F03 | High | Roadmap | R1 must ship a baked, signed stock Mac model, but R1 schedules no `train`, `check`, `package` or signing |
| F04 | High | Release format | The release schema has no field for the request budget, and the tuple hash omits the category list |
| F05 | High | Release format | The release schema requires a Mac profile and holds one category list for both platforms |
| F06 | High | Export | The 4,096-example export cap forces a user to erase data after about 100 days of use |
| F07 | Medium | Training tools | `check` needs a release digest that `package` creates only after `check` passes |
| F08 | Medium | Mac performance | Many categories fail the screen pass-share check, and the fallback is no screen at all |
| F09 | Medium | Releases | Project and Premium runs may publish only `paired` releases (32.5) versus Mac-only releases (8.10 rule 4) |
| F10 | Medium | Capture | The storage window has two definitions and needs a tokenizer the capture paths do not load |
| F11 | Medium | Capture | A pending OK sample needs persisted state and an owner that the plugin design does not have |
| F12 | Medium | Release trust | `sequence` and `filter_id` are not defined for self-hosted publishers |
| F13 | Medium | Training | Per category, yes and no examples are about 1 to k, with a fixed threshold of one half |
| F14 | Medium | Product intent | Stock categories are "a starting point, not a mandatory judgment", yet nothing lets a user drop one |
| F15 | Low | Export | A mark whose OK sample is later marked loses its pair permanently while showing as eligible |
| C01 to C09 | Low | Cleanup | Missing gate step, conflicting rules, stale vocabulary, broken table and links |

## High

### F01. Undo: removal or exclusion

**Where.** [Section 2.0](../02-product-business-architecture.md#collected-data-filters-and-the-single-feedback-action)
line 45 and REQ-MINUS-UNDO (docs/02 line 142): "undo removes both".
[Section 10](../10-critical-data-flows.md#capture-synchronize-and-export)
step 1, line 63: "undo removes the mark and its OK sample". Against that:
[section 9](../09-data-architecture.md#erasure-retention-and-undo) line 87,
"Undo changes the effective preference; it is not erasure"; section 10
step 4, line 71, "undone marks are excluded from effective training input";
[31.7](../31-privacy-consent-and-legal-notices.md#317-collected-data-see-remove-and-count)
items 1 and 4 list "undone" as a row status and a statistic.

**Problem.** The gates contradict each other. [PAIR-01](../20-enforcement.md#203-gate-catalog)
requires "`FeedbackTransition` property tests: undo removes the mark and its
OK sample". VIEW-01 requires "a row disappears only after a user's
remove-row or remove-all command". No capture store passes both. If undo
only excludes rows, the redacted text of a post the user undid stays in the
App Group store and in iCloud with no time limit, because nothing removes
rows automatically (section 9, Retention).

**Resolution [recommendation].** Section 2.0 is the owner's text and says
"removes", so make undo an erasure of both rows with the same tombstone as
remove-row. Then change section 9 line 87, section 10 step 4, VIEW-01 ("only
after remove-row, remove-all or undo") and 31.7 (drop the "undone" status
and statistic, or redefine it as a count of tombstones). The section 9
acceptance case "undo-before-mark delivery" then covers erasure ordering
across devices.

### F02. App-side site switches and withdrawal can miss pages

**Where.** [Section 6, Activation on a page](../06-plugin-architecture.md#activation-on-a-page),
steps 2, 4 and 5 (lines 141 to 164), and the assumption list (line 180).

**Problem.** Step 4 detects a switch or an agreement withdrawal made in the app
only when a page becomes hidden and visible again. Two cases escape it:

1. macOS: the app window sits next to Safari. The user turns X off or
   withdraws the agreement, and Safari never becomes hidden, so no
   `visibilitychange` fires. The assumption at line 180 is checked only on
   iPhone and iPad.
2. Any platform: the background is still alive and holds the old site
   states. The user returns to a tab with no plugin, then opens x.com. Step 2
   answers from the cached "on", and step 5 with PERF-06 forbids another
   native message. The fallback at line 183, "the app switch applies at the
   next page load", is also false while that background lives.

In both cases the plugin keeps reading, dimming and capturing on a site that
is off, or after consent was withdrawn. That breaks REQ-SITE-CHOICE and
REQ-INFORMED-CONSENT, and contradicts section 6 item 3 of Choosing sites
("they keep no second copy that could disagree").

**Resolution [recommendation].** Make the native extension the enforcement
point. Every classification batch and capture request already carries the
preferences revision (SitePlugin contract, line 194). The native side
rejects a request whose revision is stale, or any request after the
agreement was withdrawn, and returns the current revision and consent
record version; the page then applies `SiteStateChanged`. This
needs no new message, so PERF-06 holds. A late "off" then costs at most one
batch and never a capture; a late "on" is harmless. Add the macOS case to
the PR [5/8] assumption list, and extend SITE-01 with a fixture where the
revision changes while the page stays visible.

### F03. R1 cannot build the release it ships

**Where.** [25.4](../25-roadmap.md#254-releases-after-bootstrap) R1 row,
line 77: `local-training` delivers only "`scrub` and `derive`, run by the
project to produce the bundled iOS model from stock pico";
[8.11](../08-ml-architecture.md#811-open-source-training-framework) line 396
agrees. [8.10](../08-ml-architecture.md#810-one-training-derived-ios-model)
rule 6, line 340: "R1 ships one stock release with both models, built by the
release pipeline". [24.5](../24-github-actions-automation.md#245-shared-and-local-workflow-code)
line 147: the R1 model "is fetched at build time".

**Problem.** Since ADR-0031 the stock Mac model is pico plus a project-made
adapter and category head (docs/02 line 130). Making them is `train` in bake
mode: a prompted teacher pass of about 25 to 46 hours
([section 18](../18-risks-and-unknowns.md) line 31), then `check`, then
`package`, which signs with the project's Ed25519 key. R1 schedules none of
`train`, `check` or `package`; they arrive in R2. No Buildkite queue
([24.3](../24-github-actions-automation.md#243-runners-and-hardware)) runs a
multi-day training job, `release.example.yml` only archives and tests, and
no document says where the project model-signing key is kept. Section 24.5
says the model is fetched, 8.10 says the pipeline builds it, and nothing
produces the URL it is fetched from.

**Resolution [recommendation].** Add the stock bake to R1: `train` (bake
mode), `check` and `package` as project-internal commands, as R1 already
does for `scrub` and `derive`. Name the machine that runs the teacher pass,
and define the custody and use of the project signing key (which machine,
who can sign, how rotation works, per 32.4). Then make 8.10 rule 6 and 24.5
say the same thing: a model release is built and signed outside the app
release pipeline, and the app release fetches it by digest.

### F04. The release schema cannot hold the request budget

**Where.** [`secure-delivery.schema.json`](../specs/secure-delivery.schema.json)
`profile` (lines 54 to 87) and `release` (lines 88 to 118);
[8.11](../08-ml-architecture.md#811-open-source-training-framework) line
405; [8.10](../08-ml-architecture.md#810-one-training-derived-ios-model)
rule 6; [32.4](../32-secure-training-model-delivery.md#324-signed-release-and-trust).

**Problem.** Three gaps:

1. `package` writes "the request budget it computes" into `release.json`,
   and BUDGET-02 "recomputes `wrapper_tokens`, `request_token_limit` and
   `parallel_sequences` from the manifest". The profile has
   `additionalProperties: false` and no budget or wrapper field. The only
   candidate, `input_contract_sha256`, is a digest that 32.4 says must match
   the app's known contract, so it cannot carry a per-model budget.
2. 8.10 rule 6 says a model's tuple hash covers "base weights, adapter,
   category head, category list, tokenizer, wrapper and request budget".
   32.4 computes `tuple_sha256` from the profile and its blob entries only.
   The category list is release-level, so two releases with the same weights
   and a reordered category list get the same tuple hash. The synced model
   choice and the inference-cache key then cannot tell them apart.
3. 8.10 rule 6 says base weights the Mac app already ships "are listed by
   digest and not repeated". The format has no way to mark a blob as
   supplied by the app, while CON-02 rejects "absent blob references", so a
   personal release must either carry the 812 MB GGUF or be rejected.

**Resolution [recommendation].** Add a `request_budget` object (post limit,
wrapper token IDs digest, request limit, parallel sequences) to the
`macos-decision` profile. Put the profile's category IDs, in head-row order,
inside the profile so the tuple hash covers them. Add a blob source
`bundled` that names an app-shipped digest and is never extracted. Update
CON-02 fixtures for all three.

### F05. The release schema requires a Mac profile and one category list

**Where.** [`secure-delivery.schema.json`](../specs/secure-delivery.schema.json)
lines 99 and 107 to 109; [8.10](../08-ml-architecture.md#810-one-training-derived-ios-model)
rules 5 and 6; [30.5](../30-inference-placement.md#305-filters-at-inference).

**Problem.** `profiles` requires exactly one `macos-decision` profile, and
`categories` is one list for the whole release. Two documented cases cannot
be expressed:

1. 8.10 rule 6 says a release holds "a Mac model ..., an iPhone and iPad
   model, or both", and rule 5 lets a user choose an iPhone and iPad model
   that is not a student of their Mac model. An iPhone-only import fails
   CON-02.
2. 30.5: if one personal category's derived head fails the device checks,
   "the category is Mac-only". The iOS model then has fewer head rows than
   the release's category list. BUDGET-02 and `ArtifactValidation` ("one
   head row per category") reject it, or bind the wrong names to its rows.

**Resolution [recommendation].** Allow a `user-import` with only an
`ios-encoder` profile. Give each profile its own category ID list (a subset
of the release's categories, in head-row order), which also resolves F04
item 2.

### F06. The export cap forces erasure

**Architecture resolution [design choice, 2026-11-18].**
[32.3](../32-secure-training-model-delivery.md#323-version-1-dataset-and-provider-protocol)
now defines an indexed snapshot with no aggregate row/byte cap. Limits apply per
batch; all batches must verify before training. The schema, CON-02, snapshot flow
and training input agree. This resolves the specification gap, not a product test.
The original finding below is historical.
Optional [retention](../09-data-architecture.md#retention-policy) remains off by
default and is not required to make an export fit.

**Where.** [32.3](../32-secure-training-model-delivery.md#323-version-1-dataset-and-provider-protocol)
lines 112 to 115 ("4,096 examples ... Reject oversized transfers; ask for a
smaller snapshot rather than truncating it"); schema line 42
(`maxItems: 4096`).

**Problem.** Rows are never removed automatically (section 9), and every run
trains on everything collected so far
([8.8](../08-ml-architecture.md#88-personal-training-from-clustered-marks)
line 190; [2.4](../02-product-business-architecture.md#24-premium-orchestration-future-context-only)
lines 290 to 291, "nothing is dropped between rounds"). A user who marks 20
items a day reaches 2,048 pairs, 4,096 examples, in about 100 days. After
that every export is rejected. The only way to shrink a snapshot is remove,
which erases rows everywhere (31.7 item 2, "Removal is the only action").
The user must permanently delete their own data to train again.

**Resolution [recommendation].** Let one snapshot span several batches
under one snapshot ID. The protocol already keeps IDs stable across
overlapping exports, so the 4,096 limit becomes a per-batch decoder limit,
not a lifetime limit. If the owner prefers a hard cap, state it as a product
limit in 2.0 and tell the user before they reach it.

## Medium

### F07. `check` and `package` depend on each other

**Where.** [8.11](../08-ml-architecture.md#811-open-source-training-framework)
command table, lines 404 to 405, and rules 1 to 3; MODEL-03.

**Problem.** `check` "runs the device checks on a release" and outputs a
"check report bound to the release digest". `package` writes `release.json`,
which defines that digest, and "refuses a model without a passing check
report" (rule 2). If the report goes inside the release, the digest covers
the report: circular. Also, the report is written by the user's own copy of
the open-source tool, so the app cannot trust it. MODEL-03's check that an
import "lacks a passing `local-training check` report bound to its digest"
tests only that a file exists.

**Resolution [recommendation].** Run `check` on the models, binding the
report to their tuple hashes, then let `package` write and sign the release.
Treat the report as advice to the user. Move every check that matters for
device safety into the app's on-device checks; BUDGET-02 is already repeated
there.

### F08. Many categories make the Mac slower, not faster

**Where.** [30.10.2](../adr/0031-baked-classifier-no-prompt.md)
item 4, lines 454 to 466; BUDGET-02;
[8.10](../08-ml-architecture.md#810-one-training-derived-ios-model) rules 4
and 5.

**Problem.** The number of categories is not limited, and each category's
screen head passes its own share of items to pico. A release whose union
pass share is above `screen_pass_share_max` fails BUDGET-02. A personal run
with 30 clusters can fail it. The documented outcome of a failed derivation
is a Mac-only release whose Mac model runs unscreened, which sends every
visible item to pico at about 152 ms each, more work than the screen that
was rejected. The iPhone also loses the new personal model. No input can
change the result: there is no category cap, thresholds are forbidden, and
retraining on the same rows gives the same clusters.

**Resolution [recommendation].** Compare a screen with the unscreened cost
instead of failing it: ship any screen that passes less than everything,
and let the governor (29.9) limit throughput. Or define a framework constant
that merges the smallest clusters when the share is too high. Either option
touches the "no thresholds" rule in 2.0, so the owner decides.

### F09. Mac-only releases from project and Premium runs

**Where.** [32.5](../32-secure-training-model-delivery.md#325-preparation-and-recoverable-activation)
line 233: "Project training and future Premium publish only `paired`
releases; failed derivation keeps the old pair." Against that,
[8.10](../08-ml-architecture.md#810-one-training-derived-ios-model) rule 4,
lines 281 to 282: "A self-hosted or Premium run then writes a release with
only the Mac model". MODEL-06 accepts only paired releases and primary-only
user imports.

**Problem.** When a Premium full derivation fails the iOS caps, 8.10 delivers a
Mac-only release, and 32.5 with MODEL-06 forbids publishing it. A Premium
user's paid run is either withheld or rejected by its own gate.

**Resolution [recommendation].** Pick one rule. If Premium may deliver a
Mac-only result, add a release kind for it and accept it in MODEL-06. If
not, 8.10 rule 4 should say that Premium keeps the old pair and reports the
failure.

### F10. Two definitions of the storage window

**Where.** [ADR-0031](../adr/0031-baked-classifier-no-prompt.md) line 66:
rows are cut to "the active model's post token limit".
[30.10.3](../adr/0031-baked-classifier-no-prompt.md)
item 6, lines 509 to 523: "the stock Mac model's post token limit, counted
with the pico tokenizer". BUDGET-04; the dataset schema's single
`storage_window_tokens`.

**Problem.**

1. The two definitions differ whenever a user model is active.
2. `post_token_limit` is a per-release value that `package` computes. When a
   later stock release changes it, for example after `n_ctx` 4,096 is
   measured, old rows stay cut at the old window and new rows at the new
   one. Equal items then have different stored text, the export's equal-text
   check stops matching, and a dataset mixes windows under one
   `storage_window_tokens`.
3. On a Mac running a user model with another tokenizer, or with ML paused,
   capture needs the pico tokenizer, but "capture never waits for inference
   or model loading" (section 10 step 1). The macOS memory ledger has no
   tokenizer entry (C04).
4. The iPhone and iPad containing app must cut rows with the pico tokenizer,
   and no document says the iOS app ships it. BUDGET-04 keeps uncut rows out
   of exports but not out of iCloud sync, so another device can receive an
   uncut row.

**Resolution [recommendation].** Make the storage window a framework
constant with its own version and tokenizer digest, independent of any
release; update ADR-0031 to match. Ship the pico tokenizer in every app and
add it to each memory ledger. Cut a row before it enters the sync outbox.

### F11. The pending OK sample has no owner

**Where.** [Section 6, SitePlugin contract](../06-plugin-architecture.md#siteplugin-contract)
lines 201 to 209; PAIR-01.

**Problem.** "If the list is empty, the mark is stored with its OK sample
pending, and the next item scrolled past on that site fills it." The list is
in page memory and dies with the page session, and the background caches
only site states. A later page does not know that a pending mark exists
unless it asks native code, which PERF-06 forbids per item. With sync on, a
pending mark can reach a second device, and if both fill it the pair has two
OK samples, breaking PAIR-01's "exactly one". If the user turns the site
off, the mark never completes and never trains, which the Collected data
screen does not show.

**Resolution [recommendation].** Fill a pending OK sample only within the
same page session; otherwise the pair stays incomplete and 31.7 shows it as
such. If cross-session filling matters, keep one pending slot per site in
the native store, return "pending exists" with the site state the
background already fetches, and let only the capturing device fill it.

### F12. Release `sequence` and `filter_id` are undefined for users

**Where.** [32.4](../32-secure-training-model-delivery.md#324-signed-release-and-trust)
lines 173 and 189 to 191; schema lines 95 and 98.

**Problem.** Replay protection keeps "the highest sequence per
signer/audience/filter", and "personal releases must match the local owner
and filter". No document defines a filter or says how `package` assigns
`sequence`. A user who packages again on a second Mac, or after reinstalling
the framework, starts again at 1, and the app rejects the release as replay
or same-sequence equivocation.

**Resolution [recommendation].** Define `filter_id` (for example, an opaque
ID the app creates and hands to the framework when the user pairs a
signing key) and a sequence that needs no stored counter, such as UTC
milliseconds at packaging time. State that deleting models keeps the
high-water mark.

### F13. Per-category yes and no examples are unbalanced

**Where.** [8.8](../08-ml-architecture.md#88-personal-training-from-clustered-marks)
steps 2 and 4, lines 154 to 172; [8.3](../08-ml-architecture.md#83-filters-and-the-cover-decision)
line 72; CAT-01 and PAIR-01.

**Problem.** Each marked row is a yes example for its own category only, and
each OK sample is a no example for every category. Yes and no are equal
only in total. With k equal clusters, each head trains at about 1 yes to k
no. A run with 10 clusters of 50 pairs gives each head 50 yes against 500
no, and the answer threshold is fixed at one half with no calibration, so
heads lean towards "no" and leave marked kinds of content uncovered. This
gets worse as categories grow (F08), and with evaluation forbidden nothing
detects it. Separately, step 2 removes duplicate marked rows without saying
whether their OK samples are removed too; if not, total equality also fails.

**Resolution [recommendation].** Weight each head's loss so that yes and no
carry equal weight per category, as a framework constant recorded in the
release record, and reword CAT-01 and PAIR-01 per category. State that
removing a duplicate marked row removes its whole pair.

### F14. Stock categories cannot be dropped

**Where.** [Section 2.0](../02-product-business-architecture.md#20-product-intent-and-user-control)
lines 17 to 19: the six stock categories "are a starting point, not a
mandatory judgment, and no model has thresholds or other settings to tune".
[30.7](../30-inference-placement.md#307-fitness-for-the-task) line 303:
"There is no per-category switch (section 2.0)".

**Problem.** An R1 or R2 user who does not find promotion polarizing cannot
stop promotional posts being covered except by turning a whole site or all
filtering off. A personal model arrives only in R3, and naming needs a
machine that runs a 12B LLM ([section 18](../18-risks-and-unknowns.md) line
38). Until then the authors' six categories act as a fixed filter, which is
in tension with REQ-AGENCY.

**Resolution [recommendation, owner decision].** Either add a per-category
on/off switch (a choice, not a tuned threshold), or reword 2.0 to say that
stock categories apply as a set and that the alternatives are another
starting model or personal training. This decision also bears on the open
30.7 question of shipping three or six categories in R1.

## Low

### F15. A mark loses its pair when its OK sample is marked later

**Where.** [Section 10](../10-critical-data-flows.md#capture-synchronize-and-export)
step 5, lines 80 to 90; [31.7](../31-privacy-consent-and-legal-notices.md#317-collected-data-see-remove-and-count)
item 1.

**Problem.** The user scrolls past post A and marks post B, so A becomes B's OK
sample. Later the user marks A. Every export removes A as an OK sample, so
B's pair is incomplete in every training run. This is documented, and the
export preview counts the removals, but the Collected data screen still
shows B as "eligible for training", because hashes exist only during an
export.

**Resolution [recommendation].** Show such marks with an accurate status
after the first export that removes their OK sample, or state in 31.7 that
"eligible" means "eligible before the export check".

## Cleanup (C01 to C09)

| ID | Where | Problem |
|---|---|---|
| C01 | [`ci.example.yml`](../specs/ci.example.yml) | BUDGET-04 has stages P and B but appears in no step label, so GEN-01 fails on the example |
| C02 | [32.4](../32-secure-training-model-delivery.md#324-signed-release-and-trust) lines 166 to 168 | Accepts "a bounded ZIP of the complete `.mlpackage`" and also rejects "nested archives" |
| C03 | docs/07 lines 78 to 79, docs/09 line 19, docs/25 lines 91 to 92, docs/12 line 23, docs/14 line 24, ADR-0025 lines 46 to 50, glossary line 59 | Vocabulary from replaced designs: `CategoryMembership` and user-created topic groups, "evaluation" as a release obligation, "student-to-primary agreement", ADR-0025's agreement gate and old derivation hours, "Device coverage ... none excluded" (section 29.5 now admits only the App Store's restricted devices) |
| C04 | [`memory-ledger.example.yaml`](../specs/memory-ledger.example.yaml) | The macOS profile has no tokenizer entry (see F10), and both `redactor` entries use `kind: detector`, which the [29.4](../29-device-performance.md#294-memory-ledger-and-weight-mapping) table (line 129) does not allow |
| C05 | [docs/17](../17-entire-architecture.md) lines 50 to 51; [product AGENTS.md template](../../agents/unpolar/AGENTS.md) line 48 | Docs/17 says "obtain required commit confirmation", while this repository's AGENTS.md says to commit and push verified work without waiting. The template's "Write no comments of any kind" (CMT-01) conflicts with agents' global rule to mark deliberate shortcuts with a `ponytail` comment; state which rule wins in the product repository |
| C06 | docs/09 line 40, docs/11 line 16 | "Explicit resolution" of concurrent settings edits and contradictory mark heads has no UI or rule, so conflicting marks stay out of training with nothing for the user to do |
| C07 | [`modules.example.yaml`](../specs/modules.example.yaml) lines 87 to 93; docs/05 line 62 | `local-training` is declared `languages: [python]`, but `scrub` runs "through a Swift helper on macOS" that shares the app's redactor configuration (docs/08 line 400) |
| C08 | [docs/14](../14-licensing-strategy.md) line 62 | The pinned naming LLM is `basal-omni-1.1-max`, but the GGUF given for llama.cpp is `basal-omni-1.0-max-GGUF` |
| C09 | docs/01 lines 44 and 46; docs/06 line 199; docs/18 line 17 | The docs/01 decisions table: the Inference profiles row lacks its Where cell, which sits at the end of the Training row. Docs/06 says "section 30.3" but links `#302-shared-design`. Docs/18 cites "30.10.5 item 6" for the length distribution, which is item 5 |

## Checks run on this revision

- Relative links and anchors across every Markdown file: zero broken.
- Every REQ ID used is defined in the docs/02 table: zero undefined.
- JSON and YAML under `docs/specs/` parse.
- Not run: the Buildkite MCP `validate_pipeline` tool, which was not
  available in this session. No pipeline file changed.
