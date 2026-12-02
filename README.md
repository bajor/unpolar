# unpolar website

The project website of unpolar, served by GitHub Pages at
<https://bajor.github.io/unpolar/>. This repository holds only the website.
unpolar's architecture is on Entire:
<https://entire.com/et/unpolar/unpolar-architecture>.

## Rules

The pages in `site/` are plain HTML and CSS. They run no script, hold no form
or embed, and load nothing from another host: no analytics, and no fonts or
images from elsewhere. Put images in `site/` and refer to them with relative
paths, because GitHub Pages serves the site under `/unpolar/`. The house
style (one font, at most three font sizes, at most four colours) and its
sources are in [STYLE.md](STYLE.md).

## Brand assets

`brand/` holds the logo kit as the owner delivered it: the logo and the iOS
app icon set. `site/images/` holds copies of the files the page uses, because
only `site/` is published.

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
