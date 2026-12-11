---
id: "O07"
trail: O
repository: github.com/bajor/unpolar-inference
depends_on: ["O04", "O06"]
status: Planned
week: "T11, 2027-02-15"
---
# O07. Compare an int8 product with dequantize-and-SGEMM

**Question.** With the ARM target of O06, is `ggml-cpu`'s Q8_0 product
faster than the BLAS path that dequantizes to F32 before `cblas_sgemm`, and
does it remove the 26.9 MB Accelerate scratch?

## Read first

- [Section 34.5](../../34-inference-optimization.md#345-leads) lead 1 and [`ggml-blas.cpp` at `b12110`](https://github.com/ggml-org/llama.cpp/blob/b12110/ggml/src/ggml-blas/ggml-blas.cpp)
- The ARM Q8_0 kernels in [`ggml-cpu/arch/arm/quants.c` at `b12110`](https://github.com/ggml-org/llama.cpp/blob/b12110/ggml/src/ggml-cpu/arch/arm/quants.c)
- [ExLlamaV3, T6](https://github.com/bajor/open-source-inference-engines/blob/main/analyses/turboderp-org--exllamav3.md#t6-rekonstrukcja-wag-powyżej-144-wierszy-w-plastrach-po-32-768-kolumn): dequantizing in slices to cap the buffer

## Predict

M1 and M2 for three builds: stock (BLAS), BLAS off with the O06 target, and
BLAS with dequantization in slices (`ExLlamaV3` T6, prioritizing bounded slice
dequantization first to eliminate the 26.9 MB Accelerate scratch). Accelerate
was 1.9 to 2.8 times faster than a build without it (30.2), measured without an
ARM target.

## Deliver

1. The three builds of the prediction, each with its digest, and M1, M2, M3
   (against `O07`'s / `unpolar-training`'s own PyTorch/CPU FP32 reference fixtures), and `DEC-03`
   bit-repeatability on `floor-mobile`.
2. If the int8 path loses on time but wins on memory, the margin it frees
   in MB, for O10.
3. The build change, if adopted, as a reviewed change to the build table of
   [section 30.2](../../30-inference-placement.md#the-llamacpp-build-is-part-of-the-envelope)
   and the contract's digests (PERF-08).

## Acceptance

A record with the three builds, `DEC-03` bit-repeatability pass, and the
owner's decision; the readouts of an adopted build within `0.01` of `O07`'s /
`unpolar-training`'s PyTorch / CPU FP32 reference under MODEL-05 (note: `M-2026-12-09` showed
`GGML_BLAS=OFF` differs from stock BLAS by `0.025–0.031` with 100% argmax match,
so non-BLAS Q8_0 kernels verify MODEL-05 against that CPU/PyTorch
FP32 reference).
