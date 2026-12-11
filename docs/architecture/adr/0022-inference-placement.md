---
type: ADR
status: Partly superseded
superseded_by: "0031, 0032"
amended_by: "0037"
---
# ADR-0022: Two inference profiles in the Safari extension process

**Changed on 2026-11-20 by [ADR-0032](0032-basal-runtime-prompts.md):** both
profiles run a basal decision model through one Swift runtime of basal's
prompt format 2 on llama.cpp: stock pico on Mac (`macos-decision`) and pico
with a trimmed vocabulary, or a student of pico's architecture, on iPhone
and iPad (`ios-decision`). The derived encoder, its Core ML runtime and the
Mac screen and fallback below are replaced. The handler placement stands.

**Changed on 2026-11-14 by
[ADR-0031](0031-baked-classifier-no-prompt.md):** the Mac model receives no
prompt, so the Swift port of basal's prompt contract below is dropped. The two
profiles stand.

## Context

On iOS the containing app is usually not running while Safari is, and an
extension cannot call it, so live inference must run in the Safari native
extension handler. [M-2026-11-11](../measurements/2026-11-11-extension-model-load/index.md)
measured a 188.7 MB per-process limit on iPhone Air and iPad Air M3 and a
1,000 MiB limit reported, not enforced, on a Mac. Mapped weights cost under
0.5 MB, but llama.cpp's runtime buffers took pico to the mobile limit, while
the target encoder ran at 11.7 MB on CPU. iOS 27 restricts background Neural
Engine access. Candidate evidence and its limits are recorded in
[section 30.3](../30-inference-placement.md#303-ios-and-ipados-profile-ios-decision).
Foundation Models is rate-limited for Safari extensions on battery and does not
support Polish.

## Decision

**[design choice, pending measurement]** One shared `InferencePort` with two
profiles, both running in the extension handler:

- `ios-encoder` on iPhone and iPad: trimmed multilingual-e5-small, int8, Core
  ML on CPU by default; never GPU compute units.
- `macos-decision` on Mac: basal-omni-pico Q8_0 GGUF on llama.cpp CPU with
  mapped weights and repacking off, with `ios-encoder` as the first-pass
  screen and as the fallback (memory pressure, load or latency failure).

The containing app prepares models and is never on the live path. Caps are
defined in section 29.3 (ADR-0023).

## Consequences

Two model artifacts from one training: the Mac model is trained and the iOS
model is derived from it ([ADR-0025](0025-one-training-derived-ios-model.md)).
Both are evaluated, and there is one Swift port of basal's prompt contract to
maintain. Custom zero-shot categories exist only on Mac; iOS gets them as heads
distilled from the Mac model. Rejected: app-hosted inference on
iOS, Foundation Models, JavaScript inference, basal-2.0-mini (Bielik terms forbid processing personal data; over the Mac
artifact cap) and MLX on Mac.

## Verification

Specification: [section 30](../30-inference-placement.md). Gates MODEL-01 to
MODEL-03, PERF-01 and PERF-03 in [section 20](../20-enforcement.md).
Measured in part by M-2026-11-11 (section 30.9 lists what remains). Accepted
only after both profile models pass MODEL-01 to MODEL-05, PERF-01 and PERF-08
on the required devices of section 29.5.
