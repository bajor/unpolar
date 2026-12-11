# M-2026-11-29 name tagger probe: what `NLTagger` finds in English and Polish

**Decision:** [ADR-0046](../../adr/0046-redact-handles-and-names.md), which
adds handles and names to the redaction of
[section 31.2](../../31-privacy-consent-and-legal-notices.md#312-redaction-on-the-device-before-storage).
Does Apple's name tagger find names in the two languages R1 reads, and does
the handle pattern match what it should?

**Result: English yes, Polish no.** `NLTagger`'s name scheme is on the Mac for
English without any request, and it found the planted English names except
lowercase ones. There was no name scheme for Polish, and a request for it got
no answer, neither `available` nor `notAvailable`, within 300 seconds,
while German and French gained the scheme on request. The handle pattern matched every planted handle and no
e-mail address.

Captured 2026-11-29 UTC on the floor Mac only: MacBook Air M4 16 GiB
(`Mac16,12`), macOS 26.5.2 (`25F84`). No iPhone or iPad was measured; the
[33.18](../../33-r1-experiments.md#3318-redaction-speed-and-what-it-finds-in-polish)
re-run covers them. Synthetic text only, no real person's data.

## 1. Method as run

Two command-line programs, built with `/usr/bin/swiftc -O` and run as plain
processes, not in the Safari handler:

- [`name_tagger_probe.swift`](source/name_tagger_probe.swift) lists
  `availableTagSchemes(for: .word, language:)` for English, Polish, German
  and French, tags six sentences with one reused `NLTagger` (`.nameType`,
  options `.omitWhitespace`, `.omitPunctuation` and `.joinNames`), applies
  the handle pattern to one line, samples `phys_footprint` before and after
  the first tagging calls, and times 200 calls each on one 2,000-character
  English item and one Polish item. It ran twice, both times inside the
  agent's sandbox.
- [`name_assets_probe.swift`](source/name_assets_probe.swift) calls
  `NLTagger.requestAssets(for:tagScheme:)` with `.nameType` for each
  language on its command line, waits for the answer and lists the schemes
  again. Inside the sandbox the request fails, because the sandbox blocks
  the framework's XPC service (`Connection init failed at lookup with error
  159 - Sandbox restriction`), so it ran outside the sandbox: first for
  `pl de en` with a 120-second wait, then, as stored, for `fr pl` with 300
  seconds. Both runs share one semaphore across languages, so a late answer
  from a timed-out language could end the next language's wait early.
  Neither run printed a late answer, and each answer line names its own
  language, so the results below are unaffected; reproduce one language per
  process.

**[verified]** Apple documents `requestAssets` as asking "the Natural
Language framework to load any missing assets for a tag scheme onto the
device for the given language", and `availableTagSchemes` as the schemes
available "on the current device"
([requestAssets](https://developer.apple.com/documentation/naturallanguage/nltagger/requestassets(for:tagscheme:completionhandler:)),
[availableTagSchemes](https://developer.apple.com/documentation/naturallanguage/nltagger/availabletagschemes(for:language:))).

## 2. Which languages have a name scheme

**[verified]** From `availableTagSchemes` and the `requestAssets` result.

| Language | Before any request | `requestAssets` | After the request |
|---|---|---|---|
| English | `NameType` | `available` | `NameType` |
| Polish | none | no answer within 120 s (run 1) or 300 s (run 2): neither `available` nor `notAvailable` | none |
| German | none | `available` | `NameType` |
| French | none | `available` | `NameType` |

The second sandboxed run came after the requests and still listed `NameType`
for English only, so a process that cannot reach the framework's XPC service
does not see the schemes gained on request.

## 3. What the tagger and the pattern found

**[verified]** One reused tagger; both runs found the same names.

| Input | Personal names found |
|---|---|
| `Yesterday John Smith told Mary Johnson that the meeting in London moved to Friday.` | `John Smith`, `Mary Johnson` |
| The same sentence with both names replaced by `[NAME]` | none |
| `honestly elon musk and bill gates are both wrong about this` | none |
| `Mary Johnson` on its own | `Mary Johnson` |
| `Wczoraj Jan Kowalski powiedział Annie Nowak, że spotkanie w Warszawie przeniesiono na piątek.` | none, also with the language set to Polish |
| The Polish sentence with `[NAME]` placeholders | none |

`NLLanguageRecognizer` identified the Polish sentence as Polish, so its names
are missed because the scheme is missing, not because the language was
misread. `London` was not reported as a personal name; the probe does not
print place or organization tags.

The handle pattern of section 31.2,
`(?<![\p{L}\p{N}_])@[\p{L}\p{N}_]+(?:[.\-][\p{L}\p{N}_]+)*`, on
`Thanks @jan_kowalski and @Ola.Nowak-1. Mail jan@example.com at @ 5pm, or
@Zażółć. .@jack @@dup` matched `@jan_kowalski`, `@Ola.Nowak-1`, `@Zażółć`,
`@jack` and `@dup`, and nothing in `jan@example.com` or at the lone `@`. The
first run used a stricter pattern that also refused a `.` or an `@` before
the `@`; it was dropped so that X's `.@name` form matches.

## 4. Rough cost on the Mac

**[measured]** One process per run; not the handler, and not protocol 29.8.

| Reading | Run 1 | Run 2 |
|---|---:|---:|
| `phys_footprint` growth after the first tagging calls, bytes | 1,556,528 | 1,540,144 |
| Growth after 400 more calls, bytes | 2,080,840 | 2,113,608 |
| English 2,000 characters, median and p95, ms | 0.260 and 0.295 | 0.237 and 0.248 |
| Polish 2,000 characters, median and p95, ms | 0.299 and 0.331 | 0.296 and 0.310 |

**[limitation]** As in [M-2026-11-26](../2026-11-26-33-18-redaction/index.md),
`phys_footprint` is sampled around the calls, not read as the kernel peak that
protocol 29.8 names. The growth includes the probe's own strings and the
language recognizer, and the probe drains no autorelease pool, so the reading
after 400 more calls may include objects not yet released. It is not a ledger
value. Unless the recognizer and those objects account for most of it, the
tagger does not fit in the 1 MB `redactor` entry, which the data detector
alone fills to 852,040 bytes on this Mac **[assumption]**.

## 5. What this changes

1. Section 31.2 removes names only where the device already has the scheme:
   English, not Polish. Polish names stay in stored captures unless the owner
   approves another source ([ADR-0046](../../adr/0046-redact-handles-and-names.md)).
2. The tagger is cheap in time next to the data detector's 2.0 to 9.1 ms p95
   on this Mac, and probably too large for the `redactor` entry. Task 026c
   decides the entry with the budget, on the 33.18 re-run.
3. The fail-closed rescan of section 31.2 step 4 does not trip on `[NAME]`.
4. The probe left the German and French name assets on the floor Mac. No
   removal was attempted, so later readings there, including the 33.18
   re-run, start from that state.

## Reproduce

```sh
swiftc -O -module-cache-path "$TMPDIR/mc" source/name_tagger_probe.swift -o "$TMPDIR/name_tagger_probe"
"$TMPDIR/name_tagger_probe"
swiftc -O -module-cache-path "$TMPDIR/mc" source/name_assets_probe.swift -o "$TMPDIR/name_assets_probe"
for language in pl de fr en; do "$TMPDIR/name_assets_probe" "$language"; done
```

Run the second program outside any sandbox that blocks XPC services, one
language per process (section 1).
