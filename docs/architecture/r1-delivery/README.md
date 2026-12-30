# R1 delivery backlog

**[user requirement, 2026-12-06 UTC; reconciled 2026-12-11 UTC by ADR-0067, ADR-0068, ADR-0069, and ADR-0070]** R1 is inference only
([ADR-0055](../adr/0055-inference-only.md)); R2 follows it before the mid-2027 milestone ([Deferred to R5 or R6](#deferred-to-r5-or-r6)). **130 implementation cards are active (63 `Done` + 67 `Planned`, including migration track `M01`–`M06`)**: per [ADR-0070](../adr/0070-github-hosting-and-github-actions-cicd.md), every repository lives canonically on GitHub (`github.com/bajor/*`) with GitHub Actions CI/CD (zero Buildkite, zero `*-releases` mirrors) and daily development on GitHub-backed Entire Trails (`--project gh/bajor`). Migration track **Group M (`M01`–`M06`) runs first before all remaining unstarted R1 cards** (`P01`, `005`, `017a`, `036a`, `066c`). `github.com/bajor/unpolar-architecture` remains permanently alive as the high-level orchestrator ([ADR-0067](../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)), Group A (`001`, `003`, `005`, `026c`) and `017a` execute in `github.com/bajor/unpolar-architecture`, `P00a` (`github.com/bajor/skills`), `M02` (`github.com/bajor/github-workflows`, replacing historical `P00b`), `017b` (`github.com/bajor/unpolar` self-hosted GitHub Actions `device-lab` runners), and `017c` (`github.com/bajor/unpolar` isolated `release-signing` runner) unblock CI-runner scheduling, `P03d` (`github.com/bajor/unpolar`), `P03e` (`github.com/bajor/unpolar`), `036b`/`036d`/`036e`/`036f`/`036g` (`github.com/bajor/unpolar-sites` with native GitHub Releases, [ADR-0068](../adr/0068-sites-repository-in-r1-and-github-releases.md)), `066i` (`github.com/bajor/unpolar-inference`), `066k` (`github.com/bajor/unpolar-inference`), `066l` (`github.com/bajor/unpolar-inference` skill lock), `069p` (`github.com/bajor/unpolar-inference` sandboxed `.appex` Metal probe), and `061c` (`github.com/bajor/unpolar-website` website sync) enforce pre-push performance/boundary/contract sync, immutable native GitHub Releases, sandboxed macOS `.appex` probe verification (after `017a` + `066k` + `066i`), and anti-drift verification (before `007`/`008`, `037`/`045`, `066`, `069`, and `061d`/`061b`/`062` respectively), their `-bdd` follow-ups are merged as inline behavioral test specifications (`status: Merged`, implemented directly via native Swift Testing `@Test`, Vitest and XCUITest inside each card's PR rather than separate blocking Gherkin PRs per [ADR-0064](../adr/0064-architecture-review-hardening.md) decision 16), cards `010a`, `P04`, `P05`, `P06` (folded into `P00` per ADR-0067) and `P13` (and their follow-ups) are `Withdrawn`, and cards `041a`, `050b`, `061d`, `062a` and `071a` close the R1 shell, cross-site inference isolation, Polish website + `basal` credits, TestFlight beta review ([ADR-0069](../adr/0069-r1-testflight-beta-and-website-invitations.md)) and model-bundling gaps. 23 cards and follow-ups keep `status: Deferred` (model import `077`, imported sites `080`–`082a` for R5, and the training repository's bootstrap `066b`, `066e`, `066f`, `066h`, `066j` and `078d`, moved to R6 by [ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md) and [ADR-0084](../adr/0084-r2-engine-first-type-design-and-hardening.md)); the iCloud sync cards 083 to 085 and the collection cards withdrawn by ADR-0081 keep `status: Withdrawn`. All are listed under [Deferred to R5 or R6](#deferred-to-r5-or-r6). In a kept card, any deferred behavior is out of scope. No release has Premium, data collection, export or iCloud sync ([ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).

**[user requirement, 2026-12-08 UTC]** R1 includes both X and Instagram
([ADR-0062](../adr/0062-r1-bundles-x-and-instagram.md)). Cards 045, 045a and
050 and their follow-ups cover both plugins, their bundling and isolation;
079 qualifies performance for each, and 063 rejects a release missing either.
Existing card IDs and filenames are retained.
After R1 the [optimization backlog](../optimization-delivery/README.md)
takes over.

**[user requirement, 2026-12-18 UTC] Architecture approval (card
[005](tasks/005-capture-contract-approval.md)).** The owner approved this
architecture for R1 product work. The R1 / R2 Free boundary of
[section 25.4](../25-roadmap.md#254-releases-after-bootstrap) is final for R1:
any R1 status, notice or document that claims collection, capture sync, export
or training is a defect to remove.
[ADR-0055](../adr/0055-inference-only.md),
[ADR-0058](../adr/0058-premium-collection-and-training.md),
[ADR-0059](../adr/0059-r2-capture-sync-and-free-model-import.md),
[ADR-0062](../adr/0062-r1-bundles-x-and-instagram.md),
[ADR-0063](../adr/0063-icloud-syncs-only-collected-data.md),
[ADR-0071](../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)
and
[ADR-0072](../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)
are `Accepted`. The approval identity is this
record together with the owner's merge of its pull request on `main`, whose
commit card 005 records as `completed_commit`. The approval unblocks `026c`
(then `008`) and `066`. It does not authorize archiving `unpolar-architecture`
([ADR-0067](../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)),
an external TestFlight beta or App Store release
([ADR-0069](../adr/0069-r1-testflight-beta-and-website-invitations.md)), and it
closes no device or performance experiment.

**[design choice, 2026-11-17 UTC]** This is an executable planning backlog,
not evidence of completed work or authorization to create the product repository,
change account settings, merge, archive a repository or submit an app.
Until 2026-12-06 all 256 tasks were active: 128 implementation cards and
their 128 follow-up cards. Cards 006, 014, 024 and 026b are merged into
group P and remain only as redirects. The source reviewed when drafting is
architecture commit `0de279a79b9e118512fb25a0dafd426f2ec1b4e5`; group P was
added from commit `e08ce921743713c47750868bd38fe517172aa9e2`; group I was added
from commit `0d6e0f4`, when [ADR-0034](../adr/0034-inference-ships-in-r1.md)
moved inference into R1; group J was added on 2026-11-25 UTC, when
[ADR-0035](../adr/0035-imported-site-plugins.md) let the user import a site,
and cards 066a and 066b on the same day, when
[ADR-0036](../adr/0036-separate-training-repository.md) moved the training
framework into its own repository. Group I's cards were listed only in the
diagram until group J was added. On 2026-11-26 UTC cards 036a, 045a, 051a,
066c, 072a, 080a and 082a were added and others moved repository, when
[ADR-0037](../adr/0037-inference-repository.md) and
[ADR-0038](../adr/0038-site-plugins-repository.md) gave the decision engine
and the site plugins their own repositories. On 2026-11-27 UTC cards P03b,
036b, 066d and 066e added each repository's architecture-diagram
verification skill after its repository-creation card, and cards 066f and
069a added the training and inference metrics-history skills (DIAG-01,
HIST-01). Card 026c, added the same day, blocks group D until the owner
decides the redaction budget and fail-closed timeout the floor-iPhone
measurements left open, and the storage window the prompt-fit run bounds
([section 33.19](../33-r1-experiments.md#3319-the-run-of-2026-11-26)). Card
073a, added the same day, carries the per-site filter cap and its latency
metric gates (FILTER-02, PERF-10), when
[ADR-0039](../adr/0039-filters-attach-to-sites.md) scoped filters to
sites; on 2026-11-29 UTC cards 026c, 061, 072a, 073, 073a, 074, 075 and
081 changed when [ADR-0042](../adr/0042-site-filters-with-answer-choices.md)
gave each site its own ordered filters of 2 to 5 answers, and cards 061, 072a,
073, 073a, 074, 075, 079, 081 and 084 changed again the same day when
[ADR-0045](../adr/0045-one-filter-per-domain.md) replaced the per-site cap
with one filter per registrable domain. Card 010a, added on 2026-11-29 UTC, takes CMT-01 out of card 010 so
the zero-comment rule has its own pre-commit and Buildkite acceptance on the
shared `comments` check; card 011 now waits for it. Group K, cards 083 to
085, was added on 2026-11-29 UTC, when
[ADR-0043](../adr/0043-icloud-sync-ships-in-r1.md) moved iCloud sync into R1;
card 057 now waits for 085. On the same day cards 051, 051a, 052 and 053
were removed when [ADR-0044](../adr/0044-r1-bundles-only-x.md) took YouTube
out of R1; card 082a took over the cross-site isolation checks of 053.
Cards 026c and 027 changed the same day when
[ADR-0046](../adr/0046-redact-handles-and-names.md) added handles and names
to redaction: 026c now waits for the 33.18 re-run and also decides the
`redactor` entry, and 027 builds the handle and name finders. On the same day
every active card got a follow-up card, `<ID>-bdd`, that verifies the merged
task with Gherkin scenarios; the [follow-up protocol](bdd-follow-ups.md#order-and-execution)
sets which cards wait for it, and the redirect cards get none. On
2026-12-01 UTC cards 038 to 043, 046, 048, 074 and 084, their follow-ups, 049-bdd and
064-bdd changed when [ADR-0051](../adr/0051-collection-is-the-users-choice.md) made
collection the user's choice. On the same day cards P01a, P03c, 036c, 066g
and 066h were added, so every repository records its pushes in the journey
repository with objective metrics, right after it
is created (JRN-01). Card 061a, added the same day, builds a plain project
website from the release's own files: where the code is, how unpolar works,
its licenses and the Privacy Policy as shipped (WEB-01); card 062 now waits
for it and uses its policy page as the public privacy-policy URL. Card 061b,
added the same day, gives the website and the extension one house style from
the token source of card P11, with the rules the hosted website repository
already checks (STYLE-01). On 2026-12-03 UTC cards 074 and 074-bdd
changed when the owner asked for a dim switch on each answer of a filter and
a check that at least one answer is switched on and one off; the check stays
in the `FilterDefinition` construction of card 073, and FILTER-01's journeys
cover the editor. On the same day the owner limited what the product,
inference and training repositories record in the journey repository to
performance and every training metric: cards P01a, P03c, 066g and 066h
and their follow-ups changed; cards P09, 066f and 069a and their
follow-ups now keep the record of a failing run or give each history
value a noise threshold, so the journey can name regressions; and cards
036c and 036c-bdd were removed, because the sites repository writes no
performance record (JRN-01). Later that day the owner asked for the story
behind the numbers: cards P01a, P03c, 066g and 066h and their follow-ups
now have each entry name every commit of its range with what it changed,
and explain each regression and improvement with its commit, its cause and
the commands that reproduce it, showing code and profiles where they
explain it; card P09's `perf-check` records the cause it found (JRN-01,
PERF-09). On 2026-12-04 UTC cards 078a to 078d were added when
[ADR-0052](../adr/0052-engine-releases-flow-into-the-app.md) let engine
releases flow into the app: the inference repository measures every push on
the floor devices against the limits its contract declares and charts each
performance metric (078a, PERF-11, HIST-02), publishes a DecisionKit release
from every green `main` (078b, REL-02), and the product (078c) and the
training repository (078d) take each MINOR release on their own (PIN-01).
Card 066a's tag step became 078b's release step, and card 079 now waits for 078c. On 2026-12-05 UTC the owner removed the original journey repository: cards P01a, P03c, 066g and 066h and their follow-ups now write performance reports into `github.com/bajor/unpolar-performance` under `reports/<repo>/`, listed at <https://bajor.github.io/unpolar-performance/raporty.html>, and gate JRN-01 became PERF-12. The same day the owner let a domain's filter hold up to three questions on the Mac, of which only the first syncs and runs on iPhone and iPad (ADR-0045 decisions 8 to 10); cards 072a, 073, 073a, 074, 075, 078, 079 and 084 and their follow-ups changed. On 2026-12-06 UTC the owner made R1 inference only ([ADR-0055](../adr/0055-inference-only.md)): 33 cards and their follow-ups became `Deferred`; cards 003, 005, 026a, 030, 037, 044, 050, 057, 060, 071, 072a and 079 now depend on the nearest kept card; card 071 moved to the inference repository; cards 001, 003, 005, 026c, 038 to 042, 057, 058, 074 and 075 lost their collection, import and sync steps, and Try it in 074 runs on text the user types or pastes.

On 2026-12-07 UTC [ADR-0060](../adr/0060-summed-dim-probability-and-threshold-help.md)
kept the sum-and-threshold gate instead of the highest-answer alternative.
Cards 073 and 074 and their follow-ups now check the hiding set of every Mac
question and explain each editable threshold through accessible help.

On 2026-12-09 UTC [ADR-0063](../adr/0063-icloud-syncs-only-collected-data.md) took iCloud sync out of R1 entirely and
limited it, from R2, to Premium collected data. Card 083 and its follow-up
are withdrawn like 084 and 085; capture sync of opt-in collected data was
initially assigned to Premium (`P2-01`) and then moved by
[ADR-0071](../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)
into the Free R2 collection track (`COL-01`..`COL-03`). Cards 008, 041, 057, 061 and 061a and the follow-ups 041-bdd,
049-bdd, 057-bdd, 061-bdd, 062-bdd, 063-bdd, 074-bdd and 081-bdd lost their
sync cases or now check that nothing syncs. Later on 2026-12-09 UTC
[ADR-0064](../adr/0064-architecture-review-hardening.md) reconciled active
R1 cards (`P02`, `P09`, `P10`, `P17`, `005`, `020`, `020a`, `025`,
`026a`, `026c`, `039`, `040`, `061a`, `066c-bdd`, `070`, `071`, `075`,
`078b`, `078c`) with inference-only R1, X+Instagram, native Swift Testing /
Vitest behavioral checks, `P09` docs-only exclusion and streamlined R1
gates, keeping the June 2027 schedule unchanged. On 2026-12-10 UTC
[ADR-0068](../adr/0068-sites-repository-in-r1-and-github-releases.md) restored
`github.com/bajor/unpolar-sites` from the start of R1 strictly for `SitePlugin` and
bundled `x` and `instagram` plugins (publishing immutable `vMAJOR.MINOR.0`
tarballs on `github.com/bajor/unpolar-sites`), reactivating `036b`,
`036b-bdd`, and `036d`, adding `036e`/`036f`/`036g`, moving `036a` and `045`
into `github.com/bajor/unpolar-sites`, and keeping imported sites (`080`–`082a`) and
YouTube deferred to R5 ([ADR-0084](../adr/0084-r2-engine-first-type-design-and-hardening.md)).

On 2026-12-10 UTC [ADR-0069](../adr/0069-r1-testflight-beta-and-website-invitations.md)
scoped R1 completion to an authorized **Apple TestFlight external beta** release
and form-free testing invitations on the project website (`https://unpolar.app/`),
updating `061a`–`061d`, `062`, `062a`, `P17`, `063`, `064`, and `065` without
changing any `depends_on` edges or card IDs; public App Store publication moves
after R1.

**[user requirement, 2026-11-18 UTC]** Group P runs first. It creates the
generic simplicity and reuse skill first, then the monorepo, verification
workflow and delivery pipelines with inert apps;
the other groups then continue in their existing order. Group P encodes no R1
product behavior, so it does not wait for tasks 001 to 005. Each group P gate
applies to every trail created after the task that introduces it merges.

The [release matrix](../25-roadmap.md#254-releases-after-bootstrap) owns scope;
the [requirements](../02-product-business-architecture.md#stable-requirement-references)
own REQ definitions; the [gate catalog](../20-enforcement.md#203-gate-catalog)
owns enforcement; and the [executable R1 delivery contract](r1-delivery-contract.md)
([r1-delivery-contract.yaml](../specs/r1-delivery-contract.yaml)) maps each R1
obligation to its owner, acceptance case, gate, and task. Task IDs below are
work identifiers, not requirements.
Where sources disagree about R1 behavior, complete tasks 001 to 005 before
encoding a choice. Publishing this backlog does not resolve those disagreements.

## How to execute

1. Read the [agent protocol](agent-protocol.md), then the next task file. For
   a follow-up card, or a change that edits a `@task-` scenario, also read
   the [follow-up protocol](bdd-follow-ups.md).
2. Use each file's `depends_on` field as the dependency authority. The default
   is deliberately sequential: the preceding task must be accepted and merged
   through the authorized workflow. An implementation PR being open is not enough.
   Migration track `M01`–`M06` ([ADR-0070](../adr/0070-github-hosting-and-github-actions-cicd.md))
   runs first before all remaining unstarted R1 cards (`P01`, `005`, `017a`,
   `036a`, `066c`), after which parallel product/sites/inference/architecture
   tracks (`P01`, `005`, `017a`, `036a`, `066c`) and delivery branches
   (`P17` after `017c` + `019`) run beside the main
   chain and join it where a card's `depends_on` names them. Paired `<ID>-bdd`
   inline behavioral specs (`status: Merged`) live alongside their source cards
   and execute inside each source card's PR ([ADR-0064](../adr/0064-architecture-review-hardening.md)
   decision 16; implementation cards never depend on `<prev>-bdd`). Each group P
   card also lists the earlier outputs it actually uses.
3. Produce one review-sized change per task. If it exceeds a 15-minute complete
   review, split it into explicitly linked subtasks before implementation; keep
   the original ID and update downstream prerequisites. Do not compress code or
   omit tests to fit. The cards are a starting decomposition, not a PR quota.
4. Record real change URLs, exact source revisions and check results in the task
   handoff. Do not mark a task accepted from a promise, checkpoint or screenshot.
5. Do not start a later task merely to work around a blocked prerequisite.

## Trail grouping

Letters are intent groups, not already-created Entire trail numbers. Reuse an
existing trail with the same intent; otherwise create its trail when work starts.
Each implementation task becomes its own repository branch change within the
group. Use the installed Entire help for publication and authorization rules.

| Group | Intent | Tasks | Target repository |
|---|---|---|---|
| M | GitHub hosting and GitHub Actions migration ([ADR-0070](../adr/0070-github-hosting-and-github-actions-cicd.md)) | M01, M02, M03, M04, M05, M06 | `M01`/`M06` in `github.com/bajor/unpolar-architecture`; `M02` in `github.com/bajor/github-workflows`; `M03` in `github.com/bajor/unpolar-website` (+ `github.com/bajor/unpolar`); `M04` in `github.com/bajor/unpolar-performance`; `M05` in `github.com/bajor/unpolar-inference` |
| P | Monorepo, verification workflow and delivery | P00, P00a, P00b (historical Done), P01–P17, P01a, P03a, P03b, P03c, P03d, P03e, 007, 017a, 018 (P04, P05, P06, P13, 017b, 017c withdrawn) | `P00`, `P00a` in `github.com/bajor/skills`; `P00b` historical in `buildkite-pipelines` (superseded by `M02`); `P01a` in `github.com/bajor/unpolar-performance`; `017a` in `github.com/bajor/unpolar-architecture`; remaining tasks in `github.com/bajor/unpolar` (dual-repo `P03c` publishes reports to and `P03d` reads `github.com/bajor/unpolar-performance`) |
| A | Make the R1 contract and locked defaults implementable | 001, 003, 005, 026c | `github.com/bajor/unpolar-architecture` ([ADR-0067](../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)) |
| B | Repository and verification foundation | 008 to 013, 015, 016 (010a withdrawn by ADR-0064; 017b withdrawn by ADR-0092) | `github.com/bajor/unpolar` |
| C | Apple/Safari foundations and qualification | 017, 019, 020, 020a, 021 to 023, 025, 026a (plus P03b, P11, P12 after 019) | `github.com/bajor/unpolar` |
| D | Local atomic file store and consent state | 030 to 032 (027 to 029 and 033 to 036 deferred) | `github.com/bajor/unpolar` |
| E | Consent, app shell and site controls end to end | 036a, 036b, 036d, 036e, 036f, 036g, 037 to 041c, 042 (043 deferred) | `github.com/bajor/unpolar-sites` (`036a`–`036g`, publishing to `github.com/bajor/unpolar-sites`); `github.com/bajor/unpolar` (`037`–`042`, pinning `@unpolar/sites` over HTTPS) |
| F | X and Instagram extraction and pre-inference isolation | 044, 045, 045a, 050 (046 to 049 deferred) | `github.com/bajor/unpolar-sites` (`045`, releasing `v1.1.0` to `github.com/bajor/unpolar-sites`); `github.com/bajor/unpolar` (`044`, `045a`, `050`) |
| G | Collected-data interface, deferred | 054 to 056, all deferred | `github.com/bajor/unpolar` |
| I | Local inference, user filters, bundling, post-training 4-bit `pico-t`, and isolation | 066c, 066d, 066g, 066i, 066k, 066l, 066, 066m, 066a, 069p, 069, 067, 068, 070, 072, 071, 071b, 071c, 071d, 078, 078p, 069a, 078a, 078b, 071e, 071f, 071a, 072a, 072m, 073, 073a, 074, 074a, 074b, 075, 050b, 076, 079, 078c, 071g (066b, 066e, 066f, 066h, 066j, 077, 078d deferred) | `github.com/bajor/unpolar-inference` for 066c–078b and `071e`; `github.com/bajor/unpolar-post-training` for `071c`, `071d`, `071f` ([ADR-0077](../adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md)); `github.com/bajor/unpolar` for 071a–078c and `071g` (including `072m`, `074a`, `074b`, `050b`) |
| J | Primitive imported sites, removable defaults, and `(i)` AI instructions ([ADR-0098](../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)) | 080, 080a, 081, 082, 082a | `github.com/bajor/unpolar-sites` (`080`, `082`); `github.com/bajor/unpolar` (`080a`, `081`, `082a`) |
| K | iCloud sync, withdrawn | 083 to 085, all withdrawn ([ADR-0063](../adr/0063-icloud-syncs-only-collected-data.md)) | `github.com/bajor/unpolar` |
| H | Release evidence, authorized publication, and pre-R2 baseline | 057, 058, 060 to 065, 065a, with 061a, 061b, 061c, 061d and 062a (059 deferred; 017c withdrawn by ADR-0092; P17 before 063) | `github.com/bajor/unpolar` (dual-repo publishing to `github.com/bajor/unpolar-website` for `061b`, `061d`, `062`, `065`; `061c` directly in `github.com/bajor/unpolar-website`; dual-repo publishing to `github.com/bajor/unpolar-performance` and `github.com/bajor/unpolar-inference` for `065a`) |

Inline behavioral specs (`<ID>-bdd`) live alongside each source card and are
implemented inside that card's PR (`ADR-0064`), so `P00-bdd` and `P01a-bdd`
require no separate cross-repo PRs.

If a selected generic skill or shared CI check needs a change, make a small
prerequisite PR in its canonical GitHub repository and record its URL on the
blocked task. Do not fork it locally, rewrite a vendored copy or invent a tag.
`unpolar-architecture` stays permanently alive as the live orchestrator
([ADR-0067](../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md));
its relative links are designed to work both here and in the read-only snapshot
synced under `github.com/bajor/unpolar/docs/architecture/` via `architecture.lock.json`.

## Ordered tasks

```text
Legend: --> must merge before (exact match to YAML depends_on).
        Group M (M01..M06) runs first before all remaining unstarted R1 cards.
        Each box [X] includes its inline native tests (ADR-0064).

Group M (GitHub + GitHub Actions migration, ADR-0070):
  [M01]-->[M02]  and  [M01]-->[M03]-->[M04]
  [M02]+[M04]-->[M05]
  [M02]+[M03]+[M04]+[M05]-->[M06]  (M06->P01, 005, 017a, 036a, 066c)

Group A (github.com/bajor/unpolar-architecture):
  [001]-->[003]+[M06]-->[005]-->[026c]  (005->066; 026c->008, 071)

Group P + B (github.com/bajor/unpolar + prerequisites):
  [P00]+[M06]-->[P01]-->[P02]+[P00a]-->[P03]-->[P03a]-->[P03d(<-P01a)]/[P03e]
  [P03a]-->[P07]-->[P08]
  [P08]+[P03d]+[P03e]-->[P14]-->[P15]-->[P16]
  [P08]+[P03d]+[P03e]-->[007]-->[018]
  [018]+[017a(<-M06)]-->[P09]-->[P10]  and  [009]+[010]+[011]+[P15]-->[012]
  [P09]-->[P03c]-->[064]  (advisory report skill)
  [P08]+[P03d]+[P03e]+[026c]-->[008]-->[009]/[010(<-007)]/[011]
  [008]+[M02]-->[011]   and   [012]-->[013]
  [P14]-->[015]   and   [013]+[015]-->[016]
  [017a]+[P16]+[019]-->[P17]-->[063]  (017b/017c withdrawn, ADR-0092)

Group C + D + E + F (github.com/bajor/unpolar):
  [016]+[018]-->[017]   and   [016]+[018]-->[019]
  [017]+[019]-->[P03b]-->[064]   and   [017]+[019]-->[P11]+[P10]-->[P12]
  [017]+[019]-->[020]   and   [019]+[017a]-->[020a]
  [020]+[020a]-->[021]-->[022]
  [022]-->[025]-->[064]   and   [022]-->[023]
  [023]+[P09]-->[026a]-->[079]
  [017]+[017a]-->[030]+[020a]-->[031]+[020]-->[032]
  [036g]+[020a]-->[037]
  [032]+[037]+[023]-->[038]+[P12]-->[039]/[041]
  [038]-->[042]-->[044]
  [039]-->[040]-->[040a]+[041]-->[041a]-->[041b]-->[041c]
  [044]+[045]+[040]-->[045a]+[041]-->[050]

Sites track (github.com/bajor/unpolar-sites, after M06):
  [M06]-->[036a]-->[036b]-->[064]
  [036a]-->[036d(<-P01a)]/[036e]/[036f(<-P00)]-->[036g]
  [036g]+[026c]-->[045]-->[045a]   (036g+020a-->037)
  [045]-->[080]-->[082]

Group J (Primitive imported sites & AI instructions, ADR-0098):
  [038]+[045a]+[080]-->[080a]+[040]-->[081]+[042]+[045a]+[082]-->[082a]
  [082a]-->[061]   and   [082a]-->[063]

Group I (github.com/bajor/unpolar-inference, after M06):
  [M06]-->[066c]-->[066d]-->[064]   and   [066c]+[P01a]-->[066g]-->[064]
  [066c]-->[066k]/[066i(<-P01a)]+[005]-->[066]-->[066m]-->[066a]
  [066a]+[066l(<-066c+P00+P00a)]+[069p(<-017a+066k+066i)]-->[069]
  [069]-->[067]-->[068]-->[070]-->[072]+[026c]-->[071]-->[071b]
  [071b]-->[078]-->[078p]-->[069a]+[017a]-->[078a]-->[078b]
  [066a]+[071b]-->[071c]-->[071d]+[078p]+[078b]-->[071e]-->[071f]

Product integration & Group H (unpolar + unpolar-website):
  [078]+[022]-->[071a]+[078b]+[039]+[040a]-->[072a]-->[072m]
  [072a]+[045a]-->[073]-->[073a]  and  [073]+[041a]-->[074]+[050]-->[075]
  [074]+[041b]-->[074a]+[041c]+[072m]-->[074b]
  [075]-->[050b]   and   [075]+[072m]-->[076]
  [050b]+[076]-->[057]/[058]/[060]
  [050b]+[076]+[026a]+[073a]-->[079]
  [057]+[058]+[060]+[079]+[074b]-->[061]
  [072a]+[P16]+[041]+[045a]-->[061a]-->[061c]-->[061d]+[075]-->[061b]
  [071f]+[071a]+[072a]+[079]+[061b]-->[071g]
  [061]+[061b]-->[062]
  [062]-->[062a]+[P17]+[071g]-->[063]   and   [079]-->[078c]-->[064]
  [063]+[025]+[078c]+[P03b]+[P03c]+[036b]+[066d]+[066g]-->[064]-->[065]
  [065]-->[065a]  (full R1 Mac+iPad+iPhone perf baseline before R2)
```

### M. GitHub hosting and GitHub Actions migration (ADR-0070)

Execute `M01`–`M06` before all remaining unstarted R1 cards so every repository
lives canonically on `github.com/bajor/*` with GitHub Actions CI/CD, native
GitHub Releases, and GitHub-backed Entire Trails (`--project gh/bajor`).

- [M01 Migrate `unpolar-architecture` to GitHub with GitHub Actions CI and `gh/bajor` Entire Trails](tasks/M01-migrate-architecture-to-github.md), in `github.com/bajor/unpolar-architecture`
- [M02 Create `github.com/bajor/github-workflows` shared `HYG-01` checks (`v1.0.0`)](tasks/M02-create-github-workflows-repo.md), in `github.com/bajor/github-workflows`
- [M03 Rename website repo to `github.com/bajor/unpolar-website` and create empty `github.com/bajor/unpolar`](tasks/M03-rename-website-and-create-product-monorepo.md), in `github.com/bajor/unpolar-website` (+ `github.com/bajor/unpolar`)
- [M04 Update `github.com/bajor/unpolar-performance` links and `refresh-limits` to GitHub](tasks/M04-update-performance-repo-to-github.md), in `github.com/bajor/unpolar-performance`
- [M05 Migrate `unpolar-inference` (`066c` code) to GitHub Actions and native GitHub Releases](tasks/M05-migrate-inference-to-github-actions.md), in `github.com/bajor/unpolar-inference`
- [M06 Decommission Buildkite pipelines, legacy `et/unpolar/*` remotes, and redundant `*-releases` mirrors](tasks/M06-decommission-buildkite-and-legacy-remotes.md), in `github.com/bajor/unpolar-architecture`

### P. Monorepo, verification workflow and delivery

Tasks `P09`, `P10`, `P14`, and `P17` need a runnable app, local devices, or
self-hosted runners, so local device-lab (`017a`), toolchain (`007`), app-shell
(`018`), baseline capture (`P09`), GitHub Actions `device-lab` runners (`017b`),
and isolated `release-signing` runner (`017c`) cards execute in
this order. Cards `P03b`, `P11`, and `P12` belong to trail `P` and depend on
`019` (`TypeScript workspace` in Group C), so they appear strictly after `019`
in Group C below to preserve topological reading order (`zero inversions`).
Merged duplicates: `006` into `P01`, `014` into `P14`, `024` into `P17`, `026b`
into `P09`, and the skill sync of `015` into `P03`.

- [P00 Simplicity and reuse verification skill](tasks/P00-simplicity-and-reuse-verification.md), in `bajor/skills`; inline spec [P00-bdd](tasks/P00-bdd-simplicity-and-reuse-verification.md)
- [P00a Migrate generic Apple skills from tools-configs into bajor/skills](tasks/P00a-migrate-generic-apple-skills.md), in `bajor/skills`
- [P00b Staged repository hygiene checks (historical Done; superseded by M02)](tasks/P00b-buildkite-pipelines-staged-hygiene.md)
- [017a Local device-lab and devicectl readiness](tasks/017a-device-lab-readiness.md), in `github.com/bajor/unpolar-architecture`; inline spec [017a-bdd](tasks/017a-bdd-device-lab-readiness.md)
- [P01 Monorepo, architecture import and protected first merge](tasks/P01-monorepo-and-architecture-import.md); inline spec [P01-bdd](tasks/P01-bdd-monorepo-and-architecture-import.md)
- [P01a Performance reports of each repository](tasks/P01a-performance-reports-for-every-repository.md), in `unpolar-performance`; inline spec [P01a-bdd](tasks/P01a-bdd-performance-reports-for-every-repository.md)
- [P02 R1 component layout and owners](tasks/P02-r1-component-layout.md); inline spec [P02-bdd](tasks/P02-bdd-r1-component-layout.md)
- [P03 Locked generic skills and discovery](tasks/P03-skill-lock-and-discovery.md); inline spec [P03-bdd](tasks/P03-bdd-skill-lock-and-discovery.md)
- [P03a Verification skills review through POL-01](tasks/P03a-verification-skill-immutability.md); inline spec [P03a-bdd](tasks/P03a-bdd-verification-skill-immutability.md)
- [P03d Pre-push performance-sync verification skill (`verify-performance-sync`) for the product repository](tasks/P03d-product-performance-sync-skill.md)
- [P03e Pre-push R1 boundary and anti-drift verification skill (`verify-r1-boundaries`) for the product repository](tasks/P03e-product-r1-boundary-verification-skill.md)
- [P07 Component changelogs](tasks/P07-component-changelogs.md); inline spec [P07-bdd](tasks/P07-bdd-component-changelogs.md)
- [P08 Changelog-to-scenario coverage (native tests)](tasks/P08-changelog-scenario-coverage.md); inline spec [P08-bdd](tasks/P08-bdd-changelog-scenario-coverage.md)
- [P14 Shared checks and hooks](tasks/P14-shared-checks-and-hooks.md); inline spec [P14-bdd](tasks/P14-bdd-shared-checks-and-hooks.md)
- [P15 GitHub Actions evidence gates](tasks/P15-github-actions-evidence-gates.md); inline spec [P15-bdd](tasks/P15-bdd-github-actions-evidence-gates.md)
- [P16 Release manifest and notes](tasks/P16-release-manifest-and-notes.md); inline spec [P16-bdd](tasks/P16-bdd-release-manifest-and-notes.md)
- [007 Reproducible bootstrap](tasks/007-reproducible-bootstrap.md); inline spec [007-bdd](tasks/007-bdd-reproducible-bootstrap.md)
- [018 App and extension skeletons](tasks/018-apple-target-skeletons.md); inline spec [018-bdd](tasks/018-bdd-apple-target-skeletons.md)
- [P09 Device performance history](tasks/P09-device-performance-history.md); inline spec [P09-bdd](tasks/P09-bdd-device-performance-history.md)
- [P03c Performance report skill for the product repository](tasks/P03c-product-performance-report-skill.md); inline spec [P03c-bdd](tasks/P03c-bdd-product-performance-report-skill.md)
- [P10 Per-app UX verification](tasks/P10-per-app-ux-verification.md); inline spec [P10-bdd](tasks/P10-bdd-per-app-ux-verification.md)
- (`P03b`, `P11`, and `P12` depend on `017`/`019` and are listed strictly after `019` under Group C below; `017b` and `017c` are withdrawn by [ADR-0092](../adr/0092-local-only-device-testing-and-withdraw-self-hosted-runners.md), and `P17` depends directly on `017a`/`P16`/`019` under Group H below.)
- Withdrawn by [ADR-0064](../adr/0064-architecture-review-hardening.md), [ADR-0067](../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md), and [ADR-0092](../adr/0092-local-only-device-testing-and-withdraw-self-hosted-runners.md): [P04](tasks/P04-feature-drift-skills.md) ([P04-bdd](tasks/P04-bdd-feature-drift-skills.md)), [P05](tasks/P05-platform-drift-skills.md) ([P05-bdd](tasks/P05-bdd-platform-drift-skills.md)), [P06](tasks/P06-readability-review-skill.md) ([P06-bdd](tasks/P06-bdd-readability-review-skill.md)), [P13](tasks/P13-trail-verification-gate.md) ([P13-bdd](tasks/P13-bdd-trail-verification-gate.md)), [017b](tasks/017b-github-actions-device-lab-runners.md), [017c](tasks/017c-github-actions-release-signing-runner.md)

### A. Architecture prerequisites

These execute in `github.com/bajor/unpolar-architecture` (live orchestrator,
[ADR-0067](../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md))
starting on Day 1; task `008` in Group B syncs `architecture.lock.json` after
`026c`.

- [001 R1 delivery contract](tasks/001-r1-delivery-contract.md); inline spec [001-bdd](tasks/001-bdd-r1-delivery-contract.md)
- [003 Consent and site-state freshness](tasks/003-authoritative-state-freshness.md); inline spec [003-bdd](tasks/003-bdd-authoritative-state-freshness.md)
- [005 Inference contract and architecture approval](tasks/005-capture-contract-approval.md); inline spec [005-bdd](tasks/005-bdd-capture-contract-approval.md)
- [026c R1 storage bounds and EN/PL starter filter defaults](tasks/026c-collection-decisions.md); inline spec [026c-bdd](tasks/026c-bdd-collection-decisions.md)

### B. Repository foundation

- [008 Registry and R1 scope (with `architecture.lock.json` sync)](tasks/008-registry-and-release-scope.md); inline spec [008-bdd](tasks/008-bdd-registry-and-release-scope.md)
- [009 Affected-change selection](tasks/009-affected-change-selection.md); inline spec [009-bdd](tasks/009-bdd-affected-change-selection.md)
- [010 Source-quality gates (including suppression bans and PERF-05)](tasks/010-source-quality-gates.md); inline spec [010-bdd](tasks/010-bdd-source-quality-gates.md)
- Withdrawn by [ADR-0064](../adr/0064-architecture-review-hardening.md): [010a Zero-comment gate](tasks/010a-zero-comment-gate.md) ([010a-bdd](tasks/010a-bdd-zero-comment-gate.md))
- [011 Hygiene and licensing](tasks/011-hygiene-and-licensing.md); inline spec [011-bdd](tasks/011-bdd-hygiene-and-licensing.md)
- [012 Release-aware CI planning](tasks/012-release-aware-ci.md); inline spec [012-bdd](tasks/012-bdd-release-aware-ci.md)
- [013 Protected paths and merge safeguards](tasks/013-protected-paths-and-merge-gates.md); inline spec [013-bdd](tasks/013-bdd-protected-paths-and-merge-gates.md)
- [015 Agent-harness safeguards](tasks/015-skills-and-harness-safeguards.md); inline spec [015-bdd](tasks/015-bdd-skills-and-harness-safeguards.md)
- [016 Requirement traceability and test inventory](tasks/016-traceability-and-test-inventory.md); inline spec [016-bdd](tasks/016-bdd-traceability-and-test-inventory.md)

### C. Platform foundations

Suffixed IDs insert prerequisites without renumbering existing cards. The index
is strictly topological; `depends_on` remains the execution authority.

- [017 Swift targets and property testing](tasks/017-swift-targets-and-properties.md); inline spec [017-bdd](tasks/017-bdd-swift-targets-and-properties.md)
- [019 TypeScript workspace](tasks/019-typescript-workspace.md); inline spec [019-bdd](tasks/019-bdd-typescript-workspace.md)
- [P03b Architecture-diagram verification skill (Group P leaf after 019)](tasks/P03b-architecture-diagram-skill.md); inline spec [P03b-bdd](tasks/P03b-bdd-architecture-diagram-skill.md)
- [P11 Typography tokens and visual-check (Group P after 017 and 019)](tasks/P11-typography-tokens-and-visual-check.md); inline spec [P11-bdd](tasks/P11-bdd-typography-tokens-and-visual-check.md)
- [P12 Per-app visual review (Group P after P10 and P11)](tasks/P12-per-app-visual-review.md); inline spec [P12-bdd](tasks/P12-bdd-per-app-visual-review.md)
- [020 Message contracts](tasks/020-r1-message-contracts.md); inline spec [020-bdd](tasks/020-bdd-r1-message-contracts.md)
- [020a Isolated Safari fixture access](tasks/020a-safari-fixture-route.md); inline spec [020a-bdd](tasks/020a-bdd-safari-fixture-route.md)
- [021 Native bridge](tasks/021-native-bridge.md); inline spec [021-bdd](tasks/021-bdd-native-bridge.md)
- [022 Apple build and smoke jobs](tasks/022-apple-build-and-smoke-jobs.md); inline spec [022-bdd](tasks/022-bdd-apple-build-and-smoke-jobs.md)
- [023 Safari lifecycle qualification](tasks/023-safari-lifecycle-qualification.md); inline spec [023-bdd](tasks/023-bdd-safari-lifecycle-qualification.md)
- [025 Mutation and formal tooling (nightly leaf)](tasks/025-mutation-and-formal-tooling.md); inline spec [025-bdd](tasks/025-bdd-mutation-and-formal-tooling.md)
- [026a Pre-publication performance comparison](tasks/026a-prepublication-performance-comparison.md); inline spec [026a-bdd](tasks/026a-bdd-prepublication-performance-comparison.md)

Performance is checked from the first runnable app in task 018 under
[section 29.8.1](../29-device-performance.md#2981-r1-pre-publication-regression-check),
not first at the release task. Task P09 adds the device history (`main`/nightly/release/`perf/*` device-lab cadence, [ADR-0064](../adr/0064-architecture-review-hardening.md)) and the root `perf-check` skill; card 026a extends the
comparisons for R1 launch/idle/extension regressions.

### D. Storage and consent state

- [030 Transactional store selection](tasks/030-transactional-store-selection.md); inline spec [030-bdd](tasks/030-bdd-transactional-store-selection.md)
- [031 Protected App Group storage](tasks/031-protected-app-group-storage.md); inline spec [031-bdd](tasks/031-bdd-protected-app-group-storage.md)
- [032 Consent state and record](tasks/032-consent-state-and-record.md); inline spec [032-bdd](tasks/032-bdd-consent-state-and-record.md)

### E. Controls and app shell

- [036a Sites repository, SitePlugin contract, plugin.json schema, and GitHub Actions CI](tasks/036a-sites-repository.md), in `unpolar-sites`; inline spec [036a-bdd](tasks/036a-bdd-sites-repository.md)
- [036b Sites architecture-diagram skill](tasks/036b-sites-architecture-diagram-skill.md), in `unpolar-sites`; inline spec [036b-bdd](tasks/036b-bdd-sites-architecture-diagram-skill.md)
- [036d Sites pre-push performance-sync verification skill (`verify-performance-sync`)](tasks/036d-sites-performance-sync-skill.md), in `unpolar-sites`
- [036e Sites pre-push contract, manifest, purity, and R1-scope verification skill (`verify-sites-contract`)](tasks/036e-sites-contract-verification-skill.md), in `unpolar-sites`
- [036f Lock simplicity-and-reuse skill in `unpolar-sites`](tasks/036f-sites-skills-sync.md), in `unpolar-sites`
- [036g Publish immutable `@unpolar/sites` GitHub releases from every green `main`](tasks/036g-sites-release-pipeline.md), in `unpolar-sites` (releases on `github.com/bajor/unpolar-sites`)
- [037 Site catalog generation](tasks/037-site-catalog-generation.md); inline spec [037-bdd](tasks/037-bdd-site-catalog-generation.md)
- [038 Preference revisions and status](tasks/038-preference-revisions-and-status.md); inline spec [038-bdd](tasks/038-bdd-preference-revisions-and-status.md)
- [039 Extension popup](tasks/039-extension-popup.md); inline spec [039-bdd](tasks/039-bdd-extension-popup.md)
- [040 App site settings](tasks/040-app-site-settings.md); inline spec [040-bdd](tasks/040-bdd-app-site-settings.md)
- [040a Advanced inference settings, confirmation-gated reset to defaults, and local Tuning Stats](tasks/040a-advanced-settings-and-tuning-stats-ui.md); inline spec [040a-bdd](tasks/040a-bdd-advanced-settings-and-tuning-stats-ui.md)
- [041 Agreement and withdrawal UI](tasks/041-agreement-and-withdrawal-ui.md); inline spec [041-bdd](tasks/041-bdd-agreement-and-withdrawal-ui.md)
- [041a App shell, Safari setup guide, model-prep UX and local reset](tasks/041a-app-shell-setup-and-reset.md)
- [041b Local `npx e2e` iOS app E2E suite and `pre-push` hook (SMK-02, ADR-0079)](tasks/041b-ios-app-e2e-shell-and-pre-push-hook.md)
- [041c Local `npx e2e` macOS app E2E suite in `pre-push` (SMK-02, ADR-0079)](tasks/041c-macos-app-e2e-shell-pre-push.md)
- [042 Page activation and refresh](tasks/042-page-activation-and-refresh.md); inline spec [042-bdd](tasks/042-bdd-page-activation-and-refresh.md)

### F. X and Instagram (extraction and pre-inference isolation)

- [044 Bounded observation](tasks/044-bounded-browser-observation.md); inline spec [044-bdd](tasks/044-bdd-bounded-browser-observation.md)
- [045 X and Instagram extraction and identity](tasks/045-x-extraction-and-identity.md), in `unpolar-sites`; inline spec [045-bdd](tasks/045-bdd-x-extraction-and-identity.md)
- [045a Bundle X and Instagram](tasks/045a-bundle-x-plugin.md); inline spec [045a-bdd](tasks/045a-bdd-bundle-x-plugin.md)
- [050 X and Instagram pre-inference lifecycle and isolation](tasks/050-x-lifecycle-failures.md); inline spec [050-bdd](tasks/050-bdd-x-lifecycle-failures.md)

### G. Data UI

All three cards are withdrawn ([ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)); see [Deferred to R5 or R6](#deferred-to-r5-or-r6).

### I. Inference, filters and models

- [066c Inference repository and its pipeline](tasks/066c-inference-repository.md), in `unpolar-inference`; inline spec [066c-bdd](tasks/066c-bdd-inference-repository.md)
- [066d Inference architecture-diagram skill](tasks/066d-inference-architecture-diagram-skill.md), in `unpolar-inference`; inline spec [066d-bdd](tasks/066d-bdd-inference-architecture-diagram-skill.md)
- [066g Inference performance report skill](tasks/066g-inference-performance-report-skill.md), in `unpolar-inference`; inline spec [066g-bdd](tasks/066g-bdd-inference-performance-report-skill.md)
- [066i Inference pre-push performance-sync verification skill (`verify-performance-sync`)](tasks/066i-inference-performance-sync-skill.md), in `unpolar-inference`
- [066k Inference pre-push contract, purity, and envelope verification skill (`verify-inference-contract`)](tasks/066k-inference-contract-verification-skill.md), in `unpolar-inference`
- [066l Locked generic skills in `unpolar-inference`](tasks/066l-inference-skills-sync.md), in `unpolar-inference`
- [066 Model artifact contract](tasks/066-model-artifact-contract.md), in `unpolar-inference`; inline spec [066-bdd](tasks/066-bdd-model-artifact-contract.md)
- [066m Standardize MiB (`phys_footprint`) memory accounting and headroom formulas in DecisionKit](tasks/066m-mib-memory-accounting-standardization.md), in `unpolar-inference`; inline spec [066m-bdd](tasks/066m-bdd-mib-memory-accounting-standardization.md)
- [066a Published and tagged model import contract](tasks/066a-published-model-import-contract.md), in `unpolar-inference`; inline spec [066a-bdd](tasks/066a-bdd-published-model-import-contract.md)
- [069p Sandboxed macOS XPC / `.appex` Metal residency-set and GPU-signal probe](tasks/069p-macos-appex-metal-probe.md), in `unpolar-inference`
- [069 Runtime build and envelope](tasks/069-runtime-build-and-envelope.md), in `unpolar-inference`; inline spec [069-bdd](tasks/069-bdd-runtime-build-and-envelope.md)
- [067 Format-2 runtime and readout](tasks/067-format2-runtime-and-readout.md), in `unpolar-inference`; inline spec [067-bdd](tasks/067-bdd-format2-runtime-and-readout.md)
- [068 Tokenizer binding and pure-Swift BPE token counter](tasks/068-tokenizer-binding.md), in `unpolar-inference`; inline spec [068-bdd](tasks/068-bdd-tokenizer-binding.md)
- [070 Artifact preparation and the stamp](tasks/070-artifact-preparation-and-stamp.md), in `unpolar-inference`; inline spec [070-bdd](tasks/070-bdd-artifact-preparation-and-stamp.md)
- [072 Engine decisions, prefix session and state reuse](tasks/072-inference-port-and-state-reuse.md), in `unpolar-inference`; inline spec [072-bdd](tasks/072-bdd-inference-port-and-state-reuse.md)
- [071 iOS default, balanced trim and local sweep](tasks/071-ios-default-derivation.md), in `unpolar-inference`; inline spec [071-bdd](tasks/071-bdd-ios-default-derivation.md)
- [071b `pico-t` split vocab/quantization benchmark (`Q8_0`/`Q5_K_M`/`Q4_K_M`), Apache-2.0 PL+EN golden set, and HTTPS release publication](tasks/071b-picot-quantization-and-vocab-benchmark.md), in `unpolar-inference`; inline spec [071b-bdd](tasks/071b-bdd-picot-quantization-and-vocab-benchmark.md)
- [071c Create `github.com/bajor/unpolar-post-training` repository, contract pin, and RunPod runner (ADR-0077)](tasks/071c-post-training-repository-and-runpod-runner.md), in `unpolar-post-training`; inline spec [071c-bdd](tasks/071c-bdd-post-training-repository-and-runpod-runner.md)
- [071d Single-step BF16-to-`Q4_K_M` quantization and 40k vocab trim on RunPod (ADR-0077)](tasks/071d-bf16-vocab-trim-and-q4-quantization-runpod.md), in `unpolar-post-training`; inline spec [071d-bdd](tasks/071d-bdd-bf16-vocab-trim-and-q4-quantization-runpod.md)
- [078 Qualifying tier of the decision-runtime spike](tasks/078-decision-runtime-qualification.md), in `unpolar-inference`; inline spec [078-bdd](tasks/078-bdd-decision-runtime-qualification.md)
- [078p iOS real-load Jetsam & `mmap` thrashing (`ru_majflt`) qualification protocol](tasks/078p-ios-real-load-jetsam-mmap-qualification.md), in `unpolar-inference`; inline spec [078p-bdd](tasks/078p-bdd-ios-real-load-jetsam-mmap-qualification.md)
- [069a Inference metrics history](tasks/069a-inference-metrics-history.md), in `unpolar-inference`; inline spec [069a-bdd](tasks/069a-bdd-inference-metrics-history.md)
- [078a Measure on the floor devices and chart each metric](tasks/078a-measure-every-push.md), in `unpolar-inference`; inline spec [078a-bdd](tasks/078a-bdd-measure-every-push.md)
- [078b Publish a DecisionKit release from every green main](tasks/078b-release-from-every-green-main.md), in `unpolar-inference`; inline spec [078b-bdd](tasks/078b-bdd-release-from-every-green-main.md)
- [071e Qualify 4-bit `pico-t Q4_K_M` quality gates and iOS 4-bit inference on `floor-mobile` & admitted >= 8 GB mobile floor (ADR-0077)](tasks/071e-ios-4bit-quant-and-runtime-qualification.md), in `unpolar-inference`; inline spec [071e-bdd](tasks/071e-bdd-ios-4bit-quant-and-runtime-qualification.md)
- [071f Publish qualified R1 `pico-t` (`Q4_K_M` + trimmed vocab) on public Hugging Face from Mac (ADR-0077)](tasks/071f-publish-r1-picot-q4-huggingface.md), in `unpolar-post-training`; inline spec [071f-bdd](tasks/071f-bdd-publish-r1-picot-q4-huggingface.md)
- [071a Fetch, verify and bundle platform default models (MODEL-02)](tasks/071a-fetch-and-bundle-default-models.md)
- [072a Pin the engine and serve decisions through the port](tasks/072a-pin-engine-and-serve-port.md); inline spec [072a-bdd](tasks/072a-bdd-pin-engine-and-serve-port.md)
- [072m Persistent macOS XPC service for `macos-decision` (`BasalRuntime` + Metal)](tasks/072m-macos-persistent-xpc-inference-service.md); inline spec [072m-bdd](tasks/072m-bdd-macos-persistent-xpc-inference-service.md)
- [073 Filters, persistence, PromptFitPort and the filter gate](tasks/073-filters-and-filter-gates.md); inline spec [073-bdd](tasks/073-bdd-filters-and-filter-gates.md)
- [073a Filter latency metric (PERF-10)](tasks/073a-filter-cap-and-latency-metric.md); inline spec [073a-bdd](tasks/073a-bdd-filter-cap-and-latency-metric.md)
- [074 Filter editor, starter library and Try it](tasks/074-filter-editor-and-try-it.md); inline spec [074-bdd](tasks/074-bdd-filter-editor-and-try-it.md)
- [074a Local `npx e2e` iOS app E2E suite for filters, starter library, Try it and model preparation (SMK-02, ADR-0079)](tasks/074a-ios-app-e2e-filters-and-try-it.md)
- [074b Local `npx e2e` macOS app E2E suite for filters, starter library, Try it and model preparation (SMK-02, ADR-0079)](tasks/074b-macos-app-e2e-filters-and-try-it.md)
- [075 Dim, reveal and combined revision refresh](tasks/075-dim-reveal-and-presentation.md); inline spec [075-bdd](tasks/075-bdd-dim-reveal-and-presentation.md)
- [050b X and Instagram inference, dimming and global-disablement isolation](tasks/050b-x-instagram-inference-isolation.md)
- [076 Memory guard and governor](tasks/076-memory-guard-and-governor.md); inline spec [076-bdd](tasks/076-bdd-memory-guard-and-governor.md)
- [079 Inference performance and the scroll session](tasks/079-inference-performance-qualification.md); inline spec [079-bdd](tasks/079-bdd-inference-performance-qualification.md)
- [078c Take each engine release in the app](tasks/078c-take-each-engine-release.md); inline spec [078c-bdd](tasks/078c-bdd-take-each-engine-release.md)

### J. Primitive imported sites, removable defaults, and `(i)` AI instructions (ADR-0098)

The format (`080`) and the engine (`082`) come after the X/Instagram plugins
(`045`) in `github.com/bajor/unpolar-sites`; the app's Swift validator and
removable-default revision store (`080a`), unified Sites/Import UI with
Restore defaults and `(i)` AI authoring sheet + `URL-01` (`081`), and
`optional_host_permissions` + `scripting.registerContentScripts` runtime
(`082a`) run in `github.com/bajor/unpolar` ahead of `061`/`063`
([ADR-0035](../adr/0035-imported-site-plugins.md),
[ADR-0038](../adr/0038-site-plugins-repository.md),
[ADR-0086](../adr/0086-in-app-ai-authoring-prompts-and-url-freshness.md),
[ADR-0098](../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)).

- [080 Site document format, validator and fixtures](tasks/080-site-document-contract.md), in `unpolar-sites`; inline spec [080-bdd](tasks/080-bdd-site-document-contract.md)
- [080a Validate site documents in the app and keep their revision](tasks/080a-site-document-in-the-app.md); inline spec [080a-bdd](tasks/080a-bdd-site-document-in-the-app.md)
- [081 Paste, preview and manage primitive sites, Restore defaults, `(i)` AI instructions and `URL-01`](tasks/081-site-import-and-list.md); inline spec [081-bdd](tasks/081-bdd-site-import-and-list.md)
- [082 The site-document engine](tasks/082-site-document-engine.md), in `unpolar-sites`; inline spec [082-bdd](tasks/082-bdd-site-document-engine.md)
- [082a Run imported sites through the pinned engine](tasks/082a-run-imported-sites.md); inline spec [082a-bdd](tasks/082a-bdd-run-imported-sites.md)

### K. iCloud sync

No release has iCloud sync ([ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
[ADR-0059](../adr/0059-r2-capture-sync-and-free-model-import.md) withdrew
cards 084 and 085, and
[ADR-0063](../adr/0063-icloud-syncs-only-collected-data.md) withdrew card 083.

### H. Release

- [057 Storage and privacy audit](tasks/057-storage-and-privacy-audit.md); inline spec [057-bdd](tasks/057-bdd-storage-and-privacy-audit.md)
- [058 Update and migration recovery](tasks/058-update-and-migration-recovery.md); inline spec [058-bdd](tasks/058-bdd-update-and-migration-recovery.md)
- [060 Accessibility and compatibility](tasks/060-accessibility-and-compatibility.md); inline spec [060-bdd](tasks/060-bdd-accessibility-and-compatibility.md)
- [061 User guide and verification runbook](tasks/061-user-guide-and-runbook.md); inline spec [061-bdd](tasks/061-bdd-user-guide-and-runbook.md)
- [061a Project website](tasks/061a-project-website.md); inline spec [061a-bdd](tasks/061a-bdd-project-website.md)
- [061c Website AGENTS.md and pre-push sync verification skill (`verify-website-sync`)](tasks/061c-website-agents-and-sync-verification-skill.md), in `github.com/bajor/unpolar-website`
- [061d Polish website version (default EN with PL switch) and basal credits](tasks/061d-polish-website-and-basal-credits.md)
- [061b Shared house style](tasks/061b-shared-house-style.md); inline spec [061b-bdd](tasks/061b-bdd-shared-house-style.md)
- [071g Switch iOS R1 bundle to qualified 4-bit `pico-t` from Hugging Face and link it on the website (Group I late-R1 leaf before 063, ADR-0077)](tasks/071g-bundle-ios-4bit-picot-from-huggingface.md); inline spec [071g-bdd](tasks/071g-bdd-bundle-ios-4bit-picot-from-huggingface.md)
- [062 Legal and store/beta declarations](tasks/062-legal-and-store-declarations.md); inline spec [062-bdd](tasks/062-bdd-legal-and-store-declarations.md)
- [062a TestFlight beta metadata, What to Test notes and Beta App Review Notes](tasks/062a-store-metadata-and-review-notes.md)
- [P17 iOS and macOS local-signed delivery pipelines](tasks/P17-ios-and-macos-delivery.md); inline spec [P17-bdd](tasks/P17-bdd-ios-and-macos-delivery.md)
- [063 R1 release-scope validation](tasks/063-sealed-release-pipeline.md); inline spec [063-bdd](tasks/063-bdd-sealed-release-pipeline.md)
- [064 Exact-candidate review](tasks/064-exact-candidate-review.md); inline spec [064-bdd](tasks/064-bdd-exact-candidate-review.md)
- [065 Authorized TestFlight beta release and website invitations](tasks/065-authorized-release.md); inline spec [065-bdd](tasks/065-bdd-authorized-release.md)
- [065a Full R1 physical-device performance baseline (macOS, iPadOS, iOS) and dedicated `unpolar-performance` page before R2](tasks/065a-r1-full-device-performance-baseline-before-r2.md) **(mandatory before R2, owner gate)**

<a id="deferred-to-r3-or-r4"></a>

## Deferred to R5 or R6

**[user requirement, 2026-12-06 UTC; amended 2026-12-24 by ADR-0084]** These
cards and their follow-ups wait for R5 or R6
([ADR-0055](../adr/0055-inference-only.md),
[ADR-0084](../adr/0084-r2-engine-first-type-design-and-hardening.md)).
**[user requirement, 2026-12-17 UTC]** R2 (the project's own Rust engine) ships
after R1 and before the mid-2027 milestone
([ADR-0075](../adr/0075-r2-rust-engine.md)), R5 adds
BYOM, Core ML ANE, and imported sites after `BYOM-01`, and R6 adds open model
tuning and full CUDA builds
([ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
[ADR-0084](../adr/0084-r2-engine-first-type-design-and-hardening.md)).
Their files keep their text and `depends_on`, which describe the order
they will need when that release is planned.

R5 (BYOM — imported sites moved to R1 by [ADR-0098](../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)):

- [077 Model import, choice and rollback](tasks/077-model-import-and-rollback.md); follow-up [077-bdd](tasks/077-bdd-model-import-and-rollback.md)

R6 (the project's open model tuning in `github.com/bajor/unpolar-post-training`):

- [066b Extend `unpolar-post-training` with `local-training` skeleton and R6 contract pins (R6)](tasks/066b-training-repository-and-pin.md), in `unpolar-post-training`; follow-up [066b-bdd](tasks/066b-bdd-training-repository-and-pin.md)
- [066e Architecture-diagram verification skill for `unpolar-post-training` (R6)](tasks/066e-training-architecture-diagram-skill.md), in `unpolar-post-training`; follow-up [066e-bdd](tasks/066e-bdd-training-architecture-diagram-skill.md)
- [066f Training metrics history for `unpolar-post-training` (R6)](tasks/066f-training-metrics-history.md), in `unpolar-post-training`; follow-up [066f-bdd](tasks/066f-bdd-training-metrics-history.md)
- [066h Performance report skill for `unpolar-post-training` (R6)](tasks/066h-training-performance-report-skill.md), in `unpolar-post-training`; follow-up [066h-bdd](tasks/066h-bdd-training-performance-report-skill.md)
- [066j Pre-push performance-sync verification skill (`verify-performance-sync`) for `unpolar-post-training` (R6)](tasks/066j-training-performance-sync-skill.md), in `unpolar-post-training`
- [078d Take each engine release in `unpolar-post-training` (R6)](tasks/078d-training-takes-each-engine-release.md), in `unpolar-post-training`; follow-up [078d-bdd](tasks/078d-bdd-training-takes-each-engine-release.md)

Withdrawn:

- Withdrawn by [ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md): [002 Undo, removal and statistics](tasks/002-undo-and-removal-semantics.md); follow-up [002-bdd](tasks/002-bdd-undo-and-removal-semantics.md)
- Withdrawn by [ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md): [004 Pending OK-sample ownership](tasks/004-pending-sample-ownership.md); follow-up [004-bdd](tasks/004-bdd-pending-sample-ownership.md)
- Withdrawn by [ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md): [026 Collection measurement harness](tasks/026-collection-measurement-harness.md); follow-up [026-bdd](tasks/026-bdd-collection-measurement-harness.md)
- Withdrawn by [ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md): [027 Native redaction](tasks/027-native-redaction.md); follow-up [027-bdd](tasks/027-bdd-native-redaction.md)
- Withdrawn by [ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md): [028 Standalone capture tokenizer](tasks/028-standalone-capture-tokenizer.md); follow-up [028-bdd](tasks/028-bdd-standalone-capture-tokenizer.md)
- Withdrawn by [ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md): [029 Measured capture profile](tasks/029-measured-capture-profile.md); follow-up [029-bdd](tasks/029-bdd-measured-capture-profile.md)
- Withdrawn by [ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md): [033 Feedback and pair transitions](tasks/033-feedback-and-pair-transitions.md); follow-up [033-bdd](tasks/033-bdd-feedback-and-pair-transitions.md)
- Withdrawn by [ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md): [034 Durable capture transaction](tasks/034-durable-capture-transaction.md); follow-up [034-bdd](tasks/034-bdd-durable-capture-transaction.md)
- Withdrawn by [ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md): [035 Replay and concurrent recovery](tasks/035-replay-and-concurrent-recovery.md); follow-up [035-bdd](tasks/035-bdd-replay-and-concurrent-recovery.md)
- Withdrawn by [ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md): [036 Atomic undo and removal](tasks/036-atomic-undo-and-removal.md); follow-up [036-bdd](tasks/036-bdd-atomic-undo-and-removal.md)
- Withdrawn by [ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md): [043 Native write authorization](tasks/043-native-write-authorization.md); follow-up [043-bdd](tasks/043-bdd-native-write-authorization.md)
- Withdrawn by [ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md): [046 Minus and undo controls](tasks/046-minus-and-undo-controls.md); follow-up [046-bdd](tasks/046-bdd-minus-and-undo-controls.md)
- Withdrawn by [ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md): [047 OK-sample candidate pool](tasks/047-ok-sample-candidate-pool.md); follow-up [047-bdd](tasks/047-bdd-ok-sample-candidate-pool.md)
- Withdrawn by [ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md): [048 Pending-sample completion](tasks/048-pending-sample-completion.md); follow-up [048-bdd](tasks/048-bdd-pending-sample-completion.md)
- Withdrawn by [ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md): [049 X vertical journey](tasks/049-x-vertical-journey.md); follow-up [049-bdd](tasks/049-bdd-x-vertical-journey.md)
- Withdrawn by [ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md): [054 Collected-row list](tasks/054-collected-row-list.md); follow-up [054-bdd](tasks/054-bdd-collected-row-list.md)
- Withdrawn by [ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md): [055 Removal UI](tasks/055-removal-ui.md); follow-up [055-bdd](tasks/055-bdd-removal-ui.md)
- Withdrawn by [ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md): [056 Local statistics](tasks/056-local-statistics.md); follow-up [056-bdd](tasks/056-bdd-local-statistics.md)
- Withdrawn by [ADR-0063](../adr/0063-icloud-syncs-only-collected-data.md): [083 Sync port, CloudKit adapter and the sync setting](tasks/083-sync-port-and-cloudkit.md); follow-up [083-bdd](tasks/083-bdd-sync-port-and-cloudkit.md)
- Withdrawn by [ADR-0059](../adr/0059-r2-capture-sync-and-free-model-import.md): [084 Configuration merge, history and restore](tasks/084-configuration-merge-and-history.md); follow-up [084-bdd](tasks/084-bdd-configuration-merge-and-history.md)
- Withdrawn by [ADR-0059](../adr/0059-r2-capture-sync-and-free-model-import.md): [085 Sync settings, configuration history UI and the two-device journeys](tasks/085-sync-settings-and-two-device-journeys.md); follow-up [085-bdd](tasks/085-bdd-sync-settings-and-two-device-journeys.md)
- Withdrawn by [ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md): [059 Collection performance qualification](tasks/059-collection-performance-qualification.md); follow-up [059-bdd](tasks/059-bdd-collection-performance-qualification.md)

## R1 completion

Use the authoritative [R1 scope](../25-roadmap.md#254-releases-after-bootstrap)
and its [applicable gates](../20-enforcement.md#203-gate-catalog), not a second
definition here. Tasks 064 and 065 distinguish a verified candidate from an
actually authorized and completed R1 TestFlight external beta release with live
website invitations ([ADR-0069](../adr/0069-r1-testflight-beta-and-website-invitations.md));
card 065 includes its inline post-release verification scenarios (`065-bdd`), and
public App Store submission stays outside R1. Task
[065a](tasks/065a-r1-full-device-performance-baseline-before-r2.md) then freezes
the full physical R1 speed and performance baseline across macOS, iPadOS, and
iOS and publishes it on a dedicated page in `github.com/bajor/unpolar-performance`
as a mandatory prerequisite before any R2 card begins. Missing hardware, unresolved R1
behavior, unavailable mandatory checks or missing owner approval leave the
relevant task blocked. R2 findings do not become R1 work by proximity.
