"""Check that the site keeps the house style of STYLE.md.

The font, the type sizes and the colours are tokens in :root of the one
stylesheet, and every other rule uses them. So a page shows one font, at most
three sizes that follow the reader's text size, and at most four colours, at
most one of them saturated.

Usage: python3 scripts/check_style.py SITE_DIR
"""

import string
import sys
from dataclasses import dataclass
from pathlib import Path

import tinycss2

STYLESHEET = "style.css"
TOKEN_SELECTOR = ":root"
FONT_TOKEN = "--font"
SIZE_PREFIX = "--size-"
COLOR_PREFIX = "--color-"
MAX_SIZES = 3
MAX_COLORS = 4
MAX_SATURATED_COLORS = 1
MAX_CHANNEL = 255
# Above this share of the full channel range a colour reads as a hue, not a grey.
SATURATED_CHROMA = 0.2
# rem scales with the reader's chosen text size; px and vw do not, and em compounds.
SIZE_UNIT = "rem"
# Without this reset, browser defaults give h2, small or code another size or font.
RESET_SELECTOR = "*"
RESET_PROPERTIES = ("font-family", "font-size", "color")
COLOR_FUNCTIONS = frozenset({"rgb", "rgba", "hsl", "hsla", "hwb", "lab", "lch",
                             "oklab", "oklch", "color", "color-mix"})
# @font-face defines a face; which face the page uses is still decided by --font.
SKIPPED_AT_RULES = frozenset({"font-face"})
USAGE_ERROR = 2


@dataclass(frozen=True)
class Declaration:
    selector: str
    name: str
    value: list
    line: int

    @property
    def text(self) -> str:
        return tinycss2.serialize(self.value).strip()


def is_saturated(red: int, green: int, blue: int) -> bool:
    # Chroma, not HSL saturation: HSL rates near-white #fbfbfd at 0.33, chroma at 0.008.
    chroma = (max(red, green, blue) - min(red, green, blue)) / MAX_CHANNEL
    return chroma > SATURATED_CHROMA


def parse(css: str) -> tuple[list[Declaration], list[str]]:
    declarations, problems = [], []
    for rule in tinycss2.parse_stylesheet(css, skip_comments=True, skip_whitespace=True):
        found, refused = rule_declarations(rule)
        declarations += found
        problems += refused
    return declarations, problems


def rule_declarations(rule) -> tuple[list[Declaration], list[str]]:
    if rule.type == "error":
        return [], [f"{rule.source_line}: cannot parse: {rule.message}"]
    if rule.type == "at-rule":
        return at_rule_declarations(rule)
    selector = tinycss2.serialize(rule.prelude).strip()
    declarations, problems = [], []
    for node in tinycss2.parse_blocks_contents(rule.content, skip_comments=True,
                                               skip_whitespace=True):
        if node.type == "declaration":
            declarations.append(Declaration(selector=selector, name=node.lower_name,
                                            value=node.value, line=node.source_line))
        else:
            problems.append(f"{node.source_line}: nested rules are not supported")
    return declarations, problems


def at_rule_declarations(rule) -> tuple[list[Declaration], list[str]]:
    if rule.lower_at_keyword in SKIPPED_AT_RULES:
        return [], []
    if rule.lower_at_keyword != "media" or rule.content is None:
        return [], [f"{rule.source_line}: @{rule.lower_at_keyword} is not supported; "
                    "extend scripts/check_style.py first"]
    declarations, problems = [], []
    for inner in tinycss2.parse_rule_list(rule.content, skip_comments=True, skip_whitespace=True):
        found, refused = rule_declarations(inner)
        declarations += found
        problems += refused
    return declarations, problems


def tokens_of(value: list) -> list:
    return [token for token in value if token.type not in ("whitespace", "comment")]


def walk(value: list):
    for token in value:
        yield token
        yield from walk(getattr(token, "arguments", None) or getattr(token, "content", None) or [])


def hex_rgb(digits: str) -> tuple[int, int, int] | None:
    if len(digits) in (3, 4):
        digits = "".join(digit * 2 for digit in digits)
    if len(digits) not in (6, 8) or any(digit not in string.hexdigits for digit in digits):
        return None
    return int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16)


def referenced_tokens(value: list) -> list[str]:
    return [tokens_of(token.arguments)[0].value for token in walk(value)
            if token.type == "function" and token.lower_name == "var" and tokens_of(token.arguments)]


def size_token_problem(declaration: Declaration) -> str | None:
    value = tokens_of(declaration.value)
    if len(value) == 1 and value[0].type == "dimension" and value[0].lower_unit == SIZE_UNIT:
        return None
    return f"{declaration.name} is {declaration.text}; a size token is one {SIZE_UNIT} value"


def color_token_problem(declaration: Declaration) -> str | None:
    value = tokens_of(declaration.value)
    if len(value) == 1 and value[0].type == "hash" and hex_rgb(value[0].value):
        return None
    return f"{declaration.name} is {declaration.text}; a colour token is one hex value"


def token_problems(tokens: list[Declaration]) -> list[str]:
    names = {token.name for token in tokens}
    sizes = {name for name in names if name.startswith(SIZE_PREFIX)}
    colors = {name for name in names if name.startswith(COLOR_PREFIX)}
    fonts = {name for name in names if name.startswith(FONT_TOKEN)}
    problems = ([] if fonts == {FONT_TOKEN}
                else [f"define exactly one font token, {FONT_TOKEN}; found {sorted(fonts)}"])
    if len(sizes) > MAX_SIZES:
        problems.append(f"{len(sizes)} size tokens {sorted(sizes)}; at most {MAX_SIZES}")
    if len(colors) > MAX_COLORS:
        problems.append(f"{len(colors)} colour tokens {sorted(colors)}; at most {MAX_COLORS}")
    for token in tokens:
        check = (size_token_problem if token.name in sizes
                 else color_token_problem if token.name in colors else None)
        problem = check(token) if check else None
        if problem:
            problems.append(f"{token.line}: {problem}")
    return problems + saturation_problems(tokens=[token for token in tokens if token.name in colors])


def saturation_problems(tokens: list[Declaration]) -> list[str]:
    saturated = set()
    for token in tokens:
        value = tokens_of(token.value)
        rgb = hex_rgb(value[0].value) if len(value) == 1 and value[0].type == "hash" else None
        if rgb and is_saturated(*rgb):
            saturated.add(token.name)
    if len(saturated) <= MAX_SATURATED_COLORS:
        return []
    return [f"saturated colour tokens {sorted(saturated)}; at most {MAX_SATURATED_COLORS}, "
            "for a state or the one primary action"]


def holds_color_literal(value: list) -> bool:
    return any(token.type == "hash"
               or (token.type == "function" and token.lower_name in COLOR_FUNCTIONS)
               for token in walk(value))


def only_token(declaration: Declaration) -> str | None:
    """The token name when the value is exactly var(--name), else None."""
    value = tokens_of(declaration.value)
    referenced = referenced_tokens(declaration.value)
    return referenced[0] if len(value) == 1 and len(referenced) == 1 else None


def usage_problem(declaration: Declaration) -> str | None:
    token = only_token(declaration)
    if declaration.name == "font":
        return "the font shorthand hides the family and size; use font-family and font-size"
    if declaration.name == "font-family" and declaration.text != "inherit" and token != FONT_TOKEN:
        return f"font-family is {declaration.text}; use var({FONT_TOKEN})"
    if (declaration.name == "font-size" and declaration.text != "inherit"
            and not (token and token.startswith(SIZE_PREFIX))):
        return f"font-size is {declaration.text}; use a var({SIZE_PREFIX}...) token"
    if holds_color_literal(declaration.value):
        return f"{declaration.name} is {declaration.text}; use a var({COLOR_PREFIX}...) token"
    return None


def has_reset(declarations: list[Declaration]) -> bool:
    inherited = {declaration.name for declaration in declarations
                 if RESET_SELECTOR in [part.strip() for part in declaration.selector.split(",")]
                 and declaration.text == "inherit"}
    return set(RESET_PROPERTIES) <= inherited


def stylesheet_problems(css: str) -> list[str]:
    declarations, problems = parse(css)
    custom = [declaration for declaration in declarations if declaration.name.startswith("--")]
    tokens = [declaration for declaration in custom if declaration.selector == TOKEN_SELECTOR]
    defined = {token.name for token in tokens}
    problems += [f"{declaration.line}: {declaration.name} is defined outside {TOKEN_SELECTOR}"
                 for declaration in custom if declaration.selector != TOKEN_SELECTOR]
    problems += token_problems(tokens=tokens)
    for declaration in declarations:
        undefined = [name for name in referenced_tokens(declaration.value) if name not in defined]
        problem = None if declaration.name.startswith("--") else usage_problem(declaration)
        problems += [f"{declaration.line}: {problem}"] if problem else []
        problems += [f"{declaration.line}: var({name}) is not defined in {TOKEN_SELECTOR}" for name in undefined]
    if not has_reset(declarations):
        problems.append(f"no `{RESET_SELECTOR}` rule sets {', '.join(RESET_PROPERTIES)} to inherit")
    return problems


def site_problems(site: Path) -> list[str]:
    stylesheets = sorted(site.rglob("*.css"))
    if stylesheets != [site / STYLESHEET]:
        return [f"{site}: expected exactly one stylesheet, {STYLESHEET}; found {[str(path) for path in stylesheets]}"]
    stylesheet = site / STYLESHEET
    return [f"{stylesheet}: {problem}" for problem in
            stylesheet_problems(stylesheet.read_text(encoding="utf-8"))]


def main(arguments: list[str]) -> int:
    if len(arguments) != 1:
        print(__doc__, file=sys.stderr)
        return USAGE_ERROR
    problems = site_problems(Path(arguments[0]))
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
