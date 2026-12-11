---
id: "069-bdd"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: []
verifies: "069"
status: Merged
merged_into: "069"
---
# 069-bdd. Behavioral spec for 069: Runtime build and envelope

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `069` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `069`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
merged task [069](069-runtime-build-and-envelope.md) links a Metal-free
llama.cpp build on iPhone and iPad and a Metal build on the Mac, whose
digests the contract names with the CPU reference's, and that PERF-08
refuses every setting and build outside the envelope, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 069](069-runtime-build-and-envelope.md) and the sources its Read
  first lists

## Behavior checks

Every behavioral check carries `@task-069`; B1 to B4 and B6 to B8 also carry
`@REQ-EFFICIENCY`.

- **B1.** Given the built runtime for iOS, when it starts, then it reports
  its registered backends, and they are only the CPU and BLAS backends.
- **B2.** Given envelopes with `load_mode` other than mmap,
  `use_extra_bufts` on, `n_rs_seq` other than 0 or `n_outputs_max` below
  `n_seq_max`, one per fixture, when `RuntimeSettings` are built from each,
  then each is refused (PERF-08).
- **B3.** Given a request for more than one sequence in one `llama_decode`,
  and a shape or thread count outside the envelope, when settings are built,
  then each is refused.
- **B4.** Given a linked runtime binary whose digest differs from the one
  `contract/profiles.yaml` records, when PERF-08 runs, then it fails.
- **B5.** Given a valid envelope, when `RuntimeSettings` are built for each
  profile, then every setting equals the envelope's value.
- **B6.** Given `macos-decision` envelopes whose `gpu_offload` names a
  device other than the Metal device (unless `069p` proved Qwen3.5 requires
  `devices = NULL` with `n_gpu_layers = -1` and `cb_eval` verification), sets
  `n_gpu_layers` other than -1 or turns `offload_kqv` off, one per fixture,
  when `RuntimeSettings` are built from each, then each is refused (PERF-08).
- **B7.** Given the Mac runtime and a fake llama.cpp boundary whose device
  list holds no Metal device, when a tiny fixture model is loaded, then the
  load is refused and the boundary receives no model load, so no layer runs
  on the CPU.
- **B8.** Given the iOS slices, and fixture iOS bundles of which one links
  `Metal.framework` and one holds a `.metallib` file, when the no-Metal
  linkage check runs on each, then the slices pass and each bundle fails
  naming the framework or the file; run on the Mac slice, the same symbol
  check fails, so it can see Metal.

## Architecture checks

- **A1.** Given `contract/profiles.yaml` at the commit under test, when its
  build entries are read, then they name the pinned llama.cpp tag and,
  beside it, the digest of each slice the build produced: both iOS slices,
  the Mac slice and the CPU reference.
- **A2.** Given the package's products and privacy manifest, when the
  libraries each one links and `DecisionKit`'s `PrivacyInfo.xcprivacy` are
  listed, then DecisionKit links the Metal-free build on iOS and the
  Metal build on macOS, the CPU reference reaches no DecisionKit product,
  no executable links both Mac builds, and `PrivacyInfo.xcprivacy` declares
  the required reasons (`C617.1`, `35F9.1`, `NSPrivacyTracking = false`)
  ([ADR-0037](../../adr/0037-inference-repository.md) decision 2).

## Seeded deviations

On disposable branches:

- Drop the explicit `GGML_METAL=OFF` from the iOS build: B1 fails.
- Accept `n_outputs_max` below `n_seq_max`: B2 fails.
- Skip the binary digest comparison: B4 fails.
- Accept a `gpu_offload` block with `offload_kqv` off: B6 fails.
- Load on the CPU backends when no Metal device is found: B7 fails.
- Leave `.metallib` files out of the bundle check: B8 fails.
- Link the CPU reference into DecisionKit on macOS: A2 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B8, A1, A2 and the deviations above. The `cb_eval` placement probe has no
observation point here, because `bench/`, which installs it, is repaired
only by task 078; 078-bdd B8 checks it on the floor Mac.
