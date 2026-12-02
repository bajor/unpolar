# House style

The website and, from R1 card 061b, the unpolar Safari extension share one
style. This page records where the rules come from, the rules themselves and
the check that enforces each one.

## Sources

1. **The unpolar architecture**
   ([`et/unpolar/unpolar-architecture`](https://entire.com/et/unpolar/unpolar-architecture)),
   user requirements of 2026-11-18 UTC:
   - R1 card P11 (`docs/r1-delivery/tasks/P11-typography-tokens-and-visual-check.md`):
     at most three base font sizes, from shared tokens, that follow the
     user's text size, with relative CSS units in extension pages. Sizes are
     counted with a maintained parser, never with text search, and a file
     that does not parse fails.
   - R1 card P12 (`docs/r1-delivery/tasks/P12-per-app-visual-review.md`):
     hierarchy through weight and contrast, not colour alone; grouping through
     spacing; saturated colour only for a state or the one primary action;
     borders only where spacing leaves grouping unclear; the squint test.
   - R1 card 061a and gate WEB-01: no script, form or embed, and nothing
     loaded from another host.
2. **<https://www.superlogical.com>**, measured from its HTML and CSS on
   2026-12-01 UTC (home page, `/privacy` and one update page):

   | Principle | Evidence |
   |---|---|
   | One typeface for text and headings | `--font-sans` and `--font-heading` are both Suisse Intl, served from its own domain as one face, Regular 400. A monospace face appears once per page, for a label |
   | Three sizes in use | Home page classes: `text-small` 21 times (body), `text-h1` once, `text-caption` once |
   | Four semantic colours, each with a light and a dark value | `ink`, `paper`, `muted` and `rule`, where `rule` is `ink` at 12 to 14 % opacity. Home page: `text-ink` 19 times, `text-muted` 9 times, `bg-rule` 5 times |
   | Reading width in characters | `max-w-[60ch]`, `[62ch]` and `[72ch]` |
   | Space groups content, not boxes | Sections are separated by margins (`my-10`, `my-14`) on a 0.25rem spacing unit |
   | Tracking follows size | -0.02em for the title, -0.01em for body text, +0.04em for captions |

**Where the sources differ, the architecture wins.** superlogical sizes its
text with viewport units (`vw`), which do not follow the reader's chosen text
size, so this site uses `rem` only (P11). It loads no web font, because a face
from another host breaks WEB-01; the font token names the system font stack
until a self-hosted face is chosen.

## Rules and checks

| # | Rule | Enforced by |
|---|---|---|
| 1 | **One font.** The token `--font`, a comma-separated list of font families, is the only font. Every `font-family` is exactly `var(--font)`. The `font`, `all`, `zoom`, `font-size-adjust`, `text-size-adjust` and `content` properties are refused, because each sets, scales or adds text without naming a token. `@font-face` may only name a self-hosted face with `url()`; `local()`, `size-adjust` and `unicode-range` are refused | `scripts/check_style.py` |
| 2 | **At most three font sizes.** The tokens `--size-*`, at most three, each one `rem` value, defined once. Every `font-size` is exactly `var(--size-...)`, with no `calc()` and no fallback. On a selector naming `:root` or `html` only `color-scheme` and tokens are set: a `font-size` there would rescale every `rem` | `scripts/check_style.py` |
| 3 | **At most four colours, at most one saturated.** The tokens `--color-*`, each one hex value; they may change only under `(prefers-color-scheme: dark)`. A saturated colour (chroma above 0.2) marks a state or the one primary action. No other value holds a colour: no hex, colour function, named, system or deprecated system colour, no vendor keyword such as `-webkit-link` or `-apple-system-blue`, every `color` is exactly `var(--color-...)`, and no `initial`, `unset`, `revert` or `revert-layer`, which bring back browser colours | `scripts/check_style.py` |
| 4 | **The tokens start the inheritance, and browser defaults add nothing.** A top-level `body` rule sets `font-family`, `font-size` and `color` from tokens, and a top-level `*` rule sets all three to `inherit`, so `h2`, `small`, `code` or a link cannot bring in another size, font or colour. `inherit` for these three appears only in a rule whose selectors are all `*`, `*::before` or `*::after`, and none of them is `!important`, so no rule can undo the start. Text outside `body` is not shown: no rule styles `head` or `title`, and `*` sets no `display` or `list-style` | `scripts/check_style.py` |
| 5 | **One stylesheet.** All CSS is in `site/style.css`; no `<style>` block, `style` attribute or `data:` stylesheet | `scripts/check_style.py`, `scripts/check_site.py` |
| 6 | **Nothing from another host.** Pages use only the tags and attributes `check_site.py` lists; nothing is fetched from another host; relative links and anchors resolve; no root-absolute path, because GitHub Pages serves the site under `/unpolar/` | `scripts/check_site.py` |

The colours come from the logo in `brand/logo/`: ink is its navy `#242e4a`,
paper the bear's white `#fcfbf7`, the one saturated colour its blue
`#4863b4`, and muted a navy grey. The saturated colour marks the one primary
action, "Soon on the App Store" in the beta card. In dark mode the logo stands on a light panel,
because its letters are navy.

Reviewed by eye, not checked (P12): hierarchy through weight and contrast;
grouping through spacing; borders only where spacing is not enough; a reading
width of 60 to 72 characters; the squint test on a blurred screenshot, where
the groups and the one primary action stay identifiable.

Example: `h2 { font-size: 0.8rem; }` fails rule 2, because the size is not a
token; `h2 { font-size: var(--size-note); }` passes, and
`h2 { font-size: calc(var(--size-note) * 2); }` fails again.

**Not checked.** These change what the reader sees without a font, size or
colour value, so the checks cannot see them; review them by eye:
`transform: scale()`, `filter`, `opacity`, `mix-blend-mode` and gradients;
colours the browser draws itself, such as focus rings and `::selection`;
colour tokens with alpha, which mix into new shades where they overlap; a
`font-size` on a selector that matches the root without naming it, such as
`:not(p)`; and the colours of images such as the logo.

## Where the checks run

1. The pre-commit hook runs `make check` on the staged files. Run `make hooks`
   once per clone to enable it.
2. CI runs `make check` on every pull request.
3. The deploy workflow runs the same check before it publishes `site/`.
