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
     loaded from another host. Since 2026-12-02 this site runs one script of
     its own, the sketch at the top, under a Content Security Policy that keeps
     "nothing from another host" in the browser (rule 6); WEB-01 still says
     "no script" and is to be brought in line.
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
   | The top stays, the rest scrolls over it (measured 2026-12-02 UTC) | The hero is `sticky top-14 -z-10`, the content after it `relative z-10`; a script lowers the hero's `opacity` as the page scrolls, on a 390px-wide window to 0.33 after 200px and to 0 after 400px. Only the beta card has a background (`bg-paper`); the text after it has none and reads on the page over the faded hero |
| A field at the window's right edge holds the scrollbar (measured 2026-12-02 UTC) | `.field-panel` is `fixed`, 12px from the window's top, right and bottom, with 14px corners: 10px wide on a 390px window, 80px at 900px and 366px at 1280px. Its scrollbar is a pill 10px wide (6px on a phone) whose height is the window's share of the page, and the browser's own scrollbar is hidden (`scrollbar-width: none`) |

**Where the sources differ, the architecture wins.** superlogical sizes its
text with viewport units (`vw`), which do not follow the reader's chosen text
size, so this site uses `rem` only (P11). It loads no web font, because a face
from another host breaks WEB-01; the font token names the system font stack
until a self-hosted face is chosen. superlogical fades its hero with a
script; this site does it with a CSS scroll timeline, so the fade needs no script.

## Rules and checks

| # | Rule | Enforced by |
|---|---|---|
| 1 | **One font.** The token `--font`, a comma-separated list of font families, is the only font. Every `font-family` is exactly `var(--font)`. The `font`, `all`, `zoom`, `font-size-adjust`, `text-size-adjust` and `content` properties are refused, because each sets, scales or adds text without naming a token. `@font-face` may only name a self-hosted face with `url()`; `local()`, `size-adjust` and `unicode-range` are refused | `scripts/check_style.py` |
| 2 | **At most three font sizes.** The tokens `--size-*`, at most three, each one `rem` value, defined once. Every `font-size` is exactly `var(--size-...)`, with no `calc()` and no fallback. On a selector naming `:root` or `html` only `color-scheme` and tokens are set: a `font-size` there would rescale every `rem` | `scripts/check_style.py` |
| 3 | **At most four colours, at most one saturated.** The tokens `--color-*`, each one hex value; they may change only under `(prefers-color-scheme: dark)`. A saturated colour (chroma above 0.2) marks a state or the one primary action. No other value holds a colour: no hex, colour function, named, system or deprecated system colour, no vendor keyword such as `-webkit-link` or `-apple-system-blue`, every `color` is exactly `var(--color-...)`, and no `initial`, `unset`, `revert` or `revert-layer`, which bring back browser colours | `scripts/check_style.py` |
| 4 | **The tokens start the inheritance, and browser defaults add nothing.** A top-level `body` rule sets `font-family`, `font-size` and `color` from tokens, and a top-level `*` rule sets all three to `inherit`, so `h2`, `small`, `code` or a link cannot bring in another size, font or colour. `inherit` for these three appears only in a rule whose selectors are all `*`, `*::before` or `*::after`, and none of them is `!important`, so no rule can undo the start. Text outside `body` is not shown: no rule styles `head` or `title`, and `*` sets no `display` or `list-style` | `scripts/check_style.py` |
| 5 | **One stylesheet.** All CSS is in `site/style.css`; no `<style>` block, `style` attribute or `data:` stylesheet | `scripts/check_style.py`, `scripts/check_site.py` |
| 6 | **Nothing from another host.** Pages use only the tags and attributes `check_site.py` lists; nothing is fetched from another host; relative links and anchors resolve; no root-absolute path, because GitHub Pages serves the site under `/unpolar/`. A script is a file of this site, written exactly `<script src="FILE.js"></script>` with no query or fragment, and every page opens with `<!DOCTYPE html><html><head>`, an optional `<meta charset="utf-8">` and the one Content Security Policy (`default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'`), whitespace aside: text, a reference or an end tag before it would make browsers start `<body>` and ignore the policy. So the browser refuses whatever a script would fetch or send elsewhere. A vendored script matches the SHA-256 of its release: `site/vendor/p5.min.js` is p5.js 1.11.13 from npm | `scripts/check_site.py` |
| 7 | **Animation only fades.** `@keyframes` stand at the top level, and a frame sets only `opacity`, one number from 0 to 1 or one percentage from 0 to 100%, so an animation only fades an element into what lies behind it and sets no colour, size or font of its own. `@media` and `@supports` hold rules that keep every rule above; a token changes only under `@media (prefers-color-scheme: dark)` | `scripts/check_style.py` |

The colours are polar: ink is a polar-night navy `#08192b`, paper an ice
white `#f4f9fc`, muted a steel blue-grey `#3c5468`, and the one saturated
colour a glacier blue `#0a68b0`; dark mode turns them into a polar night,
`#050f1a` paper with `#edf6fc` ink, `#a4bccd` muted and an ice blue
`#62c3f2`. Text contrast is 16.7:1 in light mode and 17.6:1 in dark mode,
muted text at least 7.4:1. The saturated colour marks the one primary action,
"Soon on the App Store" in the beta card, and in the sketch the selected
answers and the "Add filter" button. The app icon keeps the logo's colours.

**The top stays while the page scrolls over it.** Where the window is at least
40rem tall, the header (the title and the sketch) is `position: sticky` and
the `.sheet` after it, from the beta card down, scrolls over it. With CSS
scroll timelines the header fades into the page in step with the scroll,
and the sheet has no background: only the beta card keeps one, so the text
reads on the page's own paper. The header is at `opacity: 0.3` after 10rem,
where the first text after the beta card reaches the header's last line, so
it still shows faintly under the text, and at 0 after 40rem, a little past
the header's height. Text over the header at 0.3 keeps at least 8.6:1
contrast in light mode and 7.0:1 in dark mode, even over the header's own
text. Without scroll timelines the header only stays, and the sheet keeps its
background and covers it. Example: a window scrolled by 5rem (80px) shows the
header at `opacity: 0.65`, by 21rem (336px) at 0.19; after 40rem the header
is gone and the sketch stops drawing. Below `opacity: 0.5`, after about 7rem,
the sketch still draws but takes no input, so a finger on it scrolls the page.

**The sketch** (`site/sandbox.js`, on p5.js) is an impression of unpolar, not
the app: made-up posts, a filter you add, and the posts it dims frosting over.
The 18 posts form a flat picker, as the time picker on iOS without the drum:
rows of one height, as tall as the longest post, move a tick at a time and
always stop with one post in the middle of the feed's window, the others
fainter by half for each row away. The bar keeps the room of its
tallest question whether the filter is open or closed, so the window and its
middle stay put. The picker ticks on by itself every 3.2 s, and after the last
post comes the first again, about a minute a round. A drag moves the rows
with the finger and, let go, flings on as far as its speed takes it in 0.25 s,
at most four rows, and stops on the nearest; the wheel, once the sketch has
focus (the page keeps it until then), does the same once it has stopped for
0.2 s; the up and down arrows tick one row on or back; a tap on another row
moves it to the middle. The
steps wait 5 s after the reader's own input and do not run with
`prefers-reduced-motion`. A finger on the sketch drags the feed while the
header is at least half opaque, and scrolls the page after that.
It reads its colours, the font and the sizes `--size-text` and `--size-note`
from the tokens (`site/tokens.js`), so it follows them and dark mode.

**The progress bar** (`site/progress.js`, on p5.js) runs along the top of the
window, 0.75rem from its top and sides, as superlogical's field stands 0.75rem
from the window's edges, and 0.75rem tall. It lies on the axis of a 2.25rem
band of the page's colour: text scrolling up is cut 0.75rem below the bar, as
far below its middle as its middle is below the window's top, so no letter
reaches it; the beta card, the one thing with a background of its own, passes
over the band and the bar; and a section a link jumps to stops below the
band. It fills from the left as the page
scrolls down and empties as it scrolls back up; its outline is always there,
and its empty part is the page's colour. It takes the place of the browser's
scrollbar while it runs (without JavaScript the browser's stays), and a press
or a drag along it scrolls the page to the same share. The fill is a gradient
of Perlin noise between the page's colour and its blue, `--color-paper` and
`--color-accent`, the blue of the yes and no buttons, after Daniel Shiffman's
noise sketches for p5.js: noise in three dimensions, along the bar, across it
and, as the third, how far the page is scrolled, so the gradient shifts as the
page scrolls and comes back as it scrolls back. The seed is new on every visit.
Example: on a 1280px window the bar is 1256px wide, and scrolled halfway down
the page it is filled to 628px.

**The beta card casts a light shadow**, always, so it reads as lifted over
the page and, as it scrolls up, over the band and the progress bar. No colour
token has alpha, so `.beta-shadow`, an empty layer with the card's shape under
it, casts the shadow in `--color-ink` at full strength and fades as a whole,
to `opacity: 0.22`. In dark mode the ink is light and no token is darker than
the page, so a shadow in a token would be a light halo or would not show;
there `filter: brightness(0)` turns the shadow black, at 0.9. This black is the
one exception to rule 3: a colour outside the tokens, only in this shadow.
Example: in light mode the shadow is at most 22 % ink, just below the card's
bottom edge, and is gone 3.5rem below it; in dark mode the page just below
the card goes from `#050f1a` to nearly black.

Reviewed by eye, not checked (P12): hierarchy through weight and contrast;
grouping through spacing; borders only where spacing is not enough; a reading
width of 60 to 72 characters; the squint test on a blurred screenshot, where
the groups and the one primary action stay identifiable.

Example: `h2 { font-size: 0.8rem; }` fails rule 2, because the size is not a
token; `h2 { font-size: var(--size-note); }` passes, and
`h2 { font-size: calc(var(--size-note) * 2); }` fails again.

**Not checked.** These change what the reader sees without a font, size or
colour value, so the checks cannot see them; review them by eye:
`transform: scale()`, `filter`, `opacity` outside a frame, `mix-blend-mode`
and gradients; what a script draws on a canvas, such as the sketch's
translucent cards and the progress bar's noise; a `transition` between colour tokens, which passes
through colours between them;
colours the browser draws itself, such as focus rings and `::selection`;
colour tokens with alpha, which mix into new shades where they overlap; a
`font-size` on a selector that matches the root without naming it, such as
`:not(p)`; and the colours of images such as the logo.

## Where the checks run

1. The pre-commit hook runs `make check` on the staged files. Run `make hooks`
   once per clone to enable it.
2. CI runs `make check` on every pull request.
3. The deploy workflow runs the same check before it publishes `site/`.
