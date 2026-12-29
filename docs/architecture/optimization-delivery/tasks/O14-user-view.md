---
id: "O14"
trail: O
repository: github.com/bajor/unpolar
depends_on: ["O12", "ENG-05b", "078c"]
# Soft optional pre-cutoff inputs (paused if R2 ENG-04 has not started by 2027-03-01, ADR-0085): O10, O11, O13
status: Planned
week: "after O12, before the mid-2027 milestone; the owner sets the week (ADR-0075)"
---
# O14. Measure what the user sees

**Question.** With the adopted engine in the app, how fast do posts arrive
while scrolling, how many are decided before they leave the screen and
within the owner's 5 s, and what does a session cost in battery?

## Read first

- [Experiment 33.6](../../33-r1-experiments.md#336-item-arrival-rate-while-scrolling) and [33.8](../../33-r1-experiments.md#338-energy-of-a-sustained-inference-session)
- [ENG-05b](../../r2-delivery/tasks/ENG-05b-unpolar-rust-engine-cutover-and-uvocab.md) and [O12](O12-branch-work.md): `ENG-05b` cuts `github.com/bajor/unpolar` over from `BasalRuntime` to `UnpolarEngine.xcframework` + `.uvocab` v1, and `O14` pins the `O12`-optimized `DecisionKit` release on top of `ENG-05b`
- Card [079](../../r1-delivery/tasks/079-inference-performance-qualification.md) and [065a](../../r1-delivery/tasks/065a-r1-full-device-performance-baseline-before-r2.md): `item_latency_p95_max_ms` is the owner's 5,000 ms, with a 5 s timeout and a near-viewport lookahead window of 3 posts ([ADR-0057](../../adr/0057-five-seconds-per-post.md)), comparing against the frozen shipped-R1 baseline `B0-R1-065a` while consuming the `O12` Rust engine pinned into `github.com/bajor/unpolar` via `078c`'s release-bump workflow (`DEC-02`).

## Predict

The arrival rate (`items/min`) and dwell-time percentiles of ordinary scrolling
on X and Instagram, and the share of posts decided before they leave the screen
at `B0-R1-065a`'s and at the adopted `O12` Rust engine's latency.

## Deliver

1. On top of `ENG-05b`'s Rust engine cutover in `github.com/bajor/unpolar`, pin
   the adopted `O12` `DecisionKit` release via `078c`'s release-bump workflow
   (`REL-02`, `078c` pin bump).
2. 33.6 separately on X and Instagram on `floor-mobile`: arrival rate in
   `items/min` and dwell-time percentiles (`p50`/`p95`) of real scrolling,
   counts/timings only, never text.
3. The share of visible posts decided in time, at `B0-R1-065a` and with the
   adopted `O12` Rust engine, from the scroll session of PERF-02 separately on
   X and Instagram.
4. 33.8's sustained energy run (`2,100 s` on `floor-mac` using `caffeinate -dimsu`
   with unprivileged `IOPSCopyPowerSourcesInfo` 1% steps and Power Profiler,
   no `sudo` or `powermetrics`, and `Power Profiler` / `powerlog` + saturated
   `33.8` on `floor-ipad` per `perf/budgets.yaml` and section 29.7, verifying
   continuous
   on-device log timestamps) with the adopted `O12` Rust engine, against
   `B0-R1-065a`'s energy
   (Mac Metal vs. CPU reference comparison runs in
   [O15](O15-final-run.md) inside `unpolar-inference`; here measure `floor-mac`
   with up to 9 questions and `floor-mobile` with up to 3 questions inside the
   product app per [ADR-0066](../../adr/0066-three-ios-nine-macos-questions.md)).
5. The session's per-item p95 against the owner's 5,000 ms, and how many
   posts the default timeout and window leave undecided.

## Acceptance

A record covering both X and Instagram with the four measurements (including
`items/min` and dwell-time percentiles) and the share of posts decided within
the owner's 5 s.
