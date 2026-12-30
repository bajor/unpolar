---
type: Plan
status: Proposed
---
# 33. Experiments that confirm the R1 scope

**[design choice, 2026-11-26]** These experiments run before the R1 backlog
builds what depends on them. Each answers one question that the architecture
now carries as an assumption, and each names what changes in R1 if the answer
is no. They are the measurable half of the open items in
[section 18](18-risks-and-unknowns.md) and
[section 30.9](30-inference-placement.md#309-measurements-and-decisions-still-needed);
the owner decisions they lead to come after the results.

**[user requirement, 2026-12-06; amended 2026-12-30 by ADR-0098]** R1 is
inference only ([ADR-0055](adr/0055-inference-only.md)) and includes primitive
imported site documents ([ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)),
so 33.14 (the documents page of imported sites, now GitHub public repo in `081`)
and 33.17 (the paste-import screen in `062a`/`065`) are active in R1, while 33.5
(the capture tokenizer) is retired. **[user requirement, 2026-12-21]** 33.18
(redaction on the device)
and 33.20 (CloudKit) are not planned in any release: no release stores
captured content or uses iCloud sync
([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)). After R1, the experiments that optimize the engine are
the cards of the [optimization program](34-inference-optimization.md); 33.6,
33.8 and 33.9 run again there with the adopted engine (cards O13 and O14).

## 33.1 Rules for every experiment

1. **Feasibility, not qualification.** A result chooses between options and
   sizes the work. It writes no value into `perf/budgets.yaml` or the inference
   contract's `profiles.yaml` and qualifies nothing; the qualifying tier of
   [section 30.10](30-inference-placement.md#3010-the-decision-runtime-spike)
   and the backlog's gates do that later (BUDGET-03).
2. **No quality measurement in R1.** No experiment here measures how good a
   model's answers are or compares two models' answers. Only the training
   pipeline measures answer quality, for the models it trains and from R2;
   the stock models R1 ships are originals and are not measured
   ([section 8.9](08-ml-architecture.md#89-measurement-against-the-original)).
   Experiments measure memory, time, energy, numerical equality, token counts
   and platform behavior.
3. **The device protocol.** Every device measurement follows
   [section 29.8](29-device-performance.md#298-validation-protocol-and-pass-or-fail):
   a fresh process per case, the kernel `ledger_phys_footprint_peak` and not a
   sampled maximum, 3 consecutive completions, and a kernel `memorystatus`
   record for any termination. Device identity, OS build, harness digest, model
   and tokenizer digests are recorded with every row.
4. **Synthetic inputs, no user content.** Fixtures are synthetic or come from
   approved sources. Experiment 33.6 runs on real pages and records counts
   only, never text.
5. **One record per experiment.** Each result is a dated measurement record,
   `docs/measurements/<date>-<slug>/index.md`, in this repository until the
   product, inference and sites repositories exist, then in the repository that
   owns the fact (ADR-0037 decision 6).
6. **The archived harness has known defects.** Until the inference
   repository's `bench/` fixes them (30.10), the operator confirms before each
   run with the archived M-2026-11-24 harness that its fixture file loaded all
   20 rows and that its output holds decision rows, not only footprint rows.

## 33.2 Order

```text
Legend: --> must finish before; brackets on one line can run in parallel.

Stage 1   [33.3 pico-t on iPhone]   [33.7 prompt fit, host only]
               |
               v
Stage 2   [33.4 Safari handler: PASSED feasibility, floor-ipad] (33.5 retired)
               |
               v
Stage 3   [33.6 arrival] [33.8 energy] [33.9 lifetime] [33.10 OS builds]

Any time  [33.11 Safari (R1 + 082a)] [33.12 gaming tier] [33.13 Mac pressure]
          [33.14 public docs (081)] [33.15 lab] [33.17 beta (062a/065)]
Not run   [33.18 redaction] [33.20 CloudKit] (ADR-0081)

When stage 1 or 2 leaves doubt about pico-t: [33.16 Julia-1 on Core ML]
```

Stages 1 and 2 decide whether R1 ships inference on iPhone and iPad with
`pico-t`; 33.7 needs no device. The experiments marked "any time" do not
depend on the model and can run beside them. Experiment 33.16 is the owner's
alternative for iPhone and iPad.

| ID | Question | What it decides | Devices | Result, 2026-11-26 unless dated |
|---|---|---|---|---|
| 33.3 | Does `pico-t` fit and how slow is it on the floor iPhone? | iPhone inference in R1 | iPhone Air | **[pass](measurements/2026-11-27-floor-iphone/index.md)**: 118.88 to 118.93 MB over three fresh processes on the floor iPhone, the slowest of the three devices (2026-11-27) |
| 33.4 | Is a Safari handler process heavier than the app process, and does `mmap` thrash under Safari tab pressure? | The ledger, cap, and admitted >= 8 GB mobile floor real-load gate (ADR-0085) (`078p`) | `floor-mobile` (`iPad Air M3`, [ADR-0065](adr/0065-single-mobile-floor-device.md)) + mandatory admitted >= 8 GB mobile floor real-load gate (ADR-0085) ([ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)) | **[pass (feasibility, 1 valid PID; 3-fresh-process runs in `078` + admitted >= 8 GB mobile floor real-load `ru_majflt` / `< 115 MiB` gate in `078p`)](measurements/2026-12-09-review-measurements/index.md)**: `107.89 MiB` peak vs `124 MiB` cap (`cap_headroom_mib = 16.11 MiB`) and `180.00 MiB` Jetsam limit (`jetsam_headroom_mib = 72.11 MiB`), `0.00` diff vs app, clean `5.70 MiB` release post-free (2026-12-10) |
| 33.5 | Can capture tokenize beside the engine? | The capture window's unit | Retired ([ADR-0064](adr/0064-architecture-review-hardening.md) decision 7) | Retired: model-independent UTF-8/char window needs no standalone capture tokenizer; historical `M-2026-11-26`/`27` archived |
| 33.6 | How fast do items arrive while scrolling? | Prefetch, and how many posts the timeout and window let through (ADR-0057) | `floor-mobile` | [blocked](measurements/2026-11-26-section-33-not-run/index.md) (owner-run real-feed calibration / post-R1 `O13` refinement; R1 `079` qualifies on synthetic X/Instagram fixtures) |
| 33.7 | Which window and filter limits fit `n_ctx` 1,024? | Task 026c's bound, filter limits | Mac host | **[measured](measurements/2026-12-09-review-measurements/index.md)**: real Polish 5-answer max fits `1,200` chars at `901/1,024` tokens (`123` headroom); adversarial diacritics overflow (`1,081`), proving exact active-tokenizer fit check at save is mandatory ([ADR-0064](adr/0064-architecture-review-hardening.md)) |
| 33.8 | What does a sustained inference session cost in battery? | The energy budget, the lab method | `floor-mobile` + `floor-mac` | [part](measurements/2026-11-27-33-8-energy/index.md): floor iPhone only, 30.8 battery points per hour saturated, so about 2.6 for five minutes; unattended capture fails; the iPad and Mac are wired and cannot discharge (2026-11-27) |
| 33.9 | How long does the handler keep the model? | Reload cost, prefetch (assigned to card `O13`) | `floor-mobile`, `floor-mac` | [blocked](measurements/2026-11-26-section-33-not-run/index.md) |
| 33.10 | Does the OS build change the readouts? | The preparation stamp (OS build removed from stamp by ADR-0064) | `floor-mobile`, `floor-mac` | [part](measurements/2026-11-27-floor-iphone/index.md): all three devices ran; no OS build or chip difference moved a readout and the platform did, but that still rests on two-factor pairs, so OS build was dropped from `PreparationStamp` ([ADR-0064](adr/0064-architecture-review-hardening.md)) (2026-11-27) |
| 33.11 | Do the R1 Safari behaviors of section 6 hold? | Site switches (`023`, done) and `optional_host_permissions` / `scripting.registerContentScripts` (`082a`, [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)) | Simulator, `floor-mobile`, `floor-mac` | [blocked](measurements/2026-11-26-section-33-not-run/index.md) |
| 33.12 | Does the gaming-tier key admit the floor iPad? | Store settings before submission (assigned to card P17) | `floor-ipad` (`floor-mobile`) | [blocked](measurements/2026-11-26-section-33-not-run/index.md) |
| 33.13 | Does macOS enforce the handler limit under pressure? | The Mac cap, a helper process (assigned to card 078) | `floor-mac` | [blocked](measurements/2026-11-26-section-33-not-run/index.md) |
| 33.14 | Can the documents page be read without an Entire account? (R1 per ADR-0098; now GitHub public repo) | Imported sites link (`081`) | Any, logged out | [part](measurements/2026-11-26-33-14-documents-page/index.md): reads logged out, copy not exercised (2026-11-27) |
| 33.15 | Can the lab run the release rows unattended? | Release gates, tasks 017a / 017b | Lab Mac, `floor-mobile`, `floor-mac` | [part](measurements/2026-11-26-section-33-not-run/index.md) |
| 33.16 | Can Julia-1 run on Core ML in the handler? | A second iOS engine | `floor-mobile` (`iPad Air M3`, [ADR-0065](adr/0065-single-mobile-floor-device.md)) | [not started](measurements/2026-11-26-section-33-not-run/index.md) |
| 33.17 | Does beta review accept the paste-import screen? | Imported sites in R1 (`062a`/`065`, [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)) | TestFlight | [blocked](measurements/2026-11-26-section-33-not-run/index.md) |
| 33.18 | Is redaction fast enough, and what does it detect in Polish? | The redaction budget | iPhone Air | [fail on time, pass on recall](measurements/2026-11-26-33-18-redaction/index.md), confirmed on the floor iPhone at p95 8.24 ms (2026-11-27); data detector only. Not run again: no release redacts on the device ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)) |
| 33.20 | Do CloudKit encrypted values and two-device CI work for the collection records? | None: no release uses CloudKit ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)) | Simulator, iPhone Air, MacBook Air M4 | Not planned; added 2026-11-29, never started |

## 33.3 `pico-t` on the floor iPhone

- **Question.** Does `pico-t` stay under the 130 MB (`124 MiB` active binary
  cap; `[historical decimal MB pre-ADR-0072]`) iOS cap on the floor
  iPhone, and what does one item cost there?
- **Why.** The iPhone is the device that decides iOS inference and has never
  been measured: it was locked during
  [M-2026-11-24](measurements/2026-11-24-decision-runtime-spike/index.md).
  The iPad peak was 118.3 MB (`112.8 MiB`), 11.7 MB (`11.2 MiB`) under the cap
  `[historical decimal MB pre-ADR-0072]`.
- **Method.** The archived feasibility harness, Metal-free with Accelerate
  BLAS, on an unlocked iPhone Air: `n_ctx` 1,024, `n_batch` 512, `n_ubatch` 64
  and 128, `n_seq_max` 2, `n_outputs_max` 2, 4 threads. The footprint by step
  (tokenizer only, model load, context creation, first decode), then items of
  1, 5, 10 and 15 Polish fixture filters over the 231-, 358- and 407-token
  fixture states, three fresh processes per shape.
- **Record.** Kernel peak per step and per shape, per-item p50 and p95 by
  number of filters, terminations with their kernel records.
- **Pass.** At least one shape completes three consecutive fresh processes
  with a kernel peak at most 130 MB (`124 MiB`, `[historical decimal MB
  pre-ADR-0072]`). Latency has no pass rule until the owner sets the per-item
  target.
- **If it fails.** `pico-t` cannot be the mobile default. In R1 unpolar ships
  **macOS only** (never an empty iOS/iPadOS binary without filtering, App
  Review Guidelines 2.1 and 4.2,
  [ADR-0064](adr/0064-architecture-review-hardening.md) decision 15), and the
  owner chooses between a distilled student, which needs a Polish corpus that
  does not exist ([section 18](18-risks-and-unknowns.md)) unless a larger open
  model writes one ([ADR-0054](adr/0054-distillation-stays-open.md)), and
  Julia-1 (33.16).

## 33.4 The engine in a Safari extension handler

- **Question.** Does the extension handler process charge more than the app
  process the feasibility tier used?
- **Why.** Every R1 number must come from the handler (30.10). The ledger's
  `13.4 MB` (`12.78 MiB`, `13,400,000 B`, `[historical decimal MB pre-ADR-0072]`,
  [ADR-0064](adr/0064-architecture-review-hardening.md)) allocator entry was
  measured as the gap in an app process (29.4).
- **Method.** A minimal containing app and Safari web extension whose native
  handler loads `pico-t` through the same harness code when a synthetic page
  sends a message, on the required mobile floor device (`iPad Air M3` or
  `iPhone Air`, [ADR-0065](adr/0065-single-mobile-floor-device.md)). Idle
  footprint and `limit_bytes_remaining` first, then the 33.3 shapes, three
  fresh processes each, and the cold load time of the first item.
- **Record.** As 33.3, plus idle handler footprint, cold load, major page
  faults (`ru_majflt` / `task_events_info.pageins`), prefill `p50`/`p95`, and
  per-question latency after `llama_memory_seq_cp` (all memory in **MiB**,
  [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)).
- **Pass.** The handler's kernel peak is at most `124 MiB` on `floor-mobile`
  (`078`), and under the mandatory R1 admitted >= 8 GB mobile floor real-load gate (ADR-0085) (`078p`:
  12–15 active Safari tabs, 20 sequential posts x 3–5 filters) completes with
  **0 Jetsam kills** and **peak `phys_footprint < 115 MiB`**.
- **If it fails.** The difference becomes a ledger entry; if it pushes the
  total over the cap or triggers Jetsam/`mmap` thrashing, 33.3's failure branch
  applies (R1 TestFlight ships macOS-only until resolved). This harness is the
  seed of the inference repository's `bench/` (ADR-0037).
- **Where it stands [measured, 2026-12-10].** **Feasibility PASSED on `iPad Air M3`
  ([ADR-0065](adr/0065-single-mobile-floor-device.md))**
  ([M-2026-12-09](measurements/2026-12-09-review-measurements/index.md)):
  `107.89 MiB` peak vs `124 MiB` cap (`cap_headroom_mib = 16.11 MiB`) and
  `180.00 MiB` Jetsam limit (`jetsam_headroom_mib = 72.11 MiB`), `2,924.2 ms`
  for 10 filters, `0.00e+00` diff vs app, and `5.70 MiB` post-free. Production
  3-fresh-process qualification (`078`) and the mandatory admitted >= 8 GB mobile floor (ADR-0085)
  real-load Jetsam/`mmap` gate (`078p`, `ADR-0072`) remain open for R1 iOS.

## 33.5 The capture tokenizer beside the engine (Retired by ADR-0064)

**Retired on 2026-12-09 ([ADR-0064](adr/0064-architecture-review-hardening.md)
decision 7):** R1 and R2+ capture use a model-independent UTF-8/character
window (`storage_char_limit: 1,200`, `item_text_byte_cap: 2,400`), so no
standalone capture tokenizer runs beside the engine. Historical notes below
remain archived for context.

- **Question.** Can the handler cut captures to the storage window with the
  full pico tokenizer while `pico-t` is loaded, inside 130 MB?
- **Why.** Live items are cut with the capture function
  ([section 30.5](30-inference-placement.md#305-filters-at-inference) item 2),
  the window counts pico tokens
  ([capture window](09-data-architecture.md#capture-window)), llama.cpp
  charges 72 MB for pico's 248,320-token vocabulary (30.1), and the declared
  ledger leaves about 7 MB (29.4).
- **Method.** In the 33.4 handler, with `pico-t` loaded and one 10-filter item
  decoded, load each candidate standalone tokenizer for pico's vocabulary: the
  llama.cpp vocabulary-only load as the known baseline, a Swift BPE
  tokenizer built from pico's `tokenizer.json`, and a vocabulary **prebuilt
  offline and used from a read-only mapping**, which costs nothing to
  construct. Check that each candidate gives the Hugging Face tokenizer's
  token counts on the TOK-01 fixtures.
- **Record.** Resident bytes of each candidate with the engine loaded, and the
  kernel peak.
- **Pass.** A candidate gives identical counts and keeps the kernel peak at
  most 130 MB with `pico-t` loaded.
- **If it fails.** The owner chooses: count the storage window in Unicode
  characters or bytes, which needs no tokenizer and stays model-independent,
  or count it with `pico-t`'s tokenizer, which ties the window to the iOS
  model. Either changes the capture profile before task 029.
- **Where it stands.** The first three candidates fail by 50.9 to 117.2 MB
  ([M-2026-11-26](measurements/2026-11-26-33-5-capture-tokenizer/index.md)).
  The prebuilt mapped vocabulary costs 0.28 to 0.33 MB on the iPad and the Mac
  ([M-2026-11-27](measurements/2026-11-27-33-5-mapped-vocabulary/index.md))
  and 0.29 to 0.31 MB on the floor iPhone
  ([M-2026-11-27](measurements/2026-11-27-floor-iphone/index.md)), but in an
  app process, not in the handler this method names, so the pass rule is not yet met and the
  fallback above is not yet withdrawn.

## 33.6 Item arrival rate while scrolling

- **Question.** How many items enter the viewport per minute, and for how long
  does each stay, in ordinary scrolling on each R1 site, X and Instagram
  ([ADR-0062](adr/0062-r1-bundles-x-and-instagram.md)), on `floor-mobile`
  (`iPad Air M3`, [ADR-0065](adr/0065-single-mobile-floor-device.md))?
- **Why.** The feasibility tier measured 2.1 to 2.9 s per item for ten filters
  on the iPad (30.5 item 10). If items arrive faster than that, most scroll past
  undecided, so the initial `[design choice]` parameters in
  `perf/budgets.yaml` (`classification_cap_per_minute: 60`,
  `scroll_interval_ms: 1500`) serve as R1 synthetic-fixture defaults in card
  `079`, while optional owner-run live-feed calibration (`33.6`) or post-R1
  refinement (`O13`) may tune them later.
- **Method.** A counting-only content script on `floor-mobile` (and optional
  iPhone Air) that records, per minute, how many items enter the viewport and
  their dwell times, and nothing else: no text, no identifiers. Three 5-minute
  sessions per site.
- **Record.** Items per minute and dwell-time percentiles, separately for X
  and Instagram; an X measurement does not qualify Instagram.
- **Pass.** None. Together with 33.3/33.4 it gives the share of items decided
  before they leave the viewport with the active domain's questions (up to 3
  on mobile and up to 9 on macOS,
  [ADR-0066](adr/0066-three-ios-nine-macos-questions.md)). Since 2026-12-06 the
  owner's target is 5,000 ms per item, with a 5 s timeout, the visible
  posts first, the three posts below the screen right after them and a
  window of up to 10 posts below it
  ([ADR-0057](adr/0057-five-seconds-per-post.md)), so the share tells how
  many posts those settings let through, and it sets nothing.
- **If the share is low.** Undecided items stay visible
  (REQ-LOCAL-INFERENCE), and the owner decides whether the defaults
  change.

## 33.7 Prompt fit for the storage window and the filter limits

- **Question.** Which storage window and which filter limits fit `pico-t`'s
  `n_ctx` 1,024 in the worst case?
- **Why.** `n_ctx` 2,048 is over the cap on the iPad (30.3), `pico-t` needs
  1.39 to 1.45 times the tokens of pico for Polish (8.10), the window is never
  shortened to fit a model (owner decision 7 in section 18), and the filter
  limits are in characters while scripts that fall back to byte tokens can take
  several tokens per character.
- **Method.** On a Mac with the full and the trimmed tokenizers and no device:
  render the longest allowed prompt with the production template (37 tokens),
  a state at candidate windows from 128 to 768 pico tokens, and the longest
  allowed filter (a 300-character question and the most answers of 60
  characters: ten in the 2026-11-26 run, five since
  [ADR-0042](adr/0042-site-filters-with-answer-choices.md)) in
  Polish, English, Ukrainian, Chinese and emoji fixtures, and count `pico-t`
  tokens.
- **Record.** The largest window that fits 1,024 for each script, and the
  worst tokens per character for questions and answers.
- **Pass.** A window and limits exist that fit 1,024 for every fixture script;
  they become the upper bound that the R1 `DecisionKit` / `PromptFitPort`
  bounds must respect (task 029, which was to inherit them, is withdrawn by
  [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
- **If some scripts do not fit.** Decided on 2026-12-05: filters are written
  only in English and Polish, from a fixed character set, with limits counted
  in characters, and the window and the limits are sized for Polish
  ([ADR-0053](adr/0053-english-and-polish-filters.md)). The re-run at five
  answers measures that pair with the set's most costly characters.
- **Where it stands [measured, 2026-12-09].** Re-run completed with real Polish
  diacritics (`bytes_per_char = 1.0795`) and 5 answers
  ([M-2026-12-09](measurements/2026-12-09-review-measurements/index.md)). A
  real Polish max 5-answer filter (`292 + 5x60` chars) costs `350 pico-t`
  tokens: a **`1,200`-char (`1,293 B`)** state fits at `901/1,024` tokens
  (`123` headroom), `1,400` chars fits at `993/1,024`, and `1,600` chars
  overflows (`1,076`). An adversarial 300 + 5x60 filter of dense allowed
  diacritics (`ŹĆŃŚĄĘŁÓŻ`) costs **`1,081` tokens at 0-char state**, proving
  exact `pico-t` token-budget validation at filter save ([ADR-0064](adr/0064-architecture-review-hardening.md))
  is mandatory alongside character limits.

## 33.8 Energy of a sustained inference session

- **Question.** What does sustained inference with up to 3 questions on
  `floor-mobile` (and up to 9 on `floor-mac`,
  [ADR-0066](adr/0066-three-ios-nine-macos-questions.md)) cost in battery on
  each required floor device, and can it be measured without a person?
- **Why.** REQ-EFFICIENCY, and the release tiers need energy rows
  (29.8); Power Profiler reads 0 while charging (29.7).
- **Method.** The harness loops items at the 33.6 arrival rate on battery,
  with wireless debugging, three runs per device, recording battery level,
  Power Profiler energy and `ProcessInfo.thermalState`; one run also tries an
  unattended `xctrace` capture.
- **Record.** Battery delta per run, energy impact, the highest thermal state,
  and whether the unattended capture produced readings.
- **Correction to this method [measured, 2026-11-27; split per platform per section 29.7].**
  On `floor-mac`, `caffeinate -dimsu` prevents display sleep while
  `IOPSCopyPowerSourcesInfo` moves in 1% steps over a 2,100 s (35-minute)
  unprivileged battery run alongside human Power Profiler review (no `sudo` / `powermetrics`). On
  `floor-ipad` (`iPad Air M3`, 28.9 Wh), `UIDevice.batteryLevel` moves only in
  5-point steps (requiring 1.5–3+ hours for two steps) and unattended wireless
  `xctrace` fails, so `floor-ipad` uses a `300 s` saturated-duty thermal/throughput
  capture paired with human Power Profiler / `powerlog` review
  ([M-2026-11-27](measurements/2026-11-27-33-8-energy/index.md),
  [29.7](29-device-performance.md)).
- **Pass.** Three repeatable runs per device. The numbers are the draft energy
  budget, which the owner accepts or rejects.
- **If unattended capture fails.** Human Power Profiler review becomes the
  release method, recorded in tasks 017a/017b.

## 33.9 Handler lifetime with the model resident

- **Question.** How long does the handler keep `pico-t` (`floor-mobile`) and pico
  (Mac) loaded across idle gaps, a hidden page, Safari in the background and a
  locked device?
- **Why.** M-2026-11-11 measured lifetime only for a Core ML encoder on the
  iPad up to 300 s (30.6); each reload costs a cold load.
- **Method.** The 33.4 handler; gaps of 1, 5, 15, 30, 60, 120, 300 and 600 s
  with the page visible, then with the tab hidden, Safari in the background and
  the device locked. Record whether the next request finds the same PID with
  the model loaded, and the load time when it does not.
- **Record.** Survival per gap and state, and cold load times.
- **Pass.** None: recovery (30.6) keeps correctness independent of lifetime.
  The data sets the prefetch window and the energy expectation.

## 33.10 The same readouts across OS builds

- **Question.** Does the OS build change the probabilities of a prepared
  artifact?
- **Why.** Historically the preparation stamp included the OS build (30.2);
  since [ADR-0064](adr/0064-architecture-review-hardening.md) decision 11,
  `PreparationStamp` drops `OS build` and `app build number` so routine OS
  updates do not pause dimming.
- **Method.** The same harness build and artifact on the floor devices,
  which run different OS builds (29.5): probabilities on the DEC-01
  fixture prompts.
- **Record.** The largest difference per device pair.
- **Pass.** Every difference within MODEL-05's 0.01. The devices also differ in
  chip, so equal readouts support dropping the OS build from the stamp without
  proving it **[assumption]**; a second run on one device across an OS update
  confirms it when an update is available.
- **If not.** The OS build stays in the stamp, and section 18 records that an
  OS update pauses dimming until the app runs.

## 33.11 The Safari behaviors behind site switches

- **Question.** Do the R1 Safari behaviors that
  [section 6](06-plugin-architecture.md#activation-on-a-page) assumes hold: the
  popup on iOS and iPadOS, `permissions.contains` reporting Safari's per-site
  grant, `visibilitychange` / `windows.onFocusChanged` / `tabs.onActivated`
  when the user returns to Safari (verified in task `023`), plus
  `"optional_host_permissions": ["https://*/*"]`, popup-gesture
  `permissions.request`, and `scripting.registerContentScripts` persistence for
  R1 imported site documents (promoted to R1 by
  [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md),
  verified in task `082a`)?
- **Method.** A minimal extension on the simulator, `floor-mobile` and
  `floor-mac` (bundled path in `023`; imported fixture host in `082a`).
- **Record.** Works or does not, per behavior and platform.
- **If one does not.** The fallback section 6 lists for it applies, and the
  affected requirement wording changes before the site-switch tasks start.

## 33.12 The gaming-tier key on the floor iPad

- **Question.** Does a TestFlight build with `iphone-performance-gaming-tier`
  install on the required mobile floor (`iPad Air M3`,
  [ADR-0065](adr/0065-single-mobile-floor-device.md))?
- **Why.** An update can relax capability keys but never add one, so they are
  fixed before the first submission
  ([section 29.5](29-device-performance.md#295-device-coverage)).
- **Method.** A minimal app with the key through TestFlight internal testing.
- **Pass.** It installs on `floor-ipad` (`iPad Air M3`).
- **If not.** The `distribution` settings change, in a protected change,
  before the first submission.

## 33.13 macOS limit enforcement under memory pressure

**[amended by [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)]**
Persistent macOS XPC service (`app.unpolar.macos.inference-xpc`) qualification:

- **Question.** Does the persistent macOS XPC service
  (`app.unpolar.macos.inference-xpc`, [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md))
  stay within its enforced `730 MiB` `phys_footprint` budget and survive
  Safari `.appex` recycling under system memory pressure?
- **Why.** M-2026-11-11 ramped an `.appex` to `2,052 MiB` without a kill in an
  idle system, and Safari recycling an `.appex` drops Metal pipelines and KV
  state. Hosting `BasalRuntime` in the persistent XPC service decouples it from
  `.appex` recycling while enforcing the `730 MiB` cap directly on the service.
- **Method.** `pico` loaded in the persistent macOS XPC service invoked by
  `SafariWebExtensionHandler`, another process creating memory pressure
  (`memory_pressure` / `DispatchSource` `.warning`/`.critical`), plus forced
  `.appex` recycle confirming warm XPC reuse; kernel records collected.
- **Record.** Service `phys_footprint` peak (MiB), wired-page delta, cold vs.
  post-recycle latency, pressure-callback unload, and any termination record.
- **Pass.** Peak stays `<= 730 MiB`, wired pages stay within steady engine
  ledger, `.appex` recycle incurs zero Metal/KV cold start, and `.critical`
  pressure unloads cleanly and fails open.

## 33.14 The documents page without login (R1, now GitHub public repo)

<a id="3314-the-documents-page-without-an-entire-account"></a>

- **Question.** Can a person without an account open the public
  `github.com/bajor/unpolar-sites` `documents/` format guide and example
  document in Safari and copy the text? (Originally tested on Entire before
  [ADR-0070](adr/0070-github-hosting-and-github-actions-cicd.md) moved hosting
  to GitHub; active in R1 under `081` per
  [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md).)
- **Why.** The app's `(i)` AI instructions in `081` link to the public
  `github.com/bajor/unpolar-sites` `documents/` guide and example (originally
  checked on Entire before
  [ADR-0070](adr/0070-github-hosting-and-github-actions-cicd.md) moved public
  hosting to GitHub, where logged-out viewing and cloning work without an
  account).
- **Method.** Open the public `github.com/bajor/unpolar-sites` `documents/`
  guide and example JSON page logged out in a private Safari window on
  `floor-mobile` and `floor-mac` (and verify URLs via `URL-01` in `081`).
- **Pass.** The text can be read and copied without logging in.
- **If not.** The owner chooses a page that needs no account for the link.

## 33.15 An unattended device lab

- **Question.** Can the lab run PERF-01, PERF-02 and the energy rows on
  `floor-mobile` and `floor-mac` ([ADR-0065](adr/0065-single-mobile-floor-device.md))
  with nobody present?
- **Why.** Tasks 075, 078 and 079 block the release on these rows, and a
  passcode-protected device stays locked after the nightly reboot of 29.7.
- **Method.** One scripted overnight run: reboot, check lock state, drive
  Safari with XCUITest with the extension enabled, collect kernel termination
  records with the lab Mac's permitted root command (24.3), and capture energy.
- **Pass.** Every required row completes, or each gap has a written manual
  procedure that tasks 017a/017b (and 017c for release signing) adopt.

## 33.16 Julia-1 on Core ML in the handler

**Deferred to R5 as Core ML / ANE (`MLState`) fallback backend ([ADR-0055](adr/0055-inference-only.md),
[ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md),
[ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md),
[ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)):**
evaluating a Core ML / Apple Neural Engine (`MLState`) fallback backend (or
alternative encoder such as Julia-1) behind `DecisionEngine` / `InferencePort`
is scoped to R5 ([ANE-01](r2-delivery/tasks/ANE-01-coreml-ane-mlstate-backend.md),
gated by `BYOM-01`). R1 uses `llama.cpp` exclusively (`pico-t` CPU on
iOS/iPadOS; stock `pico` Metal in persistent XPC service on macOS). Historical
experiment notes remain below for R5 reference.

- **Pass.** Outputs within MODEL-05's 0.01 of the reference, and a kernel peak
  at most `124 MiB` in three fresh processes. No answer is compared with
  `pico-t`'s.

## 33.17 Beta review of the paste-import screen (R1)

<a id="3317-beta-review-of-the-paste-import-screen-deferred-to-r2"></a>

**Active in R1 ([ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)):**
declarative `format: 1` imported site documents and `"optional_host_permissions":
["https://*/*"]` ship in R1 (`080`–`082a`), with Beta App Review notes
prepared in `062a` and submitted in `065`.

- **Question.** Does Apple's review accept a pasted declarative site document
  that bundled code reads?
- **Why.** It is an assumption until a review answers it (section 18) before
  imported sites ship in R1.
- **Method.** Submit the R1 TestFlight External Beta build (`065`) with the
  import screen and Beta App Review Notes (`062a`) documenting Guideline 2.5.2
  compliance (strict JSON CSS selectors interpreted by bundled code, zero
  evaluated/downloaded scripts) and user-gesture `optional_host_permissions`.
  Only the App Store submission is final.
- **If refused.** Imported sites are withdrawn cleanly from R1 without
  affecting bundled plugins (`x`, `instagram`), and `REQ-IMPORTED-SITES` is
  reworded accordingly.

## 33.18 Redaction speed and what it finds in Polish

**Not planned, 2026-12-21 ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).** No release stores captured
content, so nothing is redacted on the device and this experiment does not
run again. The runs of 2026-11-26 and 2026-11-27 stay recorded below. The
project's training corpora are scrubbed off the device
([section 31.3](31-privacy-consent-and-legal-notices.md#313-project-training-corpora)).
Until 2026-12-21 the experiment was deferred to R2 opt-in collection
([ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).

- **Question.** Does the redactor meet its 1 ms p95 per 2,000-character item on
  the floor iPhone, and which Polish phone numbers and postal addresses does it
  replace?
- **Why.** The budget is an estimate, and Polish detection is unmeasured
  ([section 31.2](31-privacy-consent-and-legal-notices.md#312-redaction-on-the-device-before-storage)).
- **Method.** XCTest `measure` over synthetic Polish and English fixtures with
  the app's `NSDataDetector` configuration; recall per class over the PRIV-01
  fixture set.
- **Pass.** p95 at most 1 ms. Recall is recorded; the owner accepted on
  2026-11-12 what the data detector leaves.
- **Handles and names.** The runs of 2026-11-26 and 2026-11-27 timed the
  data detector alone; [ADR-0046](adr/0046-redact-handles-and-names.md)
  then added the handle pattern and `NLTagger`'s name scheme. A floor Mac
  probe outside the handler left German and French name assets on that Mac
  ([M-2026-11-29](measurements/2026-11-29-name-tagger-probe/index.md)); the
  handler re-run is not planned.

## 33.19 The run of 2026-11-26

**[verified]** Every experiment above except 33.16 was attempted on
2026-11-26 UTC on the floor Mac, the floor iPad, the floor iPhone and an
iOS 26.2 simulator, from a harness rebuilt on local disk with the spike
volume unmounted. 33.16 was not started: it is optional by its own
definition, it waits on an owner decision about REQ-BASAL-MODELS, and the
Core ML conversion toolchain it needs is not installed here. The harness,
its pinned inputs and its digests are
[M-2026-11-26](measurements/2026-11-26-section-33-harness/index.md); the nine
experiments that could not run, and the single action that unblocks each, are
in [the not-run record](measurements/2026-11-26-section-33-not-run/index.md).

What the results change, in the order the owner should read them:

1. **33.7 fails and moves a number the backlog depends on.** With `n_ctx`
   1,024 and the current filter limits, the largest storage window that fits
   is **640 pico tokens for English** and **192 for Polish**, the two
   languages R1 is built for since 2026-12-05
   ([section 2.0](02-product-business-architecture.md#20-product-intent-and-user-control)),
   so the Polish number governs; Ukrainian,
   Chinese and emoji-dense filters do not fit at any window, including none at
   all. The owner decided the unit and the scripts on 2026-12-05
   ([ADR-0053](adr/0053-english-and-polish-filters.md)); the window and the
   character limits waited on the re-run at five answers (closed for R1 at
   `1,200`/`2,400` by `M-2026-12-09` and [ADR-0067](adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)).
2. **33.5 fails on memory for three candidates, and the fourth removes the
   cost.** pico's vocabulary costs 68 MB beside the loaded engine, taking an
   app process to 181 MB against a 130 MB cap, so the capture window cannot
   count pico tokens with a tokenizer built at run time. Building it
   **offline** and mapping it costs 0.29 MB, over three fresh iPad processes
   with exact id parity
   ([M-2026-11-27](measurements/2026-11-27-33-5-mapped-vocabulary/index.md)).
   The floor iPhone measured 0.29 to 0.31 MB
   ([M-2026-11-27](measurements/2026-11-27-floor-iphone/index.md)). That
   answers the memory objection, but in an app process, not in the handler
   that 33.5 names, so the experiment is not closed. (Later retired by
   [ADR-0064](adr/0064-architecture-review-hardening.md) decision 7.)
3. **33.18 fails its budget and passes its detection.** Redaction of a
   2,000-character item costs 2.3 to 10.4 ms p95 on the floor iPad, against a
   1 ms budget, and replaced 47 of 47 planted values including every Polish
   phone and address format tested.
4. **33.10, as of 2026-11-27, does support dropping the OS build within a
   platform**, and adds `n_ubatch` to the preparation identity. The
   two-device run of 2026-11-26 could not: see the follow-up below.
5. **33.3 had no iPhone row on 2026-11-26**, and the iPad reproduced
   M-2026-11-24 within 0.4 MB from published inputs alone. The iPhone rows
   were taken on 2026-11-27 and pass: see the follow-up below.
6. **Stage 2 is one manual step away.** The signed app and its Safari
   extension are installed on the iPad with the model staged beside them, and
   a page runs the whole suite from a URL hash; switching the extension on in
   Settings cannot be automated, on a device or in the simulator.

**The floor iPhone, 2026-11-27 UTC.** The device was unlocked later that day
and every row it had blocked was taken
([M-2026-11-27](measurements/2026-11-27-floor-iphone/index.md)). **33.3
passes** at 118.88 to 118.93 MB over three fresh processes, so iOS inference
in R1 no longer rests on an unmeasured device, and the iPhone is the slowest
of the three: on the three fresh processes protocol 29.8 requires it takes
4,170 to 4,400 ms per item against the iPad's 3,274 to 3,385, about 1.26 to
1.30 times. **33.10 is answered**: the iPhone and the
iPad are bit-identical across three states although they differ in OS build
and in chip, so neither moves a readout and only the platform does, which the
two-device run could not tell apart. **33.18 fails on the device its budget
names**, at p95 8.24 ms against 1 ms, with recall 47 of 47. The tightest
margin anywhere in this programme is the floor iPhone at `n_ubatch` 128:
127.68 MB, **2.32 MB** under the cap, which a UI window alone would exhaust.

**Earlier on 2026-11-27 UTC, before the iPhone was unlocked.** Both device
blockers were re-tested that morning and both held: the iPhone refused the
developer disk image with `kAMDMobileImageMounterDeviceLocked`, although
developer mode was enabled on it, and the iPad's group container still held
only the staged files, with no handler evidence, after Safari was sent to the
probe URL again. The iPhone half was cleared later that day; the Safari half
still stands. One result
moved: **33.14** now has its browser, and a logged-out Safari renders a whole
repository file, so the app's documents link can point at a file page. The
Mac's screen is no longer locked, but Safari there still cannot be driven,
because keystrokes need keyboard focus and the automation available is
background-only; that replaces blocker A's Mac half rather than clearing it.

**Energy, 2026-11-27 UTC.** With the floor iPhone unplugged and paired over
Wi-Fi, 33.8 has its first rows
([M-2026-11-27](measurements/2026-11-27-33-8-energy/index.md)). A continuous
saturated ten-filter session costs **30.8 battery points per hour**, counted
between battery steps, so the five minutes 33.8 asks about cost about 2.6
points. That is an upper bound twice over: the screen is on, and the loop is
continuous rather than at the scrolling rate 33.6 would give. Two findings outrank the
number. **Sustained per-item latency settles at 5,728 ms, 1.30 to 1.37 times the
4,170 to 4,400 ms of a fresh single-item process**, reaching that within
three minutes and holding it for thirty, so a latency budget taken from
single cases would put the runtime governor into permanent step-down during
ordinary scrolling. And **`thermalState` lags**: it first moved at ten
minutes and reached `serious` at thirty-one, while the throughput loss was
complete at three, so it cannot be the governor's trigger. The unattended
`xctrace` capture fails on a network-paired device, which is 33.8's own
branch to human Power Profiler review. The experiment is not passed: only
one of three sessions yielded a usable rate, and the iPad and the Mac are
wired and cannot discharge. One session died after three minutes when the
wireless tunnel dropped, while the host command still exited 0, which
33.15's unattended lab has to allow for.

## 33.20 CloudKit for the synced types

**Not planned, 2026-12-21 ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).** No release uses CloudKit or
iCloud sync, so this experiment never runs. Until 2026-12-21 it was deferred
to R2 opt-in capture sync of the collection records
([ADR-0059](adr/0059-r2-capture-sync-and-free-model-import.md),
[ADR-0063](adr/0063-icloud-syncs-only-collected-data.md),
[ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).

**Acceptance:** each experiment has a dated measurement record with its rows
and its pass or fail result; a failed experiment names the R1 change or the
owner decision it leads to; and no record sets a budget or contract value.
