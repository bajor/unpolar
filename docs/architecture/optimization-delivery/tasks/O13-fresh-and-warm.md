---
id: "O13"
trail: O
repository: github.com/bajor/unpolar-inference
depends_on: ["O01"]
status: Planned
week: "T19, 2027-04-12"
---
# O13. Make the first item cost what a warm one costs

**Question.** Why is a fresh handler process about 14% slower, how long does
the handler keep the model, and can a short decode at start move that cost
before the first item?

## Read first

- [Section 34.5](../../34-inference-optimization.md#345-leads) lead 6 and [dotLLM, T21](https://github.com/bajor/open-source-inference-engines/blob/main/analyses/kkokosa--dotllm.md#t21-rozgrzewka-jit-przy-starcie-serwera-i-opcjonalny-native-aot)
- [Experiment 33.9](../../33-r1-experiments.md#339-handler-lifetime-with-the-model-resident): how long the handler keeps the model

## Predict

The part of the 14% that is page faults on the mapped weights, and the part
a warm-up decode removes.

## Deliver

1. The first and the second item of fresh processes, with page-in counts.
2. A warm-up decode of a few tokens after the model loads, and M1 of the
   first item with and without it, with its energy cost.
3. The handler's lifetime with the model resident across idle gaps on
   `floor-mobile` (33.9).

## Acceptance

A record with the decomposition, the warm-up result and the owner's decision.
