# M-2026-11-27 experiment 33.5, candidate D: a prebuilt mapped vocabulary

**Experiment:** [33.5](../../33-r1-experiments.md#335-the-capture-tokenizer-beside-the-engine-retired-by-adr-0064).
Can the handler cut captures to the storage window with the full pico
vocabulary while `pico-t` is loaded, inside 130 MB?

**Result: the memory objection to a run-time pico tokenizer is answered, in
an app process on the iPad and the Mac.** pico's 248,044-entry vocabulary,
built once offline and used straight from a read-only mapping, costs
**0.28 to 0.29 MB** of process footprint on the floor iPad and 0.33 MB on the
floor Mac, against the 68.1 MB the same vocabulary costs when llama.cpp loads
it. Every one of 2,000 sampled tokens returned pico's own id, and none of 50
absent strings was found.

**This is not yet a pass of 33.5 as written.** 33.5 names the **floor iPhone**
and the **33.4 handler process**. The iPhone was unlocked later the same day
and the candidate was measured there too, at 0.29 to 0.31 MB with the same
exact parity
([M-2026-11-27 the floor iPhone](../2026-11-27-floor-iphone/index.md)
section 3), so the device is no longer the gap. The **process** still is:
every run here is an app process, and 33.5's method says the 33.4 handler,
which needs a Safari switch only a person can flip
([the not-run record](../2026-11-26-section-33-not-run/index.md)). A *fail*
measured in a lighter process generalizes upward, which is why the three
candidates of 2026-11-26 are conclusive; a *pass* does not. What is settled
is that the 68.1 MB cost is avoidable, not that the handler fits.

Captured 2026-11-27 UTC. Inputs and tools:
[M-2026-11-26 harness](../2026-11-26-section-33-harness/index.md), plus the
two files in [`source/`](source/).

## 1. Method as run

One process per run, the same shape as candidates A, B and C so the numbers
compare directly:

1. load `pico-t`, create its context at `n_ctx` 1,024, and decode one
   482-token prompt, which is the state and one filter of the s256 fixture,
   so the compute buffers exist;
2. read the parity sample, **before** the measurement, so its cost is not
   counted against the mapping;
3. `mmap` the prebuilt vocabulary `PROT_READ`, `MAP_FILE | MAP_PRIVATE`, and
   reject it unless the magic matches and every section lies inside the file;
4. look up all 2,000 sampled tokens by text, with binary search over the
   byte-sorted blob, and compare each id with pico's own;
5. look up 50 strings that are **not** in the vocabulary, which must not be
   found;
6. read one merge rank in every 17 across the whole merge table;
7. record the kernel ledger peak at every step.

The file is built by
[`build_mapped_vocab.py`](source/build_mapped_vocab.py) from pico's published
`tokenizer.json`: a byte-sorted token blob with an offset and id per token,
and a byte-sorted merge blob with an offset and rank per pair, each of the
four sections located by the header and 8-byte aligned. Sorting by bytes is
what lets a reader binary search without building an index, which is the
whole point of the candidate.

## 2. What it costs

**[measured]** Kernel `ledger_phys_footprint_peak`, protocol 29.8.

| Step | iPad run 1 | iPad run 2 | iPad run 3 | Mac |
|---|---:|---:|---:|---:|
| `pico-t` loaded | 17.38 MB | 17.24 MB | 17.20 MB | 17.56 MB |
| Context created | 75.43 MB | 75.35 MB | 75.30 MB | 75.76 MB |
| One item decoded (482 tokens) | 112.79 MB | 112.76 MB | 112.67 MB | 113.20 MB |
| Parity sample read | 112.87 MB | 112.82 MB | 112.74 MB | 113.33 MB |
| **Vocabulary mapped and used** | **113.17 MB** | **113.10 MB** | **113.03 MB** | **113.66 MB** |
| The mapping's own cost | 0.29 MB | 0.28 MB | 0.29 MB | 0.33 MB |

Three consecutive fresh processes completed on the iPad, which is what
protocol 29.8 asks for.

### At a heavier engine context

**[measured]** A fourth iPad run read the 15-filter fixture at `n_ubatch`
128, the more expensive of the two contexts 33.3 measured: one item decoded
reached 121.18 MB, the vocabulary took it to **121.55 MB** at a cost of
0.29 MB, and parity was again 2,000 of 2,000.

### What the margin is, and is not

**[measured]** Every number above comes from a process that decodes **one**
item. The margin under the 130 MB cap in that shape is 16.8 to 17.0 MB at
`n_ubatch` 64 and 8.45 MB at 128.

**[assumption]** The comparable engine cases in
[33.3](../2026-11-26-33-3-picot-on-device/index.md), which decode **every**
filter, peak at 118.69 MB and 125.85 MB and leave 11.3 MB and 4.2 MB. Adding
this candidate's 0.29 MB to those projects about 119.0 MB and **126.1 MB**,
so roughly 11.0 MB and **3.9 MB** left. The 3.9 MB figure is the one to carry
into any handler sizing, not the 8.45 MB above, and 33.3 section 3 measures a
UI window alone at 9.8 MB, which would exhaust it. This is arithmetic on two
measurements, not a measured run.

### Against the other candidates

**[measured]** All four in the same app-process shape, on the floor iPad.

| Candidate | What it does | Peak | Against the 130 MB cap |
|---|---|---:|---|
| A, llama.cpp vocabulary-only load | Loads pico's GGUF vocabulary | 180.88 MB | 50.9 MB over |
| B, Foundation maps from `tokenizer.json` | Parses the JSON, keeps two dictionaries | 230.46 MB | 100.5 MB over |
| C, compact form built in the app | Parses the JSON, builds a blob and table | 247.24 MB | 117.2 MB over |
| **D, prebuilt and mapped** | **Parses nothing, allocates nothing** | **113.17 MB** | **16.8 MB under** |

## 3. Correctness, and that the check can fail

**[verified]** On all four runs: 2,000 of 2,000 sampled tokens found with the
right id, 0 malformed entries, and **0 of 50** absent strings found. The
sample is drawn evenly across the sorted vocabulary and includes its last
token, so no tail is skipped.

**[verified] The check fails when it should.** A check that cannot fail is
worth nothing, which review of the 2026-11-26 harness established the hard
way, so three negative runs are kept in
[`evidence/negative/`](evidence/negative/):

| Negative case | Result |
|---|---|
| `--parity` pointing at a file that does not exist | `parity-unreadable`, exit 1 |
| Five of the 2,000 ids corrupted in the parity file | `correct` falls to 1,995, `mapped-vocab-parity-failed`, exit 1 |
| The vocabulary file truncated to 500,000 bytes | `mapped-vocab-bad-sections`, exit 1 |

**[measured]** 14,564 merge ranks were read across the whole table. They sum
to 1,804,327,056, a mean of 123,889.5 against the 123,793 an even sample of
ranks 0 to 247,586 should give, a ratio of 1.0008. That is weak evidence that
the merge index was parsed rather than read as misaligned bytes: it would
catch a four-byte slip, because offsets average about 3.2 million rather than
124 thousand, but not a whole-entry eight-byte shift. **No merge rank is
compared against its pair**, so the merge half of the file has a plausibility
check and no reference check.

## 4. Why it is nearly free

**[measured]** A 10,430,128-byte file was mapped, 2,050 strings scattered
across it were looked up and 14,564 merge entries were read, and the
footprint moved by 0.29 MB.

**[assumption]** A tokenizer that walked the whole table, rather than the
2,000 of 248,044 tokens and 14,564 of 247,587 merges touched here, would
presumably stay inside the roughly 7 MB the ledger allows, but that was not
measured: this run touched under 1 per cent of the tokens and under 6 per
cent of the merges.

**[design note, not separately measured]** The explanation is that a clean
file-backed mapping is not charged to `phys_footprint`, so only the pages the
process dirties count. Nothing here inspected page state, with `vmmap` or
otherwise; the inference rests on the number above and on `pico-t`, which
costs 17.3 MB of footprint while its file is 549 MiB (575.6 MB), a ratio
[the harness record](../2026-11-26-section-33-harness/index.md) already
depends on. If the inference were wrong the measurement would still stand,
because the cap is set on footprint.

Two costs that are real and belong elsewhere:

1. **Disk.** The file is 10,430,128 bytes, which counts against the 600 MB
   artifact budget of [section 29](../../29-device-performance.md), not
   against the 130 MB handler cap.
2. **First use.** In the first build of 2026-11-27, whose parity pass
   differed, a cold file's 2,000 lookups took 14.5 ms against 1.5 ms once the
   pages were in the unified buffer cache **[measured]**. A capture path that
   tokenizes once after a cold start pays that once.

## 5. What this changes

1. **The capture window can be counted in pico tokens without paying 68 MB.**
   The branch
   [33.5](../../33-r1-experiments.md#335-the-capture-tokenizer-beside-the-engine-retired-by-adr-0064)
   describes, and the owner decision
   [section 18](../../18-risks-and-unknowns.md) records, were both framed by
   run-time tokenization costing 68 MB. Prebuilding removes that cost. What
   remains in question is the handler's own baseline, not the vocabulary.
2. **The objection to counting `pico-t` tokens need not be answered.**
   Counting the window in the engine's own vocabulary would tie the stored
   window to the iOS model, which
   [section 9](../../09-data-architecture.md#capture-window) forbids. With
   candidate D the window counts **pico** tokens, the published reference.
3. **The ledger entry holds with room.**
   [Section 29.4](../../29-device-performance.md) leaves about 7 MB for
   capture tokenization; this uses 0.29 MB of it in the shape measured.
4. **What is still unmeasured:** the floor iPhone, the handler process, a
   complete encoder's working memory, the 33 `added_tokens` the file omits,
   and any merge rank against its reference.

**No value here is written into `perf/budgets.yaml` or the capture profile.**

## 6. Reproduction

```text
python3 source/build_mapped_vocab.py \
  --tokenizer-json <pico tokenizer.json> \
  --out pico-vocab.bin --parity-out pico-vocab-parity.json
# pico-vocab.bin: 10,430,128 bytes,
#   sha256 8b07972916ef17b5771d9a43cf20e769c40da9777a38bb65e3a6e71dc5982b62
# built from pico's tokenizer.json, 19,989,493 bytes, sha256
#   b6d27c11283798debbfbcb1bd3bbdbcebac6c9b20d0be0c5b79231c97de97501

# the three headline runs
<probe> --mode tokbeside --case <name> --run <ipad|mac> \
  --engine-model pico-t-Q8_0.gguf --engine-fixtures f10-s256.tsv \
  --mapped-vocab pico-vocab.bin --parity pico-vocab-parity.json \
  --n-ctx 1024 --n-ubatch 64 --threads 4 --out <name>.jsonl

# the heavier context: 15 filters at n_ubatch 128
<probe> ... --engine-fixtures f15-s256.tsv --n-ubatch 128
```

## Evidence

[`evidence/`](evidence/) holds the event stream of the three iPad runs, the
`n_ubatch` 128 run and the Mac run, and
[`evidence/negative/`](evidence/negative/) the three runs that must fail.
[`source/`](source/) holds the builder and the measuring source.

[`source/tokbeside.m`](source/tokbeside.m) is
[the 2026-11-26 file](../2026-11-26-section-33-harness/source/tokbeside.m)
with candidate D added. It is kept here as its own copy because this is the
version that produced these numbers.
