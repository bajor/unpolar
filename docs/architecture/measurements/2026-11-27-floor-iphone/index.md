# M-2026-11-27: the floor iPhone, unlocked

**What:** the rows four experiments of
[section 33](../../33-r1-experiments.md) could not take on 2026-11-26,
because the floor iPhone was locked for the whole of that run. The device was
unlocked on 2026-11-27 and every blocked row was taken: 33.3, 33.5's
candidate D, 33.10's third device, and 33.18 on the device its budget names.

**The headline: the iPhone fits, and it is the slowest of the three.** Three
fresh processes peak at **118.88 to 118.93 MB** against the 130 MB cap, so
iOS inference in R1 no longer rests on an unmeasured device. Two results are
new rather than confirming: the **iPad and the iPhone produce bit-identical
readouts** across three states, which separates the two causes 33.10 could
not tell apart; and 33.18 **fails its budget on the device the budget names**,
which was an extrapolation until now.

Captured 2026-11-27 UTC on iPhone Air (`iPhone18,4`), iOS 27.2.1 build
`24B156`, wired, developer mode enabled. Inputs and tools:
[M-2026-11-26 harness](../2026-11-26-section-33-harness/index.md).

## 1. 33.3: `pico-t` on the floor iPhone

**Result: pass.** **[measured]** Kernel `ledger_phys_footprint_peak`,
protocol 29.8, a fresh process per case.

| Case | Peak | Item time |
|---|---:|---:|
| Vocabulary only | 16.88 MB | |
| s256, 1 filter | 118.69 MB | 1,339 ms |
| s256, 5 filters | 118.82 MB | 2,241 ms |
| s256, 10 filters | 118.98 MB | 3,656 ms |
| s256, 15 filters | 119.00 MB | 5,006 ms |
| s64, 10 filters | 118.57 MB | 3,103 ms |
| s128, 10 filters | 118.74 MB | 3,393 ms |
| s512, 10 filters | 119.16 MB | 4,965 ms |

**Three consecutive fresh processes**, the headline shape of s256 with ten
filters: **118.90, 118.93, 118.88 MB**, which is what protocol 29.8 asks for,
and **4,170, 4,175 and 4,400 ms** per item. Those are the numbers to quote:
the 3,656 ms in the table above is the same shape measured during the warm
sweep, when the model's pages were already resident, and it is 14 per cent
faster than the slowest fresh process.

The cap leaves 11.1 MB in that shape. **The smallest margin measured at
`n_ubatch` 64 is 10.84 MB**, at s512 with ten filters (119.16 MB).

**[measured] `n_ubatch` 128 costs 8.7 MB and buys 13 per cent.**

| Case | Peak | Item time |
|---|---:|---:|
| s256, 1 filter, `n_ubatch` 128 | 127.31 MB | 1,267 ms |
| s256, 10 filters, `n_ubatch` 128 | **127.67 MB** | 3,173 ms |
| s256, 15 filters, `n_ubatch` 128 | **127.68 MB** | 4,203 ms |

At `n_ubatch` 128 the floor iPhone sits **2.32 MB** under the cap. That is
the tightest margin any device in this programme has shown, and it is the
number that should govern whether the profile may raise the micro-batch.

**[verified] Conformance, rule 6 of 33.1.** 14 of 14 cases readable: every
fixture row loaded, a decision per filter, 117 `tokenizer-check` rows with no
mismatch and 425 option codes all single-token and agreeing with the
reference (TOK-01). The app process reported **3,412 to 3,538 MB** of
`limit_bytes_remaining`, well below the iPad's 5,240 to 5,367 MB, as a phone
should. Nothing in this record approaches an app-process limit; the
handler's much lower one is 33.4, which did not run.

### Against the other two devices

**[measured]** Same artifact, same fixtures, same build flags.

| Device | Three-process peak | Three-process item time | Warm sweep, 10 filters | Warm sweep, 15 filters |
|---|---:|---:|---:|---:|
| MacBook Air M4 | 119.52 to 119.54 MB | 2,572 to 2,578 ms | 2,587 ms | 3,361 ms |
| iPad Air M3 | 118.69 to 118.72 MB | 3,274 to 3,385 ms | 2,956 ms | 3,872 ms |
| **iPhone Air** | **118.88 to 118.93 MB** | **4,170 to 4,400 ms** | **3,656 ms** | **5,006 ms** |

The three devices agree on footprint within 0.9 MB, and the iPhone is the
slowest of the three: on the fresh processes that protocol 29.8 requires it
takes **1.26 to 1.30 times** the iPad and about 1.65 times the Mac. It is the
floor device for latency as well as for memory, so a budget met on the iPad
is not met here.

Note that a fresh process is slower than a warm one on both iOS devices, by
about 14 per cent on the iPhone and 12 per cent on the iPad, while the Mac
barely moves. A budget written against warm numbers would be missed on the
first item after a handler starts.

## 2. 33.10: the third device, and the confound resolved

**[measured]** Largest absolute difference per pair, from
[`evidence/iphone-probabilities.json`](evidence/iphone-probabilities.json).

| Comparison | State | Largest difference |
|---|---|---:|
| **iPad against iPhone** | s64 | **0.000e+00** |
| **iPad against iPhone** | s256 | **0.000e+00** |
| **iPad against iPhone** | s512 | **0.000e+00** |
| Mac against iPhone | s64 | 9.675e-03 |
| Mac against iPhone | s256 | 6.530e-03 |
| iPhone against itself, all three fresh processes pairwise | s256 | 0.000e+00 |
| iPhone, `n_ubatch` 64 against 128 | s256 | 1.781e-03 |

**[verified] The bit-identity is not an artifact of comparing a file with
itself.** The two files carry different `run` and `case` fields, different
pids (3504 and 2754) and different checksums, and the first readout of
`f01-my-oni` prints `0.611564684` in both to all nine decimals.

**[design choice, inferred from two pairs] The OS build and the chip are
each ruled out, unless two effects cancel exactly.** The 2026-11-26
record said the two causes were confounded, because macOS 26.5.2 on M4
against iPadOS 26.6.2 on M3 differs in OS build, chip generation and kernel
page size at once. The iPhone separates them: **iPadOS 26.6.2 on M3 and
iOS 27.2.1 on A19 differ in OS build and in chip generation, and their
readouts are bit-identical across 114 probabilities in three states.**

That is still a two-factor change returning a null, as the Mac against iPad
pair was. It licenses "neither alone matters" only if an OS-build effect and
a chip effect cannot cancel, and nothing here rules that out; cancellation to
**exactly** zero across 114 probabilities is implausible but untested. The
clean experiment 33.10 names is still the one to run: the same OS build on
two chips, or one device across an OS update. The chip is ruled out between
M3 and A19, not between those and the Mac's M4, which is the device that
does differ.

What differs is the Mac, by exactly the amounts it differed from the iPad:
9.675e-03 at s64 and 6.530e-03 at s256, the same values to four digits. Both
platforms were built with the same flags, `GGML_METAL=OFF`, `GGML_BLAS=ON`
and `GGML_BLAS_VENDOR=Apple`, so the remaining difference is between the
macOS and iOS implementations of Accelerate **[assumption]**: nothing here
tested that directly, for example by rebuilding without BLAS.

**What this changes.** 33.10 asks whether the OS build changes the
probabilities of a prepared artifact. On this evidence it does not, and the
preparation stamp can drop the OS build **within a platform**. It cannot drop
the platform: a readout prepared on macOS and checked on iOS differs by up to
97 per cent of MODEL-05's bound. `n_ubatch` still belongs in the stamp, and
the iPhone reproduces the iPad's 1.781e-03 exactly.

## 3. 33.5 candidate D on the device 33.5 names

**[measured]** The prebuilt mapped vocabulary of
[M-2026-11-27](../2026-11-27-33-5-mapped-vocabulary/index.md), now on the
floor iPhone.

| Run | One item decoded | Parity sample read | Vocabulary mapped and used | The mapping's cost | Under the cap |
|---|---:|---:|---:|---:|---:|
| Run 1, `n_ubatch` 64 | 112.84 MB | 112.95 MB | 113.26 MB | 0.31 MB | 16.74 MB |
| Run 2, `n_ubatch` 64 | 112.87 MB | 112.97 MB | 113.28 MB | 0.31 MB | 16.72 MB |
| Run 3, `n_ubatch` 64 | 112.82 MB | 112.95 MB | 113.25 MB | 0.29 MB | 16.75 MB |
| 15 filters, `n_ubatch` 128 | 121.31 MB | 121.46 MB | 121.75 MB | 0.29 MB | 8.25 MB |

The cost is measured from the parity read, not from the decode: reading the
parity sample is the harness's own cost and is deliberately paid before the
measurement starts.

**[verified]** 2,000 of 2,000 sampled tokens returned pico's own id, 0 of 50
absent strings were found, and 0 entries were malformed, on all four runs.

**This still is not a pass of 33.5 as written.** The device is now the one
33.5 names, but the process is not: these run in an app process, and 33.5's
method says the 33.4 handler, which remains blocked on the Safari switch. The
margin to carry into handler sizing is the projection in
[the candidate D record](../2026-11-27-33-5-mapped-vocabulary/index.md),
about **2.0 MB** on this device at `n_ubatch` 128: 127.68 MB measured for the
engine with every filter decoded, plus 0.29 MB for the vocabulary
**[assumption]**.

## 4. 33.18 redaction on the device its budget names

**Result: fail on time, pass on recall, now without extrapolation.**
**[measured]** 200 repeats per item, one reused `NSDataDetector`, the
fail-closed rescan of section 31.2.

| Item, 2,000 characters | p50 | p95 | First call |
|---|---:|---:|---:|
| `pl-phones` | 8.19 ms | 9.13 ms | 22.75 ms |
| `pl-addresses` | 1.87 ms | 2.02 ms | 1.99 ms |
| `pl-addresses-diacritics` | 1.91 ms | 2.09 ms | 5.02 ms |
| `pl-mixed` | 2.11 ms | 2.30 ms | 2.21 ms |
| `en-mixed` | 2.71 ms | 2.90 ms | 3.09 ms |
| `pl-plain`, nothing planted | 1.94 ms | 2.09 ms | 2.05 ms |
| `pl-dense` | 6.24 ms | 7.29 ms | 6.53 ms |

Overall p50 2.12 ms, p95 **8.24 ms**, worst single call 22.75 ms, against a
**1 ms** budget. An item with no personal data at all still costs 1.94 ms,
because the rescan runs regardless.

**[verified] Recall is complete: 47 of 47 planted values replaced**, matching
the iPad and the Mac exactly, and the fail-closed rescan found no remainder.
The detector costs 573,464 bytes, inside the 1 MB `redactor` ledger entry,
and the process peaked at 9.01 MB.

The iPhone is **faster** than the iPad here, whose p95 reached 10.39 ms, and
still 8 times over budget. The budget cannot be met by choosing a device.

## 5. What this changes

1. **The last unmeasured floor device is measured.** The risk that
   [section 18](../../18-risks-and-unknowns.md) carried, that iOS inference
   in R1 rested on a device nobody had run, is closed for the engine.
2. **`n_ubatch` 128 is the decision to watch, not the model.** 127.68 MB
   leaves 2.32 MB on the floor iPhone. A UI window cost 9.8 MB **on the
   iPad** (33.3 section 3) and no windowed case was run on the iPhone, so
   **[assumption]** this configuration cannot carry one.
3. **The preparation stamp can drop the OS build within a platform**, and
   must keep the platform and `n_ubatch`.
4. **The redaction budget is not reachable.** It now fails on all three floor
   devices, including the one it names.
5. **Still not measured:** the handler process (33.4, Safari switch), the
   arrival rate (33.6, needs the owner's own sessions), and energy (33.8):
   the iPhone is now **wired**, so it charges from this Mac and Power
   Profiler reads 0, exactly the reason 29.7 gives. Energy needs it on
   Wi-Fi and unplugged.

**No value here is written into `perf/budgets.yaml` or any profile.**

## Evidence

[`evidence/iphone-cases.json`](evidence/iphone-cases.json) holds one row per
engine case with rows loaded, decisions, step footprints, item times, the
check counts and the headroom.
[`evidence/iphone-probabilities.json`](evidence/iphone-probabilities.json)
holds every readout comparison.
[`evidence/redaction-iphone.json`](evidence/redaction-iphone.json) and the
four `iphone-candidate-d-*.jsonl` files hold the other two experiments.
