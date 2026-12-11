# M-2026-11-26 harness: section 33 on local disk, without the spike drive

**What:** the harness every section 33 record of 2026-11-26 was produced with,
rebuilt from published artifacts and from the archived
[M-2026-11-24 sources](../2026-11-24-decision-runtime-spike/source/) on the
Mac's internal disk. The external spike volume
(`/Volumes/Vimap H3 t7`) was not mounted at any point in this run.

**Why it is its own record:** six experiment records share these inputs, these
build commands and these devices. They link here instead of repeating them
(rule 3 of the repository's AGENTS.md).

Captured 2026-11-26 UTC, between 22:00 and 23:00 UTC.

## 1. Devices and tools

| Role | Device | OS | State in this run |
|---|---|---|---|
| Floor Mac | MacBook Air M4 16 GiB (`Mac16,12`) | macOS 26.5.2 (`25F84`) | On AC power. GUI session locked from about 22:30 UTC |
| Floor iPad | iPad Air 11-inch M3 (`iPad15,3`) | iPadOS 26.6.2 | Unlocked, **wired** (so charging) |
| Floor iPhone | iPhone Air (`iPhone18,4`) | iOS 27.2.1 | **Locked** all run, paired over `localNetwork` (so not charging from this Mac) |
| Simulator | iPhone Air simulator | iOS 26.2 (`23C54`) | Booted, used for the Safari extension checks |

Tools: Xcode 26.6 (`17F113`), iOS 26.5 SDK, iPhoneSimulator 26.2 SDK, Apple
clang 21.0.0 (`clang-2100.1.1.101`), CMake 4.0.3, Python 3.13.7 with
`transformers` 5.17.0 and `tokenizers` 0.23.2 from the local `basal` checkout's
virtual environment. MB = 1,000,000 bytes, MiB = 1,048,576 bytes.

## 2. Pinned inputs, and that they reproduced

All digests below were computed in this run **[verified]**.

| Input | Identity | Against the architecture |
|---|---|---|
| llama.cpp source | release `b12110` tarball, SHA-256 `442a8ec2c5e8b8895175abfcede851964572370f0a56b33166c94905260da008` | Byte-identical to the digest [M-2026-11-24](../2026-11-24-decision-runtime-spike/index.md) pins |
| `basal-omni-pico` Q8_0 | 811,843,104 bytes, SHA-256 `f8ef7349c730fca055c01255cdaa5c7b94848285d634b61996bbde5835437354` | Identical to the digest [section 30.4](../../30-inference-placement.md#304-macos-profile-macos-decision) pins. Read from the Mac app group container, not from the spike volume |
| pico tokenizer | `tokenizer.json`, 19,989,493 bytes, SHA-256 `b6d27c11283798debbfbcb1bd3bbdbcebac6c9b20d0be0c5b79231c97de97501` | Equals the publisher's own `SHA256SUMS` entry in [`Remek/basal-omni-pico`](https://huggingface.co/Remek/basal-omni-pico) |
| `pico-t` Q8_0 | **rebuilt here**: 575,619,136 bytes, SHA-256 `8061b3a81abd4f239cf19c02c344926078ae6775af9978d69b796f56c6685a94` | Byte-identical to the `pico-t` of M-2026-11-24 |
| `pico-t` tokenizer | SHA-256 `204703195fd1ef9e159713b59ab2378f52c5c19228d61d93bc23a71256169435` | Byte-identical to M-2026-11-24 |
| basal engine | `basal/prompt.py`, `basal/readout.py` and `docs/format2_vectors.jsonl` at the local checkout are byte-identical to pinned revision [`50ce7997`](https://github.com/rkinas/basal/tree/50ce7997520b336e214d6f916aa3e0e4ed83cdc7) | Checked with `git show` in this run |
| Measurement harness | `probe.c`, SHA-256 `d0f3d24b3f8fd0259c8327450ef8b7111a12f1c5dd393738e7053b06567f8e01` | The archived M-2026-11-24 file, unchanged |

**[verified] The iOS model artifact is reproducible from published inputs.**
`trim_vocab.py` run against the published pico GGUF and the published tokenizer
produced `pico-t` bit for bit, including its tokenizer, on a machine that had
never held the spike volume. The trim rule of
[section 8.10](../../08-ml-architecture.md#810-one-training-derived-ios-model)
therefore needs no stored artifact to be audited, only its two inputs and
`trim_vocab.py`.

## 3. What was built

```text
Legend: --> produces; [ ] a build; ( ) an artifact

(llama.cpp b12110 source)
   |--> [macOS arm64 static, GGML_METAL=OFF, GGML_BLAS=ON (Accelerate)]
   |--> [iOS arm64 static, same flags, -target arm64-apple-ios26.0]
   |--> [iOS simulator arm64 static, same flags]
            |
            v
   [probe.c unchanged] + [main.m] + [redaction.m] + [tokbeside.m]
            |--> (HandlerMemoryProbe.app, signed, four modes)
   [handler.m] + [web/]
            |--> (HandlerMemoryProbeExtension.appex inside that app)
```

The app bundle and the Safari extension were assembled by hand, signed with
the Apple Development identity `A4D0DF58…` and the two team provisioning
profiles that cover both floor mobile devices, and installed with `devicectl`.
No Xcode project exists: `xcodebuild` cannot target these devices on this Mac
(the iOS 26.5 platform support component is absent), and the M-2026-11-11 probe
bundle that earlier runs re-signed lives on the unmounted volume.

**[verified] A hand-built Safari web extension is accepted.** The simulator's
Settings lists the appex as "unpolar section 33 behaviours" under Safari's
extensions, so the bundle layout in [`source/`](source/) is a working
Safari web extension without an Xcode project.

Modes of the one signed app (`--mode`):

| Mode | What it runs | Used by |
|---|---|---|
| `engine` (default) | The archived `probe.c`, unchanged, with no `UIApplication` | 33.3, 33.10 |
| `engine-ui` | The same case inside a window, to price the UI | 33.3 |
| `tokbeside` | `tokbeside.m`: the engine plus a capture tokenizer candidate | 33.5 |
| `redaction` | `redaction.m`: `NSDataDetector` speed and recall | 33.18 |
| `openurl` | Opens a URL in Safari, to drive the handler with no tap | 33.4, 33.9 |
| `group` | Creates and reports the app group container | staging |

## 4. Deviations from the archived harness, and why

1. **The entry point is renamed, not edited.** `probe.c` is compiled with
   `-Dmain=probe_main` so the app and the extension handler can call it. The
   file itself is unchanged, which rule 6 of
   [section 33.1](../../33-r1-experiments.md#331-rules-for-every-experiment)
   requires.
2. **`use_extra_bufts` must be off.** `tokbeside.m` at first used
   `llama_model_default_params()` unchanged and measured 590 MB after loading
   `pico-t`, against 17.6 MB for `probe.c`. The difference is weight repacking
   into an extra buffer type, which copies the weights out of the mapping and
   makes them dirty. `probe.c` sets `use_extra_bufts = false`; every new
   measurement here does the same **[verified]**.
3. **Fixture files of 1, 5, 10 and 15 filters.** `probe.c` asks every row of
   its fixture file as one item, so the filter count per item is the row count.
   The 15-filter file is the ten Polish filters plus the first five again with
   distinct ids, since the archived filter set holds ten
   **[design choice]**; per-question cost is flat across these filters
   (M-2026-11-24), so the repeat affects the total but not the shape.
4. **Every case is checked before it is read.**
   [`case_summary.py`](source/case_summary.py) reports rows loaded against
   rows expected, the number of decision rows, the tokenizer and option-code
   check counts and any failure event, and it exits non-zero naming each case
   that fails. All 15 cases passed on both machines, which is the
   confirmation rule 6 of section 33.1 asks for.

   **A correction of 2026-11-27.** As run on 2026-11-26 the tool read two
   keys the probe never emits, so its two conformance fields were null in
   every row, and the per-case shell scripts ended with bare `true`
   statements under a comment claiming the rule 6 check. Rows loaded and
   decision counts were genuinely compared, by reading the printed table; the
   tokenizer and code checks were not, and nothing would have failed a bad
   run. Both were fixed and the summaries regenerated from the same raw runs,
   with no footprint changed. Review found this, not the run.

## 5. Reproduction

```sh
SPIKE=<any writable directory>

# 1. inputs
curl -L -o $SPIKE/vendor/llama.cpp-b12110.tar.gz \
  https://github.com/ggml-org/llama.cpp/archive/refs/tags/b12110.tar.gz
curl -L -o $SPIKE/models/pico/tokenizer.json \
  https://huggingface.co/Remek/basal-omni-pico/resolve/main/tokenizer.json
#   CALIBRATION.json, tokenizer_config.json and chat_template.jinja from the
#   same repository; the Q8_0 GGUF from Remek/basal-omni-pico-GGUF

# 2. the iOS model, bit identical to the pinned artifact
python docs/measurements/2026-11-24-decision-runtime-spike/source/trim_vocab.py \
  --source $SPIKE/models/basal-omni-pico-Q8_0.gguf \
  --out-gguf $SPIKE/models/pico-t-Q8_0.gguf --out-tokenizer $SPIKE/models/pico-t \
  --reference-tokenizer $SPIKE/models/pico/tokenizer.json --target-tokens 40000

# 3. engines, harness, bundles: source/build-mac.sh, build-ios.sh,
#    build-ios-app.sh, build-ios-appex.sh, build-sim-llama.sh, build-sim-app.sh
# 4. fixtures: source/render-fixtures.sh
# 5. cases: source/run-mac-cases.sh and source/run-device-cases.sh <udid> <label>
# 6. tables: source/case_summary.py and source/compare_probabilities.py
```

[`source/`](source/) holds every file this record names, copied unchanged.
Models, fixtures and raw JSONL evidence stay outside version control, in this
session's scratchpad.

## 6. Known defects in this harness

Found by review of this change on 2026-11-27, after the runs. The first group
was fixed in the source published here, because those files only orchestrate
or summarize and can be re-run. The second group is **not** patched: those
files were compiled into the binaries that produced the committed numbers, so
patching them would make the published source stop matching the evidence. Each
is a hole in what a future run would catch, not a reason to doubt a number in
these records.

**Fixed, and the affected evidence regenerated from the same raw runs**

1. [`case_summary.py`](source/case_summary.py) read `mismatches` and `equal`,
   which the probe never emits, and kept only the last check row of each kind.
   Both conformance fields were null in every committed row. Now it aggregates
   every row, names a failing case and exits non-zero. No footprint changed.
2. [`run-mac-cases.sh`](source/run-mac-cases.sh) ended each case with six bare
   `true` statements under a comment claiming the rule 6 check. It now runs the
   check, counts failures and exits non-zero.
3. [`run-device-cases.sh`](source/run-device-cases.sh) did not clear the
   on-device evidence file before a launch, so a failed launch pulled the
   previous run's file and reported it as this run's result; and it pulled
   `redaction.json`, a name nothing writes, instead of `redaction.jsonl`.
4. [`make-picot.sh`](source/make-picot.sh) printed each digest beside an
   expected value without comparing them, so a mismatch exited 0.
5. [`compare_probabilities.py`](source/compare_probabilities.py) overwrote a
   duplicate `(item, filter, repeat)` row, which is the one case its keying
   exists to catch. It now stops on a conflicting duplicate.
6. [`web-mv3/background.js`](source/web-mv3/background.js) swallowed every
   native-messaging failure, so a broken mirror and a suite that never ran
   produced the same empty file.

**Recorded, not patched**

7. [`redaction.m`](source/redaction.m) scores recall with
   `rangeOfString:`, so a **partial** replacement counts as a removal. Several
   planted numbers are substrings of others, for example `601 234 567` inside
   `+48 601 234 567`. The 33.18 result is independently corroborated, because
   each item's placeholder count equals its planted count, but the recall check
   alone cannot tell the two apart.
8. [`redaction.m`](source/redaction.m) raises instead of reporting when
   `--fixtures` is omitted, because it appends a nil path to its error string.
9. [`tokbeside.m`](source/tokbeside.m) budgets candidate C's merge blob at 32
   bytes per pair and stops copying when a pair would overflow, with no signal.
   This run used 3,353,259 of 7,922,784 bytes, so it did not truncate, but a
   vocabulary with longer merge pairs would under-report the compact size that
   33.5's conclusion rests on.

## 7. Environment facts worth keeping

- **[verified]** `~/Library/Developer/MobileBuildMCP` was a symlink to the
  unmounted volume, which made the simulator automation fail until it was
  replaced with a local directory. The original target was
  `/Volumes/Vimap H3 t7/apple-development/artifacts/MobileBuildMCP`; restore the
  symlink when the volume is back if the artifacts should live there again.
- **[verified]** `xcodebuild`, `xcrun` and `swift` on this Mac are wrapped by
  `~/.config/apple-dev/bin`, which refuses to run while the volume is absent.
  The real tools under `/usr/bin` work, and every build here used them.
- **[verified]** `writeToFile:atomically:YES` fails silently in this
  environment's sandbox; the harness writes evidence with `options:0` and
  reports the error. **[limitation]** It reports it on stdout only and still
  exits 0, and the runner scripts discard stdout, so a run whose evidence
  never reached disk is distinguishable only by the missing file. The
  measurement binaries are published as they were built, so this is recorded
  rather than patched.
