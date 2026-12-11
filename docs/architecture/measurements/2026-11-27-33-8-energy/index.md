# M-2026-11-27 experiment 33.8: energy of a sustained inference session

**Experiment:** [33.8](../../33-r1-experiments.md#338-energy-of-a-sustained-inference-session).
What does five minutes of inference with ten filters cost in battery on each
floor device, and can it be measured without a person?

**Result: measured on the floor iPhone, and the method needs two changes.**
A saturated session costs **30.8 battery points per hour**, so the five
minutes 33.8 asks about cost about **2.6 points**. The unattended capture
the method names **fails**. Two findings matter more than the energy number:
sustained per-item latency settles **1.30 to 1.37 times** higher than the
isolated measurement, and `ProcessInfo.thermalState` **lags that by ten minutes**, so
it cannot be the governor's early warning.

Captured 2026-11-27 UTC on iPhone Air (`iPhone18,4`), iOS 27.2.1 build
`24B156`, **unplugged, paired over the local network**, Low Power Mode off,
screen on, idle timer disabled. Inputs and tools:
[M-2026-11-26 harness](../2026-11-26-section-33-harness/index.md) with the
`energy` mode added to [`main.m`](source/main.m).

## 1. What ran

Two sessions, both the s256 fixture with ten filters at `n_ctx` 1,024 and
`n_ubatch` 64, looping items continuously:

| Session | Items | Duration | Sample interval | Outcome |
|---|---:|---:|---:|---|
| 1 | 72 | 6.3 min | 15 s | Completed; too short to read a battery delta |
| 2 | 350 | 33.1 min | 30 s | Completed; the energy row below comes from this one |
| 3 | 35 | 3.0 min | 30 s | **Aborted at 3 minutes**, see section 6 |

Each sample records `UIDevice.batteryLevel`, the battery state,
`ProcessInfo.thermalState` and whether Low Power Mode is on. Every sample in
both sessions reported `unplugged`, which is the condition
[29.7](../../29-device-performance.md) requires and that the 2026-11-26 run
could not meet.

## 2. Energy

**[measured]** Session 2, the only one long enough to resolve a change.

| | Value |
|---|---|
| Battery at start | 95.0 % |
| Battery at end | 80.0 % |
| Steps observed | 95 to 90 at 390 s, 90 to 85 at 990 s, 85 to 80 at 1,560 s |
| Rate, step to step | **30.8 points per hour** |
| Five minutes, derived | **about 2.6 points** |

**The rate is counted between steps, not across the run.** The counter moves
in 5-point steps, so the endpoint delta of 15.0 points over 1,986 s, which
gives 27.2 points per hour, is biased low: 390 s before the first step and
426 s after the last, **816 s of 1,986**, contain consumption that no step
counts. Measuring from the first step to the last removes both partial
windows: 10 points over 1,170 s, 30.8 per hour, which agrees with the
observed cadence of one step per 9.5 to 10 minutes. The earlier version of
this record published the 27.2 figure; review caught it.

**[limitation] `UIDevice.batteryLevel` moves in 5-point steps.** Session 1
read exactly 95.0 % at all 27 samples across 6.3 minutes, so it produced no
energy reading at all. **A five-minute run cannot be measured this way**,
which is what 33.8 asks for. Nor is "run longer and divide" enough on its
own: a run must be long enough to contain **at least two steps**, and the
rate must be counted from the first step to the last. A twenty-minute run
holds two steps at this load, which is one interval and therefore a single
measurement with no spread; thirty-five minutes holds three.

**[limitation] The load is saturated, not the one the budget is for.**
33.8's method says the harness "loops items at the 33.6 arrival rate", and
33.6 has not run. These sessions looped back to back at 10.6 items per
minute, a 100 per cent duty cycle, so 30.8 points per hour is the cost of
**continuous** inference. Real scrolling is intermittent, so this is a
ceiling for the draft energy budget and not the figure to adopt.

**[limitation] The screen was on.** Battery monitoring needs a live
`UIApplication`, so this mode carries a window and the display is lit for the
whole session. The 30.8 points per hour therefore includes the display and is
a second reason the figure is an **upper bound** on what inference alone
costs. The production handler has
no UI. Isolating the two needs Power Profiler, which section 3 could not run.

## 3. The unattended capture fails

**[verified]** 33.8 asks that one run try an unattended `xctrace` capture.
It cannot run here:

- `xctrace list devices` reports the floor iPhone under **Devices Offline**,
  although `devicectl` has a connected tunnel to it at the same moment.
- `xctrace record --template "Power Profiler" --device 00008150-001C744E1442401C`
  ends with `Timed out waiting for device to boot`.

The device is paired through CoreDevice over the local network, which
Instruments does not treat as attached. This is 33.8's own branch: **human
Power Profiler review becomes the release method**, and task 017a records it.
An alternative worth trying before accepting that is a cabled capture with
the battery disconnected in software, which this run could not do because a
cable charges the device and zeroes the reading.

## 4. Sustained latency, which is the larger finding

**[measured]** Mean item time per tenth of session 2, 350 items:

| Items | Mean item time |
|---|---:|
| 0 to 34 | 5,123 ms |
| 35 to 69 | 5,747 ms |
| 70 to 104 | 5,705 ms |
| 105 to 139 | 5,731 ms |
| 140 to 174 | 5,726 ms |
| 175 to 209 | 5,760 ms |
| 210 to 244 | 5,738 ms |
| 245 to 279 | 5,737 ms |
| 280 to 314 | 5,737 ms |
| 315 to 349 | 5,736 ms |

p50 **5,728 ms**, p95 **5,811 ms**, max 6,182 ms, 10.6 items per minute.

**It settles, it does not spiral.** Throughput falls during the first three
minutes and is then flat for thirty, at 1.12 times the first tenth. The
steady state is **5,728 ms against the 4,170 to 4,400 ms** the same shape
takes in a fresh single-item process
([M-2026-11-27](../2026-11-27-floor-iphone/index.md) section 1), so
**sustained cost is 1.30 to 1.37 times the isolated measurement**, against
the slowest and the fastest of those three fresh processes.

Session 1 shows the same ramp inside its 6.3 minutes: first quarter 4,093 ms,
last quarter 5,614 ms, 1.37 times.

**What this changes.** `item_latency_p95_max_ms` derived from single-case
runs understates what a user scrolling continuously sees by about a third.
The budget should be set from the steady state, not from a fresh process.

## 5. Thermal state lags, so the governor cannot use it

**[measured]** Session 2:

| Time | `thermalState` |
|---|---|
| 0 to 570 s | `nominal` |
| 600 to 1,860 s | `fair` |
| 1,890 s to end | `serious` |

Session 1, 6.3 minutes, reported `nominal` at **every** sample.

The throughput loss of section 4 is complete within about three minutes,
while `thermalState` first moves at ten minutes and reaches `serious` at
thirty-one. **The signal arrives after the damage.** A governor that waits
for `fair` ([29.5](../../29-device-performance.md)) will already have served
a third of its items at the degraded rate, and a five-minute session, which
is the shape 33.8 names, never leaves `nominal` at all.

**[design choice for the owner]** The governor should watch its own
throughput, which it already measures per item, and treat `thermalState` as
corroboration rather than as the trigger.

## 6. The third session died with the network tunnel

**[verified]** Session 3 was a repeat of session 2 and ended after 3.0
minutes and 35 items. The console carries
`The connection was invalidated. (com.apple.Mercury.error error 1001)`: the
local-network tunnel to the device dropped, and because
`devicectl device process launch --console` holds the process, the app died
with it. The host command itself sat for another 34 minutes before returning
0, so **an exit code of 0 from that command does not mean the session ran**.

Its battery reading is unusable for a second reason worth recording: the
5-point step boundary happened to fall inside those three minutes, which
yields an apparent 100 points per hour. A short window plus a coarse counter
can produce any rate at all, which is the same resolution problem as session
1 wearing the opposite sign.

**What this says about 33.15.** One of two attempted long unattended runs
died from a dropped tunnel, and the failure was silent at the host. An
unattended lab over wireless needs the runner to verify the evidence file
after each case, not the exit code, and to retry on a short run. The harness
checks this for device engine cases already; the energy mode now needs the
same check.

**[limitation]** Session 3 also began hot, inherited from session 2, so even
had it run it would not have been comparable to session 2, which began at
`nominal`. A repeat needs a cooldown first.

**[measured] And `thermalState` is not monotonic.** Session 3 read `serious`
at t=0, **`fair` at t=30 s**, then `serious` from t=60 s on an already-hot
device. A governor using it even for corroboration, as section 5 proposes,
can be told the device has recovered when it has not.

## 7. Against the pass rule

33.8 asks for **three repeatable runs per device** on all three floor
devices. What this record has:

| Asked | Got |
|---|---|
| Three runs, floor iPhone | **One usable.** Session 1 was too short to read a delta, session 3 died with the tunnel. A repeat costs about 15 battery points and a cooldown, and was not taken because the device is the owner's own phone, already down from 95 to 75 per cent across these runs |
| Floor iPad | **Not run.** It is wired, so Power Profiler reads 0 and the battery does not discharge (29.7) |
| Floor Mac | **Not run**, same reason |
| Power Profiler energy | **Not captured**, section 3 |
| Battery delta | Measured, with the display included and at a 100 per cent duty cycle |
| The 33.6 arrival rate the method prescribes | **Not used**, because 33.6 has not run |
| Highest thermal state | `serious`, at 31.5 minutes |

So **33.8 is not passed**. It has its first real energy number and two
findings the budget needs, on one of three devices.

**No value here is written into `perf/budgets.yaml` or any profile.**

## Evidence

[`evidence/`](evidence/) holds the battery and thermal samples of all three
sessions and the per-item times, including the aborted one. [`source/main.m`](source/main.m) is the
harness with the `energy` mode: it samples around the same engine case every
other mode runs, and it is the only mode that carries a window, so **no
footprint from it may be quoted as a peak**.

**Changed after these runs, by review.** The mode discarded the engine's
status and exited 0 regardless, which is the same false success section 6
warns the lab about; it did not check that the sample file opened; it wrote
`batteryLevel`'s -1.0 sentinel as a level; it mapped an unknown thermal state
to `nominal`; and a non-numeric `--sample-seconds` armed a timer with no
interval. None of these affected the sessions above, whose engine returned 0,
whose files opened, whose levels and thermal states were all in range and
whose interval parsed. They are fixed for the next run.
