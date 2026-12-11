---
id: "078-bdd"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: []
verifies: "078"
status: Merged
merged_into: "078"
---
# 078-bdd. Behavioral spec for 078: Qualifying tier of the decision-runtime spike

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `078` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `078`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that
[078](078-decision-runtime-qualification.md) qualifies engine values only from
the production runtime in a real extension handler process on the two floor
devices (`floor-mobile` + `floor-mac`), including `0, 1, 3` (`floor-mobile`)
and `0, 1, 3, 9` (`floor-mac`) question counts ([ADR-0066](../../adr/0066-three-ios-nine-macos-questions.md))
plus section 33.13 Mac memory-pressure checks, and that every contract value
cites its record, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 078](078-decision-runtime-qualification.md) and the sources its
  Read first lists

## Behavior checks

Every behavioral check carries `@task-078`; B2 to B4, B8 and B9 also carry
`@REQ-EFFICIENCY`, and B7 `@REQ-RUNTIME-PROMPTS`.

- **B1.** Given a missing fixture file, a short row and a truncated file,
  one per run, when `bench/` runs, then each run fails loudly naming the
  defect.
- **B2.** Given the required floor devices (`floor-mobile` — floor iPad or
  floor iPhone, [ADR-0065](../../adr/0065-single-mobile-floor-device.md) — plus
  `floor-mac`), when the protocol runs
  through `BasalRuntime` inside the harness's Safari extension handler, then
  each case runs in a fresh process with three consecutive completions per
  shape, on the Mac once on the Metal build and once on the CPU reference
  (`@device`).
- **B3.** Given a run, when its dated measurement record is written, then it
  holds the footprint by step, the kernel peak, per-item latency with `0, 1,
  3` questions on `floor-mobile` and `0, 1, 3, 9` questions on `floor-mac`
  ([ADR-0066](../../adr/0066-three-ios-nine-macos-questions.md)), state reuse,
  the tokenizer rows, section 33.13 Mac 1,000 MiB memory-pressure headroom,
  every failure, and for the Mac the wired pages and option probabilities of
  both builds (`@device`).
- **B4.** Given a locked device, a missing kernel record, a watchdog
  timeout, a kill or a cap breach in a configuration, when the run meets it,
  then that configuration stops and is recorded as failed, with no retry
  (`@device`).
- **B5.** Given a record from an app process instead of an extension
  handler process, when the qualification reads it, then it qualifies no
  configuration.
- **B6.** Given a tuple whose tokenizer bytes differ from its manifest
  digest, when the production runtime in the harness's extension handler
  loads it on each floor device, then the load is refused, as task 068
  requires on the device (`@device`).
- **B7.** Given each floor device, when the production runtime in the
  harness's extension handler decides a fixture item from a reused state and
  again from each prompt's first token, then each filter's probabilities
  differ by at most 0.01, as MODEL-05 and task 072 require (`@device`).
- **B8.** Given the floor Mac, when each item's placement is read from task
  069's `cb_eval` probe in cases of their own and the handler's GPU time
  from the other cases, then on the Metal build every weight matrix
  multiplication runs in an `MTL0` buffer and the GPU time rises during each
  item and not while idle, on the CPU reference neither signal appears, and
  no latency, footprint or agreement row comes from a probe case (`@device`).
- **B9.** Given fixture Mac records with a missing GPU-execution signal, a
  Metal p95 with `1, 3 and 9` questions not lower than the CPU reference's, and a
  probability more than 0.01 from the reference's, one per record, when the
  qualification reads each, then it stops the Mac release for the owner's
  choice, and `contract/profiles.yaml` still names the Metal build.

## Architecture checks

- **A1.** Given each value the task wrote into `contract/profiles.yaml`,
  when BUDGET-03 runs, then it cites an existing measurement record, and a
  value without one fails.
- **A2.** Given `contract/profiles.yaml` before and after the task, when the
  caps are compared, then none was raised.
- **A3.** Given a local `bench/` run of `unpolar-inference` and a concurrent
  local canary step targeting the same floor device simultaneously, when both
  start, then the second waits on task `017a`'s shared per-device OS lockfile
  until the first releases it (`@device`; cross-repo GitHub Actions `device-lab`
  queue contention runs in `078a-bdd` A4 once `017b` provisions `device-lab`).

## Seeded deviations

On disposable branches:

- Let a truncated fixture file pass: B1 fails.
- Count an app-process record as qualifying: B5 fails.
- Take the Mac latency rows from the probe cases: B8 fails.
- Qualify a Mac record whose Metal p95 equals the reference's: B9 fails.
- Write `n_ctx` without a citation: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B9, A1 to A3 and the deviations above. A required device that stays
unavailable is recorded as unavailable, never as passed.
