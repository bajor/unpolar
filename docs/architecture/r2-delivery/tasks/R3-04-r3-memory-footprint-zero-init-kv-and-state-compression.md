---
type: Issue
id: "R3-04"
trail: R3-CORE
release: R3
repository: github.com/bajor/unpolar-inference
depends_on: ["R3-01"]
owner_gate: false
execution_host: "linux-opt-host"
required_devices: ["linux-opt-host"]
status: Deferred
---
# R3-04. Memory footprint, zero-init elimination, tight logit bounds, and drift-bounded KV/GDN state compression (iOS `078p` primary + portable `Page16K`/`Page4K` arena)

**[user requirement, 2026-12-27 UTC; swapped to R3 Apple-first by [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md); Deferred to R3; [ADR-0091](../../adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md); R3 Pillar 4a]**
Reduce peak memory (`M2`, expanding iOS `cap_headroom_mib` under `124 MiB` /
`< 115 MiB` real-load gate `078p` while keeping `Alignment::Page16K` and
`Alignment::Page4K` parameterized for future R4 Android/Windows/Linux targets)
and reinvest freed headroom into faster micro-batching (`n_ubatch`) using the
memory and precision techniques cataloged in
`github.com/bajor/open-source-inference-engines`. **Execution order ([section
38.1.1](../../38-r4-engine-optimization.md#3811-r3-north-star-ranked-4-pillar-priority-order-and-open-source-inference-engines-filter-playbook)):**
exhaust zero-drift memory wins first (Steps 1, 2, and 4: `memset` elimination
`#32043`, view-parent reuse `#34030`, 1-question `n_seq_max = 1` fast path)
**before** attempting drift-sensitive KV quantization or FP16 GDN state (Step 3).

## Read first

- [Task R3-01](R3-01-r3-engine-optimization-catalog-and-profiling-gate.md)
- [Section 38](../../38-r4-engine-optimization.md)
- [docs/specs/hardware-tcb.example.yaml](../../specs/hardware-tcb.example.yaml)
- [Gate catalog (`OPT-01`, `OPT-GUARD-01`, `CLASS-01`, `TCB-01`, `PERF-13`, `MODEL-05`, `FORM-01`, `FORM-02`)](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Zero-init (`memset`) elimination & Static Arena / view-parent reuse:**
   - Audit and eliminate unnecessary eager zeroing of graph metadata, KV cache,
     and scratch buffers (`llama.cpp T6` #34030 view-parent in-place reuse,
     `llama.cpp T11` #32043 graph metadata without zeroing, `crabml T5`,
     `LiteRT-LM T19`, `uzu T42`, `ExecuTorch T17/T29`), and evaluate sparse /
     on-demand KV page commitment (`uzu T17`), proving zero cross-item state
     leakage under `EngineSessionIsolation.tla` (`FORM-01`) and `Miri`/`Kani`
     (`FORM-02`).
2. **Minimal logit reservation & `n_ubatch` headroom reinvestment:**
   - Ensure graph reservation allocates only the single decision readout row
     (`n_outputs_max = 1`, sliced option-code `lm_head` only: `llama.cpp T8`,
     `ExecuTorch T8`, `Cactus T10`, `MLC LLM T6/T8`, `uzu T18`, `LiteRT-LM T31`)
     and measure whether freed arena bytes safely admit larger `n_ubatch`
     (e.g., `128`) within `115 MiB` real-load gate `078p`.
3. **Drift-bounded KV cache quantization & GDN/conv state precision:**
   - Evaluate quantized KV cache (`Q8_0` K-only and K+V, optional group
     Hadamard rotation: `MNN T9`, `ChatLLM.cpp T5`, `ik_llama.cpp T13`,
     `ExLlamaV2 T11`, `ExLlamaV3 T10`, `Betelgeuse T13`, `dotLLM T14`,
     `ExecuTorch T23`, `uzu T13`) and `FP16` GDN / conv1d state with single
     rounding (`MNN T11`, `ChatLLM.cpp T7`, `ExLlamaV3 T16`, `MLC LLM T19`),
     enforcing strict `MODEL-05 <= 0.01` probability drift across EN and PL
     longest prompts.
4. **Single-question `n_seq_max = 1` fast path / partial state snapshots:**
   - Benchmark avoiding the second GDN sequence slot (`~19.27 MiB`) when a
     domain filter has exactly 1 active question (`llama.cpp T44`, `MLC LLM
     T30`, `LiteRT-LM T11`), verifying Static Arena plan selection, `TCB-01`
     compliance, and preserved `Alignment::Page16K` / `Alignment::Page4K`
     parameterization (zero hardcoded `4096`/`16384` constants).
5. **Parallel trial execution (`next-ticket-r3` / `OPT-GUARD-01`), `opt/linux-frontier` integration & 3-repo docs:**
   - Execute each `OPT-R3-<nnn>` candidate in an isolated `git worktree` via
     `opt-hillclimb` and `cargo xtask opt-trial` (primary crate scope:
     `crates/unpolar-arena`, `crates/unpolar-core`, `crates/unpolar-ggml-runtime`
     state layout; `FORM-01` + `FORM-02` under `formal-lock`, serialized bench
     under `bench-lock`), auto-merging Linux-verified Pareto winners onto
     `opt/linux-frontier` for authoritative Apple `TCB-01` / `078p` promotion
     in `R3-07b`, updating `formal/hardware-tcb.yaml` citations (`BUDGET-03`),
     archiving dated rejection records, and documenting every merged winner
     across `unpolar-inference`, `unpolar-architecture`, and
     `unpolar-performance` ([ADR-0094](../../adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md)).

## Verification and acceptance

- Every adopted memory optimization passes `OPT-01`, `CLASS-01` (`--mode
  linux-screening` -> `--mode full-models` in `R3-07b`), `TCB-01`, `FORM-01`,
  `FORM-02`, `MODEL-05` (`<= 0.01` drift), `PERF-13`, `078p` real-load
  pressure on `floor-mobile`, and `x86_64-unknown-linux-gnu` arena/page-alignment
  portability tests (`Alignment::Page16K` and `Alignment::Page4K`).
- Rejected candidates retain dated measurement records.

## Stop conditions

Do not start before `R3-01` is owner-approved. Never relax `MODEL-05` (`0.01`)
or `124 MiB` / `< 115 MiB` real-load caps to force an optimization through.
