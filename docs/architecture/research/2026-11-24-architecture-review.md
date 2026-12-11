---
type: Review
status: Open
---
# Architecture review: the decision runtime against measurement (2026-11-24)

**Scope.** The inference path on `main` at commit `6f33182`: sections 8.10,
18, 20, 29 and 30, [ADR-0032](../adr/0032-basal-runtime-prompts.md),
[ADR-0033](../adr/0033-user-filters-with-gates.md), the
[basal evaluation](2026-11-20-basal-on-apple-devices.md), the
[device protocol](pico-mobile-protocol.md) and
`docs/specs/budgets.example.yaml`. It does not revisit the
[2026-11-14 review](2026-11-14-architecture-review.md), whose F01 to F15 and
C02 to C08 remain open and are not repeated here.

**Method.** Two passes. The first ran the decision-runtime spike on the floor
Mac and the floor iPad and recorded it as
[M-2026-11-24](../measurements/2026-11-24-decision-runtime-spike/index.md).
The second read each cited passage against those measurements. Findings M1 to
M6 rest on executed measurements; R1 to R6 rest on reading the documents, in
the sense of AGENTS.md rule 5.

**Limits.** No product code exists, so nothing was executed against an
implementation. Every device row ran in an app process, not in the Safari
extension handler, and through a feasibility harness rather than the product
`BasalRuntime`, so no finding here establishes a pass for either profile. The
floor iPhone was locked and was not measured, so every mobile number is from
the iPad Air M3 alone. Suggested resolutions are **[recommendation]**; the
product owner decides anything that touches section 2.0.

**Severity.** High: an implementation following the documents would reach the
wrong conclusion or a gate would pass something broken. Medium: a gap that
blocks a decision or leaves a number unsupported. Low: cleanup.

## Summary

| ID | Severity | Area | Finding |
|---|---|---|---|
| M1 | High | Envelope, gates | The largest single charge against the iOS cap is the Metal backend, which the envelope cannot express and PERF-08 cannot enforce |
| M2 | High | Gates | MODEL-05's bound on a trimmed model is measured over an empty set of prompts, so it would pass a model that answers differently on every real page |
| M3 | High | Budgets | The per-item cost model has the wrong shape and its numbers are 2 to 3 times optimistic |
| M4 | Medium | Caps | The iOS artifact cap bounds the vocabulary trim from above, which no document says |
| M5 | Medium | Runtime | The state-reuse candidate list is incomplete and unranked, and one candidate breaches the iOS cap |
| M6 | Medium | Envelope | `n_outputs_max` is missing from the envelope; its default reserves 501 MiB and one value aborts the process |
| R1 | High | Release order | The spike cannot run before the release it gates, yet section 18 asks for `pico-t` to be validated before R2 |
| R2 | Medium | Evidence | M-2026-11-11 cites an evidence location that does not exist |
| R3 | Medium | Envelope | The envelope pins three llama.cpp settings that `b12110` no longer exposes |
| R4 | Medium | Evidence | The Mac rows called "CPU backend" were measured with Metal active |
| R5 | Low | Caps | The 130 MB cap's 30 percent margin is spent before the model loads |
| R6 | Low | Device lab | Nothing in the lab procedure covers device lock state, which blocked the floor iPhone today |

## High

### M1. Metal is the largest charge, and no gate can see it

**Where.** [Section 30.2](../30-inference-placement.md#302-shared-design)
backend selection table, row "llama.cpp Metal: Forbidden" on iOS.
[PERF-08](../20-enforcement.md#203-gate-catalog): "unit tests reject Metal on
iOS ... and shapes or thread counts outside the envelope".
`docs/specs/budgets.example.yaml`, `envelope.ios-decision.metal: forbidden`.

**Problem.** Those say what the design wants and not what the runtime does.
With the pinned prebuilt `b12110` XCFramework, loading only pico's vocabulary
charges 150.4 MB, of which **74 to 76 MB is the Metal backend**: device
initialization, shader library compilation and device preparation, with
`n_gpu_layers` 0 and no GPU work requested **[measured]**. That is 57 percent
of the entire 130 MB iOS peak cap, spent before a weight is mapped.

Three ways to avoid it were tried. A build with `GGML_METAL=OFF` avoids it.
`GGML_METAL_DEVICES=0` avoids it at run time. Restricting
`llama_model_params.devices` to the CPU device does **not** avoid it: 90.49 MB
against 90.52 MB for `pico-t`, with Metal's log lines present either way
**[measured]**. A Safari app extension cannot set environment variables, so
for the handler the only available mechanism is the build.

So `metal: forbidden` is unenforceable as written: a typed `RuntimeSettings`
value cannot prevent a linked Metal backend from initializing, and PERF-08
inspects settings, not the binary. This also explains the residue that
[section 29.2](../29-device-performance.md#292-measured-facts) records as
"87 to 125 MB after load ... not explained by these buffers" and that
[section 18](../18-risks-and-unknowns.md) carries as the open "R2 prebuilt
defaults" row: it is Metal plus the vocabulary, neither of which llama.cpp
logs as a buffer.

**Resolution [recommendation].** Make the llama.cpp **build configuration**
part of the runtime envelope and of the artifact identity, not just the
release tag: `GGML_METAL` off for both profiles' extension targets and
`GGML_BLAS` recorded, with the resulting binary's digest pinned. Extend
PERF-08 to assert on the built product (no Metal backend registered, which
the runtime can report at start-up) rather than on a settings value, and add
a ledger entry for the backend so PERF-03 sees it. Section 30.2's table should
say that `n_gpu_layers` 0 does not exclude the GPU backend.

### M2. MODEL-05's trim tolerance is measured over an empty set

**Where.** [MODEL-05](../20-enforcement.md#203-gate-catalog): "a trimmed
model's probabilities on prompts whose tokenization uses only kept merges
differ from its source's by at most 0.01".
[Section 8.10](../08-ml-architecture.md#810-one-training-derived-ios-model),
"Calibration of a trim". [Section 30.3](../30-inference-placement.md#303-ios-and-ipados-profile-ios-decision),
"text whose tokenization uses only kept merges tokenizes as before".
[Section 18](../18-risks-and-unknowns.md), "Derived iOS model quality gap".

**Problem.** Both halves were measured and the gate falls between them. Fed an
identical sequence of token pieces, `pico-t` and pico return **bit-identical**
probabilities, largest difference 0.000e+00 **[measured]**, so the trim's
arithmetic is exact. But at a 40,000-token cut-off **0 of 10** realistic
prompts tokenize identically, in Polish or in English, and on those prompts
the probabilities differ by up to **0.320** (Polish) and **0.384** (English)
**[measured]**. The set MODEL-05 measures over is empty for real text, so the
gate passes while the shipped iOS model answers the user's filters
differently from the Mac model that produced it.

This matters beyond the gate. The architecture presents the derived model as a
conversion of the Mac model's weights that is "never trained on labels" and
asks the same filters, and "Try it" previews a filter on the device's own
model. With a 0.3 divergence a filter the user tuned on a Mac can behave
differently on their iPhone at the same threshold.

**Resolution [recommendation].** Keep the exact-pieces check, which is a real
correctness test of the trim, and add a second MODEL-05 row measured over the
fixture corpus as tokenized by each model, reporting the divergence instead of
bounding it at 0.01. Then let the product owner decide the acceptable
divergence, since no quality evaluation exists
([ADR-0029](../adr/0029-llm-named-clusters-no-evaluation.md)). Section 8.10
should state that a trim is answer-preserving only for text whose pieces
survive, and that a trimmed model therefore needs its own calibration file
rather than its primary's.

### M3. The per-item cost model has the wrong shape

**Where.** [Section 30.5](../30-inference-placement.md#305-filters-at-inference)
item 10 and [research 2026-11-20, 5.2](2026-11-20-basal-on-apple-devices.md#52-cost-model):
"Ten filters of 40 tokens over a 150-token state are about 590 tokens: about
0.7 s on the floor Mac CPU and 1.1 s on the iPad CPU". Also
[section 29.1](../29-device-performance.md#291-principles) principle 8 and the
section 18 row "Per-item latency with the user's filters".

**Problem.** The model is token-proportional. The measurement is not. With one
decoded state reused across questions, the cost of a question does not follow
the state length at all: 164 to 196 ms on the iPad for states from 142 to 762
tokens, and about 172 ms on the Mac **[measured]**. The shape is

```text
item_ms  =  state_prefill(S)  +  N x c
Legend: S = state tokens, N = active filters, c = per-question constant.
        c is about 170 ms on both measured devices for these fixtures.
```

The numbers are also optimistic. Ten real Polish filters took **2,007 ms** on
the floor Mac over a 128-token state and **2,077 ms** on the iPad, against
0.7 s and 1.1 s computed, and **2,846 ms** on the iPad over a 407-token state
**[measured]**. Two inputs were understated: one filter's question, options
and prefill cost 45 to 80 tokens rather than 40, so ten filters are 605
tokens rather than 400, and the per-question constant is not a token count at
all.

**Resolution [recommendation].** Replace the cost model in section 30.5 item
10 and research 5.2 with the measured form above, citing M-2026-11-24, and
state `max_active_filters` as a consequence of it: with `c` at 170 ms, the
design target of 10 filters costs at least 1.7 s per item on top of the state
prefill, on the faster of the two measured devices. If a per-item p95 budget
near 2 s is wanted, the measured ceiling is about 6 filters at a 407-token
state and about 9 at a 231-token state **[computed]**. Section 29.9's governor
keeps items visible, so this bounds coverage rather than correctness, but the
design target should be set from the curve.

### R1. The spike cannot run before the release it gates

**Where.** [Device protocol](pico-mobile-protocol.md), "Inputs and
preparation" item 1 ("Prerequisite: spike step 1 passed, so the production
`BasalRuntime` reproduces basal's prompts") and "Execution" item 1 ("Every
device row runs the production `BasalRuntime`"); a launch "in the containing
app ... cannot establish a pass".
[Section 30.10](../30-inference-placement.md#3010-the-decision-runtime-spike):
no inference number is written before the spike, and the spike "blocks the
release of both profiles".
[Section 18](../18-risks-and-unknowns.md), "R2 prebuilt defaults": "Model
owner: produce and validate `pico-t` before R2".

**Problem.** `BasalRuntime` is R2 product code in `model-management`
([section 30.2](../30-inference-placement.md#302-shared-design)). The protocol
therefore cannot be executed until R2 is implemented, while section 18 asks
for `pico-t` to be validated **before** R2 and the roadmap makes
prebuilt-default availability a condition of R2. Taken together the documents
ask for a measured iOS model choice before the only runtime that may produce
the measurement exists. Today's spike shows what can be learned without it,
and also what cannot: it answered the memory, tokenizer, state-reuse and
latency questions, and it could not run DEC-01's `basal-selfcheck` or
establish any pass.

**Resolution [recommendation].** Name a feasibility tier in section 30.10 and
in the protocol: a run that may use a harness and an app process, that must
record both deviations, that may set no value in `perf/budgets.yaml`, and
whose purpose is to choose between candidates and to size the work. Keep the
qualifying tier exactly as the protocol has it. Then reword the section 18 row
so the pre-R2 obligation is the feasibility tier and the qualifying run is
scheduled inside R2 before its release gate.

## Medium

### M4. The artifact cap bounds the trim size

**Where.** [Section 29.3](../29-device-performance.md#293-budgets-and-hard-caps):
the iOS artifact cap is 600 MB, "the size that holds `pico-t` at Q8_0 (about
585 MB ...)", and "the spike may lower it".

**Problem.** The cap also bounds it from above, which no document says. The
40,000-token trim is 575,619,136 bytes, under the cap **[measured]**. A
100,000-token trim, which would cut the Polish token inflation from 1.40 to
1.16 and reduce the divergence of M2, is 643,051,712 bytes, **over** the cap
**[measured]**, and peaked at 138.3 MB on the Mac, over the 130 MB peak cap
too. So the two caps together fix the trim at roughly 40,000 to 60,000 tokens,
and the choice of cut-off is not free.

**Resolution [recommendation].** Record in section 8.10 and 30.3 that the
cut-off is bounded by both caps, with the measured points, so a later attempt
to improve fidelity by keeping more tokens meets the constraint in writing.

### M5. State reuse: the list is incomplete and one option breaches the cap

**Where.** [Section 30.5](../30-inference-placement.md#305-filters-at-inference)
item 5 and [section 30.2](../30-inference-placement.md#302-shared-design)
concurrency; `decision_runtime.state_reuse` candidates
`[sequence_copy, saved_sequence_state, none]`; the section 18 row "State reuse
on pico".

**Problem.** Measured on both devices, the three candidates are not
equivalent and a fourth exists:

| Mechanism | Exact | Cost |
|---|---|---|
| Sequence copy | yes (0.000e+00 Mac, 3.6e-03 iPad) | cheapest; iPad item 2,846 ms against 8,594 ms without reuse |
| Saved sequence state | yes | a 25.2 MB buffer, which raises the iPad peak to 151.0 MB, **over the 130 MB cap**; also slower |
| Rollback truncation | not available | partial `llama_memory_seq_rm` refused on both devices |
| `n_rs_seq` snapshots | no help | doubles the recurrent buffer, 38.5 to 77.1 MiB |

**Resolution [recommendation].** Set `state_reuse: sequence_copy` as the
measured choice, record that the saved-state variant is rejected for iOS on
memory, and add `n_rs_seq: 0` to the envelope with its reason. Keep `none` as
the fallback the governor can fall back to.

### M6. `n_outputs_max` is missing from the envelope

**Where.** `docs/specs/budgets.example.yaml` `envelope`, and
[section 30.1](../30-inference-placement.md#301-facts-that-decide-it), which
attributes the compute reservation to "logits of a whole micro-batch over the
full vocabulary: 128 x 248,320 x 4 bytes".

**Problem.** That attribution is correct and the knob that controls it is
absent from the envelope. `n_outputs_max` defaults to `n_batch`, so the
reservation is sized for 512 rows of full-vocabulary logits: 503.0 MiB at
`n_ubatch` 512. Setting it to `n_seq_max` cuts that to 60.0 MiB with no change
to the measured peak, no change to any probability and no measurable change in
latency **[measured]**. Setting it **below** `n_seq_max` aborts the process
with SIGABRT during context creation **[measured]**, which inside the handler
is a termination rather than an error the app can report.

**Resolution [recommendation].** Add `n_outputs_max` to both profiles'
envelopes with the measured value, and have PERF-08 reject any configuration
where it is below `n_seq_max`, since the failure mode is an abort rather than
a refusal.

### R2. M-2026-11-11 cites an evidence location that does not exist

**Where.** [M-2026-11-11 index](../measurements/2026-11-11-extension-model-load/index.md),
"Files": "Brief, probe project, tools and raw evidence (1,772 files, about
1 GB) stay in `/Users/m/repos/current/unpolar-spikes/extension-model-load/`,
which is not under version control", with a `tools/summarize.py` that
"regenerates the report from the evidence".

**Problem.** That directory does not exist on the device-lab Mac
**[verified 2026-11-24]**. Nearly every measured row in sections 29 and 30
cites that record, and its raw evidence, probe project and regeneration tool
cannot be reached from the path the record gives. What survives is the
2026-11-10 probe project and the built products of the 2026-11-11 probe, in
an external build tree, plus the Mac evidence file inside the probe's own App
Group container. The device protocol's first preparation step asks the next
agent to "locate the existing probe harness, tools, raw logs and artifact pins
via the previous measurement", which cannot be done as written.

**Resolution [recommendation].** Record evidence locations that survive, or
state that the raw evidence is gone and which rows therefore cannot be
re-derived. M-2026-11-24 names its own location and the same risk applies to
it, so a durable location for both is worth deciding once.

### R3. The envelope pins settings `b12110` no longer exposes

**Where.** `docs/specs/budgets.example.yaml`, `envelope.*`: `use_mmap: true`,
`use_mlock: false`, `weight_repacking: false`.
[PERF-08](../20-enforcement.md#203-gate-catalog): "reject ... llama.cpp
repacking on, memory mapping off, `mlock` on".
[Section 29.4](../29-device-performance.md#294-memory-ledger-and-weight-mapping).

**Problem.** In `b12110` the model parameters carry neither `use_mmap` nor
`use_mlock`. Both are replaced by one enum,
`llama_load_mode` with values `AUTO`, `NONE`, `MMAP`, `MLOCK`, `MMAP_MLOCK`
and `DIRECT_IO`, and repacking is `use_extra_bufts` **[verified, the pinned
header]**. A typed `RuntimeSettings` built from this envelope cannot be
mapped onto the pinned API, and the default is `AUTO`, which the envelope
should not leave unpinned.

**Resolution [recommendation].** Replace the three fields with
`load_mode: mmap` and `use_extra_bufts: false`, note that `AUTO` is not
acceptable because it is not a fixed shape, and reword PERF-08 accordingly.

### R4. The Mac rows called "CPU backend" were measured with Metal active

**Where.** [Section 30.4](../30-inference-placement.md#304-macos-profile-macos-decision),
envelope row: "CPU backend ... **[measured configuration, M-2026-11-11]**",
and "Metal only after it is measured on the Mac".
[Section 30.2](../30-inference-placement.md#302-shared-design) backend table,
"llama.cpp CPU ... Default" for macOS.

**Problem.** The prebuilt XCFramework assigns part of the graph to Metal even
at `n_gpu_layers` 0: it logs a 30.1 MiB `MTL0` compute buffer and is 1.5 times
faster than the same release built without Metal **[measured]**. M-2026-11-11
used that framework, so its Mac latency and footprint rows are not
CPU-only rows, and "Metal only after it is measured" describes a state the
measurement had already left.

**Resolution [recommendation].** Say which build each measured row used, and
treat the Mac Metal question as partly answered: 1.5 times the speed for 74 to
76 MB of footprint, affordable under the 730 MB Mac cap and not under the
130 MB iOS cap.

## Low

### R5. The iOS cap's margin is spent before the model loads

**Where.** [Section 29.3](../29-device-performance.md#293-budgets-and-hard-caps):
the 130 MB cap is 70 percent of the measured limit, and "the 30% margin is
needed because sampled peaks missed up to about 30 MB of transient growth and
the admitted devices below the floor are not measured".

**Problem.** With the recommended configuration the measured iPad peak is
118.3 MB against the 130 MB cap, an 11.7 MB margin inside a cap that is
itself a margin. The recurrent state for two sequences is 38.5 MiB of that,
fixed by the model's architecture, and the vocabulary is 14.7 MB. The headroom
for an untested admitted device is therefore about 9 percent of the cap, not
30 percent of the limit.

**Resolution [recommendation].** State the measured peak and its margin
against the cap in section 29.3 next to the cap's own derivation, so the two
margins are not read as one.

### R6. Nothing in the lab procedure covers device lock state

**Where.** [Section 29.5](../29-device-performance.md#295-device-coverage),
"**[assumption, owner report, 2026-11-18]** These three physical devices will
be available for R1 verification", and task 017a's device-lab qualification.

**Problem.** A locked device refuses every launch: "Unable to launch ...
because the device was not, or could not be, unlocked" **[verified]**. That is
why this spike has no floor-iPhone row. The `device-perf` skill draft does
list the devices as "tethered over USB, unlocked, in Developer Mode", so the
requirement is known; it is the readiness task that does not check it.
[Task 017a](../r1-delivery/tasks/017a-device-lab-readiness.md) qualifies
connection, OS, signing and worker readiness, and neither it nor section 29.5
mentions screen state.

**Resolution [recommendation].** Add lock state to task 017a's checks and to
the protocol's preparation step, with whatever keeps the lab devices awake.

## What this review does not say

Nothing here changes a requirement in section 2.0, and nothing here is a
quality judgment of any model: by the owner's decision no model is evaluated
([ADR-0029](../adr/0029-llm-named-clusters-no-evaluation.md)). The divergence
in M2 is a difference between two models' answers, not a statement that either
is better. The latency figures in M3 are feasibility measurements from a
harness in an app process and cannot set a budget value under BUDGET-03.
