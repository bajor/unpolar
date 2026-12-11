# Measurement M-2026-11-10: Safari extension handler memory probe

**What:** how much dirty memory the Safari Web Extension native handler process
(the `SafariWebExtensionHandler` app extension) could hold before it was
replaced, on physical devices, with no ML runtime loaded.

**Status:** observation, not a guaranteed OS limit. No termination report
confirms the cause or the exact iOS/iPadOS limit. Interpretation and its use in
the architecture: [section 30](../../30-inference-placement.md).

| Device | OS | Idle MB | Last footprint MB (3 ramps) | How the ramp ended |
|---|---|---:|---|---|
| iPhone Air (`iPhone18,4`) | iOS 27.2 (24B119) | 2.459 | 187.189, 187.189, 187.205 | Log stops after step 44 (176 MiB allocated); next run has a new PID; no jetsam report |
| iPad Air 11-inch M3 (`iPad15,3`) | iPadOS 26.6.2 (23G90) | 2.294 | 187.139, 187.106, 187.139 | Same: stops after step 44; new PID; no jetsam report |
| MacBook Air M4, 16 GiB (`Mac16,12`) | macOS 26.5.2 (25F84) | 2.851 | 2152.106, 2152.139, 2152.073 | Reached the probe's 2 GiB allocation cap; no termination; real ceiling unknown |

Files:

- [REPORT.md](REPORT.md): the full report as written by the measuring agent,
  copied unchanged (SHA-256 `dead7cef8436959aedaf96d32d14e826d64e57f28945c5a67bc0cd4ba9a92027`).
- [source/](source/): the probe's handler, extension scripts, manifest and
  summary script, copied unchanged so the measurement can be repeated on each
  new OS major version (section 29.2). The full Xcode project and raw evidence
  stay outside this repository: project at
  `/Users/m/repos/current/unpolar-spikes/extension-memory/` (not under version
  control), raw evidence on the external volume listed in the report.

Captured: 2026-11-10 UTC. Copied into this repository: 2026-11-11 UTC.
