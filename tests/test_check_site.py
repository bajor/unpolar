import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().parent.parent / "scripts" / "check_site.py"
PAGE = """<!DOCTYPE html>
<html><head><link rel="stylesheet" href="style.css"></head>
<body id="top">
<a href="#top">Top</a> <a href="https://example.org/">Elsewhere</a>
<a href="mailto:someone@example.org">Mail</a>
<img src="logo.svg" alt=""> <img src="data:image/gif;base64,R0lGODlhAQABAAAAACw=" alt="">
{extra}
</body></html>"""
LOGO = '<svg xmlns="http://www.w3.org/2000/svg"/>'


def check(extra_html: str = "", css: str = "body { color: black; }") -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as directory:
        site = Path(directory)
        (site / "index.html").write_text(PAGE.format(extra=extra_html))
        (site / "style.css").write_text(css)
        (site / "logo.svg").write_text(LOGO)
        return subprocess.run([sys.executable, "-I", str(CHECK), str(site)],
                              capture_output=True, text=True, check=False)


class CheckSiteTest(unittest.TestCase):
    def assert_reported_problem(self, result: subprocess.CompletedProcess) -> None:
        # A crash also exits with 1, so a failing case must fail by a reported problem.
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_given_a_page_that_loads_only_its_own_files_when_checked_then_it_passes(self):
        result = check()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_given_a_page_breaking_a_site_rule_when_checked_then_it_fails(self):
        cases = {
            "script tag": "<script>alert(1)</script>",
            "event handler": '<p onclick="go()">Hi</p>',
            "form": '<form><input name="q"></form>',
            "stylesheet from another host": '<link rel="stylesheet" href="https://fonts.example.com/a.css">',
            "protocol-relative image": '<img src="//cdn.example.com/a.png" alt="">',
            "javascript link in mixed case with spaces": '<a href=" JavaScript:alert(1)">x</a>',
            "broken relative link": '<a href="missing.html">x</a>',
            "missing anchor": '<a href="#nowhere">x</a>',
            "root-absolute path": '<a href="/index.html">x</a>',
            "style attribute": '<p style="color: red">x</p>',
            "style block": "<style>p { margin: 0; }</style>",
        }
        for name, extra_html in cases.items():
            with self.subTest(name):
                result = check(extra_html=extra_html)
                self.assert_reported_problem(result)

    def test_given_a_stylesheet_that_loads_from_another_host_when_checked_then_it_fails(self):
        cases = {
            "unquoted url": "@font-face { src: url(https://fonts.example.com/f.woff2); }",
            "quoted url after a comment": '/* x */ body { background: url( "//cdn.example.com/a.png" ); }',
            "import": '@import "https://fonts.example.com/a.css";',
        }
        for name, css in cases.items():
            with self.subTest(name):
                result = check(css=css)
                self.assert_reported_problem(result)


if __name__ == "__main__":
    unittest.main()
