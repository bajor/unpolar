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
@supports (animation-timeline: scroll()) {
  header { animation: shade linear both; animation-timeline: scroll(root); animation-range: 0 30rem; }
}
@keyframes shade { from { filter: brightness(1); } to { filter: brightness(0.4); } }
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
            "a colour changed by a width query": (TOKENS + "@media (min-width: 40rem) { :root { --color-ink: #000; } }",
                                                  "only colours change"),
            "a colour changed by a feature query": (TOKENS + "@supports (display: grid) { :root { --color-ink: #000; } }",
                                                    "only colours change"),
            "a saturated colour only in dark mode": (TOKENS.replace("--color-paper: #111114", "--color-paper: #e11d48"),
                                                     "saturated colour tokens"),
            "a font token that is a keyword": (TOKENS.replace("system-ui, sans-serif", "initial"),
                                               "list of font names"),
            "a font token that is a variable": (TOKENS.replace("system-ui, sans-serif", "var(--size-text)"),
                                                "list of font names"),
            "a font token that is inherit": (TOKENS.replace("system-ui, sans-serif", "inherit"), "list of font names"),
            "a font token with an empty family": (TOKENS.replace("system-ui, sans-serif", ","), "list of font names"),
            "a font token with two strings in a family": (TOKENS.replace("system-ui, sans-serif", '"A" "B"'),
                                                          "list of font names"),
            "a font token naming default": (TOKENS.replace("system-ui, sans-serif", "default"), "list of font names"),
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
            "a font size on html": ("html { font-size: var(--size-note); }", "rescales every rem token"),
            "a font size on :root": (":root { font-size: var(--size-note); }", "rescales every rem token"),
            "a font size on a disguised html": ("html:not(#x) { font-size: var(--size-note); }",
                                                "rescales every rem token"),
            "a token defined only in dark mode": ("@media (prefers-color-scheme: dark) { :root { --color-night: #000; } } "
                                                  "p { color: var(--color-night); }", "not defined in :root"),
            "a second font": ("code { font-family: ui-monospace, monospace; }", "use var(--font)"),
            "the font shorthand": ("p { font: 1rem serif; }", "font is refused"),
            "all reset to browser values": ("h2, code { all: revert; }", "all is refused"),
            "zoom": ("h2 { zoom: 1.6; }", "zoom is refused"),
            "font-size-adjust": ("h2 { font-size-adjust: 0.9; }", "font-size-adjust is refused"),
            "generated text": ("html::before { content: 'Draft'; }", "content is refused"),
            "revert": ("a { color: revert; }", "only inherit may stand"),
            "initial": ("h2 { color: initial; }", "only inherit may stand"),
            "unset": ("h2 { margin: unset; }", "only inherit may stand"),
            "revert-layer": ("h2 { color: revert-layer; }", "only inherit may stand"),
            "a vendor colour keyword": ("h1 { color: -webkit-link; }", "vendor keywords"),
            "a deprecated system colour": ("h2 { background: ButtonShadow; }", "use a var(--color-...) token"),
            "inherit outside the reset": ("body, .page { font-family: inherit; }", "only in the top-level"),
            "inherit on body under a media query": ("@media (min-width: 1px) { body { color: inherit; } }",
                                                     "only in the top-level"),
            "an important font size": ("h2 { font-size: var(--size-note) !important; }", "!important"),
            "a face with a local glyph source": ('@font-face { font-family: "X"; src: local("DejaVu Serif"); }',
                                                 "only from url()"),
            "a face with size-adjust": ('@font-face { font-family: "X"; src: url(x.woff2); size-adjust: 250%; }',
                                        "size-adjust is refused"),
            "a hex colour": ("a { background: #0000ee; }", "use a var(--color-...) token"),
            "a named colour": ("h2 { background: red; }", "use a var(--color-...) token"),
            "a system colour": ("h2 { border-color: LinkText; }", "use a var(--color-...) token"),
            "a colour that is not a colour token": ("h2 { color: var(--size-text); }", "color is var(--size-text)"),
            "currentColor as the colour": ("body:not(.x) { color: currentColor; }", "color is currentColor"),
            "a Safari vendor keyword": ("h1 { background: -apple-system-blue; }", "vendor keywords"),
            "a Mozilla vendor keyword": ("h1 { background: -moz-buttontext; }", "vendor keywords"),
            "text-size-adjust": ("body { -webkit-text-size-adjust: 200%; }", "-webkit-text-size-adjust is refused"),
            "inherit in a list with the reset": ("*, body { color: inherit; }", "inherit belongs only"),
            "inherit in a reset under a media query": ("@media (min-width: 1px) { * { color: inherit; } }",
                                                       "inherit belongs only"),
            "head or title shown": ("head, title { display: block; }", "styles head or title"),
            "a marker on the root": ('html { display: list-item; list-style: "Draft " inside; }', "on the root"),
            "display on every element": ("* { display: block; }", "display on *"),
            "nesting too deep to check": ("p { margin: " + "(" * 3000 + "; }", "nested too deeply"),
            "a colour function": ("a { border: 1px solid rgb(0 0 238); }", "use a var(--color-...) token"),
            "a colour from light-dark": ("a { background: light-dark(red, lime); }", "use a var(--color-...) token"),
            "an undefined token": ("p { color: var(--color-link); }", "not defined in :root"),
            "a malformed var": ("p { margin: var({}); }", "without a fallback"),
            "an unsupported at-rule": ("@layer base { p { margin: 0; } }", "not supported"),
            "a literal font size under @supports": ("@supports (display: grid) { p { font-size: 13px; } }",
                                                    "exactly var(--size-...)"),
            "keyframes inside a media query": ("@media (min-width: 1px) { @keyframes x { to { filter: brightness(0); } } }",
                                               "not supported"),
            "a frame that changes the colour": ("@keyframes x { to { color: var(--color-accent); } }",
                                                "a frame only darkens"),
            "a frame that changes the size": ("@keyframes x { to { font-size: var(--size-title); } }",
                                              "a frame only darkens"),
            "a frame that changes a background": ("@keyframes x { to { background: var(--color-ink); } }",
                                                  "a frame only darkens"),
            "a frame that shifts the hue": ("@keyframes x { to { filter: brightness(0.5) hue-rotate(90deg); } }",
                                            "a frame only darkens"),
            "a frame that changes a token": ("@keyframes x { to { --color-ink: #000; } }", "a frame only darkens"),
            "a frame with an empty filter": ("@keyframes x { to { filter: ; } }", "a frame only darkens"),
            "a frame with a revert": ("@keyframes x { to { filter: revert; } }", "a frame only darkens"),
            "a frame that lightens": ("@keyframes x { to { filter: brightness(5); } }", "a frame only darkens"),
            "a frame that lightens by percent": ("@keyframes x { to { filter: brightness(1000%); } }",
                                                 "a frame only darkens"),
            "a frame that lightens through calc": ("@keyframes x { to { filter: brightness(calc(9)); } }",
                                                   "a frame only darkens"),
            "a frame that darkens another property": ("@keyframes x { to { backdrop-filter: brightness(0.5); } }",
                                                      "a frame only darkens"),
            "an at-rule among frames": ("@keyframes x { @media print { to { filter: brightness(0); } } }",
                                        "other than frames"),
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
            "a body rule only under a media query": (RULES.replace("body {", "@media (min-width: 1px) { body {").replace(
                "background: var(--color-paper); }", "background: var(--color-paper); } }"),
                "`body` rule must set font-family"),
            "a reset without colour": (RULES.replace(" color: inherit; }", " }", 1), "rule sets font-family"),
            "a body rule without a size": (RULES.replace("font-size: var(--size-text); color", "color"),
                                           "`body` rule must set font-size"),
            "a body rule without a colour": (RULES.replace("color: var(--color-ink);\n", "\n"),
                                             "`body` rule must set color"),
        }
        for name, (rules, problem) in cases.items():
            with self.subTest(name):
                self.assert_reported(check(TOKENS + rules), problem)

    def test_given_a_stylesheet_written_by_another_tool_when_checked_then_it_passes(self):
        cases = {
            "a charset rule": '@charset "utf-8";\n' + TOKENS + RULES,
            "a byte order mark": "\ufeff" + TOKENS + RULES,
            "a minified dark-mode query": TOKENS.replace("(prefers-color-scheme: dark)",
                                                         "(prefers-color-scheme:dark)") + RULES,
        }
        for name, css in cases.items():
            with self.subTest(name):
                result = check(css)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_given_a_second_stylesheet_when_checked_then_it_fails(self):
        self.assert_reported(check(TOKENS + RULES, extra_files=("extra.css",)), "exactly one stylesheet")


if __name__ == "__main__":
    unittest.main()
