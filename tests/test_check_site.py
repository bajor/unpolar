import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().parent.parent / "scripts" / "check_site.py"
PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><link rel="stylesheet" href="style.css"></head>
<body id="top">
<!-- a plain comment -->
<a href="#top">Top</a> <a href="https://example.org/">Elsewhere</a>
<a href="other.html#here">Other</a> <a href="guide/#start">Guide</a>
<img src="logo.svg" alt="">
{extra}
</body></html>"""
OTHER_PAGE = '<!DOCTYPE html><html><body><p id="here">Here</p></body></html>'
GUIDE_PAGE = '<!DOCTYPE html><html><body><p id="start">Start</p></body></html>'
LOGO = """<svg xmlns="http://www.w3.org/2000/svg"><!-- knock-out -->
<defs><linearGradient id="g"/></defs><rect fill="url(#g)"/><use href="#g"/></svg>"""


def check(extra_html: str = "", css: str = "body { margin: 0; }", logo: str = LOGO,
          extra_files: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as directory:
        site = Path(directory) / "site"
        (site / "guide").mkdir(parents=True)
        files = {"index.html": PAGE.format(extra=extra_html), "other.html": OTHER_PAGE,
                 "guide/index.html": GUIDE_PAGE, "style.css": css, "logo.svg": logo,
                 **(extra_files or {})}
        for name, text in files.items():
            (site / name).write_text(text)
        (Path(directory) / "outside.html").write_text(OTHER_PAGE)
        return subprocess.run([sys.executable, "-I", str(CHECK), str(site)],
                              capture_output=True, text=True, check=False)


class CheckSiteTest(unittest.TestCase):
    def assert_reported(self, result: subprocess.CompletedProcess, problem: str) -> None:
        # A crash also exits with 1, so a failing case must name the expected problem.
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertIn(problem, result.stderr)

    def test_given_a_page_that_uses_only_its_own_files_when_checked_then_it_passes(self):
        result = check()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_given_a_page_breaking_a_site_rule_when_checked_then_it_names_the_rule(self):
        cases = {
            "script tag": ("<script>alert(1)</script>", "not an allowed tag"),
            "base tag": ('<base href="https://cdn.example.com/">', "not an allowed tag"),
            "inline svg": ('<svg><image href="https://cdn.example.com/a.png"/></svg>', "not an allowed tag"),
            "form": ('<form><input name="q"></form>', "not an allowed tag"),
            "iframe": ('<iframe src="other.html"></iframe>', "not an allowed tag"),
            "event handler": ('<p onclick="go()">Hi</p>', "not an allowed attribute"),
            "style attribute": ('<p style="color: red">x</p>', "not an allowed attribute"),
            "ping": ('<a href="#top" ping="https://track.example.com/">x</a>', "not an allowed attribute"),
            "meta refresh": ('<meta http-equiv="refresh" content="0;url=https://example.com">',
                             "not an allowed attribute"),
            "script behind CDATA": ("<![CDATA[><script>alert(1)</script>]]>", "may hide markup"),
            "abruptly closed comment": ("<!--><p>shown</p>-->", "may hide markup"),
            "markup inside a comment": ("<!-- <p>old</p> -->", "markup inside a comment"),
            "stylesheet from another host": ('<link rel="stylesheet" href="https://fonts.example.com/a.css">',
                                             "from another host"),
            "protocol-relative image": ('<img src="//cdn.example.com/a.png" alt="">', "from another host"),
            "data stylesheet": ('<link rel="stylesheet" href="data:text/css,p{}">', "data: URL"),
            "javascript link in mixed case with spaces": ('<a href=" JavaScript:alert(1)">x</a>', "script URL"),
            "broken relative link": ('<a href="missing.html">x</a>', "broken link"),
            "link out of the site": ('<a href="../outside.html">x</a>', "leaves the site"),
            "missing anchor": ('<a href="#nowhere">x</a>', "missing anchor"),
            "missing anchor on another page": ('<a href="other.html#nowhere">x</a>', "missing anchor"),
            "root-absolute path": ('<a href="/index.html">x</a>', "root-absolute"),
        }
        for name, (extra_html, problem) in cases.items():
            with self.subTest(name):
                self.assert_reported(check(extra_html=extra_html), problem)

    def test_given_a_stylesheet_that_fetches_from_elsewhere_when_checked_then_it_fails(self):
        cases = {
            "unquoted url": ("@font-face { src: url(https://fonts.example.com/f.woff2); }", "from another host"),
            "quoted url after a comment": ('/* x */ body { background: url( "//cdn.example.com/a.png" ); }',
                                           "from another host"),
            "import": ('@import "https://fonts.example.com/a.css";', "from another host"),
            "image-set": ('body { background: image-set("https://cdn.example.com/a.png" 1x); }',
                          "from another host"),
            "data import": ('@import url("data:text/css,p{background:url(https://x.example/a.png)}");',
                            "data: URL"),
        }
        for name, (css, problem) in cases.items():
            with self.subTest(name):
                self.assert_reported(check(css=css), problem)

    def test_given_an_unsafe_svg_or_an_unknown_file_type_when_checked_then_it_fails(self):
        svg = '<svg xmlns="http://www.w3.org/2000/svg">{}</svg>'
        cases = {
            "script in an svg": ({"logo": svg.format("<script>alert(1)</script>")}, "may hide markup"),
            "foreignObject in an svg": ({"logo": svg.format("<foreignObject></foreignObject>")},
                                        "not allowed in an SVG"),
            "event handler in an svg": ({"logo": svg.format('<rect onclick="go()"/>')}, "not allowed in an SVG"),
            "svg image from another host": ({"logo": svg.format('<image href="https://cdn.example.com/a.png"/>')},
                                            "refers outside itself"),
            "svg xlink to a script": ({"logo": svg.format('<a xlink:href="javascript:go()"><rect/></a>')},
                                      "refers outside itself"),
            "svg paint from another host": ({"logo": svg.format('<rect fill="url(https://x.example/g.svg#a)"/>')},
                                            "refers outside itself"),
            "a JavaScript file": ({"extra_files": {"app.js": "go()"}}, "file type is not allowed"),
        }
        for name, (arguments, problem) in cases.items():
            with self.subTest(name):
                self.assert_reported(check(**arguments), problem)


if __name__ == "__main__":
    unittest.main()
