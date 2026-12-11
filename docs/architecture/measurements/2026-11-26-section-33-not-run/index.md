# M-2026-11-26: the section 33 experiments that could not run, and why

**What:** the parts of [section 33](../../33-r1-experiments.md) that the
2026-11-26 run could not finish, what was built for each, what blocks it, and
the smallest action that unblocks it. Written so that the next run is a
command and not a rediscovery.

Nine experiments took no rows at all: 33.4, 33.6, 33.8, 33.9, 33.11, 33.12,
33.13, 33.16 and 33.17. Three more are partly done and are listed here for
the part that is missing: the iPhone rows of 33.3, the handler row of 33.5,
and the unattended half of 33.15. That is the eleven rows of the table in
section 2, plus 33.3, whose own record carries its measured half.

Captured 2026-11-26 UTC. Inputs and tools:
[M-2026-11-26 harness](../2026-11-26-section-33-harness/index.md).

## 1. Three blockers cover everything

```text
Legend: [ ] blocker   --> blocks

[A device is locked]       --> 33.3 iPhone rows, 33.8, 33.6
   cleared 2026-11-27: the iPhone is unlocked and 33.3 ran. 33.8 is now
   blocked by the cable, not the lock, and 33.6 by blocker B and the
   owner's own sessions.
[A Safari extension must
 be switched on by hand]   --> 33.4, 33.5 handler rows, 33.9, 33.11, 33.13
[App Store Connect]        --> 33.12, 33.17
```

### Blocker A: the floor iPhone was locked, the Mac's screen was locked

> **Cleared on 2026-11-27.** The iPhone was unlocked and every row it blocked
> except energy was taken:
> [M-2026-11-27 the floor iPhone](../2026-11-27-floor-iphone/index.md). 33.8
> is still not measurable there, for a different reason: the device is now
> **wired**, so it charges from this Mac and Power Profiler reads 0, which is
> what [29.7](../../29-device-performance.md) warns about. Energy needs it
> unplugged and on Wi-Fi. 33.6 is also still open, because it needs the
> owner's own X and YouTube sessions. The rest of this section is the state
> during the 2026-11-26 run.

**[verified]** Every `devicectl` install on the iPhone Air failed with
`kAMDMobileImageMounterDeviceLocked`. On the Mac, screen capture and UI
automation refused with "Screen capture is unavailable while the macOS GUI
session is locked", so Safari could not be driven there either.

**[verified] Re-tested on 2026-11-27 at 07:44 UTC.** The iPhone Air is paired
and `developerModeStatus` is `enabled`, and the install still fails at the same
point: `Error mounting image: 0xe80000e2 (kAMDMobileImageMounterDeviceLocked)`.
Developer mode being on is therefore not enough; the device must be unlocked at
the moment the image mounts.

### Blocker B: a Safari web extension cannot be enabled without a person

**[verified]** The signed app carries its extension, and Safari sees it: the
simulator's Settings lists it as "unpolar section 33 behaviours, Off" with an
"Allow Extension" switch. That switch is **not reachable by automation**. The
runtime accessibility tree for that Settings page exposes neither a `switch`
element nor the text "Allow Extension", because the page is a remote view, and
the simulator automation available here offers no coordinate tap. On the floor
iPad the same conclusion was reached from the other side: the app opened
`https://example.com/#probe-idle` in Safari, and the handler wrote nothing to
the shared app group container, so the extension is off there too.

**[verified] Re-tested on 2026-11-27.** The containing app opened the same URL
at 07:41 UTC and Safari came to the front, which the app's own scene snapshot
in its data container records. At 07:45 UTC the group container held exactly
the 25 staged files and no `probe.jsonl`, so the handler had still not run.

Everything else for those experiments is already in place on the iPad: the
signed app with the extension installed, `pico-t` and the fixture files staged
in the app group container at `Library/Caches/`, and a content script that runs
a whole suite from a URL hash with no tap
([`web/content.js`](../2026-11-26-section-33-harness/source/web/content.js)).

**The action that unblocks it,** once per device: Settings > Apps > Safari >
Extensions > "unpolar section 33 probe" > Allow Extension on, then All
Websites or at least `example.com` set to Allow. After that the run is one
command per suite, for example

```text
xcrun devicectl device process launch --device <udid> \
  org.unpolar.HandlerMemoryProbe --mode openurl \
  --url "https://example.com/#probe-engine"
```

and the evidence is pulled from the group container with
`devicectl device copy from --domain-type appGroupDataContainer`.

**The domain identifier is `group.org.unpolar.HandlerMemoryProbe`,** the id in
the entitlement, not the team-prefixed `R7RD4B94MW.org.unpolar.HandlerMemoryProbe`
that names the directory on disk. **[verified]** The prefixed form fails with
`ContainerLookupErrorDomain error 7` for a copy and with "The system failed to
get a list of files on the remote device" for a listing, neither of which says
that the identifier is wrong.

### Blocker C: no App Store Connect credentials on this Mac

**[verified]** There is no API key under `~/.appstoreconnect/private_keys` or
`~/private_keys`, and no App Store Connect item in the keychain. TestFlight
also needs an app record and a paid Apple Developer Program membership, which
this run did not establish either way.

## 2. Experiment by experiment

| ID | What is ready | What blocks it | Smallest unblocking action |
|---|---|---|---|
| [33.4](../../33-r1-experiments.md#334-the-engine-in-a-safari-extension-handler) handler footprint | Handler built, signed, installed, model staged in the app group; `handler.m` runs the archived `probe.c` inside the appex and writes the same JSONL | Blocker B | Switch the extension on, then open `#probe-engine` |
| [33.5](../2026-11-26-33-5-capture-tokenizer/index.md) handler rows | Measured in an app process instead, which is a lower bound and already fails the cap | Blocker B for the handler row itself | As 33.4 |
| [33.6](../../33-r1-experiments.md#336-item-arrival-rate-while-scrolling) arrival rate | Nothing beyond the extension | Blocker B, and it needs the owner's own X and YouTube sessions and five minutes of ordinary scrolling per site | Owner runs it on the iPhone, which is now unlocked |
| [33.8](../../33-r1-experiments.md#338-energy-of-a-sustained-inference-session) energy | Ran on the floor iPhone on 2026-11-27 once it was unplugged: [M-2026-11-27](../2026-11-27-33-8-energy/index.md) | Not passed. The iPad and the Mac are wired, so they do not discharge and Power Profiler reads 0 (29.7); the unattended `xctrace` capture fails on a network-paired device | For the other two devices, a capture that does not charge them. For a second iPhone rate, a cooldown and about 15 battery points |
| [33.9](../../33-r1-experiments.md#339-handler-lifetime-with-the-model-resident) lifetime | The gap series 1 to 600 s is written and auto-starts from `#probe-lifetime` | Blocker B | As 33.4 |
| [33.11](../../33-r1-experiments.md#3311-the-safari-behaviors-behind-site-switches) Safari behaviours | A manifest v3 extension that checks all five behaviours and mirrors every observation into the handler's evidence file ([`web-mv3/`](../2026-11-26-section-33-harness/source/web-mv3/)); installed in the iOS 26.2 simulator and recognized by Safari. **Only the simulator bundle carries it:** [`build-sim-app.sh`](../2026-11-26-section-33-harness/source/build-sim-app.sh) copies `web-mv3/`, while [`build-ios-appex.sh`](../2026-11-26-section-33-harness/source/build-ios-appex.sh) copies the manifest v2 handler probe `web/` into the device appex | Blocker B on the simulator and on the iPhone, which is unlocked since 2026-11-27; blocker A's Mac half and blocker B on the Mac | Switch it on in the simulator, then open `https://example.com/#behaviours`. **On a device the appex must first be rebuilt with `web-mv3/`**, or switching the extension on runs the footprint probe instead |
| [33.12](../../33-r1-experiments.md#3312-the-gaming-tier-key-on-the-floor-ipad) gaming tier | Nothing; it needs a TestFlight build | Blocker C | Owner supplies an App Store Connect API key, or submits the build |
| [33.13](../../33-r1-experiments.md#3313-macos-limit-enforcement-under-memory-pressure) macOS pressure | The handler's `ramp` command is kept from M-2026-11-10 and reports `limit_bytes_remaining` at every step | Blocker A and B on the Mac | Unlock the Mac, switch the extension on in Safari, run `#probe-ramp` with a pressure process |
| [33.15](../../33-r1-experiments.md#3315-an-unattended-device-lab) unattended lab | Partly answered already, see below | A reboot of the floor devices and an overnight window | Owner schedules it |
| [33.16](../../33-r1-experiments.md#3316-julia-1-on-core-ml-in-the-handler) Julia-1 | Nothing | Optional by its own definition, and it needs an owner decision on REQ-BASAL-MODELS first, plus a Core ML conversion toolchain that is not installed here | Owner decides before the work starts |
| [33.17](../../33-r1-experiments.md#3317-beta-review-of-the-paste-import-screen-deferred-to-r2) beta review | Nothing | Blocker C, and Apple's Beta App Review answers in days, not in a session | Owner submits |

## 3. Two findings that belong to 33.15 already

**[verified]** The lab cannot be fully unattended for any row that needs the
Safari extension, because switching the extension on is a manual step that no
tooling here can perform. It is a **one-time** step per device and it survives
app reinstalls, so the cost is one manual setup per device and per OS reinstall,
not one per run. Task 017a should record it as the written manual procedure
that 33.15's pass rule allows.

**[verified] A dropped wireless tunnel kills the case and the host still
exits 0.** One of two long unattended runs on 2026-11-27 ended after three
minutes with `com.apple.Mercury.error 1001`, because
`devicectl device process launch --console` holds the process and the tunnel
carries it. The host command returned 0 thirty-four minutes later. An
unattended lab must check the evidence file after each case, never the exit
code ([M-2026-11-27](../2026-11-27-33-8-energy/index.md) section 6).

**[verified]** A locked device blocks installs as well as launches: the
developer disk image cannot mount, so the nightly reboot of
[section 29.7](../../29-device-performance.md) must be followed by an unlock
before any row can run. That is the same gap 33.15 exists to find, confirmed
without running the overnight test.
