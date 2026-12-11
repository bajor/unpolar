---
id: "061b"
trail: H
repository: github.com/bajor/unpolar
depends_on: ["061d", "075"]
owner_gate: true
status: Planned
---
# 061b. Give the website and the extension one house style

**[user requirement, 2026-12-01 UTC]** The project website and the Safari
extension look like one product: one font, the same three type sizes and the
same colours, enforced by the same checks in both. The rules and their checks
start in the website repository `github.com/bajor/unpolar-website`
([section 5.1](../../05-monorepo.md#51-repository-set)), whose `STYLE.md`
records their sources: cards P11 and P12 and a measurement of
superlogical.com. This card moves them into the product repository.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Task P11](P11-typography-tokens-and-visual-check.md) (token source and
  `make visual-check`), [task P12](P12-per-app-visual-review.md) (review
  criteria), [task 061a](061a-project-website.md) and [task 061d](061d-polish-website-and-basal-credits.md) (the `website` module, including `/pl/` and `basal` credits)
- STYLE-01, WEB-01 and GEN-01 in the [gate catalog](../../20-enforcement.md#203-gate-catalog)
- `STYLE.md`, `scripts/check_style.py` and their tests in
  `github.com/bajor/unpolar-website`

## Deliver

1. Add to P11's token source the one font token, at most three size tokens,
   each one `rem` value, and at most four colour tokens, each with a light and
   a dark value and at most one of them saturated, for a state or the one
   primary action. Generate from it the CSS tokens that the extension's pages
   (the popup and the in-page dim and reveal controls) and `website/` import.
   GEN-01 checks the generated files.
2. Extend `make visual-check` (advisory/nightly `STYLE-01` per ADR-0064;
   already checking Swift UI and extension CSS from P11) to `website/` (covering EN `/`, `/beta/`, and `/pl/` + `/pl/beta/` from `061a`/`061d`)
   with the cases of STYLE-01: every `font-family` is the font token or `inherit`,
   every `font-size` is a size token or `inherit`, no colour literal appears
   outside the generated tokens, a universal rule makes browser defaults
   inherit the font, the size and the colour, and no page holds inline CSS or
   the `font` shorthand. Parse CSS with the parser task 019 approved; a file that
   does not parse, or an at-rule the check does not know, fails.
3. Count tokens across the extension and the website together: a token both
   use counts once, and together they stay within the limits.
4. Give the EN+PL site build that tasks 061a and 061d prepared the generated
   tokens, verify `github.com/bajor/unpolar-website` `main` remains free of the legacy
   JS/Playwright files removed in `061c`, and perform the first authorized
   publish of the finished EN+PL static site to `github.com/bajor/unpolar-website`
   `main` so that repository's own `make check` (`check_style.py` and
   `verify_website_sync.py all`) passes on the live published site.

## Verification and evidence

Fixtures, each failing STYLE-01 with file, line and rule: a fourth size token,
a size token in `px`, a hex colour in a content-script stylesheet, a second
saturated colour token, a second font in `website/`, a missing universal
rule, and a size the website uses that the token source does not define.
Token-only extension and website CSS passes, and a token used in both counts
once. Screenshots of the popup and the website home page, light and dark, at
the default and the largest text size, go to the P12 review side by side.

## Stop conditions

Do not count sizes or colours with text search (P11). Do not copy token
values into a second file by hand; generate them. Do not lower text scaling
to fit a layout. Do not load a font from another host: a chosen face is
self-hosted and goes through LIC-01.

## Acceptance

- The extension's pages and `website/` read their font, sizes and colours from
  one generated token file, and GEN-01 passes.
- Each fixture fails STYLE-01 with file, line and rule; token-only CSS passes.
- The screenshot pairs show the same font, sizes and colours in the popup and
  on the website, and the hosted repository's `make check` passes on the
  published build.
