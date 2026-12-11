# M-2026-11-26 experiment 33.5: the capture tokenizer beside the engine

**Experiment:** [33.5](../../33-r1-experiments.md#335-the-capture-tokenizer-beside-the-engine-retired-by-adr-0064).
Can the handler cut captures to the storage window with the full pico
tokenizer while `pico-t` is loaded, inside 130 MB?

**Result: fail for all three candidates measured here, and superseded in
part.** A fourth candidate, the same vocabulary prebuilt and mapped, was
measured on 2026-11-27 and **passes** at 0.16 MB (that first build's parity
pass differed; the rebuild with exact parity costs 0.28 to 0.33 MB):
[M-2026-11-27](../2026-11-27-33-5-mapped-vocabulary/index.md). What follows
stands as the record of why the three run-time candidates fail. With `pico-t` loaded and one
item decoded, adding pico's 248,320-token vocabulary costs 68.1 MB on the iPad
and 68.2 MB on the Mac, taking the process to **180.9 MB**, 50.9 MB over the
cap. Building the same vocabulary in the app from `tokenizer.json` is worse at
its peak: 230.5 MB with Foundation containers and 248.2 MB while a compact
form is built, because the JSON parse itself costs about 62 MB.

The candidate that fails is only the **memory**: token ids matched the Hugging
Face reference exactly in every check.

Captured 2026-11-26 UTC on the floor Mac and the floor iPad, in an app
process. Inputs and tools:
[M-2026-11-26 harness](../2026-11-26-section-33-harness/index.md).

## 1. Method as run

One process per candidate, measured with
[`tokbeside.m`](../2026-11-26-section-33-harness/source/tokbeside.m):

1. load `pico-t`, create its context at `n_ctx` 1,024 and `n_ubatch` 64, and
   decode one 482-token prompt, which is the state and one filter of the
   s256 fixture, so the compute buffers exist;
2. then load the candidate capture tokenizer and keep it resident;
3. record the kernel footprint and peak at every step.

The handler itself did not run, because the Safari extension cannot be enabled
without a person (see
[the not-run record](../2026-11-26-section-33-not-run/index.md)). An app
process is the **lower bound**: the handler adds its own baseline, so a
candidate that fails here fails there.

## 2. Candidate A: llama.cpp vocabulary-only load

The known baseline of 33.5. **[measured]**

| Step | Mac peak | iPad peak |
|---|---:|---:|
| `pico-t` loaded | 17.65 MB | 17.32 MB |
| Context created | 75.76 MB | 75.38 MB |
| One item decoded (482 tokens) | 113.26 MB | 112.77 MB |
| pico vocabulary loaded beside it | **181.57 MB** | **180.88 MB** |

The vocabulary's own cost is 68,223,048 bytes on the Mac and 68,091,952 to
68,190,256 bytes on the iPad, which agrees with the 72 MB that
[section 30.1](../../30-inference-placement.md) records for the same
vocabulary loaded alone.

**[verified] Correctness is not the problem.** Tokenizing the ten Polish
fixture prompts with this vocabulary reproduced the Hugging Face reference ids
exactly, 10 of 10, on both machines.

## 3. Candidates B and C: a tokenizer built in the app

Both read pico's published `tokenizer.json` (19,989,493 bytes) with the engine
already loaded and one item decoded. **[measured]**

| Step | Mac | iPad |
|---|---:|---:|
| Engine loaded, one item decoded | 113.35 MB | 112.64 MB |
| `tokenizer.json` read into memory | 133.22 MB | about 133 MB |
| Parsed with `NSJSONSerialization` | 175.49 MB | 174.65 MB |
| B: Foundation maps kept, parse released | **231.34 MB** | **230.46 MB** |
| C: compact UTF-8 blob and merge table built | **248.24 MB** | 247.24 MB |

Candidate C's finished structures are small: 3,111,730 bytes of token text,
3,353,259 bytes of merge text and about 2.0 MB of offsets and ids, so about
8.5 MB in all. The peak is paid by the parse, not by the result.

## 4. What this changes

1. **The capture window cannot count pico tokens with a tokenizer loaded at
   run time from the published artifacts.** Candidate A is 50.9 MB over the
   cap and candidates B and C are worse at their peak, so the branch
   [33.5](../../33-r1-experiments.md#335-the-capture-tokenizer-beside-the-engine-retired-by-adr-0064)
   describes is now the live one, and the owner chooses.
2. **A fourth option exists that 33.5 did not list, and it was measured the
   next day and passes.** Because the finished compact form is about 8.5 MB,
   a prebuilt binary vocabulary shipped in the app and mapped, rather than a
   JSON file parsed on the device, should fit. It does, with far more room
   than expected: 0.15 to 0.16 MB of footprint, because a clean mapping is
   not charged to the process. See
   [M-2026-11-27 candidate D](../2026-11-27-33-5-mapped-vocabulary/index.md)
   **[measured]**.
3. The ledger entry in [section 29.4](../../29-device-performance.md) that
   leaves about 7 MB for capture tokenization is confirmed as the binding
   constraint. The 68 MB candidate was never compatible with it.
4. Counting the window in `pico-t` tokens instead needs no extra tokenizer at
   all, because the engine's own vocabulary is already resident, but it ties
   the stored window to the iOS model, which is what
   [section 9](../../09-data-architecture.md#capture-window) forbids today.
   Candidate D removes the need for that trade: it counts pico tokens for
   0.16 MB.

**No value here is written into `perf/budgets.yaml` or the capture profile.**

## Evidence

[`evidence/`](evidence/) holds the raw event stream of each candidate on each machine.
