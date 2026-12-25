---
type: Issue
id: "BYOM-06"
trail: BYOM
repository: github.com/bajor/unpolar-inference
depends_on: ["BYOM-02"]
status: Deferred
release: R3
---
# BYOM-06. Dense-only admission: refuse mixture-of-experts (MoE) models

**[user requirement, 2026-12-24 UTC]** From R3 (BYOM) the engine imports and runs
only dense models
([ADR-0082](../../adr/0082-dense-models-only-no-moe.md), criterion class 8
of [section 36.2](../../36-custom-model-verification-and-import.md#362-hard-qualification-criteria-unpolar-performance-unpolar-inference-unpolar)).
This card adds the refusal to the engine's static admission, its operator
allowlist and its qualification CLI, so no MoE model reaches `mmap`, the
Static Arena or the device probe.

## Read first

- [ADR-0082](../../adr/0082-dense-models-only-no-moe.md): decision 2 defines
  the MoE signals; its Why section explains the refusal
- [BYOM-02](BYOM-02-generalized-decision-contract-and-cli.md):
  `StaticAdmissionValidator`, the GGUF architecture and operator allowlist,
  and `decisions qualify`, which this card extends
- [MODEL-03 and MODEL-08](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Add the list of known MoE family names (for example `qwen35moe`) next to
   BYOM-02's architecture allowlist; the list only names the refusal and
   admits nothing.
2. In `unpolar-admission`, make `StaticAdmissionValidator` refuse a GGUF with
   reason code `model.architecture.moe` when any one MoE signal of ADR-0082
   decision 2 holds, reading only the GGUF header and tensor index, before
   any weight is mapped and before BYOM-02's unknown-architecture refusal:
   a known MoE family name; a metadata key
   `<arch>.*expert*count` greater than 0; or a tensor whose base name (between
   `blk.N.` and the `.weight` or `.bias` suffix) starts with `ffn_gate_inp`
   or ends with `_exps` or `_chexps`.
3. Exclude `GGML_OP_MUL_MAT_ID` from BYOM-02's operator allowlist as a second
   barrier behind the signals.
4. Make `decisions qualify` print the reason code, the signal that matched
   and a pointer to ADR-0082, and pass the code to `DecisionKit`, which
   `BYOM-04` shows as a readable refusal reason.
5. Raise `contract/VERSION` MAJOR for the new refusal (`MODEL-08`) and mirror
   the rule in `docs/r2-model-requirements.md`.

## Verification and acceptance

- Seeded fixtures, one per signal, each with no other signal: a known MoE
  family name; an `expert_count` key on a dense family; an
  `attention.value_expert_count` key; tensors `blk.0.ffn_gate_inp.weight`;
  tensors `blk.0.ffn_up_exps.weight`; tensors `blk.0.ffn_up_chexps.weight`.
  Each is refused with `model.architecture.moe` by `StaticAdmissionValidator`
  and by `decisions qualify`, and the test asserts that the tensor data
  region is never mapped.
- One fixture is the header and tensor index cut from a real published
  `qwen35moe` GGUF (no weights), so the patterns are tested against real
  names, not names the fixtures were written from.
- A synthetic graph that needs `GGML_OP_MUL_MAT_ID`, given directly to the
  operator allowlist check, is refused (the core builds no MoE graph).
- A dense fixture of the same file size passes this check, and a dense model
  with `expert_count = 0` is not refused.
- `make check` passes; `cargo xtask check-formal` covers the new GGUF
  header and tensor-name parsing (`FORM-02`, correctness-first without `--fast`
  per [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)).

## Stop conditions

Stop and report if a family the R3 allowlist needs mixes dense and expert
layers in a way these signals cannot tell apart; that needs an owner
decision, not a widened rule.
