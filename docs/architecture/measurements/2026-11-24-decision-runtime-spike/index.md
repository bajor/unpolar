# Measurement M-2026-11-24: format-2 decisions on llama.cpp, Mac and iPad

**What:** the first measurement of basal prompt format 2 on a device. It
measured where the handler footprint of `basal-omni-pico` actually goes, built
`pico-t` and measured it, tested whether one decoded state can serve every
question of an item, and measured per-item latency against the number of active
filters.

**Status:** incomplete. The floor Mac and the floor iPad were measured. The
floor iPhone was not: the device refused every launch while locked. Every
device row ran in an **app process, not in the Safari extension handler**, so
by the rule of the
[device protocol](../../research/pico-mobile-protocol.md) no row here
establishes a pass for either profile. Inference ran through a C harness that
reads prompts rendered by basal's own code, not through the product
`BasalRuntime`, which does not exist yet. Read these rows as engineering
feasibility evidence that answers open questions in
[section 29](../../29-device-performance.md),
[section 30](../../30-inference-placement.md) and
[section 18](../../18-risks-and-unknowns.md).

Devices: MacBook Air M4 16 GiB (`Mac16,12`, macOS 26.5.2 `25F84`, on AC power),
iPad Air 11-inch M3 (`iPad15,3`, iPadOS 26.6.2 `23G90`). Tools: Xcode 26.6
(`17F113`), iOS 26.5 SDK, Apple clang 21.0.0. MB = 1,000,000 bytes,
MiB = 1,048,576 bytes.

## Pinned inputs

| Input | Identity |
|---|---|
| llama.cpp prebuilt XCFramework | release `b12110`, `llama-b12110-xcframework.zip`, SHA-256 `fca702506b04cba11c7f1226056371d16ddfa80e1248da979166a1eec36c415f` |
| llama.cpp source (own builds) | release `b12110` tarball, SHA-256 `442a8ec2c5e8b8895175abfcede851964572370f0a56b33166c94905260da008` |
| basal engine | v2.8.1 at [`50ce7997`](https://github.com/rkinas/basal/tree/50ce7997520b336e214d6f916aa3e0e4ed83cdc7). `basal/prompt.py`, `basal/readout.py` and `docs/format2_vectors.jsonl` are byte-identical at the local checkout used to render prompts (`git diff` against the pinned revision is empty) |
| `basal-omni-pico` Q8_0 | 811,843,104 bytes, SHA-256 `f8ef7349c730fca055c01255cdaa5c7b94848285d634b61996bbde5835437354`, the digest [section 30.4](../../30-inference-placement.md#304-macos-profile-macos-decision) pins |
| `pico-t` Q8_0 (made here) | 575,619,136 bytes, SHA-256 `8061b3a81abd4f239cf19c02c344926078ae6775af9978d69b796f56c6685a94`; trimmed tokenizer SHA-256 `204703195fd1ef9e159713b59ab2378f52c5c19228d61d93bc23a71256169435` |
| `pico-t100k` Q8_0 (made here) | 643,051,712 bytes, 100,000 kept tokens, measured only on the Mac |
| Harness | `source/probe.c`, SHA-256 `d0f3d24b3f8fd0259c8327450ef8b7111a12f1c5dd393738e7053b06567f8e01` |

## Results used by the architecture

All rows are **[measured]** unless tagged otherwise.

| Question | Result |
|---|---|
| Where the unexplained footprint goes | Two places, neither of them a buffer llama.cpp logs. The **Metal backend charges about 74 to 76 MB** and the **248,320-token vocabulary charges about 72 MB**. Loading only pico's vocabulary with the pinned prebuilt XCFramework costs 150.4 MB on the Mac, which alone exceeds the whole 130 MB iOS cap before a weight is mapped or a context exists. This closes the "87 to 125 MB after load is unexplained" row of [section 29.2](../../29-device-performance.md#292-measured-facts) |
| Which step charges Metal | `ggml_metal_device_init` +2.1 MB, `ggml_metal_library_compile_all` +37.7 MB, `llama_prepare_model_devices` +34.1 MB, with `n_gpu_layers` 0 and no GPU work requested |
| How Metal can be avoided | Only by building llama.cpp without it. `GGML_METAL_DEVICES=0` works at run time (pico vocabulary 74.9 MB instead of 150.4 MB) and a `GGML_METAL=OFF` build matches it (74.6 MB), but a `llama_model_params.devices` list holding only the CPU device does **not** (90.5 MB either way for `pico-t`). A Safari app extension cannot set environment variables, so the build is the only mechanism available to the handler |
| Vocabulary cost against vocabulary size | Metal-free, after load, minus the idle process: 248,320 tokens 72.1 MB (iPad) and 72.3 MB (Mac); 100,000 tokens 30.1 MB (Mac); 40,000 tokens 14.7 MB (both); 8,000 tokens about 7.4 MB **[computed]**. About 0.28 KB per kept token **[computed]** |
| Does `pico-t` exist and what does it weigh | Yes. 40,000 kept tokens of 248,320 and 39,433 merges of 247,587 at cut-off merge rank 39,905, every byte token, all 33 control and user-defined tokens and all 255 format-2 codes kept. `token_embd.weight` 270.2 MB to 43.5 MB by byte-exact Q8_0 row slicing, no requantization and no training. Artifact **575,619,136 bytes**, under the 600 MB iOS cap, against "about 585 MB" **[computed]** in [section 30.3](../../30-inference-placement.md#303-ios-and-ipados-profile-ios-decision) |
| Is the trim numerically faithful | Yes, exactly, where the pieces are the same. Fed the identical sequence of token pieces, `pico-t` and pico return **bit-identical** calibrated probabilities (largest difference 0.000e+00 over 10 prompts and every option code) |
| Does the trim change answers in practice | Yes, materially. **0 of 10** realistic prompts tokenize identically, in Polish or English, so the probabilities move: largest difference **0.320** (Polish) and **0.384** (English). MODEL-05's current wording bounds only "prompts whose tokenization uses only kept merges", a set that is empty for these fixtures |
| What the trim costs in tokens | On identical text, `pico-t` needs 1.39 to 1.45 times more tokens for Polish (a 256-token state becomes 358) and 1.027 times for English (256 becomes 263). `pico-t100k` needs 1.16 times for Polish but is 643.1 MB, over the iOS artifact cap |
| Does `pico-t` fit the iOS cap | Yes, on the iPad, in an app process, Metal excluded at build and Accelerate BLAS on, with state reuse and 10 active filters over a 358-token state: peak **112.1 MB** at `n_ctx` 512 and `n_ubatch` 64, **118.3 MB** at 1,024 and 64, **125.5 MB** at 1,024 and 128, and 138.9 MB at 2,048 and 128, which is over. The cap is 130 MB |
| Does stock pico fit the iOS cap | No, in no configuration measured. Best case on the iPad 178.0 MB, and on the Mac 163.5 MB at `n_ctx` 512 and `n_ubatch` 32, both above the 130 MB cap, and the iPad figure is close to the 188.7 MB per-process limit |
| Is the chosen configuration repeatable | Yes. Three consecutive fresh processes of `pico-t` at `n_ctx` 1,024 and `n_ubatch` 64 on the iPad (PIDs 2614, 2616, 2618) reached peaks of 118.28, 118.44 and 118.31 MB with item times of 2,930, 2,938 and 2,956 ms, every readout finite |
| Can one decoded state serve every question | Yes, by copying the sequence. `llama_memory_seq_cp` after decoding the state once gave probabilities identical to decoding each prompt from its first token on the Mac (largest difference 0.000e+00 over 30 decodes) and within 3.6e-03 on the iPad, which is inside MODEL-05's 0.01. It is also the cheapest: on the iPad one item of 10 filters took 2,846 ms with the copy against 8,594 ms decoding each prompt whole, a factor of 3.0 |
| Saved sequence state | Also exact, but worse on both axes: it allocates a 25.2 MB buffer per saved state, raising the iPad peak to 151.0 MB, which is over the cap, and it was slower (234 ms against 196 ms per question) |
| Rollback truncation | Refused. `llama_memory_seq_rm` of a partial range returned false for the recurrent sequence on the Mac (0 of 3) and the iPad (0 of 1), with and without `n_rs_seq` 1, and `n_rs_seq` 1 doubles the recurrent buffer from 38.5 MiB to 77.1 MiB and raises the Mac peak by about 41 MB. Do not set it |
| What an item actually costs | `item_ms` is about `state_prefill(S) + N x c`, not proportional to total tokens. The per-question cost `c` is flat against state length: 164 to 196 ms on the iPad for states of 142 to 762 tokens, and about 172 ms on the Mac. For 10 real Polish filters over a 231-token state the iPad took 2,077 ms and over a 407-token state 2,846 ms |
| Measured prompt sizes | The template, system message and `State:` prefix cost **37 tokens**; one filter's question, options and prefill cost **45 to 80 tokens** in Polish (38 to 60 in English). Ten filters sum to **605 tokens**, against the 400 assumed in [research 2026-11-20, 5.2](../../research/2026-11-20-basal-on-apple-devices.md#52-cost-model) |
| Against the architecture's latency estimate | [Section 30.5](../../30-inference-placement.md#305-filters-at-inference) item 10 computes about 0.7 s on the floor Mac and 1.1 s on the iPad for ten filters over a 150-token state. Measured for ten real filters: **2,007 ms** on the Mac at a 128-token state and **2,077 ms** on the iPad, so 2.9 and 1.9 times the estimate, and 2,846 ms on the iPad at a 407-token state |
| `n_outputs_max` | Left at its default it is `n_batch`, so llama.cpp reserves the compute buffer for a whole micro-batch of full-vocabulary logits: 501 MiB at `n_ubatch` 512 (the REPORT reads 503.0 MiB). Setting it to `n_seq_max` cuts that to 42 MiB (REPORT: 60.0 MiB) with no change to the measured peak, no change to any probability, and no measurable change in latency. Setting it **below** `n_seq_max` aborts the process with SIGABRT instead of returning an error, which in a handler is a termination |
| Accelerate BLAS | Worth its memory on mobile. On the iPad, `pico-t` at `n_ctx` 1,024 and `n_ubatch` 64 peaked at 118.3 MB and took 2,930 ms per item with BLAS, against 91.6 MB and 5,427 ms without: 1.9 to 2.8 times the speed for about 27 MB across the shapes measured |
| Metal on the Mac | The prebuilt XCFramework assigns part of the graph to Metal even at `n_gpu_layers` 0, logging a 30.1 MiB `MTL0` compute buffer and charging 74 to 76 MB. **[Erratum, 2026-12-09, ADR-0064]** The earlier claim of a "1.5 times" Metal speed-up is retracted: `REPORT.md` lines 163 vs 175–176 show Metal active (`460 ms/question`, `4,626 ms`) was slower than Metal off (`169 ms/question`, `2,652 ms`, and `134 ms/question`, `2,027 ms` at `n_ubatch` 64). Full GPU offload (`n_gpu_layers -1`) remains unmeasured |
| Tokenizer parity (TOK-01) | llama.cpp's token IDs equalled the Hugging Face tokenizer's for all 10 prompts, for pico and for `pico-t`, on the Mac and on the iPad. All 38 option codes of the fixture set were single tokens at the answer position and equalled the reference IDs |
| `seq_rm` with a negative sequence id | Refused in `b12110` ("invalid seq_id (-1) - larger than n_seq_max"), although the header documents it as matching any sequence. `llama_memory_clear` is the working form |

## Not measured

The floor iPhone (device locked, no row). The Safari extension handler, so no
row carries the handler's own baseline or its 188.7 MB limit; the app process
reported 5.37 GB available and nothing was killed. The product `BasalRuntime`.
`basal-selfcheck` against the Swift runtime (DEC-01). Energy, thermal state,
sustained runs, background, hidden-page and locked states, handler lifetime.
Metal on the Mac beyond the one latency comparison above. The storage window,
which is still unset, so no row uses a state cut to it. Model quality.
A distilled student. `pico-t100k` on any device.

The UI-less harness app is suspended after roughly 20 to 30 seconds, so each
case is short; one three-repeat run was cut off mid-case and was repeated with
one repeat. Cases that report three repeats ran them inside one process, except
the three fresh-process rows named above.

## Files

- [REPORT.md](REPORT.md): every case, its settings and its numbers.
- [source/](source/): the harness and the tools, with the commands that
  reproduce each table. `probe.c` is the measurement harness, `trim_vocab.py`
  builds `pico-t`, `make_fixtures.py` renders the format-2 fixtures with
  basal's own code, and `summarize.py`, `compare_models.py` and
  `equivalence_fixture.py` produce the comparisons.
- Models, fixtures and raw evidence (about 2.5 GB) stay outside version
  control in
  `/Volumes/Vimap H3 t7/apple-development/projects/unpolar-decision-runtime/`,
  under `models/`, `fixtures*/` and `evidence/`.

Captured: 2026-11-24 UTC. Written into this repository: 2026-11-24 UTC.
