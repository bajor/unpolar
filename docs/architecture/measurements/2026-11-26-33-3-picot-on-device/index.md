# M-2026-11-26 experiment 33.3: `pico-t` on the floor devices

**Experiment:** [33.3](../../33-r1-experiments.md#333-pico-t-on-the-floor-iphone).
Does `pico-t` stay under the 130 MB iOS cap on the floor iPhone, and what does
one item cost there?

**Result: the iPhone row is blocked, the iPad row passes.** The floor iPhone
was locked for the whole run and refused the developer disk image, so it has
still never been measured. The floor iPad reproduced
[M-2026-11-24](../2026-11-24-decision-runtime-spike/index.md) within 0.4 MB
from a rebuilt toolchain, and three consecutive fresh processes of the chosen
shape peaked at 118.7 MB against the 130 MB cap.

Captured 2026-11-26 UTC. Inputs, tools, digests and the app's modes:
[M-2026-11-26 harness](../2026-11-26-section-33-harness/index.md).

## 1. The iPhone

**[verified]** `devicectl` reached the iPhone Air over the local network and
could read its properties, but every install failed at
`kAMDMobileImageMounterDeviceLocked: The device is locked.` Nothing was
installed, so no row exists. This repeats the M-2026-11-24 outcome for the
same reason, and the same consequence follows: iOS inference in R1 still
rests on an unmeasured device.

What the device needs before the rows can be taken, in order: unlock it, set
Settings > Display & Brightness > Auto-Lock to Never while the run lasts, and
leave it on the network or cabled. The run itself is then one command,
`source/run-device-cases.sh 00008150-001C744E1442401C iphone`, which installs
the signed app, pushes the model and fixtures and takes every row below in
about twelve minutes without further attention.

## 2. The iPad, app process, no window

`pico-t`, Metal excluded at build, Accelerate BLAS on, `n_ctx` 1,024,
`n_batch` 512, `n_seq_max` 2, `n_outputs_max` 2, four threads, state reuse by
sequence copy, one fresh process per case. Every case loaded all its fixture
rows and produced one decision per filter (rule 6 of section 33.1).
**[measured]**

| Step | Kernel peak |
|---|---:|
| Tokenizer only (`--vocab-only`) | 16.84 MB |
| Model loaded | 17.19 to 17.24 MB |
| Context created | 75.25 to 75.40 MB |
| First decode | 118.36 to 118.65 MB |

| Case (state in pico tokens, filters, `n_ubatch`) | Peak | Item |
|---|---:|---:|
| s64, 10, 64 | 118.39 MB | 2,412 ms |
| s128, 10, 64 | 118.59 MB | 2,727 ms |
| s256, 10, 64 | 118.69 MB | 2,956 ms |
| s512, 10, 64 | 118.98 MB | 3,948 ms |
| s256, 1, 64 | 118.57 MB | 1,151 ms |
| s256, 5, 64 | 118.62 MB | 1,935 ms |
| s256, 15, 64 | 118.70 MB | 3,872 ms |
| s256, 1, 128 | 125.47 MB | 1,041 ms |
| s256, 10, 128 | 125.85 MB | 2,637 ms |
| s256, 15, 128 | 125.83 MB | 3,501 ms |

Three consecutive fresh processes, s256, ten filters, `n_ubatch` 64:
**118.72, 118.69 and 118.69 MB**, items 3,274, 3,309 and 3,385 ms, every
readout finite. M-2026-11-24 measured 118.28, 118.44 and 118.31 MB for the
same shape, so the rebuild lands 0.3 to 0.4 MB higher and within its spread.

**Pass for the iPad:** at most 130 MB in three consecutive fresh processes, at
`n_ubatch` 64 and at 128. The margin at 64 is 11.3 MB and at 128 it is 4.2 MB.

## 3. What a window costs the measurement

**[measured]** The same case inside a `UIApplication` with one window peaked
at **128.50 MB**, 9.8 MB above the headless run, with the model-load step at
22.55 MB instead of 17.20 MB. A Safari extension handler has no window, so the
figure does not enter the ledger, but it shows how little room the 130 MB cap
leaves: a UI, or any comparable baseline, consumes most of the margin.

## 4. Latency

**[measured]** On the iPad the cost is a state prefill plus a flat per-filter
cost. From the `n_ubatch` 64 rows at s256: 1,151 ms for one filter and 3,872 ms
for fifteen, which is about 195 ms per added filter. Larger micro-batches buy
speed for memory: ten filters cost 2,637 ms at `n_ubatch` 128 against 2,956 ms
at 64, for 7.2 MB more.

Latency has no pass rule until the owner sets the per-item target
(33.3). Against [section 30.5](../../30-inference-placement.md#305-filters-at-inference)
item 10, which computes about 1.1 s for ten filters on the iPad, the measured
2.6 to 3.4 s is 2.4 to 3.1 times the estimate, consistent with M-2026-11-24.

## 5. Conformance checked on the device

**The iPhone rows were taken on 2026-11-27**, after the device was unlocked:
three fresh processes at 118.88 to 118.93 MB, 14 of 14 cases readable, and
the slowest latency of the three devices. See
[M-2026-11-27 the floor iPhone](../2026-11-27-floor-iphone/index.md). What
follows is the 2026-11-26 run, in which the iPhone was locked throughout.

**[verified]** With `--checks`, llama.cpp's token ids equalled the Hugging
Face reference ids in **117 of 117** `tokenizer-check` rows per device, with
`first_difference` -1 in every row, and all **425** option codes per device
were a single token at the answer position agreeing with the reference
(TOK-01). Those counts are now in every row of the evidence files, as
`tokenizer_check` and `code_check`.

**A correction.** Until 2026-11-27 both fields were null in every committed
row, because [`case_summary.py`](../2026-11-26-section-33-harness/source/case_summary.py)
read two keys the probe never emits and kept only the last check row of each
kind. The claim above was true, and the raw runs prove it, but the published
evidence could not show it and the tool could not have failed a bad run. The
tool was fixed, the summaries were regenerated from the same raw runs, and
every footprint in this record is unchanged. The tool now also exits non-zero
and names the case when a rule 6 check fails.

The app process reported **5,240 to 5,367 MB** of `limit_bytes_remaining` on
the iPad, so nothing in this record approaches an app-process limit; macOS
reported no limit to the process at all. The handler's much lower limit is
[33.4](../2026-11-26-section-33-not-run/index.md), which did not run.

## 6. What this changes

1. The iPad shape of ADR-0034 holds on a rebuilt toolchain, and the artifact
   that produced it is reproducible from published inputs, so the R1 iPad
   profile does not depend on the spike volume.
2. **The iPhone remains the open risk of
   [section 18](../../18-risks-and-unknowns.md).** Everything needed to close
   it is built and signed; it needs the device unlocked.
3. The 9.8 MB window cost is a warning for the ledger: the handler's own
   baseline, measured by 33.4, must be small or the cap is at risk even though
   the engine itself fits.

## Evidence

[`evidence/`](evidence/) holds the distilled case tables, `ipad-cases.json` and `mac-cases.json`, one row per case with rows loaded, decisions, step footprints, item times, the tokenizer and option-code check counts, and the smallest and largest `limit_bytes_remaining` seen during the run. The full JSONL stays outside version control.
