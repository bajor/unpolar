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
a { color: var(--color-accent); border-bottom: 1px solid var(--color-muted); }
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
    def assert_reported_problem(self, result: subprocess.CompletedProcess) -> None:
        # A crash also exits with 1, so a failing case must fail by a reported problem.
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_given_one_font_three_sizes_and_one_saturated_colour_when_checked_then_it_passes(self):
        result = check(TOKENS + RULES)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_given_a_stylesheet_breaking_the_house_style_when_checked_then_it_fails(self):
        cases = {
            "a fourth size token": TOKENS.replace("--size-note", "--size-tiny: 0.75rem; --size-note"),
            "a size token in px": TOKENS.replace("1.125rem", "18px"),
            "a size token in vw": TOKENS.replace("2rem", "4vw"),
            "a literal font size": TOKENS + "p { font-size: 1.1rem; }",
            "a second font": TOKENS + "code { font-family: ui-monospace, monospace; }",
            "a second font token": TOKENS.replace("--size-title", "--font-mono: monospace; --size-title"),
            "the font shorthand": TOKENS + "p { font: 1rem serif; }",
            "a hex colour outside the tokens": TOKENS + "a { color: #0000ee; }",
            "a colour function outside the tokens": TOKENS + "a { border: 1px solid rgb(0 0 238); }",
            "a fifth colour token": TOKENS.replace("--color-muted", "--color-rule: #ddd; --color-muted"),
            "a second saturated colour": TOKENS.replace("#6e6e73", "#e11d48"),
            "a colour token that is not hex": TOKENS.replace("#6e6e73", "gray"),
            "an undefined token": TOKENS + "p { color: var(--color-link); }",
            "a token defined outside :root": TOKENS + "p { --color-x: #111; }",
            "an unsupported at-rule": TOKENS + "@supports (display: grid) { p { margin: 0; } }",
        }
        for name, tokens in cases.items():
            with self.subTest(name):
                result = check(tokens + RULES)
                self.assert_reported_problem(result)

    def test_given_no_reset_of_browser_defaults_when_checked_then_it_fails(self):
        result = check(TOKENS + RULES.replace("font-size: inherit; ", ""))
        self.assert_reported_problem(result)

    def test_given_a_second_stylesheet_when_checked_then_it_fails(self):
        result = check(TOKENS + RULES, extra_files=("extra.css",))
        self.assert_reported_problem(result)


if __name__ == "__main__":
    unittest.main()
