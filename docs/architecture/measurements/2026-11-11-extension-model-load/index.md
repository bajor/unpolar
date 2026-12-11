# Measurement M-2026-11-11: model memory in the Safari extension handler

**What:** the second handler probe. It measured the per-process limit
directly, how model files count against it, Core ML compute units and
llama.cpp with `basal-omni-pico` inside the `SafariWebExtensionHandler`
process, on the three floor devices.

**Status:** incomplete working report. Every P0 case was attempted on all
three devices. Mac P1, iPhone P1, the entitlement test (Q7) and the sustained
run (Q8) were not run. No model quality was measured: inputs were synthetic.
Interpretation: [section 29](../../29-device-performance.md) (caps, ledger,
validation) and [section 30](../../30-inference-placement.md) (backends,
settings, lifecycle).

Devices: iPhone Air (`iPhone18,4`, iOS 27.2 `24B119`), iPad Air 11-inch M3
(`iPad15,3`, iPadOS 26.6.2 `23G90`), MacBook Air M4 16 GiB (`Mac16,12`,
macOS 26.5.2 `25F84`, on AC power). Xcode 26.6 (`17F113`), iOS and macOS 26.5
SDKs, llama.cpp `b12110`, coremltools 9.0. MB = 1,000,000 bytes.

## Results used by the architecture

All rows are **[measured]** unless tagged. Evidence paths are relative to the
spike folder below.

| Question | Result | Evidence |
|---|---|---|
| Mobile per-process limit | 188,743,680 bytes (180 MiB) on both mobile devices **[computed: idle `phys_footprint` + `limit_bytes_remaining`]**. Kernel `memorystatus` records confirm `per-process-limit` kills of the handler (iPad ramp; four iPhone pico runs, footprint at kill 184,322 to 187,938 KB) | `evidence/iphone-air/pico-termination-confirmed.jsonl`, `evidence/ipad-air-m3/q1-system-filtered.ndjson:982` |
| `os_proc_available_memory()` in the extension | Returned the same value as `limit_bytes_remaining` (186,104,232 bytes on iPhone, 186,465,648 on iPad), not 0 | `evidence/iphone-air/coreml-1794390802108649000.jsonl:2` |
| Mac limit | The kernel ledger reported 1,048,576,000 bytes (1,000 MiB) at idle, but a ramp to 2,152 MB was not killed. The terminating ceiling is unknown | `evidence/macbook-air-m4/coreml.jsonl:2` |
| Sampling error | Last 5 ms sample before an iPhone kill: 158.0 MB; kernel footprint at kill: 187,938 KB. Sampled maxima understate the true peak by up to about 30 MB | REPORT.md section 6 |
| Read-only mapped weights | Mapping the 812 MB pico file read-only and touching every page added 0.39 to 0.48 MB on every device. With it mapped, anonymous memory still reached 184.5 MB (iPhone) and 185.6 MB (iPad) | REPORT.md section 4 |
| Heap copy and private writes | Added the file size (33.6 and 134.3 MB for 32 and 128 MiB files); the 812 MB heap copy did not complete on mobile | REPORT.md section 4 |
| Metal no-copy buffer over a mapping | 14 to 40 MB during first use, 1.1 to 2.0 MB after 60 s | REPORT.md section 4 |
| Core ML target shape (`A-target`) | Compiled 29,498,546 bytes (batch 1) and 30,186,685 bytes (batch 8): 40,000-row vocabulary, int8 linear weights, 4-bit palettized embeddings | `evidence/setup/coreml-artifacts.jsonl` |
| Core ML on CPU (`cpuOnly`) | Completed on all devices. Footprint after load 3.5 to 4.7 MB; sampled peak while predicting 4.5 to 11.7 MB. Batch 1 x 128 tokens p50 3.2 to 3.6 ms; batch 8 p50 18.0 to 20.7 ms, p95 at most 24.2 ms. First load in a process 154 to 228 ms; load in a new process 4.7 to 31 ms | REPORT.md section 5 |
| Core ML on Neural Engine (`cpuAndNeuralEngine`) | Completed on all devices. Warm batch 1 p50 1.3 to 1.9 ms, batch 8 p50 9.6 to 10.2 ms. The first Neural Engine load of `A-target` took 1.5 to 2.8 s with a process peak of 100.4 to 101.6 MB (kernel ledger); later loads 24 to 50 ms at about 7 MB. On iPhone, the full-size control's neural memory was recorded as `neural_nofootprint` (43.0 MB), not in `phys_footprint` | REPORT.md section 5 |
| Core ML on GPU (`cpuAndGPU`, `all`), iPad only | `A-target` on GPU reached 124 to 187 MB sampled and was slower (batch 1 23.5 ms, batch 8 94 ms). The full-size control on GPU and `all` lost the handler before any prediction (163 to 186 MB) | `evidence/ipad-air-m3/coreml-all-1794399733919084000.jsonl` |
| Numerical validity | float16 conversion with the default float32 attention-mask minimum produced NaN outputs; the corrected `fp16safe` artifacts use a finite additive mask. Neural Engine outputs differed from CPU by at most 0.0018. P0 checked only the first output of each series; iPad P1 checked every output | REPORT.md section 11 |
| pico on iPhone and iPad (CPU, mapped) | Footprint after load 157 to 176 MB. Runtime buffers from llama.cpp's own log: compute 497 MiB reserved at microbatch 512 and 124 MiB at 128, KV cache 24 MiB, recurrent state 19 MiB per sequence. iPhone: all runs killed. iPad: 1 of 10 tuning runs completed (context 2,048, microbatch 128, peak 182.3 MB, prefill 256 tokens 473 ms); its rerun did not complete | REPORT.md section 6 |
| pico Metal on iPad | The corrected run selected the GPU but never returned first logits | REPORT.md section 6 |
| pico on Mac (CPU, mapped, repacking off, unified KV cache) | 1 sequence: after load 177 MB, peak 234 to 248 MB. 8 sequences: after load 325 MB, peak 390 to 414 MB. Prefill 256 tokens 345 to 358 ms, 512 tokens 626 to 648 ms; 8 x 128 tokens 1,217 ms; decode 73 to 74 tokens/s. First load of the session 4.9 s; later 0.30 s | REPORT.md section 6 |
| pico with weight repacking on (Mac) | 506 MiB of weights moved from the mapping into process memory: after load 977 MB, peak 1,009 to 1,165 MB, prefill 256 tokens 3.37 to 3.44 s | REPORT.md section 6 |
| pico with 8 sequences and a split KV cache | Each sequence received 256 tokens of context and `llama_decode` failed on a 512-token prompt | REPORT.md section 6 |
| Lifetime with a model resident (iPad) | Core ML `A-target` stayed loaded in the same process across sequential idle gaps of 1, 5, 15, 30, 60, 120 and 300 s with the page visible. Not a lifetime guarantee | REPORT.md section 7 |

**Correction, 2026-11-20 UTC.** Two summary rows above understate REPORT.md
section 6: the iPad footprint after load ranged from 136.8 MB (the completed
run at microbatch 128) to 176.4 MB, and repacking replaced 506 MiB of mapped
weights with a 761.88 MiB `CPU_REPACK` buffer. REPORT.md and its evidence are
unchanged.

## Not measured

Mac terminating ceiling; Mac Metal; iPhone P1 compute units and lifetime;
increased-memory-limit entitlement; sustained run, energy and thermal state;
background, locked and hidden-page states; tokenizer memory and real tokenized
text; whole-device memory and inference-service processes; model quality;
devices weaker than the three above; the cause of the iPad pico terminations
below the limit.

## Files

- [REPORT.md](REPORT.md): the measuring agent's report, copied unchanged
  (SHA-256 `aac12bc76e7dd4b0c9e7057097cc9f37fba8597493514efaabdd5e4168091548`).
- [STRATEGY-VALIDATION.md](STRATEGY-VALIDATION.md): its parameter summary,
  copied unchanged (SHA-256 `d95281cf0c3bc349fce2b43a633e5b51529b9232e64a9ff52827d72b5cf1997f`).
- Brief, probe project, tools and raw evidence (1,772 files, about 1 GB) stay
  in `/Users/m/repos/current/unpolar-spikes/extension-model-load/`, which is
  not under version control. The brief is `README.md` there (SHA-256
  `2f30c651c33d220f1158094765adbe8d4289c78545eff247afa344729b6c2993`);
  `tools/summarize.py` regenerates the report from the evidence.

Captured: 2026-11-11 UTC. Copied into this repository: 2026-11-11 UTC.
