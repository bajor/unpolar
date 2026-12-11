---
id: "061b-bdd"
trail: H
repository: github.com/bajor/unpolar
depends_on: []
verifies: "061b"
status: Merged
merged_into: "061b"
---
# 061b-bdd. Behavioral spec for 061b: Shared house style

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `061b` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `061b`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-12-01 UTC]** Verify with behavioral tests that the
merged task [061b](061b-shared-house-style.md) gave the website and the
extension one font, the same three type sizes and the same colours from one
token source, enforced by STYLE-01, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 061b](061b-shared-house-style.md) and the sources its Read first lists

## Behavior checks

Every behavioral check carries `@task-061b`. They check style only, so none carries a
REQ tag.

- **B1.** Given extension CSS and `website/` that use only tokens, when
  `make visual-check` runs, then it passes, and a size token both use is
  counted once.
- **B2.** Given a fourth size token, a size in `px`, a second font or a hex
  colour outside the tokens, in the extension or in `website/`, when
  `make visual-check` runs, then STYLE-01 fails and names file, line and rule.
- **B3.** Given one saturated colour token, when `make visual-check` runs,
  then it passes, and given a second one, then it fails.
- **B4.** Given the popup and the website home page at the largest text
  size, when they are captured, then the text of both scales.
- **B5.** Given the build task 061a publishes, when `make check` of
  `github.com/bajor/unpolar-website` runs on it, then it passes.

## Architecture checks

- **A1.** Given the generated CSS tokens, when GEN-01 regenerates them from
  P11's token source, then there is no difference, and a hand edit fails.
- **A2.** Given the extension's pages and the `website` module, when DEP-01
  runs, then each takes its tokens only from the token component.

## Seeded deviations

On disposable branches:

- Edit a colour in the generated CSS by hand: A1 fails.
- Add `font-family: Georgia` to the popup: B2 fails.
- Set the popup's body size in `px`: B2 and B4 fail.
- Add a second saturated colour token: B3 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1, A2 and the deviations above.
