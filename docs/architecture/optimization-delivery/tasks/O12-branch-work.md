---
id: "O12"
trail: O
repository: github.com/bajor/unpolar-inference
depends_on: ["O09"]
status: Planned
week: "T16 to T18, 2027-03-22"
---
# O12. Build the branch G1 chose

**Question.** How far can three weeks of the chosen branch move M1 and M2,
with M3 within 0.01?

## Read first

- The record of [O09](O09-gate-g1.md) and [section 34.6](../../34-inference-optimization.md#346-gate-g1-patch-llamacpp-or-write-an-engine)
- Every technique rated for unpolar: <https://bajor.github.io/open-source-inference-engines/unpolar/>

## Deliver, branch A (patches on llama.cpp)

1. The patches O09 ranked highest by predicted gain, one per change, for
   example a Gated DeltaNet update and read in one pass
   ([CTranslate2, T29](https://github.com/bajor/open-source-inference-engines/blob/main/analyses/opennmt--ctranslate2.md#t29-rekurencja-gateddeltanet-na-cpu-z-aktualizacją-stanu-i-odczytem-w-jednej-pętli))
   or dequantization in slices
   ([ExLlamaV3, T6](https://github.com/bajor/open-source-inference-engines/blob/main/analyses/turboderp-org--exllamav3.md#t6-rekonstrukcja-wag-powyżej-144-wierszy-w-plastrach-po-32-768-kolumn)).
2. Each patch with its own M1, M2, M3, `DEC-03` bit-repeatability check, and the
   build digests (PERF-08).

## Deliver, branch B (an engine of the project's own)

1. The `pico-t` forward pass in `bench/`: embeddings, the 24 layers, the
   final norm and the option-code readout, in C with Accelerate, mapping the
   GGUF weights read-only.
2. Parity with the stock engine on the MODEL-05 fixtures within 0.01 (and
   `DEC-03` bit-repeatability), layer by layer first, then the readouts.
3. M1 and M2 against B0 and against branch A's best patch. It reaches the
   app only as a second `DecisionEngine` in a DecisionKit release (REL-02).

## Acceptance

A record per patch or per milestone of the prototype (with `DEC-03`
bit-repeatability recorded), and the owner's decision on each.
