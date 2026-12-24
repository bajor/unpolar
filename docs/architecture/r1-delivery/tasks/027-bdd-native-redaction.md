---
id: "027-bdd"
trail: D
repository: github.com/bajor/unpolar
depends_on: ["027"]
verifies: "027"
status: Withdrawn
release: R2
---
# 027-bdd. Gherkin scenarios for 027: Native redaction

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [027](027-native-redaction.md) redacts selected text with the
data detector, the handle pattern and the name tagger before any
persistence boundary, and that every error path returns metadata only,
under the [follow-up protocol](../bdd-follow-ups.md).

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 027](027-native-redaction.md) and the sources its Read first lists
- [ADR-0046](../../adr/0046-redact-handles-and-names.md)

## Behavior scenarios

Every scenario carries `@task-027`; B1 to B4, B7 and B8 also carry
`@REQ-PII-REDACTION`. B1 to B5, B7 and B8 drive the redactor's public API.

- **B1.** Given English and Polish synthetic text with one match of each
  data detector class and one handle, and English text with one
  capitalized personal name, when the redactor runs, then the
  `RedactedText` it returns holds that class's placeholder for each match,
  and redacting it again changes nothing.
- **B2.** Given the data detector, and in another run the name tagger,
  fails for the next item, when the redactor runs, then it returns the
  metadata-only outcome, and no log or error description holds the original
  text.
- **B3.** Given an injected clock that passes the redaction deadline, when
  the redactor runs, then it returns the same metadata-only outcome as in B2.
- **B4.** Given fakes at the platform boundary whose rescan of the redacted
  output still finds a data detector match, and in another run a name, when
  the redactor runs, then it returns the metadata-only outcome, never text
  that holds the match.
- **B5.** Given a synthetic numeric identifier, an organization name and a
  place name, when the redactor runs, then the `RedactedText` it returns
  holds them unchanged, because no identifier, organization or place rule
  exists.
- **B6.** Given a fixture that logs a value of each sensitive type, when it
  is compiled, then the build fails, because the types have no printable
  description (PRIV-03).
- **B7.** Given text that holds `@jan_kowalski`, `@Zażółć`, the `@jack` of
  `.@jack` and the address `jan@example.com`, when the redactor runs, then
  each handle becomes `[HANDLE]`, and the address becomes `[EMAIL]` with
  nothing of it left.
- **B8.** Given English text that holds `@John Smith`, when the redactor
  runs, then the handle and the name become one `[HANDLE]`, and no part of
  `Smith` remains.

## Architecture scenarios

- **A1.** Given the commit under test, when DEP-01 and PURE-01 run, then only
  the `feedback-collection` adapters call `NSDataDetector` and `NLTagger`,
  and its Domain and Application targets import no platform API.
- **A2.** Given a fixture source file that encodes raw extracted text for
  persistence, when it is compiled, then the build fails, because only the
  redactor constructs the storable-text type (TYPE-01).
- **A3.** Given redaction of a fixture corpus, when the redactor's network
  traffic is observed, then it makes no request (REQ-NO-COLLECTION).
- **A4.** Given the commit under test, when the redactor's sources are
  searched, then no code calls `requestAssets`, and no name list,
  capitalization rule or ID-number pattern exists (the card's stop
  conditions).

## Seeded deviations

On disposable branches:

- Return the raw text when the name tagger fails: B2 fails.
- Rescan the redacted output with the data detector only: B4 fails.
- Leave the handle pattern out of the redactor: B7 fails.
- Replace only the handle when it overlaps a name: B8 fails.
- Give the raw-text type a persistence encoding: A2 fails.
- Request the Polish name assets at launch: A4 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B8, A1 to A4 and the deviations above. Capture into the store arrives with
task 034, so 034-bdd B3 checks the stored row of a failed redaction. The
handoff records task 027's coverage report per class and language, which
lists the Polish names the tagger does not find.
