# unpolar website

The project website of unpolar, served by GitHub Pages at
<https://bajor.github.io/unpolar/>. This repository holds only the website.
unpolar's architecture is on Entire:
<https://entire.com/et/unpolar/unpolar-architecture>.

## Rules

The pages in `site/` are HTML and CSS. The site's own scripts run on p5.js:
the sketch `site/sandbox.js` at the top of the page, the progress bar
`site/progress.js`, and `site/tokens.js`, which reads the colours and sizes
both draw with. Pages hold no
form or embed and load nothing from another host: no analytics, and no fonts,
scripts or images from elsewhere; the Content Security Policy every page
carries makes the browser refuse anything else. Put images in `site/` and refer to them with relative
paths, because GitHub Pages serves the site under `/unpolar/`. The house
style (one font, at most three font sizes, at most four colours) and its
sources are in [STYLE.md](STYLE.md).

## Brand assets

`brand/` holds the logo kit as the owner delivered it: the logo and the iOS
app icon set. `site/images/` holds copies of the files the page uses, because
only `site/` is published.

## Vendored code

`site/vendor/p5.min.js` is p5.js 1.11.13, unchanged from the npm package
`p5@1.11.13`, under the LGPL-2.1 in [LICENSE-p5.js.txt](LICENSE-p5.js.txt).
`scripts/check_site.py` pins its SHA-256. To update it:

1. Download the package from npm and compare its SHA-512 with the `integrity`
   value the registry lists; stop if they differ.
2. Copy `lib/p5.min.js` and `license.txt`, and set the new SHA-256 in
   `VENDORED` in `scripts/check_site.py`.
3. Open the page over HTTP and read the browser console: a request the
   policy blocks means the release fetches something on its own. p5.js 2.4.0
   fetches translations from jsDelivr at load, which is why the site uses the
   1.x line.

## Check

`make check` creates `.venv` with the pinned CSS parser of
`requirements.txt`, runs the checks' tests, and checks `site/` with
`scripts/check_site.py` and `scripts/check_style.py`. CI runs the same
command on every pull request and before every deploy.

Run `make hooks` once per clone: the pre-commit hook then runs `make check`
on the staged files and stops a commit that breaks a rule. `make hooks` sets
`core.hooksPath`, so Git no longer runs hooks in `.git/hooks`; if Entire
capture is enabled here later, call its hooks from `.githooks/`.

## Deploy

A push to `main` runs `.github/workflows/deploy.yml`: it runs the check,
uploads `site/` and publishes it to GitHub Pages.

## License

[Apache-2.0](LICENSE)
