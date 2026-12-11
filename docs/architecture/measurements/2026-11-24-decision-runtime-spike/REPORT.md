# M-2026-11-24: every case and its numbers

Companion to [index.md](index.md), which holds the rows the architecture uses.
MB = 1,000,000 bytes, MiB = 1,048,576 bytes. All numbers are **[measured]**
unless tagged. Footprint means the kernel `phys_footprint` of the measuring
process; peak means `ledger_phys_footprint_peak` read at the end of the case.

## 1. Method

One process runs one configuration and prints a JSONL event at every step,
each event carrying the footprint, the peak, the resident size and the
available memory. llama.cpp's own log lines are captured as events, so the
buffer sizes it reports are attributed to the step that allocated them.

Prompts are not rendered by the harness. `make_fixtures.py` calls the basal
engine's own `basal.prompt.render`, `basal.prompt.letter_ids` and
`basal.prompt.tokens_once` at the pinned revision and writes, per prompt, the
whole token ID sequence, the shared head and the per-question tail, the option
code IDs and the calibration temperature. The harness decodes those IDs,
reads the logits of the code IDs at the last position, applies
`p_cal = softmax(log(max(p, 1e-12)) / T)` and reports the probabilities. It
also tokenizes the prompt text with llama.cpp and compares the IDs with the
reference, which is the TOK-01 check.

Two kinds of run exist. A Mac run links either the pinned prebuilt
XCFramework or a local `b12110` build. A device run is the same C file
compiled for `arm64-apple-ios26.0`, placed in the app bundle of the probe
app from
[M-2026-11-11](../2026-11-11-extension-model-load/index.md), re-signed and
installed with `devicectl`, then launched once per case with its arguments.
The model, the fixtures and the output file live in the app's own data
container.

## 2. Fixtures

Ten filters a user could write, in the product's own terms: four yes/no/maybe
(`choice`, three options), two yes/no (`noul`), two named-category `choice`
questions of five and seven options, and two `score` scales of five levels.
Polish, with an English set of the same shape for the language comparison.
States are one plausible post cut to an exact token count.

Token counts with pico's tokenizer:

| State tokens | Head tokens (template, system, state) | Tail tokens per filter | Whole prompt | Sum of tails |
|---:|---:|---:|---:|---:|
| 64 | 101 | 45 to 80 | 146 to 181 | 605 |
| 128 | 164 | 45 to 80 | 209 to 244 | 605 |
| 256 | 293 | 45 to 80 | 338 to 373 | 605 |
| 512 | 549 | 45 to 80 | 594 to 629 | 605 |
| 1,024 | 1,061 | 45 to 80 | 1,106 to 1,141 | 605 |

The head is the state plus a constant 37 tokens. Per filter the tails are
`f05-reklama` 45, `f10-pogarda` 48, `f04-wscieklosc` 52, `f03-strach` 60,
`f01-my-oni` 61, `f08-natarczywosc` 64, `f09-uogolnienia` 64,
`f02-odczlowieczenie` 66, `f06-ton` 65 and `f07-temat` 80.

**[computed]** Per item with state reuse the cost is `37 + S + 605` tokens for
these ten filters; without reuse it is `10 x (37 + S) + 605`. At S = 256 that
is 898 against 3,535 tokens.

## 3. Where the footprint goes

Vocabulary-only loads, which allocate no weights, no context and no compute
buffer. The Mac rows use the pinned prebuilt XCFramework unless the build is
named.

| Case | Idle | After vocabulary load | Charge |
|---|---:|---:|---:|
| Mac, pico, prebuilt XCFramework | 2.59 MB | 150.37 MB | 147.78 MB |
| Mac, pico, `GGML_METAL_DEVICES=0` | 2.57 MB | 74.88 MB | 72.31 MB |
| Mac, pico, own `GGML_METAL=OFF` build | 2.25 MB | 74.55 MB | 72.30 MB |
| Mac, `pico-t`, prebuilt XCFramework | 2.62 MB | 91.11 MB | 88.49 MB |
| Mac, `pico-t`, `GGML_METAL_DEVICES=0` | 2.61 MB | 17.30 MB | 14.69 MB |
| Mac, `pico-t`, own `GGML_METAL=OFF` build | 2.23 MB | 16.94 MB | 14.71 MB |
| Mac, `pico-t100k`, `GGML_METAL=OFF` build | 2.2 MB **[computed]** | 32.33 MB | 30.13 MB |
| iPad, pico, `GGML_METAL=OFF` build | 1.79 MB | 73.86 MB | 72.07 MB |
| iPad, `pico-t`, `GGML_METAL=OFF` build | 1.74 MB | 16.42 MB | 14.68 MB |

So the charge splits into a fixed part that is the Metal backend, 74 to 76 MB,
and a part that scales with the vocabulary at about 0.28 KB per kept token
**[computed from the 40,000 and 248,320 rows]**.

The Metal part appears at these steps, with an 8,000-token trim so the
vocabulary part is small:

```text
Legend: the footprint after the log line that llama.cpp printed.

   2.57 MB  process start
   3.74 MB  llama_model_loader: loaded meta data, 35 kv, 320 tensors
   5.83 MB  ggml_metal_device_init                            +2.10 MB
  43.52 MB  ggml_metal_library_compile_all: compiled 'fa_aux' +37.68 MB
  78.41 MB  llama_prepare_model_devices: using device MTL0    +34.10 MB
  82.00 MB  init_tokenizer: initializing tokenizer for type 2  +3.59 MB
  84.28 MB  load: 0 unused tokens                              +2.28 MB
```

`n_gpu_layers` was 0 and no GPU work was requested in any of these runs.
Restricting `llama_model_params.devices` to the CPU device does not prevent
it: `pico-t` loaded at 90.49 MB with the restriction and 90.52 MB without,
with 51 Metal log lines either way.

## 4. Building `pico-t`

`trim_vocab.py` applies the rule of
[section 8.10](../../08-ml-architecture.md#810-one-training-derived-ios-model)
to the GGUF directly. Q8_0 stores 32 blocks of 34 bytes per 1,024-value row,
so a row is 1,088 bytes and whole rows are sliced without requantizing.

| Target kept tokens | Cut-off merge rank | Kept tokens | Kept merges | `token_embd` | Artifact bytes |
|---:|---:|---:|---:|---:|---:|
| 8,000 | 7,405 | 8,000 | 7,433 | 8.7 MB | 539,689,184 |
| 40,000 | 39,905 | 40,000 | 39,433 | 43.5 MB | 575,619,136 |
| 100,000 | 166,232 | 100,000 | 99,433 | 108.8 MB | 643,051,712 |

Of 248,320 tokens, 143,407 pass the script rule (Latin letters including
Polish diacritics, digits, punctuation, whitespace, emoji). Always kept: 256
byte tokens, 33 control and user-defined tokens, 255 of 255 format-2 option
codes. `tokenizer.ggml.eos_token_id` and `padding_token_id` are remapped
(248,044 to 39,724 for the 40,000-token trim). The step also writes the
matching Hugging Face tokenizer, so one tokenizer identifies the tuple, and a
derivation record with the teacher digest, the rule version, the cut-off and
the counts.

## 5. Is the trim faithful

Two different questions, with two different answers.

**Fed the same pieces, the models agree exactly.** `equivalence_fixture.py`
takes `pico-t`'s tokenization of each English prompt, reads its pieces, and
looks the same pieces up in pico's vocabulary, so both models receive an
identical piece sequence. Over 10 prompts and every option code the largest
difference between the calibrated probabilities is **0.000e+00**. The slicing,
the renumbering and the readout are therefore exact.

**Fed the same text, they disagree.** No realistic prompt tokenizes the same
way under both vocabularies.

| Set | Prompts with identical pieces | Largest probability difference |
|---|---:|---:|
| English, state 256 | 0 of 10 | 0.384 (`e06-tone`) |
| Polish, state 256 | 0 of 10 | 0.320 (`f03-strach`) |

Token inflation on identical text, pico to `pico-t`:

| State | pico | `pico-t` | Ratio | `pico-t100k` | Ratio |
|---|---:|---:|---:|---:|---:|
| Polish 64 | 64 | 93 | 1.45 | - | - |
| Polish 128 | 128 | 183 | 1.43 | - | - |
| Polish 256 | 256 | 358 | 1.40 | 298 | 1.16 |
| Polish 512 | 512 | 713 | 1.39 | - | - |
| Polish 1,024 | 1,024 | 1,424 | 1.39 | - | - |
| English 256 | 256 | 263 | 1.027 | - | - |

## 6. Envelope, Mac

`basal-omni-pico` and `pico-t`, CPU, weights mapped, no repacking, state
reuse by sequence copy, 10 filters over the 256-token Polish state, three
repeats in one process, `n_seq_max` 2, `n_outputs_max` 2, 4 threads.

| Build | Model | `n_ctx` | `n_ubatch` | After load | After context | Peak | Per question | Item |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| XCFramework, Metal active | pico | 2,048 | 512 | 150.98 | 228.18 | 326.49 | 460 ms | 4,626 ms |
| XCFramework, `GGML_METAL_DEVICES=0` | pico | 2,048 | 512 | 150.11 | 227.33 | 327.26 | 468 ms | 4,647 ms |
| XCFramework, Metal off at run time | `pico-t` | 2,048 | 128 | 17.74 | 88.70 | 140.87 | 154 ms | 2,158 ms |
| XCFramework, Metal off at run time | `pico-t` | 1,024 | 128 | 17.84 | 76.14 | 127.52 | 154 ms | 2,148 ms |
| XCFramework, Metal off at run time | `pico-t` | 1,024 | 64 | 17.83 | 76.19 | 119.54 | 155 ms | 2,447 ms |
| XCFramework, Metal off at run time | `pico-t` | 512 | 64 | 17.71 | 69.81 | 114.48 | 156 ms | 2,454 ms |
| Own build, Metal off, BLAS on | `pico-t` | 2,048 | 128 | 17.47 | 88.46 | 141.41 | 159 ms | 2,247 ms |
| Own build, Metal off, BLAS on | `pico-t` | 1,024 | 64 | 17.37 | 75.84 | 119.24 | 172 ms | 2,581 ms |
| Own build, Metal off, BLAS on | `pico-t100k` | 1,024 | 64 | 32.33 | 92.32 | 138.25 | 151 ms | 2,252 ms |
| Own build, Metal off, BLAS off | `pico-t` | 2,048 | 128 | 17.42 | 88.38 | 113.07 | 234 ms | 3,480 ms |
| Own build, Metal off, BLAS off | `pico-t` | 1,024 | 128 | 17.50 | 75.86 | 99.71 | 238 ms | 3,560 ms |
| Own build, Metal off, BLAS off | pico | 1,024 | 128 | 75.09 | 131.96 | 152.09 | 180 ms | 2,634 ms |
| Own build, Metal off, BLAS off | pico | 2,048 | 512 | 74.97 | 153.11 | 195.74 | 169 ms | 2,652 ms |
| XCFramework, Metal off at run time | pico | 1,024 | 64 | 75.45 | 132.25 | 173.21 | 134 ms | 2,027 ms |
| XCFramework, Metal off at run time | pico | 512 | 32 | 75.48 | 126.04 | 163.50 | 178 ms | 2,616 ms |

Buffers llama.cpp logged, independent of the model: recurrent state 38.53 MiB
for two sequences (19.27 MiB each, `R` 2.53 MiB and `S` 36.00 MiB), output
buffer 1.89 MiB for pico and 0.31 MiB for `pico-t`, KV cache 24 MiB at
`n_ctx` 2,048, compute buffer 60.0 MiB at `n_ubatch` 512, 16.1 MiB at 128 and
9.4 MiB at 64 with `n_outputs_max` 2.

`n_outputs_max` left at its default reserves the compute buffer for a whole
micro-batch of full-vocabulary logits:

| `n_ubatch` | `n_outputs_max` | CPU compute buffer | Peak | Per question |
|---:|---|---:|---:|---:|
| 512 | default (`n_batch`) | 503.0 MiB | 326.49 MB | 460 ms |
| 512 | 2 | 60.0 MiB | 327.26 MB | 468 ms |
| 128 | default | 125.8 MiB | 275.04 MB | 689 ms |
| 128 | 2 | 15.0 MiB | 274.56 MB | 679 ms |
| 32 | 2 | 4.8 MiB | 261.90 MB | 1,396 ms |

The reservation is virtual: cutting 443 MiB of it did not move the measured
peak. Probabilities were identical across `n_ubatch` 512, 256 and 128 and
across both `n_outputs_max` values (largest difference 0.000e+00), and moved
by 2.2e-03 at `n_ubatch` 32. `n_outputs_max` 1 with `n_seq_max` 2 aborted the
process with SIGABRT during context creation.

## 7. Envelope, iPad Air M3

`pico-t` unless stated, own `GGML_METAL=OFF` build, Accelerate BLAS on unless
stated, state reuse by sequence copy, 10 filters, two repeats in one process,
`n_seq_max` 2, `n_outputs_max` 2, 4 threads, 358-token Polish state.

| Model | BLAS | `n_ctx` | `n_ubatch` | After load | After context | Peak | Per question | Item |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `pico-t` | on | 512 | 64 | 16.86 | 68.83 | **112.08** | 195 ms | 2,964 ms |
| `pico-t` | on | 1,024 | 64 | 16.89 | 75.15 | **118.49** | 188 ms | 2,849 ms |
| `pico-t` | on | 1,024 | 128 | 16.89 | 75.15 | **125.52** | 167 ms | 2,428 ms |
| `pico-t` | on | 2,048 | 128 | 16.91 | 87.77 | 138.94 | 170 ms | 2,470 ms |
| `pico-t` | off | 1,024 | 64 | 16.99 | 75.19 | 91.62 | 366 ms | 5,427 ms |
| `pico-t` | off | 1,024 | 128 | 16.94 | 75.15 | 98.45 | 391 ms | 6,035 ms |
| `pico-t` | off | 2,048 | 128 | 16.93 | 87.72 | 111.82 | 458 ms | 6,899 ms |
| pico | on | 1,024 | 128 | 74.42 | 131.16 | 177.95 | 160 ms | 2,276 ms |

Three consecutive fresh processes, `pico-t`, `n_ctx` 1,024, `n_ubatch` 64,
one repeat each:

| Run | PID | Peak | Item | Readouts finite |
|---|---:|---:|---:|---|
| 1 | 2614 | 118.28 MB | 2,930 ms | yes |
| 2 | 2616 | 118.44 MB | 2,938 ms | yes |
| 3 | 2618 | 118.31 MB | 2,956 ms | yes |

State length and thread count, `n_ctx` 1,024, `n_ubatch` 128:

| State (`pico-t` tokens) | State prefill | Per question | Item | Peak |
|---:|---:|---:|---:|---:|
| 142 | 279 ms | 164 ms | 1,885 ms | 124.99 MB |
| 231 | 434 ms | 167 ms | 2,077 ms | 125.47 MB |
| 407 | 895 ms | 196 ms | 2,846 ms | 125.52 MB |
| 762 | 1,318 ms | 169 ms | 2,973 ms | 126.01 MB |

| Threads | State prefill | Per question | Item |
|---:|---:|---:|---:|
| 2 | 1,022 ms | 194 ms | 2,926 ms |
| 4 | 895 ms | 196 ms | 2,846 ms |
| 6 | 880 ms | 185 ms | 2,701 ms |

## 8. Reusing one decoded state

Three mechanisms, each compared against decoding every prompt from its first
token.

| Mechanism | Mac | iPad |
|---|---|---|
| Sequence copy (`llama_memory_seq_cp`) | works; largest probability difference 0.000e+00 over 30 decodes; item 2,158 ms against 4,665 ms | works; largest difference 3.59e-03; item 2,846 ms against 8,594 ms |
| Saved sequence state (`llama_state_seq_get_data` and `set_data`) | works; largest difference 0.000e+00; 23.81 MB buffer; item 2,156 ms; peak 335.23 MB against 310.63 MB for the copy | works; 25.21 MB buffer; item 3,346 ms; peak 151.00 MB, over the 130 MB cap |
| Rollback truncation (partial `llama_memory_seq_rm`) | refused, 0 of 3 | refused, 0 of 1 |

`n_rs_seq` 1 did not enable truncation and doubled the recurrent buffer from
38.53 MiB to 77.07 MiB, raising the Mac peak from 310.63 MB to 351.91 MB.

Scratch decoding on the Mac against state length, same ten filters:

| State tokens | Scratch item | Copy item | Copy per question | Factor |
|---:|---:|---:|---:|---:|
| 64 | 2,755 ms | 1,952 ms | 167 ms | 1.4 |
| 128 | 3,281 ms | 2,007 ms | 169 ms | 1.6 |
| 256 | 4,665 ms | 2,158 ms | 173 ms | 2.2 |
| 512 | 8,507 ms | 2,555 ms | 174 ms | 3.3 |
| 1,024 | 15,092 ms | 3,305 ms | 179 ms | 4.6 |

The per-question cost does not follow the state length, so the cost of an item
is the state prefill once plus a constant for each filter. On these fixtures
that constant is about 172 ms on the Mac and 164 to 196 ms on the iPad, of
which roughly 80 ms is the question's own tokens at the measured prefill rate
and the rest is the sequence copy and graph setup **[computed]**.

## 9. Conformance checks that passed

- TOK-01: for all 10 prompts, pico and `pico-t`, Mac and iPad, llama.cpp's
  token IDs equalled the Hugging Face tokenizer's exactly.
- Option codes: 38 of 38 codes in the fixture set were a single token at the
  answer position and equalled the reference IDs.
- Every readout in every completed case was finite.
- `pico-t`'s head plus tail token IDs reconstruct the whole prompt exactly, and
  basal's own `tokens_once` agrees with the whole-prompt tokenization, checked
  in the fixture generator for every prompt.

## 10. Failures, surprises and limits of this harness

1. `llama_memory_seq_rm` with `seq_id` -1 is rejected in `b12110`, although
   the header documents a negative id as matching any sequence. The first
   version of the harness used it, and every decode after the first failed
   with "inconsistent sequence positions". `llama_memory_clear` works.
2. `n_outputs_max` below `n_seq_max` aborts the process instead of failing to
   create the context.
3. The UI-less harness app is suspended after roughly 20 to 30 seconds. One
   three-repeat scratch case on the iPad stopped after 19 of 30 decodes with
   no `end` event and no failure logged; it was repeated with one repeat and
   completed. Device cases are kept short for this reason.
4. Launching without `--console` returns before the app has finished, so the
   first attempt to pull evidence files pulled partial files. Device cases use
   `--console` to block and then copy the file.
5. The app process reported 5.37 GB of available memory, against the 188.7 MB
   the extension handler reported in M-2026-11-11. Nothing was killed here, so
   the peaks are clean readings rather than survival tests.
6. The harness is not the product runtime. It reproduces format 2's readout
   and calibration over prompts rendered by basal's own code, which is enough
   to measure cost and numerical agreement, and not enough to satisfy DEC-01.

## 11. Reproduction

With the drive mounted and `apple-dev check` passing:

```text
ROOT=/Volumes/Vimap' 'H3' 't7/apple-development
SPIKE=$ROOT/projects/unpolar-decision-runtime

# 1. fixtures, rendered by the basal engine's own code
cd /Users/m/repos/current/basal
.venv/bin/python $SPIKE/tools/make_fixtures.py
.venv/bin/python $SPIKE/tools/make_fixtures.py --english \
  --out-dir $SPIKE/fixtures-en

# 2. pico-t
.venv/bin/python $SPIKE/tools/trim_vocab.py \
  --source $SPIKE/models/basal-omni-pico-Q8_0.gguf \
  --out-gguf $SPIKE/models/pico-t-Q8_0.gguf \
  --out-tokenizer $SPIKE/models/pico-t \
  --reference-tokenizer $SPIKE/models/pico/tokenizer.json --target-tokens 40000

# 3. a Mac build without Metal, and the harness
cmake -B $SPIKE/build/llama-mac-blas -DGGML_METAL=OFF -DGGML_BLAS=ON \
  -DGGML_BLAS_VENDOR=Apple -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF
cmake --build $SPIKE/build/llama-mac-blas --target llama -j 8
clang -O2 -std=c11 -arch arm64 -I include -I ggml/include \
  -o probe-blas probe.c \
  libllama.a libggml.a libggml-base.a libggml-cpu.a libggml-blas.a \
  -lc++ -framework Foundation -framework Accelerate

# 4. one Mac case
$SPIKE/build/probe-blas --model $SPIKE/models/pico-t-Q8_0.gguf \
  --fixtures $SPIKE/fixtures-pico-t/fixtures-s256.tsv \
  --n-ctx 1024 --n-ubatch 64 \
  --n-seq-max 2 --n-outputs-max 2 --threads 4 --reuse seqcp \
  --repeats 3 --checks \
  --out $SPIKE/evidence/case.jsonl

# 5. one iPad case: install the re-signed probe app, push the model, launch
xcrun devicectl device install app --device <udid> HandlerMemoryProbe.app
xcrun devicectl device copy to --device <udid> --domain-type appDataContainer \
  --domain-identifier org.unpolar.HandlerMemoryProbe \
  --source $SPIKE/models/pico-t-Q8_0.gguf \
  --destination Documents/pico-t-Q8_0.gguf
xcrun devicectl device process launch --console --device <udid> \
  org.unpolar.HandlerMemoryProbe --out Documents/case.jsonl \
  --model Documents/pico-t-Q8_0.gguf \
  --fixtures Documents/fixtures-picot-s256.tsv \
  --n-ctx 1024 --n-ubatch 64 --n-seq-max 2 --n-outputs-max 2 --threads 4 \
  --reuse seqcp --repeats 1

# 6. tables
python3 $SPIKE/tools/summarize.py $SPIKE/evidence/*.jsonl --compare
```

The probe app bundle reuses the identity, entitlements and embedded
provisioning profile of the M-2026-11-11 probe, because no wildcard profile
for this team exists; only its main executable is replaced, so the Safari
extension of that build stays in place. The profile covers both floor mobile
devices and expires on 2027-11-10.
