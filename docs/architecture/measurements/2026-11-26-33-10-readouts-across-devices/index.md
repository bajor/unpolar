# M-2026-11-26 experiment 33.10: the same readouts across devices

**Experiment:** [33.10](../../33-r1-experiments.md#3310-the-same-readouts-across-os-builds).
Does the OS build change the probabilities of a prepared artifact?

**Result: partial, and superseded on 2026-11-27.** The third device was
measured the next day and changes the reading of this record: see
[M-2026-11-27 the floor iPhone](../2026-11-27-floor-iphone/index.md)
section 2. What follows is the two-device run.

**Result as recorded on 2026-11-26: partial, and it does not support
dropping the OS build from the stamp.** Two of the three floor devices ran. Their readouts differ by up to
**9.675e-03**, which is inside MODEL-05's 0.01 but uses 97 per cent of it, and
the two devices differ in chip as well as OS build, so neither cause is
isolated. A third finding is new: `n_ubatch` alone moves a readout by
1.781e-03, so the micro-batch belongs to the numerical identity.

Captured 2026-11-26 UTC. Inputs and tools:
[M-2026-11-26 harness](../2026-11-26-section-33-harness/index.md).

## 1. What ran

| Device | OS build | Chip | Ran |
|---|---|---|---|
| MacBook Air M4 | macOS 26.5.2 (`25F84`) | M4 | yes |
| iPad Air 11-inch M3 | iPadOS 26.6.2 | M3 | yes |
| iPhone Air | iOS 27.2.1 | A19-class | not in this run, locked; **run on 2026-11-27**, see [M-2026-11-27](../2026-11-27-floor-iphone/index.md) |

The same `pico-t` artifact, the same ten Polish fixture filters and the same
engine build ran on both machines, Metal excluded, Accelerate on, `n_ctx`
1,024, `n_ubatch` 64, state reuse by sequence copy. Probabilities are the
calibrated readouts `probe.c` prints to nine decimals; each is keyed by item,
filter, repeat and code index by
[`compare_probabilities.py`](../2026-11-26-section-33-harness/source/compare_probabilities.py),
which avoids the keying defect the archived `compare_models.py` has.

## 2. Largest difference per pair

**[measured]**

| Comparison | State | Largest difference | Against MODEL-05's 0.01 |
|---|---|---:|---|
| Mac against iPad | s64 | **9.675e-03** | within, 97 per cent of the bound |
| Mac against iPad | s128 | 6.182e-03 | within |
| Mac against iPad | s256 | 6.530e-03 | within |
| Mac against iPad | s512 | 4.707e-03 | within |
| iPad against itself, fresh processes | s256 | **0.000e+00** | identical |
| iPad headless against the same case in a window | s256 | 0.000e+00 | identical |
| iPad `n_ubatch` 64 against 128 | s256 | 1.781e-03 | within |

Across the 38 probabilities of the s256 item, the Mac to iPad differences have
a median of 3.70e-04 and a 95th percentile of 3.80e-03; nine exceed 1e-03 and
one exceeds 5e-03.

## 3. What this changes

1. **The stamp cannot drop the OS build on this evidence** (superseded on
   2026-11-27 by item 2)**.** 33.10's pass rule
   is met in the sense that every difference is within 0.01, but the rule's
   reading, that equal readouts support dropping the OS build, is not: the
   readouts are not equal, and 9.675e-03 leaves 3.25e-04 of headroom. One
   shorter state, one more aggressive quantization or one compiler change
   could cross the bound.
2. **The two causes were confounded, and are no longer.** macOS 26.5.2 on M4
   against iPadOS 26.6.2 on M3 differs in OS build, chip generation and
   kernel page size at once. The floor iPhone, measured on 2026-11-27, splits
   them: iOS 27.2.1 on A19 against iPadOS 26.6.2 on M3 differs in OS build
   **and** chip, and the two are **bit-identical** across three states. So
   neither the OS build nor the chip moves a readout; the Mac does, by the
   same amounts it differs from the iPad. See
   [M-2026-11-27 the floor iPhone](../2026-11-27-floor-iphone/index.md)
   section 2. That pair still varies two factors at once, so the clean run
   this record named, **the same OS build on two chips, or one device across
   an OS update**, is still the one that would prove it rather than infer
   it.
3. **A device is deterministic.** Three fresh processes on the iPad produced
   bit-identical readouts, and so did the same case run inside a window. A
   difference between runs on one device would therefore be a real defect, not
   noise, which makes PERF and DEC gates cheap to assert.
4. **`n_ubatch` joins the preparation identity.** Changing only the
   micro-batch moved a readout by 1.781e-03 on one device. The profile must
   pin `n_ubatch`, or the stamp must record it, or a device that silently
   chooses a different micro-batch will answer differently
   **[design choice for the owner]**.

**No value here is written into any budget or contract.**

## Evidence

[`evidence/mac-vs-ipad-probabilities.json`](evidence/mac-vs-ipad-probabilities.json) holds all 40 readout pairs with their differences.
