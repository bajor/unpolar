# M-2026-11-26 experiment 33.18: redaction speed and what it finds in Polish

**Experiment:** [33.18](../../33-r1-experiments.md#3318-redaction-speed-and-what-it-finds-in-polish).
Does the redactor meet its 1 ms p95 per 2,000-character item, and which Polish
phone numbers and postal addresses does it replace?

**Result: the budget fails, the detection passes.** On the floor iPad the p95
for one 2,000-character item is **2.27 to 10.39 ms**, two to ten times the
1 ms budget, and the floor Mac is not much faster at 1.97 to 9.12 ms. Recall
was **100 per cent**: every planted URL, e-mail address, Polish phone number
and Polish postal address was replaced, in all ten phone formats and all ten
address formats, with and without diacritics.

Captured 2026-11-26 UTC. The floor iPhone is locked, so its row is missing
and the device the budget names is still unmeasured. Inputs and tools:
[M-2026-11-26 harness](../2026-11-26-section-33-harness/index.md).

## 1. Method as run

One `NSDataDetector` with `.link`, `.phoneNumber` and `.address`, created once
per process and reused, writing `[URL]`, `[EMAIL]`, `[PHONE]` and `[ADDRESS]`
in one pass, then the fail-closed rescan of
[section 31.2](../../31-privacy-consent-and-legal-notices.md#312-redaction-on-the-device-before-storage)
step 4. Seven synthetic items of exactly 2,000 characters each
([`redaction_fixtures.py`](../2026-11-26-section-33-harness/source/redaction_fixtures.py)),
with 47 planted values in all; no real person's data. 300 repeats per item on
the Mac, 200 on the iPad, in an app process
([`redaction.m`](../2026-11-26-section-33-harness/source/redaction.m)).

Two timings are reported: **redact**, the single pass that produces the stored
text, and **full**, that pass plus the fail-closed rescan, which is what step 4
actually requires.

## 2. Time per 2,000-character item

**[measured]** Milliseconds.

| Item | iPad redact p95 | iPad full p95 | Mac redact p95 | Mac full p95 | iPad first call |
|---|---:|---:|---:|---:|---:|
| Polish, ten phone numbers | 9.258 | **10.394** | 8.110 | 9.119 | 14.55 |
| Polish, ten postal addresses | 1.197 | 2.273 | 1.039 | 1.970 | 2.49 |
| Polish addresses with diacritics | 1.222 | 2.327 | 1.109 | 2.069 | 4.48 |
| Polish, mixed classes | 1.446 | 2.561 | 1.284 | 2.274 | 2.71 |
| English, mixed classes | 2.151 | 3.228 | 1.912 | 2.879 | 3.56 |
| Polish, no personal data at all | 1.166 | **2.326** | 1.025 | 2.044 | 2.38 |
| Polish, dense personal data | 3.733 | 6.965 | 3.159 | 5.859 | 7.11 |

Three readings matter more than the spread:

- **The floor is about 1.2 ms, not 1 ms.** An item with nothing to find still
  costs 1.166 ms for the scan and 2.326 ms with the rescan, so no
  implementation detail can bring the current configuration under the budget.
- **Phone numbers dominate.** The phone-heavy item costs eight times the plain
  item. Dropping `.phoneNumber` would meet the budget and lose the class with the
  most planted matches, which the owner has already decided to keep.
  **[corrected 2026-12-05]** It would not meet it: the first reading above
  puts the floor at 1.166 ms for the scan alone and 2.326 ms with the rescan.
- **The first call is slow.** 14.55 ms on the iPad, and one Mac first call
  reached 57.90 ms. Since redaction runs when the user taps minus, the first
  tap after launch pays this.

Footprint: the detector costs 704,560 bytes on the iPad and 852,040 bytes on
the Mac, inside the 1 MB `redactor` ledger entry **[measured]**. Peak process
footprint was 8.9 MB on the iPad. **[limitation]** Unlike the engine
records, this one samples `phys_footprint` between repeats rather than the
kernel's `ledger_phys_footprint_peak` that protocol 29.8 names, so it is the
process size around the measured calls and not a true peak.

## 3. What the detector found

**The floor iPhone, which the budget names, was measured on 2026-11-27** and
also fails: p95 8.24 ms, worst call 22.75 ms, recall 47 of 47
([M-2026-11-27](../2026-11-27-floor-iphone/index.md) section 4). The budget
is now missed on all three floor devices.

**[measured]** 47 of 47 planted values were replaced, and the fail-closed
rescan found no remaining match in any item on either platform. The table
below is the fixture file and the recall rows of both evidence files, which
agree exactly.

| Item | What it plants | Planted | Replaced |
|---|---|---:|---:|
| `pl-phones` | Ten Polish phone formats, including `+48 601 234 567`, `+48601234567`, `601-234-567`, `(22) 123 45 67`, `221234567` | 10 | 10 |
| `pl-addresses` | Ten Polish postal addresses without diacritics, including `ul. Marszalkowska 12/34, 00-001 Warszawa` | 10 | 10 |
| `pl-addresses-diacritics` | Four of those addresses rewritten with diacritics, `ul. Świętokrzyska 31/33`, `ul. Długa 7 lok. 12`, `os. Piastowskie 23, 61-148 Poznań` | 4 | 4 |
| `pl-mixed` | A Polish post mixing two phones, two addresses, one URL, one e-mail | 6 | 6 |
| `en-mixed` | The same shape in English | 6 | 6 |
| `pl-plain` | Polish prose with nothing planted, to price the no-match case | 0 | 0 |
| `pl-dense` | Four phones, three addresses, two URLs, two e-mails in one item | 11 | 11 |

By placeholder that is `[PHONE]` 18, `[ADDRESS]` 21, `[EMAIL]` 4 and `[URL]` 4
on both the iPad and the Mac.

**A correction.** Until 2026-11-27 this record, the risk register and section
33.19 all said 51 of 51. The fixture file plants 47 and both evidence files
carry 47 recall rows, so the recall is 47 of 47; the denominator was wrong,
never the result, which is complete recall in both runs.

The Mac ran under locale `en_PL`. The iPad's locale was not recorded by this
build **[limitation]**; `NSDataDetector` address parsing is locale sensitive,
so a device whose region is not Poland should be re-checked before PRIV-01
treats this recall as settled.

## 4. What this changes

1. **The 1 ms p95 budget of section 31.2 item 3 is not feasible as written**,
   on any device measured, and the floor iPhone is likely slower than both.
   The branch 33.18 names applies: the budget changes with the measurement
   before task 027, or redaction leaves the per-item path. It already is off
   the per-item path, since it runs only on a mark and its OK sample, so the
   straightforward resolution is a budget that matches the measurement, for
   example 12 ms p95 per 2,000-character item with the rescan included
   **[design choice for the owner]**, and the 20 ms timeout of step 4 then sits
   only about 1.9 times above the worst measured case, which is tight.
2. **The timeout needs re-examining with the budget.** The phone-heavy item at
   10.39 ms p95 and a 14.55 ms first call are close enough to the 20 ms timeout
   that a cold first tap on a slower device could store a mark without text.
3. **Polish detection is no longer an assumption.** Section 31.2's
   `[assumption]` about Polish phone numbers and postal addresses can become
   `[measured]` for these 51 fixtures, with the locale caveat above.
4. The `redactor` ledger entry of 1 MB holds: 0.70 MB measured on the iPad.

## Evidence

[`evidence/`](evidence/) holds both machines' results and the fixture set: `redaction-mac.json`, `redaction-ipad.json` and `priv-fixtures.json`.
