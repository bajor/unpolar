---
type: ADR
status: Accepted
amends: "0071, 0074, 0075, 0081"
amended_by: "0083 (withdraws deterministic inference; MoE refusal still stands on mmap, caps, page faults, Static Arena and scope)"
---
# ADR-0082: Dense models only; no mixture of experts (MoE) from R2

**Amended on 2026-12-24 UTC by [ADR-0083](0083-withdraw-deterministic-inference.md):** the deterministic-inference requirement (point 5 under *Why* and the determinism gate in *Consequences*) is withdrawn; the dense-only rule remains in force for the other five reasons.

## Context

**[user requirement, 2026-12-24 UTC]** The owner decided that from R2 the
engine imports and runs only dense models, never mixture-of-experts (MoE)
models, for the reasons below, and asked for the rule to be enforced at
import and explained where it applies.

A dense model uses all of its weights for every token. An MoE model splits
each feed-forward block into `E` experts and a router; each token runs only
its top `k` experts, so a token computes with a fraction of the weights while
the file still holds all `E` experts.

Facts this decision rests on:

- **[verified, section 30.1]** `basal-omni-pico` and `pico-t` are dense:
  24 layers (18 Gated DeltaNet, 6 attention), hidden size 1,024.
- **[verified, sections 29.3 and 36.2]** Weights load only through a
  read-only file mapping (`mmap`), and the artifact caps count every byte of
  the file: `<= 572 MiB` on `ios-decision`, `<= 858 MiB` on `macos-decision`.
- **[verified, section 36.2 class 4]** The workload is a prefill and a
  one-token readout: a post of up to 1,200 characters plus a filter, with
  at least 600 tokens of `n_ctx` reserved for the post, and one option code
  read out.
- **[verified, llama.cpp `b12110` `src/llama-arch.cpp` and
  `ggml/include/ggml.h`]** GGUF marks an MoE model by its own architecture
  name (for example `qwen35moe` next to dense `qwen35`), by seven metadata
  keys of the form `<arch>.*expert*count` (`expert_count`,
  `expert_used_count`, `expert_shared_count`, `expert_group_count`,
  `expert_group_used_count`, `attention.value_expert_count`,
  `attention.value_expert_used_count`), and by tensors named
  `blk.N.ffn_gate_inp` (the router), `blk.N.*_exps` (for example
  `ffn_up_exps`, `attn_v_exps`) and `blk.N.ffn_*_chexps`, each followed by a
  `.weight` or `.bias` suffix in the file. The expert product is the ggml
  operator `GGML_OP_MUL_MAT_ID`.

## Decision

1. **Dense only [user requirement].** From R2, every model the engine runs
   on any profile is dense: the bundled defaults, the project's R3 releases
   and every user import (`REQ-USER-MODELS`). A model with routed experts is
   refused at import with its own reason code and never replaces the active
   tuple (`REQ-MODEL-ATOMIC`). R1 is unchanged: its bundled `pico` and
   `pico-t` are already dense.
2. **What counts as MoE [design choice].** A GGUF is MoE when any one of
   these signals holds, read from its header and tensor index:
   - its `general.architecture` is on the engine's list of known MoE
     family names (for example `qwen35moe`), a list that only names the
     refusal and admits nothing;
   - a metadata key of the form `<arch>.*expert*count` is greater than 0;
   - a tensor's base name (between `blk.N.` and the `.weight` or `.bias`
     suffix) starts with `ffn_gate_inp` or ends with `_exps` or `_chexps`.

   The MoE check runs before BYOM-02's refusal of an architecture outside
   its allowlist, so an MoE model gets the MoE reason code. BYOM-02's
   operator allowlist excludes `GGML_OP_MUL_MAT_ID`, which the routed expert
   matrices (`*_exps`) use, as a second barrier.
   Whether Core ML imports are admitted at all is open in BYOM-01
   (section 36.4 question 2); if they are, BYOM-01 applies this rule to the
   architecture the manifest declares and gives it a gate.
3. **Where it is enforced.** `StaticAdmissionValidator` in
   `github.com/bajor/unpolar-inference` refuses the model before any weight
   is mapped, `decisions qualify` reports the same code to model authors,
   and the app shows the reason (gate `MODEL-03`, card
   [BYOM-06](../r2-delivery/tasks/BYOM-06-dense-only-admission.md)). The
   criterion is class 8 of
   [section 36.2](../36-custom-model-verification-and-import.md#362-hard-qualification-criteria-unpolar-performance-unpolar-inference-unpolar).
4. **The Rust core builds no MoE path [design choice].** No forward graph,
   router, expert dispatch or expert-aware arena plan is built in R2
   (ADR-0075 decision 3 lists the graphs the core owns).

## Why

1. **`mmap` saves nothing for MoE on this workload [design choice; the
   coverage is an assumption].** The hoped-for gain of MoE under `mmap` is
   that untouched experts stay on disk. A prefill of hundreds of tokens
   routes each token to its own `k` experts, so nearly every expert of every
   layer is touched. Example with uniform routing, `E = 64`, `k = 8`: all
   600 tokens of a post that fills the reserved allowance skip a given
   expert with probability `(1 - 8/64)^600 = 0.875^600`, about `1.6e-35`; a
   short post of 50 tokens skips it with probability `0.875^50`, about
   `1.3e-3`, and the posts of one browsing session together read nearly
   every expert. Real routing is not uniform **[assumption, unmeasured]**,
   but it would have to leave whole experts unused across every post to
   help. The resident set is then the whole file, as for a dense model.
2. **The caps count total bytes, not active bytes [design choice].** The
   file caps and the clean-page budget apply to all experts. At the
   `572 MiB` iOS cap an MoE model computes each token with only `k/E` of
   its expert feed-forward bytes, while a dense model of the same size uses
   all of its bytes; embeddings, attention, the router and any shared
   experts run for every token in both. Whether that
   loses quality for filter decisions is unmeasured **[assumption]**, and
   R2 needs no compute saving: the dense `pico-t` is the model the latency
   budget is measured on (section 34).
3. **Memory pressure behaves worse [design choice].** When iOS reclaims
   clean mapped pages, a dense model re-reads its weights in layer order. An
   MoE model re-reads experts in an order the router chooses per token, so
   page faults are scattered. Near the `124 MiB` handler cap and the
   governor thresholds (section 29.9), that means more random flash reads
   inside the 5,000 ms item budget **[assumption, unmeasured]**.
4. **Static memory planning and formal checks [design choice].** The
   Static Arena (ADR-0080) plans every live tensor before `eval_item`.
   Routing makes the number of tokens each expert receives data-dependent,
   so the plan needs worst-case bounds per expert and new `verify_plan`,
   `Kani` and `TCB-01` cases. Dense layers have fixed shapes.
5. **Deterministic inference [design choice].** Section 35 requires
   repeatable readouts. Top-`k` routing needs a stable rule for ties between
   router scores, and a one-bit difference in a score can select a
   different expert, which is likely to move a probability by more than
   rounding does **[assumption, unmeasured]**.
6. **Engine and training scope [design choice].** Each architecture family
   needs a forward graph in the Rust core (ADR-0075), and the R3 pipeline
   trains LoRA adapters on the linear layers of a dense decoder (section 8).
   MoE adds a router, expert dispatch, load-balancing losses and per-expert
   adapters to both, for no gain R2 or the mid-2027 milestone needs.

## Consequences

- Section 36.2 gains criterion class 8, and `REQ-USER-MODELS` names the
  dense-only rule.
- `MODEL-03` gains seeded MoE fixtures, one per signal of decision 2 and
  one cut from a real `qwen35moe` header, each refused with the MoE reason
  code, and a graph needing `GGML_OP_MUL_MAT_ID` refused by the operator
  allowlist.
- Section 8.8 starts R3 tuning only from dense models.
- Card [BYOM-06](../r2-delivery/tasks/BYOM-06-dense-only-admission.md) in
  `github.com/bajor/unpolar-inference` delivers the check;
  [BYOM-05](../r2-delivery/tasks/BYOM-05-qualify-reference-non-basal-models.md)
  adds an MoE candidate to its negative device suite.
- Section 36.4 question 2 keeps its open part (which dense families beyond
  `qwen35`); MoE families are no longer candidates.
- To lift the rule, a later ADR must show measured floor-device evidence
  that an MoE model within the caps keeps the memory, latency and
  determinism gates and decides filters at least as well as `pico-t`.

Acceptance: an MoE GGUF fixture with any one signal of decision 2 is refused
by `StaticAdmissionValidator` and `decisions qualify` with the MoE reason
code before any weight is mapped; a dense fixture of the same size passes
this check; R1 cards and gates are unchanged.
