# Basal typed decisions inside Safari on physical devices

**[Historical 2026-11-24 protocol; superseded in part by ADRs 0042–0067]**
Subsequent decisions updated the active qualifying baseline while keeping the
measurement procedure intact: (1) filters hold 1 question on iOS/iPadOS up to 3
and on macOS up to 9, each with 2–5 answers ([ADR-0042](../adr/0042-site-filters-with-answer-choices.md),
[ADR-0066](../adr/0066-three-ios-nine-macos-questions.md)); (2) the required
physical devices are `floor-mobile` (one mobile floor device: `iPad Air M3` or
`iPhone Air`) plus `floor-mac` (`MacBook Air M4 16 GB`), not all three
simultaneously ([ADR-0065](../adr/0065-single-mobile-floor-device.md)); (3) the
storage window is locked at `storage_char_limit: 1,200` /
`item_text_byte_cap: 2,400` ([ADR-0064](../adr/0064-architecture-review-hardening.md),
[ADR-0067](../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md));
and (4) Metal offload (`n_gpu_layers: -1`) is enabled on `macos-decision`, while
`ios-decision` remains Metal-free CPU+BLAS.

**[design choice]** This protocol's historical feasibility tier
([section 30.10](../30-inference-placement.md#3010-the-decision-runtime-spike))
has run on the floor Mac, the floor iPad (`33.4` passed feasibility inside the
real `SafariWebExtensionHandler`, `M-2026-12-09`), and the floor iPhone (`M-2026-11-27`).
The 3-fresh-process production Swift `BasalRuntime` qualifying tier runs in card
`078` against the current ADR checklist above. It is the physical-device
procedure for the device rows of the
[decision-runtime spike](../30-inference-placement.md#3010-the-decision-runtime-spike)
under [ADR-0032](../adr/0032-basal-runtime-prompts.md), and its result gates
both R1 inference profiles. Collection runs independently of them. Run each candidate in a
native Safari Web Extension handler on a physical iPhone, iPad and floor Mac.
A launch in the containing app or a simulator cannot establish a pass, and a
Mac result qualifies only the `macos-decision` profile.

**[design choice]** Filters arrive at run time as format-2 prompts
(REQ-RUNTIME-PROMPTS, [section 30.5](../30-inference-placement.md#305-filters-at-inference)).
The `ios-decision` candidate is `pico-t`
([section 8.10](../08-ml-architecture.md#810-one-training-derived-ios-model)).
A distilled student of pico's architecture is a candidate only after the
product owner decides to build it
([roadmap 25.4](../25-roadmap.md#254-releases-after-bootstrap)); until a
candidate passes, iPhone and iPad stay unavailable. Stock `basal-omni-pico`
runs on iPhone and iPad only as the footprint baseline of spike step 3,
because it exceeds the `ios-decision` artifact cap
([section 29.3](../29-device-performance.md#293-budgets-and-hard-caps),
MODEL-01). The `macos-decision` candidate is stock pico, pinned in
[section 30.4](../30-inference-placement.md#304-macos-profile-macos-decision).
Fixture counts and pass criteria below are protocol choices; caps are those
of section 29.3, and even a successful prefill above a cap fails. In this
protocol MB means 1,000,000 bytes and MiB means 1,048,576 bytes.

**[verified]** Use [basal v2.8.1 at `50ce7997`](https://github.com/rkinas/basal/tree/50ce7997520b336e214d6f916aa3e0e4ed83cdc7),
the revision the [basal evaluation](2026-11-20-basal-on-apple-devices.md) and
section 30.4 pin, specifically basal/prompt.py, basal/readout.py and
docs/format2_vectors.jsonl (all three present at that commit, checked through
the GitHub API on 2026-11-24 UTC).

## Inputs and preparation

1. Prerequisite: spike step 1 passed, so the production `BasalRuntime`
   reproduces basal's prompts on the floor Mac. On the device-lab Mac locate
   the existing probe harness, tools, raw logs and artifact pins via the
   [previous measurement](../measurements/2026-11-11-extension-model-load/index.md).
   Record clean source revisions or source snapshots, OS builds, Xcode, signing
   and device class, and the llama.cpp build flags and binary digest, which
   decide most of the footprint
   ([section 30.2](../30-inference-placement.md#302-shared-design)). Each
   device must be unlocked and stay awake: a locked device refuses every
   launch, which is why M-2026-11-24 has no floor-iPhone row. Run the limit
   probe if an OS build changed. Missing
   hardware, signing or kernel evidence makes that device's result incomplete.
2. Use llama.cpp b12110 with the candidate's mapped Q8_0 GGUF, CPU except the
   Mac Metal row of spike step 5, and no repack or mlock. Verify stock pico's
   file against its digest in section 30.4. Take the weight, tokenizer and
   calibration digests of `pico-t` or a student from its derivation record
   (8.10). Pin the format-2 renderer, option readout and calibration file by
   digest. Prepare the mapped file in the App Group before starting the
   handler.
3. Freeze synthetic Polish and English posts, two different filters on the
   same post, reordered answer options, a changed question, and literal
   strings resembling control tokens. Exercise `noul`, `choice` and `score`,
   the types filters use (30.5), with the pinned reference implementation's
   per-type semantics. Use the same GGUF quantization, calibration file and
   option order on reference and device. Use CPU reference token IDs, option
   code IDs and probabilities. Record the entire formatted token count,
   including system message and answer prefix. Include short states, states
   at the median fixture length, states at the storage window and filters at
   the longest allowed question. Cut fixture states with the capture
   function of 30.5 item 2 at the pinned `storage_char_limit: 1200` /
   `item_text_byte_cap: 2400` ([ADR-0064](../adr/0064-architecture-review-hardening.md),
   [ADR-0067](../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)). Never cut a state
   further, truncate an option or drop a question (DEC-02).
4. Before timing, record the approved `item_latency_p95_max_ms`, sustained
   items per minute and scroll and energy limits, if set. With unset targets
   report feasibility and measurements only. Freeze fixtures and thresholds
   before looking at results. An engineering pass cannot itself authorize
   release.

## Execution

1. Every device row runs the production `BasalRuntime` (29.8 rule 6). The
   earlier probe supplies only the harness, because it did not use format 2.
   For each trial predeclare an external host watchdog and record its
   timeout in the run manifest. A timeout is a failed case even if the
   handler answers later. Use a local fixture page in visible Safari. Send
   from the content script via the extension background script to the native
   handler. Time message dispatch, tokenization, load, the state prefill,
   each filter's prefill, typed readout and receipt separately.
2. Use a fresh process for each candidate and configuration; discard any
   state the prior configuration left. Run the shapes of spike step 3 in
   increasing size and record requested and actual runtime settings and
   every buffer size. Start the Mac at its M-2026-11-11 envelope (30.4). On
   iPhone and iPad the thread count is a tested shape like `n_ctx`; spike
   step 7 may set only a tested value. llama.cpp splits a logical batch into
   execution chunks of `n_ubatch` tokens; record effective values if it
   rounds any setting. Submit long prompts in successive chunks on the same
   sequence and request logits at each required readout position. Clear an
   item's state before the next item; the template and system message may be
   kept between items of one language (30.5 item 5). Reuse an item's state
   across its filters only where spike step 4 passed for that candidate;
   otherwise decode each prompt from its first token. A context that cannot
   hold the longest allowed prompt (30.5 item 8) is recorded but cannot
   qualify (DEC-02). A fixture too long for a context is skipped only for
   that shape and runs at the next larger context. For coverage freeze at
   least one complete Polish and English fixture per type. Any failed attempt
   invalidates that configuration; never retry until it passes. Only expand a
   passing configuration; stop a configuration at the first kill, cap breach,
   timeout or invalid output.
3. For each candidate admitted to the final envelope, require three
   consecutive fresh handler PIDs per device and shape, including cold load
   and 20 warm repetitions per filter type per process. Record kernel
   lifetime peak (`ledger_phys_footprint_peak`), available memory, p50 and
   p95 latency, all numeric outputs, retries, thermal and power status and
   exact termination time. Correlate missing responses with kernel logs by
   PID and time. Never treat a last sample or a single successful iPad run as
   a peak or a pass.
4. Run the latency rows of spike step 5 by the same procedure on all three
   devices, including the Mac Metal row, so that spike step 7 can set
   `item_latency_p95_max_ms` (a page asks one question on iPhone and iPad and up to three on the Mac,
   ADR-0045).
5. After spike step 7 sets the latency budget, run a 300 s scroll on battery with the page's filter against the paused
   extension control; energy needs a longer run, at least two battery-level
   steps, about 35 minutes (section 29.7).
   Include stale replies, cancellation, tab hide and reopen, lock and unlock,
   and memory pressure. Record stalls, energy, coverage, timeouts, handler
   restarts and item latency across all filters. Verify unavailable and stale
   decisions leave items visible.

## Mac reference and profile

**[design choice]** On the floor Mac, render the frozen fixtures with basal's
own prompt code at the pinned revision and read the options from each
candidate GGUF on CPU, as basal's GGUF mode does. Save the reference token
IDs and probabilities per candidate; device results are compared with the
reference of the same GGUF. Then replay the fixtures end to end in the native
Mac Safari handler with `BasalRuntime`, using the same watchdog and fixture
hashes, a fresh PID, 20 warm repetitions and three consecutive completions.
Record all runtime settings, kernel peak, typed parity and end-to-end latency.
Qualify the Mac independently of iPhone and iPad. In R2, 30.9 item 8 runs a
fused fixture model through the same procedure; any model is admitted only
by the device checks of [section 8.5](../08-ml-architecture.md#85-device-checks).

## Record and decision

**[design choice]** A configuration is feasible only on the devices and shapes
actually tested. Require three completions, no kill or watchdog timeout,
kernel peak at most the profile's peak cap (section 29.3), identical token IDs
and option mapping, all probabilities finite and within the MODEL-05
tolerance of the candidate's CPU reference, valid typed results and working
cancellation. A context that cannot hold the longest allowed prompt does not
qualify (DEC-02). Require at least one representative complete prompt per
supported type. A device with no passing configuration stays unavailable. Do
not raise a memory or artifact cap. Only a candidate this protocol tested can
qualify; spike step 7 picks the `ios-decision` model from those that passed.

Write a dated directory under docs/measurements with the protocol revision,
run manifest, per-attempt results including failures, sanitized source and
reproduction commands, SHA-256 evidence inventory and stable evidence locations.
Keep device identifiers and signing material private. Mark each device pass,
fail or incomplete. In a separate reviewed change update the profile, budgets,
memory ledger, risk and roadmap using those records. Keep missing budget
values unset and the release gate closed until all product gates pass.

## Claude Code handoff

On the device-lab Mac, clone or update et/unpolar/unpolar-architecture. Read
AGENTS.md, this protocol, ADR-0032, section 30.10 and the linked prior
measurement. Locate or reconstruct the probe harness outside the architecture
repo; inference goes through `BasalRuntime`. Run the protocol on the physical
devices, retain every failure and report missing prerequisites without
inferring results. Write the dated evidence record in a first reviewed
change. In a second change update the architecture and machine-readable
examples to match the observed envelope, validate links, requirement IDs and
specs, then submit the verified changes in an Entire trail for review. Report
the trail, evidence paths, device verdicts and remaining R1 inference gates.
