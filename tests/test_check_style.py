import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().parent.parent / "scripts" / "check_style.py"
# A near-white paper and one saturated accent: the most a stylesheet may hold.
TOKENS = """:root {
  --font: system-ui, sans-serif;
  --size-title: 2rem;
  --size-text: 1.125rem;
  --size-note: 0.875rem;
  --color-ink: #1c1c1e;
  --color-paper: #fbfbfd;
  --color-muted: #6e6e73;
  --color-accent: #3f5bd8;
}
@media (prefers-color-scheme: dark) {
  :root { --color-ink: #f5f5f7; --color-paper: #111114; }
}
"""
RULES = """* { font-family: inherit; font-size: inherit; color: inherit; }
body { font-family: var(--font); font-size: var(--size-text); color: var(--color-ink);
       background: var(--color-paper); }
h1 { font-size: var(--size-title); }
a { color: var(--color-accent); border-bottom: 1px solid var(--color-muted);
    text-decoration-color: currentColor; background: transparent; }
@media (min-width: 40rem) { body { padding: 2rem; } }
@font-face { font-family: "Logo Face"; src: url(logo.woff2); }
"""


def check(css: str, extra_files: tuple[str, ...] = ()) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as directory:
        site = Path(directory)
        (site / "style.css").write_text(css)
        for name in extra_files:
            (site / name).write_text("")
        return subprocess.run([sys.executable, str(CHECK), str(site)],
                              capture_output=True, text=True, check=False)


class CheckStyleTest(unittest.TestCase):
    def assert_reported(self, result: subprocess.CompletedProcess, problem: str) -> None:
        # A crash also exits with 1, so a failing case must name the expected problem.
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertIn(problem, result.stderr)

    def test_given_one_font_three_sizes_and_one_saturated_colour_when_checked_then_it_passes(self):
        result = check(TOKENS + RULES)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_given_tokens_breaking_the_house_style_when_checked_then_it_names_the_rule(self):
        cases = {
            "a fourth size token": (TOKENS.replace("--size-note", "--size-tiny: 0.75rem; --size-note"),
                                    "4 size tokens"),
            "a size token in px": (TOKENS.replace("1.125rem", "18px"), "one rem value"),
            "a size token in vw": (TOKENS.replace("2rem", "4vw"), "one rem value"),
            "a fifth colour token": (TOKENS.replace("--color-muted", "--color-rule: #ddd; --color-muted"),
                                     "5 colour tokens"),
            "a second saturated colour": (TOKENS.replace("#6e6e73", "#e11d48"), "saturated colour tokens"),
            "a colour token that is not hex": (TOKENS.replace("#6e6e73", "gray"), "one hex value"),
            "a colour under another name": (TOKENS.replace("--font:", "--brand: #e11d48; --font:"),
                                            "holds a colour"),
            "no font token": (TOKENS.replace("--font:", "--face:"), "no font token"),
            "a size changed by a media query": (TOKENS + "@media (min-width: 40rem) { :root { --size-title: 3rem; } }",
                                                "only colours change"),
            "a token defined outside :root": (TOKENS + "p { --color-x: #111; }", "outside :root"),
        }
        for name, (tokens, problem) in cases.items():
            with self.subTest(name):
                self.assert_reported(check(tokens + RULES), problem)

    def test_given_a_rule_breaking_the_house_style_when_checked_then_it_names_the_rule(self):
        cases = {
            "a literal font size": ("p { font-size: 1.1rem; }", "exactly var(--size-...)"),
            "a size token inside calc": ("h2 { font-size: calc(var(--size-title) * 2); }",
                                         "exactly var(--size-...)"),
            "a size token with a fallback": ("small { font-size: var(--size-note, 13px); }",
                                             "exactly var(--size-...)"),
            "a font size inside a media query": ("@media (min-width: 1px) { p { font-size: 13px; } }",
                                                 "exactly var(--size-...)"),
            "a font size on the root": ("html { font-size: var(--size-note); }", "rescales every rem token"),
            "a second font": ("code { font-family: ui-monospace, monospace; }", "use var(--font)"),
            "the font shorthand": ("p { font: 1rem serif; }", "font is refused"),
            "all reset to browser values": ("h2, code { all: revert; }", "all is refused"),
            "zoom": ("h2 { zoom: 1.6; }", "zoom is refused"),
            "a browser colour by keyword": ("a { color: revert; }", "only inherit may stand"),
            "a hex colour": ("a { color: #0000ee; }", "use a var(--color-...) token"),
            "a named colour": ("h2 { color: red; }", "use a var(--color-...) token"),
            "a system colour": ("h2 { color: LinkText; }", "use a var(--color-...) token"),
            "a colour function": ("a { border: 1px solid rgb(0 0 238); }", "use a var(--color-...) token"),
            "a colour from light-dark": ("a { color: light-dark(red, lime); }", "use a var(--color-...) token"),
            "an undefined token": ("p { color: var(--color-link); }", "not defined in :root"),
            "a malformed var": ("p { margin: var({}); }", "without a fallback"),
            "an unsupported at-rule": ("@supports (display: grid) { p { margin: 0; } }", "not supported"),
            "a nested rule": ("p { span { margin: 0; } }", "nested rules"),
            "a declaration that does not parse": ("p { margin 0; }", "nested rules and parse errors"),
            "a rule that does not parse": ("p { margin: 0; } }", "cannot parse"),
        }
        for name, (rule, problem) in cases.items():
            with self.subTest(name):
                self.assert_reported(check(TOKENS + RULES + rule), problem)

    def test_given_no_start_or_reset_of_inheritance_when_checked_then_it_fails(self):
        cases = {
            "no reset": (RULES.replace("font-size: inherit; ", ""), "rule sets font-family"),
            "a reset only for print": (RULES.replace("* {", "@media print { * {").replace(
                "color: inherit; }", "color: inherit; } }", 1), "rule sets font-family"),
            "no body rule": (RULES.replace("body {", "main {"), "`body` rule must set font-family"),
        }
        for name, (rules, problem) in cases.items():
            with self.subTest(name):
                self.assert_reported(check(TOKENS + rules), problem)

    def test_given_a_second_stylesheet_when_checked_then_it_fails(self):
        self.assert_reported(check(TOKENS + RULES, extra_files=("extra.css",)), "exactly one stylesheet")


if __name__ == "__main__":
    unittest.main()
