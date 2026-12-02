import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().parent.parent / "scripts" / "check_site.py"
POLICY = ('<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'self\'; '
          'style-src \'self\'; img-src \'self\'; base-uri \'none\'; form-action \'none\'">')
PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">""" + POLICY + """<link rel="stylesheet" href="style.css"></head>
<body id="top">
<!-- a plain comment -->
<a href="#top">Top</a> <a href="https://example.org/">Elsewhere</a>
<a href="other.html#here">Other</a> <a href="guide/#start">Guide</a>
<img src="logo.svg" alt=""> <img src="photo.png" alt="">
<picture><source srcset="logo.svg" media="(prefers-color-scheme: dark)"><img src="photo.png" alt=""></picture>
<div><span>Grouped</span></div>
{extra}
<script src="app.js"></script>
</body></html>"""
OTHER_PAGE = '<!DOCTYPE html><html><head>' + POLICY + '</head><body><p id="here">Here</p></body></html>'
GUIDE_PAGE = '<!DOCTYPE html><html><head>' + POLICY + '</head><body><p id="start">Start</p></body></html>'
SVG = '<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg">{}</svg>'
LOGO = SVG.format('<!-- knock-out --><defs><linearGradient id="g"/></defs><rect fill="url(#g)"/>')
PNG = b"\x89PNG\r\n\x1a\n" + bytes(16)


def check(extra_html: str = "", css: str = "body { margin: 0; }", logo: str = LOGO,
          page: str = PAGE, extra_files: dict | None = None,
          links: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as directory:
        site = Path(directory) / "site"
        (site / "guide").mkdir(parents=True)
        files = {"index.html": page.format(extra=extra_html), "other.html": OTHER_PAGE,
                 "guide/index.html": GUIDE_PAGE, "style.css": css, "logo.svg": logo,
                 "photo.png": PNG, "app.js": "go()", **(extra_files or {})}
        for name, content in files.items():
            (site / name).parent.mkdir(parents=True, exist_ok=True)
            write = (site / name).write_bytes if isinstance(content, bytes) else (site / name).write_text
            write(content)
        (Path(directory) / "outside").mkdir()
        (Path(directory) / "outside.html").write_text(OTHER_PAGE)
        for name, target in (links or {}).items():
            os.symlink(target, site / name)
        return subprocess.run([sys.executable, "-I", str(CHECK), str(site)],
                              capture_output=True, text=True, check=False)


class CheckSiteTest(unittest.TestCase):
    def assert_reported(self, result: subprocess.CompletedProcess, problem: str) -> None:
        # A crash also exits with 1, so a failing case must name the expected problem.
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertIn(problem, result.stderr)

    def assert_cases(self, cases: dict) -> None:
        for name, (arguments, problem) in cases.items():
            with self.subTest(name):
                self.assert_reported(check(**arguments), problem)

    def test_given_a_page_that_uses_only_its_own_files_when_checked_then_it_passes(self):
        result = check()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_given_a_page_breaking_a_site_rule_when_checked_then_it_names_the_rule(self):
        cases = {
            "inline script": ("<script>alert(1)</script>", "not exactly <script"),
            "a script with another attribute": ('<script src="app.js" async></script>', "not exactly <script"),
            "a script in upper case": ('<SCRIPT src="app.js"></SCRIPT>', "not exactly <script"),
            "a script with code after its file": ('<script src="app.js">go()</script>', "not exactly <script"),
            "a script from another host": ('<script src="https://cdn.example.com/a.js"></script>',
                                           "from another host"),
            "a script from a data URL": ('<script src="data:text/javascript,go().js"></script>', "data: URL"),
            "a missing script": ('<script src="missing.js"></script>', "broken link"),
            "a script that is not a .js file": ('<script src="style.css"></script>', "must name a .js file"),
            "a script named .js only in its query": ('<script src="style.css?.js"></script>',
                                                     "must name a .js file"),
            "base tag": ('<base href="https://cdn.example.com/">', "not an allowed tag"),
            "inline svg": ('<svg><image href="https://cdn.example.com/a.png"/></svg>', "not an allowed tag"),
            "form": ('<form><input name="q"></form>', "not an allowed tag"),
            "event handler": ('<p onclick="go()">Hi</p>', "not an allowed attribute"),
            "style attribute": ('<p style="color: red">x</p>', "not an allowed attribute"),
            "ping": ('<a href="#top" ping="https://track.example.com/">x</a>', "not an allowed attribute"),
            "meta refresh": ('<meta http-equiv="refresh" content="0;url=https://example.com">',
                             '<meta http-equiv="refresh"> is not allowed'),
            "a tag hidden by a double equals": ('<p class=="><img src=x onerror=go()>">x</p>',
                                                "not a canonical start tag"),
            "a tag hidden by a no-break space": ('<img alt=a alt="x onerror=go() src=y" src="photo.png">',
                                                 "not a canonical start tag"),
            "an unquoted value": ('<p class=note>x</p>', "not a canonical start tag"),
            "a < in text": ("<p>1 < 2</p>", "a < in text"),
            "script behind CDATA": ("<![CDATA[><script>alert(1)</script>]]>", "may hide markup"),
            "abruptly closed comment": ("<!--><p>shown</p>-->", "may hide markup"),
            "markup inside a comment": ("<!-- <p>old</p> -->", "markup inside a comment"),
            "processing instruction": ('<?xml-stylesheet href="https://x.example/a.css"?>',
                                       "processing instruction"),
            "second declaration": ('<!DOCTYPE html PUBLIC "x">', "declaration"),
            "stylesheet from another host": ('<link rel="stylesheet" href="https://fonts.example.com/a.css">',
                                             "from another host"),
            "protocol-relative image": ('<img src="//cdn.example.com/a.png" alt="">', "from another host"),
            "a picture source from another host": ('<picture><source srcset="https://cdn.example.com/a.png">'
                                                   '<img src="photo.png" alt=""></picture>', "from another host"),
            "backslash host": ('<img src="\\\\cdn.example.com\\a.png" alt="">', "backslash"),
            "data stylesheet": ('<link rel="stylesheet" href="data:text/css,p{}">', "data: URL"),
            "javascript link in mixed case with spaces": ('<a href=" JavaScript:alert(1)">x</a>', "script URL"),
            "broken relative link": ('<a href="missing.html">x</a>', "broken link"),
            "link out of the site": ('<a href="../outside.html">x</a>', "leaves the site"),
            "missing anchor": ('<a href="#nowhere">x</a>', "missing anchor"),
            "missing anchor on another page": ('<a href="other.html#nowhere">x</a>', "missing anchor"),
            "root-absolute path": ('<a href="/index.html">x</a>', "root-absolute"),
            "a manifest link": ('<link rel="manifest" href="style.css">', '<link rel="manifest"> is not allowed'),
            "a stylesheet link to a non-CSS file": ('<link rel="stylesheet" href="logo.svg">', "must point to a .css"),
            "an entity without a semicolon": ('<a href="#q&notes">x</a>', "not a canonical start tag"),
            "an unknown entity": ('<a href="#q&notes;">x</a>', "not a known character reference"),
            "a repeated attribute": ('<link rel="manifest" rel="icon" href="logo.svg">', "repeats an attribute"),
            "a second URL hidden in srcset": ('<picture><source srcset="logo.svg?v 2x, https://x.example/a.png">'
                                              '<img src="photo.png" alt=""></picture>', "exactly one URL"),
        }
        self.assert_cases({name: ({"extra_html": html}, problem) for name, (html, problem) in cases.items()})

    def test_given_a_page_without_the_html_doctype_when_checked_then_it_fails(self):
        self.assert_reported(check(page=PAGE.removeprefix("<!DOCTYPE html>")), "must start with")

    def test_given_a_page_without_the_exact_policy_when_checked_then_it_fails(self):
        cases = {
            "no policy": (PAGE.replace(POLICY, ""), "must open with"),
            "a weaker policy": (PAGE.replace("default-src 'none'", "default-src *"), "must be exactly"),
            "a policy after the stylesheet": (PAGE.replace(POLICY, "").replace("</head>", POLICY + "</head>"),
                                              "must open with"),
            "text before the html tag": (PAGE.replace("<html", "x<html", 1), "must open with"),
            "a reference before the policy": (PAGE.replace(POLICY, "&nbsp;" + POLICY), "must open with"),
            "an end tag before the policy": (PAGE.replace(POLICY, "</br>" + POLICY), "must open with"),
            "the policy first in the body": (PAGE.replace('<meta charset="utf-8">' + POLICY, "</head><body>" + POLICY),
                                             "must open with"),
        }
        self.assert_cases({name: ({"page": page}, problem) for name, (page, problem) in cases.items()})

    def test_given_a_vendored_script_that_differs_from_its_release_when_checked_then_it_fails(self):
        self.assert_reported(check(extra_files={"vendor/p5.min.js": "go()"}), "not the vendored release")

    def test_given_a_stylesheet_that_fetches_from_elsewhere_when_checked_then_it_fails(self):
        cases = {
            "unquoted url": ("@font-face { src: url(https://fonts.example.com/f.woff2); }", "from another host"),
            "quoted url after a comment": ('/* x */ body { background: url( "//cdn.example.com/a.png" ); }',
                                           "from another host"),
            "import": ('@import "https://fonts.example.com/a.css";', "from another host"),
            "image-set through a variable": (':root { --u: "https://x.example/a.png"; } '
                                             'body { background: image-set(var(--u) 1x); }', "image-set()"),
            "data import": ('@import url("data:text/css,p{background:url(https://x.example/a.png)}");',
                            "data: URL"),
            "an import behind a byte-order mark": ('\ufeff@import "https://fonts.example.com/a.css"; body { margin: 0; }',
                                                  "from another host"),
            "-webkit-image-set": ('body { background: -webkit-image-set("a.png" 1x); }', "-webkit-image-set()"),
            "a rule that does not parse": ("body { margin: 0; } }", "does not parse"),
        }
        self.assert_cases({name: ({"css": css}, problem) for name, (css, problem) in cases.items()})

    def test_given_an_unsafe_svg_image_when_checked_then_it_names_the_rule(self):
        cases = {
            "script": ("<script>alert(1)</script>", "script is not allowed"),
            "script under another prefix": ('<s:script xmlns:s="http://www.w3.org/2000/svg">go()</s:script>',
                                            "script is not allowed"),
            "XHTML script": ('<h:script xmlns:h="http://www.w3.org/1999/xhtml">go()</h:script>',
                             "script is not allowed"),
            "foreignObject": ("<foreignObject/>", "foreignObject is not allowed"),
            "event handler": ('<rect onclick="go()"/>', "attribute onclick is not allowed"),
            "style attribute": ('<rect style="fill: red"/>', "attribute style is not allowed"),
            "xlink under another prefix": ('<rect xmlns:l="http://www.w3.org/1999/xlink" '
                                           'l:href="https://x.example/a.png"/>', "href is not allowed"),
            "paint from another host in upper case": ('<rect fill="URL(https://x.example/g.svg#a)"/>',
                                                      "refers outside itself"),
            "stylesheet instruction": ('<?xml-stylesheet href="https://x.example/a.css"?><rect/>',
                                       "processing instruction"),
            "not well-formed": ("<rect>", "not well-formed"),
            "image-set in a mask": ("<rect mask=\"image-set('https://x.example/m.png' 1x)\"/>",
                                    "function that is not allowed"),
        }
        self.assert_cases({name: ({"logo": SVG.format(body)}, problem) for name, (body, problem) in cases.items()})
        self.assert_reported(check(logo='<!DOCTYPE svg><svg xmlns="http://www.w3.org/2000/svg"/>'),
                             "<!doctype is not allowed")
        self.assert_reported(check(logo='<?xml-stylesheet href="https://x.example/a.css"?>'
                                        '<svg xmlns="http://www.w3.org/2000/svg"/>'), "processing instruction")
        self.assert_reported(check(logo=SVG.replace('version="1.0"', 'version="1.0" encoding="Shift_JIS"').format("")),
                             "declares encoding Shift_JIS")

    def test_given_a_file_the_check_cannot_read_safely_when_checked_then_it_fails(self):
        cases = {
            "a text file": ({"extra_files": {"notes.txt": "x"}}, "file type is not allowed"),
            "a stylesheet named as a PNG": ({"extra_files": {"photo.png": "body { color: red; }"}},
                                            "not a PNG image"),
            "a linked directory": ({"links": {"assets": "../outside"}}, "symbolic link"),
        }
        self.assert_cases(cases)


if __name__ == "__main__":
    unittest.main()
