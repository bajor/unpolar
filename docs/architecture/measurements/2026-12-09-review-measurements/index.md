# M-2026-12-09 review follow-up measurements: 33.7, Mac Metal vs CPU, iPad BLAS, and iPad 33.4 handler

**Scope:** Four targeted hardware and tokenizer measurements executed on
2026-12-09 and 2026-12-10 UTC to close open items raised by the 2026-12-09
architecture review ([ADR-0064](../../adr/0064-architecture-review-hardening.md)):

1. **Corrected [33.7](../../33-r1-experiments.md#337-prompt-fit-for-the-storage-window-and-the-filter-limits):**
   real Polish diacritics (`bytes_per_char > 1.0`), five answers
   ([ADR-0042](../../adr/0042-site-filters-with-answer-choices.md)), adversarial
   [ADR-0053](../../adr/0053-english-and-polish-filters.md) strings, and
   character/UTF-8 storage windows.
2. **Floor Mac (`Mac16,12`, Apple M4) Metal vs CPU:** full GPU offload
   (`n_gpu_layers = -1`) against Metal-free CPU+BLAS (`GGML_METAL=OFF`) and
   Metal-linked `n_gpu_layers = 0` across `n_ubatch = 64, 128, 512` on
   `basal-omni-pico-Q8_0.gguf` and `pico-t-Q8_0.gguf`.
3. **Floor iPad Air M3 (`iPad15,3`) `GGML_BLAS=ON` vs `GGML_BLAS=OFF`:**
   direct measurement of the Accelerate BLAS retained work buffer versus
   latency and numerical delta on Q8_0 (informing `O07`).
4. **[33.4](../../33-r1-experiments.md#334-the-engine-in-a-safari-extension-handler)
   on physical iPad Air M3 (`iPad15,3`):** `pico-t-Q8_0.gguf` running inside the
   real `SafariWebExtensionHandler` app extension (`entry_point=content-script`)
   under iPadOS Jetsam.

**Units.** **MiB = 1,048,576 bytes; MB = 1,000,000 bytes.** Both are stated
where ledger caps use decimal MB and `mach` / `llama.cpp` logs report MiB.

**Summary of results [measured]:**

```text
+------------------------------------------------------------------------------+
| Experiment               | Key measured result                               |
+--------------------------+---------------------------------------------------+
| A. 33.7 (PL + 5 answers) | Real PL filter (292+5x60): 350 pico-t tok;        |
|                          | 1,200-char PL post fits (901/1,024); 1,400 fits   |
|                          | (993); adversarial allowed diacritics = 1,081 tok |
|                          | at 0-char post (overflows n_ctx -> token check!)  |
+--------------------------+---------------------------------------------------+
| B. Mac Metal vs CPU      | Metal (ngl=-1) is 2.5x-3.1x faster than CPU+BLAS: |
|    (Mac16,12, M4)        | 3 filters s256: 337.1 ms (224.9 MiB) at u128 vs   |
|                          | 818.5 ms CPU u512 / 1,068.3 ms CPU u64.           |
|                          | MODEL-05 max diff = 0.0017 (<= 0.01); DEC-03 = 0. |
+--------------------------+---------------------------------------------------+
| C. iPad BLAS ON vs OFF   | Dropping ggml-blas frees 25.6 MiB steady peak     |
|    (iPad15,3, app proc)  | (113.4 -> 87.8 MiB) but slows Q8_0 by 1.99x       |
|                          | (2,817 -> 5,593 ms, 10f s256); diff 0.025-0.031.  |
+--------------------------+---------------------------------------------------+
| D. 33.4 Safari Handler   | PASS on iPad Air M3: peak 107.89 MiB (113.13 MB)  |
|    (iPad15,3, BLAS ON)   | under measured 180.00 MiB (188.74 MB) Jetsam cap  |
|                          | (72.11 MiB headroom); 10f s256 = 2,924.2 ms;      |
|                          | 0.00 diff vs app; returns to 5.70 MiB after free. |
+------------------------------------------------------------------------------+
Legend: | and - frame summary rows; -> indicates measured change or consequence.
```

**Mobile floor status ([ADR-0065](../../adr/0065-single-mobile-floor-device.md), 2026-12-10):**
Under ADR-0065, one physical iOS/iPadOS floor device (`floor-ipad` or
`floor-iphone`, not both) is required beside `floor-mac`. Passing 33.4 on the
floor iPad Air M3 therefore satisfies the mobile 33.4 requirement; running 33.4
on the physical iPhone Air (`iPhone18,4`) is optional and non-gating.

## 1. Environment and pinned inputs

All builds ran directly with `/usr/bin/clang`, `/usr/bin/codesign`, and
`/usr/bin/xcrun devicectl` without mounting `/Volumes/Vimap H3 t7`
(**[verified]**).

| Item | Observed value | Provenance |
|---|---|---|
| Floor Mac | MacBook Air, Apple M4, `Mac16,12`, macOS 26.5.2 (`25F84`) | **[verified]** local host |
| Floor iPad | iPad Air 11-inch (M3), `iPad15,3`, iPadOS 26.6.2 (`23G90`), Wi-Fi `devicectl` | **[verified]** paired device |
| Toolchain | Xcode 26.6 (`17F113`), macOS 26.5 SDK, iOS 26.5 SDK, target `arm64-apple-ios26.0` | **[verified]** `/usr/bin/xcodebuild` |
| `llama.cpp` source | Tag `b12110`, tarball SHA-256 `442a8ec2c5e8b8895175abfcede51964572370f0a56b33166c94905260da008` | **[verified]** |
| `basal-omni-pico-Q8_0.gguf` | 811,843,104 B, SHA-256 `f8ef7349c730fca055c01255cdaa5c7b94848285d634b61996bbde5835437354` | **[verified]** |
| `pico-t-Q8_0.gguf` | 575,619,136 B (40,000 kept tokens), SHA-256 `8061b3a81abd4f239cf19c02c344926078ae6775af9978d69b796f56c6685a94` | **[verified]** |
| `pico-t` `tokenizer.json` | SHA-256 `204703195fd1ef9e159713b59ab2378f52c5c19228d61d93bc23a71256169435` | **[verified]** |

Evidence and modified harness sources committed with this record:

- [`evidence/33-7-real-diacritics.json`](evidence/33-7-real-diacritics.json)
- [`evidence/mac-metal-vs-cpu-summary.json`](evidence/mac-metal-vs-cpu-summary.json)
- [`evidence/ipad-blas-comparison-summary.json`](evidence/ipad-blas-comparison-summary.json)
- [`evidence/ipad-33-4-handler-summary.json`](evidence/ipad-33-4-handler-summary.json)
- [`evidence/ipad-33-4-probe.jsonl`](evidence/ipad-33-4-probe.jsonl)
- [`source/probe_gpu.c`](source/probe_gpu.c) (adds `--n-gpu-layers N` to the archived `probe.c`)

## 2. Experiment A: Corrected 33.7 (real Polish diacritics, five answers, char windows)

**Why.** The archived `M-2026-11-26` `prompt_fit.py` stripped Polish diacritics
(`bytes_per_char == 1.000`) and tested ten answers
([M-2026-11-26 erratum](../2026-11-26-33-7-prompt-fit/index.md)). This run uses
`basal.prompt.render(..., fmt=2)` with real Polish text containing diacritics
(`bytes_per_char`: state `1.0795`, question `1.0616`), five 60-character
answers ([ADR-0042](../../adr/0042-site-filters-with-answer-choices.md)), and
two adversarial 300 + 5x60 character filters constructed solely from characters
permitted by [ADR-0053](../../adr/0053-english-and-polish-filters.md).

### 2.1 Zero-state filter cost (0-character post, 5 answers) [measured]

| Filter fixture | Question chars | Answer chars | `pico` tokens | `pico-t` tokens | Fits `n_ctx` 1,024 |
|---|---:|---|---:|---:|---|
| `en_real_5ans` | 297 | 5 x 60 | 186 | 197 | Yes |
| `pl_real_5ans` | 292 | 5 x 60 | 231 | 350 | Yes |
| `adv_punct_5ans` (allowed punctuation) | 300 | 5 x 60 | 527 | 588 | Yes |
| `adv_diac_5ans` (dense allowed `ŹĆŃŚĄĘŁÓŻ`, `2.0 B/char`) | 300 | 5 x 60 | 769 | **1,081** | **No** |

**Consequence.** Character limits plus the ADR-0053 character set alone do not
guarantee fit inside `n_ctx = 1,024`: a dense diacritic filter consumes 1,081
`pico-t` tokens with zero post text. Exact `pico-t` token-budget validation at
filter save ([ADR-0064](../../adr/0064-architecture-review-hardening.md)) is
confirmed necessary.

### 2.2 Character / UTF-8 storage windows (real 5-answer max filters) [measured]

| State char window | PL UTF-8 bytes | PL `pico` tok (whole) | PL `pico-t` tok (whole) | PL fits 1,024 | EN `pico-t` tok (whole) | EN fits 1,024 |
|---:|---:|---:|---:|---|---:|---|
| 0 | 0 | 231 | 350 | Yes | 197 | Yes |
| 400 | 427 | 353 | 530 | Yes | 284 | Yes |
| 600 | 642 | 416 | 622 | Yes | 323 | Yes |
| 800 | 864 | 483 | 721 | Yes | 367 | Yes |
| 1,000 | 1,081 | 544 | 810 | Yes | 410 | Yes |
| **1,200** | **1,293** | **605** | **901** | **Yes (123 headroom)** | **452** | **Yes** |
| **1,400** | **1,508** | **666** | **993** | **Yes (31 headroom)** | **489** | **Yes** |
| 1,600 | 1,718 | 727 | 1,076 | No | 533 | Yes |
| 2,000 | 2,156 | 855 | 1,268 | No | 616 | Yes |

For reference against the legacy pico-token window: at 5 answers with real
Polish text, **384 pico tokens** (`1,236` chars) totals **917 `pico-t` tokens**
(fits, double the 10-answer 192-token bound), while **512 pico tokens**
(`1,639` chars) totals **1,101 `pico-t` tokens** (overflows).

## 3. Experiment B: Floor Mac Metal vs CPU (`Mac16,12`, Apple M4)

**Method.** Two static builds of `llama.cpp b12110` on the floor Mac:
`probe-mac-cpu` (`GGML_METAL=OFF, GGML_BLAS=ON`) and `probe-mac-metal`
(`GGML_METAL=ON, GGML_METAL_EMBED_LIBRARY=ON, GGML_BLAS=ON`) using
[`source/probe_gpu.c`](source/probe_gpu.c). One fresh process per case, 3
repeats per case, `n_ctx = 2048, n_batch = 512, n_seq_max = 2, n_outputs_max = 2,
threads = 4, load_mode = mmap, kv_unified = 1, reuse = seqcp`. Footprint values
in [`evidence/mac-metal-vs-cpu-summary.json`](evidence/mac-metal-vs-cpu-summary.json)
are in **MiB** (`bytes / 1,048,576`).

### 3.1 Latency and footprint on `Mac16,12` [measured]

| Case | `load_ms` | `item_ms` median (3 repeats) | `after_load` (MiB) | `after_ctx` (MiB) | `end` (MiB) | `peak` (MiB) | `peak` (MB) | `DEC-03` max repeat diff |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `pico-f3-cpu-u64` | 126.8 | 1,068.3 | 71.6 | 137.8 | 175.9 | 176.0 | 184.5 | 0.00e+00 |
| `pico-f3-cpu-u128` | 133.3 | 949.7 | 71.6 | 137.7 | 183.9 | 184.0 | 192.9 | 0.00e+00 |
| `pico-f3-cpu-u512` | 126.0 | 818.5 | 71.7 | 146.1 | 216.2 | 216.3 | 226.8 | 0.00e+00 |
| `pico-f3-metal-all-u64` | 4,665.4* | 342.0 | 154.9 | 221.0 | 234.4 | 234.5 | 245.9 | 0.00e+00 |
| **`pico-f3-metal-all-u128`** | **161.2** | **337.1** | **144.3** | **209.6** | **224.9** | **224.9** | **235.8** | **0.00e+00** |
| **`pico-f3-metal-all-u512`** | **167.9** | **328.3** | **144.7** | **218.8** | **244.1** | **244.1** | **256.0** | **0.00e+00** |
| `pico-f3-metal-ngl0-u64` | 146.6 | 1,358.4 | 144.1 | 209.9 | 254.5 | 255.0 | 267.4 | 0.00e+00 |
| `pico-f3-metal-ngl0-u512` | 152.2 | 971.7 | 144.1 | 217.6 | 297.1 | 297.2 | 311.6 | 0.00e+00 |
| `pico-f10-cpu-u64` | 125.0 | 2,069.8 | 71.5 | 137.7 | 175.7 | 175.9 | 184.4 | 0.00e+00 |
| `pico-f10-cpu-u512` | 127.7 | 1,808.3 | 71.5 | 146.0 | 216.1 | 216.3 | 226.8 | 0.00e+00 |
| `pico-f10-metal-all-u64` | 161.4 | 667.2 | 145.2 | 210.4 | 224.6 | 224.6 | 235.5 | 0.00e+00 |
| `pico-f10-metal-all-u512` | 154.5 | 659.4 | 145.7 | 219.2 | 244.6 | 244.6 | 256.5 | 0.00e+00 |
| `picot-f3-cpu-u64` | 32.7 | 1,393.8 | 16.6 | 84.2 | 126.0 | 126.1 | 132.2 | 0.00e+00 |
| `picot-f3-cpu-u512` | 36.3 | 989.4 | 16.6 | 88.4 | 165.5 | 165.6 | 173.6 | 0.00e+00 |
| `picot-f3-metal-all-u64` | 70.9 | 437.8 | 87.3 | 155.4 | 172.9 | 173.0 | 181.4 | 0.00e+00 |
| `picot-f3-metal-all-u512` | 65.8 | 406.9 | 88.7 | 160.5 | 189.7 | 189.7 | 198.9 | 0.00e+00 |

\*First Metal invocation after compilation populates the macOS Metal shader
cache (`4,665.4 ms` load + `706.5 ms` first item); every subsequent fresh Metal
process loaded in `154.5–167.9 ms` (`pico`) or `65.8–70.9 ms` (`pico-t`).

**Findings:**

1. **Metal (`n_gpu_layers = -1`) is 2.49x to 3.12x faster than CPU+BLAS** on
   `Mac16,12`:
   - 3 filters (Mac max), `s256`: `337.1 ms` (`u128`) and `328.3 ms` (`u512`)
     against `818.5 ms` (`CPU u512`) and `1,068.3 ms` (`CPU u64`).
   - 10 filters, `s256`: `659.4 ms` (`Metal u512`) and `667.2 ms` (`Metal u64`)
     against `1,808.3 ms` (`CPU u512`) and `2,069.8 ms` (`CPU u64`).
   - All 25/25 layers offloaded to `MTL0 (Apple M4)` (`MTL0_Mapped = 763.78 MiB`,
     `MTL0 KV = 24.00 MiB`, `MTL0 RS = 38.53 MiB`, `MTL0 compute = 15.79 MiB`
     at `u128`).
2. **Recommended Mac envelope (`n_ubatch = 128`):** `337.1 ms` (within 8.8 ms of
   `u512`) at the lowest Metal peak (`224.9 MiB` / `235.8 MB`, well under the
   730 MB Mac handler cap).
3. **`Metal` linked at `n_gpu_layers = 0` is strictly worse than `GGML_METAL=OFF`:**
   `1,358.4 ms` and `255.0 MiB` peak vs `1,068.3 ms` and `176.0 MiB` on CPU-only.
   This reproduces and explains why `M-2026-11-24` observed slower timings when
   Metal was linked at `n_gpu_layers = 0`.
4. **Numerical agreement (`MODEL-05`, limit <= 0.01) and determinism (`DEC-03`):**
   every Metal-vs-CPU pair passed `MODEL-05` with wide margin
   (`max_abs_diff = 0.001149` to `0.001704`, **100% `argmax` agreement**), and
   every configuration was bit-exact across 3 repeats (`0.00e+00`).

## 4. Experiment C: Floor iPad Air M3 `GGML_BLAS=ON` vs `GGML_BLAS=OFF` (app process)

**Method.** Two signed iOS bundles of `HandlerMemoryProbe.app` built from the
exact same `llama.cpp b12110` revision (`GGML_METAL=OFF`), differing only in
`GGML_BLAS=ON` (Apple Accelerate) vs `GGML_BLAS=OFF` (`libggml-cpu.a` only,
still linking Accelerate for `vDSP`). Both ran fresh processes per case on the
floor iPad Air M3 (`iPad15,3`) over Wi-Fi against the same staged
`pico-t-Q8_0.gguf` (`n_ctx = 1024, n_batch = 512, n_seq_max = 2, n_outputs_max = 2,
threads = 4, reuse = seqcp`). Footprint values below are **MiB** (with decimal
MB in parentheses for peaks).

| Case | `load_ms` | `pfx_ms` | `q_med` | `item_ms` | `after_ctx` (MiB) | `end` (MiB) | `peak` (MiB / MB) | `DEC-03` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `blas-s256-f1-u64` | 46.1 | 928.8 | 186.6 | 1,115.9 | 72.0 | 113.0 | 113.1 / 118.6 | 0.00e+00 |
| `noblas-s256-f1-u64` | 40.7 | 1,798.8 | 341.8 | 2,141.2 | 71.9 | 87.5 | 87.6 / 91.9 | 0.00e+00 |
| `blas-s256-f10-u64` | 46.6 | 937.1 | 184.7 | 2,817.3 | 72.1 | 113.2 | 113.4 / 118.9 | 0.00e+00 |
| `noblas-s256-f10-u64` | 48.5 | 1,895.6 | 368.9 | 5,593.4 | 72.0 | 87.7 | 87.8 / 92.1 | 0.00e+00 |
| `blas-s512-f10-u64` | 45.0 | 1,700.7 | 189.6 | 3,616.2 | 72.1 | 113.4 | 113.5 / 119.0 | 0.00e+00 |
| `noblas-s512-f10-u64` | 46.4 | 3,664.4 | 380.0 | 7,520.7 | 72.1 | 87.9 | 89.0 / 93.3 | 0.00e+00 |
| `blas-s256-f10-u128` | 47.2 | 778.2 | 163.2 | 2,385.1 | 72.0 | 119.8 | 120.0 / 125.8 | 0.00e+00 |
| `noblas-s256-f10-u128` | 47.9 | 1,909.7 | 372.1 | 5,700.5 | 71.9 | 94.1 | 94.3 / 98.9 | 0.00e+00 |

**Findings:**

1. **Direct proof of the `ggml-blas` steady retention (`25.6 MiB` / `26.8 MB`):**
   removing `libggml-blas.a` reduces both `end` and `peak` footprint by
   `25.5–25.7 MiB` (`113.4 -> 87.8 MiB` at `u64`, `120.0 -> 94.3 MiB` at `u128`),
   and eliminates the `249` CPU/BLAS graph splits logged by `sched_reserve`
   (`splits = 1` without BLAS).
2. **Cost on Q8_0:** without BLAS (no Apple AMX `cblas_sgemm`), Q8_0 slows by
   **1.92x to 2.39x** (`2,817 -> 5,593 ms` for 10 filters `s256`,
   `1,116 -> 2,141 ms` for 1 filter `s256`). This validates both why R1 keeps
   `GGML_BLAS=ON` while handler headroom permits, and why `O07` requires a
   native ARM dotprod/repacked kernel rather than simply turning BLAS off on Q8_0.
3. **Conformance checks:** `TOK-01` matched `10/10`, `DEC-02` matched `100%`,
   and `DEC-03` repeat-to-repeat diff was `0.00e+00` in both builds.
4. **Cross-backend `MODEL-05` note:** `max |p_noblas - p_blas|` reached
   `0.024555` (`s256-f10-u64`) and `0.031377` (`s512-f10-u64`) — above `0.01`,
   while `argmax` agreed on 10/10 filters — because Accelerate BLAS dequantizes
   Q8_0 to FP32 GEMM whereas `ggml-cpu` runs quantized NEON dot products. Any
   future backend swap (`O07`) must therefore re-verify `MODEL-05` against the
   PyTorch reference and not assume sub-0.01 parity with BLAS.

## 5. Experiment D: 33.4 inside the real `SafariWebExtensionHandler` on iPad Air M3

**Method.** The signed `HandlerMemoryProbe.app` + `HandlerMemoryProbeExtension.appex`
(`GGML_METAL=OFF, GGML_BLAS=ON`) was enabled in iPadOS Safari Settings with
`example.com` allowed. The page content script (`entry_point=content-script`)
invoked `idle` and then the `33.4` engine suite against `pico-t-Q8_0.gguf`
staged in `group.org.unpolar.HandlerMemoryProbe/Library/Caches/`. Because
`devicectl device copy from --domain-type appGroupDataContainer` fails with
CoreDevice error 7000 / remote-services error 11007 (matching
[M-2026-11-10](../2026-11-10-extension-memory-probe/REPORT.md)), an export-only
containing-app update copied the raw App Group `*.jsonl` files byte-for-byte to
`Documents/export/` after the suite completed.

### 5.1 Per-process Jetsam limit and headline step breakdown [measured]

Every event in [`evidence/ipad-33-4-probe.jsonl`](evidence/ipad-33-4-probe.jsonl)
(`pid = 2394, 2401, 2487`) satisfies `phys_footprint + limit_bytes_remaining =
188,743,680` bytes (**exactly `180.00 MiB` / `188.74 MB`**).

Headline case **`handler-s256-f10-u64`** (`pid = 2401`, `entry_point = content-script`,
10 Polish filters, `s256`, `n_ctx = 1024, n_ubatch = 64, threads = 4, reuse = seqcp`):

| Step | `phys_footprint` (MiB / MB) | `ledger_phys_footprint_peak` (MiB / MB) | `limit_bytes_remaining` (MiB / MB) | Timing / note |
|---|---:|---:|---:|---|
| Idle (`engine-start`) | 2.77 / 2.90 | 2.80 / 2.93 | 177.23 / 185.84 | Handler live in Safari |
| `model-loaded` (`mmap`) | 12.96 / 13.58 | 15.10 / 15.83 | 167.04 / 175.16 | `load_ms = 766.55 ms` (cold) |
| `context-created` | 68.46 / 71.78 | 68.47 / 71.80 | 111.54 / 116.96 | `ctx_ms = 20.52 ms` |
| `prefix-decoded` | 107.74 / 112.97 | 107.88 / 113.12 | 72.26 / 75.77 | `pfx_ms = 967.08 ms` |
| Max during `decoded` (10 filters) | **107.77 / 113.00** | **107.89 / 113.13** | **72.23 / 75.74** | `q_med = 192.51 ms`; `item_ms = 2,924.17 ms` |
| After `llama_free` + `llama_model_free` | **5.70 / 5.98** | 107.89 / 113.13 | **174.30 / 182.76** | `status = 0`; BLAS buffer released |

**Conformance & comparison against the iPad app process:**

- **Pass against 33.4 rule:** handler peak **`107.89 MiB` (`113.13 MB`)** is
  **`16.87 MB` below the `130 MB` product cap** and **`72.11 MiB` (`75.61 MB`)
  below the measured `180.00 MiB` (`188.74 MB`) Jetsam limit**, and is actually
  `5.5 MiB` *lower* than the app-process peak (`113.4 MiB` / `118.9 MB`) because
  the appex does not load UIKit.
- **Latency:** `2,924.2 ms` for 10 filters `s256` inside the Safari handler vs
  `2,817.3 ms` in the app process (`+3.8%`).
- **Bit-exact agreement:** `max |p_handler - p_app| = 0.00e+00` across all 10
  filters; `TOK-01 = 10/10`; `DEC-02 = 100%`.
- **Clean release on unload:** `llama_free` + `llama_model_free` returned
  `phys_footprint` to `5.70 MiB` (`5.98 MB`), proving the 25.6 MiB BLAS work
  buffer is reclaimed when the context is destroyed and does not leak across
  reloads.

### 5.2 Known harness defect found in calls 2–8 of the in-process `33.4` suite

In the archived `probe.c`, `static int g_fixture_count = 0;` is never reset at
entry to `probe_main`. When `handler.m` called `probe_main` eight times in the
same handler process (`pid = 2401`), call 1 (`handler-s256-f10-u64`) started
cleanly at `0 -> 10` fixtures, while calls 2–8 accumulated fixtures
(`20, 30, 31, 0 [missing f15], 41, 51, 61`). Therefore:

- Call 1 (`handler-s256-f10-u64`) is the sole valid single-item timing and
  fixture-count measurement from this `33.4` run.
- Calls 2–8 remain valid **stability and memory stress evidence**: across 8
  consecutive load/decode/free cycles up to 61 accumulated filters and
  `n_ubatch = 128` (`max_fp = 107.33 MiB` / `112.54 MB`), `pid = 2401`
  survived with `status = 0`, peak never exceeded `107.89 MiB`, and post-free
  footprint stayed at `5.69–6.11 MiB`.
- Future `bench/` or harness reuse of `probe_main` inside a long-lived process
  must reset `g_fixture_count = 0` and free `g_fixtures` between invocations.
