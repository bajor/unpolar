"""Check that the site keeps the house style of STYLE.md.

The font, the type sizes and the colours are tokens in :root of the one
stylesheet, and every other rule uses them as exactly var(--token). The body
rule starts the inheritance chain from the tokens and a * rule makes every
element inherit, so a page shows one font, at most three sizes that follow
the reader's text size, and at most four colours, at most one saturated.

Usage: python3 scripts/check_style.py SITE_DIR
"""

import re
import string
import sys
from dataclasses import dataclass
from pathlib import Path

import tinycss2
import tinycss2.color4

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
# The only condition under which a token may change: colours in dark mode.
# Conditions are compared without spaces, as minifiers write them.
DARK_MODE = "@media(prefers-color-scheme:dark)"
# Rules under these hold to every rule here; only the tokens care about the condition.
CONDITIONAL_AT_RULES = frozenset({"media", "supports"})
# A frame may only darken: interpolating a colour, a size or a font would show
# values between the tokens, and other filters shift the hues.
KEYFRAMES = "keyframes"
KEYFRAME_PROPERTIES = frozenset({"filter"})
KEYFRAME_FUNCTIONS = frozenset({"brightness"})
# brightness() above 1, or 100%, lightens past the tokens.
FULL_BRIGHTNESS = {"number": 1, "percentage": 100}
TOP_LEVEL = ""
CUSTOM_PREFIX = "--"
INHERIT = "inherit"
# Without the reset, browser defaults give h2, small or code another size or font;
# without the body rule, the reset inherits the browser's font, size and colour.
RESET_SELECTOR = "*"
RESET_SELECTORS = frozenset({"*", "*::before", "*::after"})
BODY_SELECTOR = "body"
TYPE_PROPERTIES = ("font-family", "font-size", "color")
BODY_TOKENS = {"font-family": FONT_TOKEN, "font-size": SIZE_PREFIX, "color": COLOR_PREFIX}
# On the root only the colour scheme and tokens are set: a font-size there rescales
# every rem token, and text shown there, such as a list marker, escapes the body rule.
ROOT_SELECTOR = re.compile(r"(?<![\w.#-])html(?![\w-])|:root")
ROOT_PROPERTIES = frozenset({"color-scheme"})
# head and title are outside body, so text they show escapes the body rule.
OUTSIDE_BODY_SELECTOR = re.compile(r"(?<![\w.#-])(?:head|title)(?![\w-])")
# On *, these could show head or title, or add list markers to the root.
SHOWING_PROPERTIES = frozenset({"display", "list-style", "list-style-type", "list-style-image",
                                "list-style-position"})
GENERIC_FAMILIES = frozenset({"serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui",
                              "ui-serif", "ui-sans-serif", "ui-monospace", "ui-rounded", "math",
                              "emoji", "fangsong"})
# They bring back browser or initial values; inherit is the one allowed keyword.
REFUSED_KEYWORDS = frozenset({"initial", "unset", "revert", "revert-layer"})
# Each sets or scales text size or colour without naming a token; content adds
# text where the inheritance from body may not reach, such as html::before.
REFUSED_PROPERTIES = frozenset({"font", "all", "zoom", "font-size-adjust", "content",
                                "text-size-adjust", "-webkit-text-size-adjust"})
# Vendor keywords such as -webkit-link name browser colours.
VENDOR_PREFIXES = ("-webkit-", "-moz-", "-ms-", "-o-", "-internal-", "-apple-", "-khtml-")
ALLOWED_COLOR_KEYWORDS = frozenset({"transparent", "currentcolor"})
SYSTEM_COLORS = frozenset({
    "accentcolor", "accentcolortext", "activetext", "buttonborder", "buttonface",
    "buttontext", "canvas", "canvastext", "field", "fieldtext", "graytext", "highlight",
    "highlighttext", "linktext", "mark", "marktext", "selecteditem", "selecteditemtext",
    "visitedtext",
    # Deprecated in CSS Color 4, still drawn by browsers.
    "activeborder", "activecaption", "appworkspace", "background", "buttonhighlight",
    "buttonshadow", "captiontext", "inactiveborder", "inactivecaption", "inactivecaptiontext",
    "infobackground", "infotext", "menu", "menutext", "scrollbar", "threeddarkshadow",
    "threedface", "threedhighlight", "threedlightshadow", "threedshadow", "window",
    "windowframe", "windowtext"})
COLOR_FUNCTIONS = frozenset({"rgb", "rgba", "hsl", "hsla", "hwb", "lab", "lch", "oklab",
                             "oklch", "color", "color-mix", "light-dark", "contrast-color",
                             "device-cmyk", "attr", "if"})
SKIPPED_AT_RULES = frozenset({"charset"})
# @font-face may name a self-hosted face; size-adjust, unicode-range or local()
# would change the glyphs of a token's font without changing the token.
FONT_FACE = "@font-face"
FONT_FACE_DESCRIPTORS = frozenset({"font-family", "src", "font-weight", "font-style", "font-display"})
USAGE_ERROR = 2


@dataclass(frozen=True)
class Declaration:
    selector: str
    name: str
    value: list
    line: int
    condition: str = TOP_LEVEL
    important: bool = False

    @property
    def text(self) -> str:
        return tinycss2.serialize(self.value).strip()

    @property
    def selectors(self) -> list[str]:
        return [part.strip() for part in self.selector.split(",")]


def is_saturated(red: int, green: int, blue: int) -> bool:
    # Chroma, not HSL saturation: HSL rates near-white #fbfbfd at 0.33, chroma at 0.008.
    chroma = (max(red, green, blue) - min(red, green, blue)) / MAX_CHANNEL
    return chroma > SATURATED_CHROMA


def parse(css: bytes) -> tuple[list[Declaration], list[str]]:
    declarations, problems = [], []
    rules, _ = tinycss2.parse_stylesheet_bytes(css, skip_comments=True, skip_whitespace=True)
    for rule in rules:
        found, refused = rule_declarations(rule=rule, condition=TOP_LEVEL)
        declarations += found
        problems += refused
    return declarations, problems


def rule_declarations(rule, condition: str) -> tuple[list[Declaration], list[str]]:
    if rule.type == "error":
        return [], [f"{rule.source_line}: cannot parse: {rule.message}"]
    if rule.type == "at-rule":
        return at_rule_declarations(rule=rule, condition=condition)
    selector = tinycss2.serialize(rule.prelude).strip()
    return block_declarations(content=rule.content, selector=selector, condition=condition)


def block_declarations(content: list, selector: str, condition: str) -> tuple[list[Declaration], list[str]]:
    declarations, problems = [], []
    for node in tinycss2.parse_blocks_contents(content, skip_comments=True, skip_whitespace=True):
        if node.type == "declaration":
            declarations.append(Declaration(selector=selector, name=node.lower_name, value=node.value,
                                            line=node.source_line, condition=condition,
                                            important=node.important))
        else:
            problems.append(f"{node.source_line}: nested rules and parse errors are not supported")
    return declarations, problems


def at_rule_declarations(rule, condition: str) -> tuple[list[Declaration], list[str]]:
    if rule.lower_at_keyword in SKIPPED_AT_RULES:
        return [], []
    if f"@{rule.lower_at_keyword}" == FONT_FACE and rule.content is not None:
        return block_declarations(content=rule.content, selector=FONT_FACE, condition=condition)
    known = rule.lower_at_keyword in CONDITIONAL_AT_RULES | {KEYFRAMES}
    if not known or rule.content is None or condition != TOP_LEVEL:
        return [], [f"{rule.source_line}: @{rule.lower_at_keyword} here is not supported; "
                    "extend scripts/check_style.py first"]
    prelude = "".join(tinycss2.serialize(rule.prelude).split())
    declarations, problems = [], []
    for inner in tinycss2.parse_rule_list(rule.content, skip_comments=True, skip_whitespace=True):
        found, refused = (frame_declarations(rule=inner, name=prelude) if rule.lower_at_keyword == KEYFRAMES
                          else rule_declarations(rule=inner, condition=f"@{rule.lower_at_keyword}{prelude}"))
        declarations += found
        problems += refused
    return declarations, problems


def frame_declarations(rule, name: str) -> tuple[list[Declaration], list[str]]:
    if rule.type != "qualified-rule":
        return [], [f"{rule.source_line}: @{KEYFRAMES} {name} holds something other than frames"]
    frame = "".join(tinycss2.serialize(rule.prelude).split())
    return block_declarations(content=rule.content, selector=f"@{KEYFRAMES} {name} {frame}",
                              condition=TOP_LEVEL)


def tokens_of(value: list) -> list:
    return [token for token in value if token.type not in ("whitespace", "comment")]


def walk(value: list):
    for token in value:
        yield token
        yield from walk(getattr(token, "arguments", None) or getattr(token, "content", None) or [])


def var_names(value: list) -> list[str | None]:
    """Each var() in the value: its token name, or None when it is not exactly var(--name)."""
    names = []
    for token in walk(value):
        if token.type == "function" and token.lower_name == "var":
            arguments = tokens_of(token.arguments)
            exact = len(arguments) == 1 and arguments[0].type == "ident"
            names.append(arguments[0].value if exact else None)
    return names


def only_token(declaration: Declaration) -> str | None:
    """The token name when the whole value is exactly var(--name), else None."""
    value = tokens_of(declaration.value)
    if len(value) != 1 or value[0].type != "function" or value[0].lower_name != "var":
        return None
    return var_names(value)[0]


def hex_rgb(digits: str) -> tuple[int, int, int] | None:
    if len(digits) in (3, 4):
        digits = "".join(digit * 2 for digit in digits)
    if len(digits) not in (6, 8) or any(digit not in string.hexdigits for digit in digits):
        return None
    return int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16)


def token_rgb(declaration: Declaration) -> tuple[int, int, int] | None:
    value = tokens_of(declaration.value)
    return hex_rgb(value[0].value) if len(value) == 1 and value[0].type == "hash" else None


def is_color_literal(token) -> bool:
    if token.type == "hash":
        return True
    if token.type == "function":
        return token.lower_name in COLOR_FUNCTIONS
    if token.type != "ident" or token.lower_value in ALLOWED_COLOR_KEYWORDS:
        return False
    return token.lower_value in SYSTEM_COLORS or tinycss2.color4.parse_color(token) is not None


def placement_problem(token: Declaration) -> str | None:
    if token.selector != TOKEN_SELECTOR:
        return f"{token.name} is defined outside {TOKEN_SELECTOR}"
    if token.condition == TOP_LEVEL:
        return None
    if token.condition == DARK_MODE and token.name.startswith(COLOR_PREFIX):
        return None
    return f"{token.name} changes under {token.condition}; only colours change, in {DARK_MODE}"


def value_problem(token: Declaration) -> str | None:
    if token.name.startswith(SIZE_PREFIX):
        value = tokens_of(token.value)
        if len(value) == 1 and value[0].type == "dimension" and value[0].lower_unit == SIZE_UNIT:
            return None
        return f"{token.name} is {token.text}; a size token is one {SIZE_UNIT} value"
    if token.name.startswith(COLOR_PREFIX):
        return None if token_rgb(token) else f"{token.name} is {token.text}; a colour token is one hex value"
    if token.name == FONT_TOKEN and not is_font_list(token.value):
        return f"{token.name} is {token.text}; the font token is a list of font names"
    if any(is_color_literal(part) for part in walk(token.value)):
        return f"{token.name} holds a colour; colours are {COLOR_PREFIX} tokens"
    return None


def count_problems(tokens: list[Declaration]) -> list[str]:
    names = {token.name for token in tokens}
    sizes = sorted(name for name in names if name.startswith(SIZE_PREFIX))
    colors = sorted(name for name in names if name.startswith(COLOR_PREFIX))
    saturated = sorted({token.name for token in tokens
                        if token.name in colors and (rgb := token_rgb(token)) and is_saturated(*rgb)})
    problems = [] if FONT_TOKEN in names else [f"no font token {FONT_TOKEN} in {TOKEN_SELECTOR}"]
    if len(sizes) > MAX_SIZES:
        problems.append(f"{len(sizes)} size tokens {sizes}; at most {MAX_SIZES}")
    if len(colors) > MAX_COLORS:
        problems.append(f"{len(colors)} colour tokens {colors}; at most {MAX_COLORS}")
    if len(saturated) > MAX_SATURATED_COLORS:
        problems.append(f"saturated colour tokens {saturated}; at most {MAX_SATURATED_COLORS}, "
                        "for a state or the one primary action")
    return problems


def is_font_list(value: list) -> bool:
    families: list[list] = [[]]
    for part in tokens_of(value):
        if part.type == "literal" and part.value == ",":
            families.append([])
        else:
            families[-1].append(part)
    return all(is_font_family(parts) for parts in families)


def is_font_family(parts: list) -> bool:
    """One family: a string, or names that are neither keywords nor a generic family among others."""
    if len(parts) == 1 and parts[0].type == "string":
        return True
    if not parts or any(part.type != "ident" for part in parts):
        return False
    names = {part.lower_value for part in parts}
    if names & (REFUSED_KEYWORDS | {INHERIT, "default"}):
        return False
    return len(parts) == 1 or not names & GENERIC_FAMILIES


def keyword_problem(declaration: Declaration) -> str | None:
    keywords = {part.lower_value for part in walk(declaration.value) if part.type == "ident"}
    if declaration.name in REFUSED_PROPERTIES:
        return f"{declaration.name} is refused; it sets, scales or adds text without a token"
    if keywords & REFUSED_KEYWORDS:
        return f"{declaration.name} is {declaration.text}; only inherit may stand for a value"
    if any(keyword.startswith(VENDOR_PREFIXES) for keyword in keywords):
        return f"{declaration.name} is {declaration.text}; vendor keywords can name browser colours"
    if declaration.name in TYPE_PROPERTIES and declaration.important:
        return f"{declaration.name} is !important; it would override the inheritance from body"
    if (declaration.name in TYPE_PROPERTIES and declaration.text == INHERIT
            and not (declaration.condition == TOP_LEVEL and is_reset(declaration))):
        return f"{declaration.name}: inherit belongs only in the top-level `{RESET_SELECTOR}` rule"
    return None


def is_reset(declaration: Declaration) -> bool:
    return set(declaration.selectors) <= RESET_SELECTORS


def placement_of_rule_problem(declaration: Declaration) -> str | None:
    selector = declaration.selector.lower()
    if OUTSIDE_BODY_SELECTOR.search(selector):
        return f"{declaration.selector} styles head or title, whose text escapes the body rule"
    if ROOT_SELECTOR.search(selector) and declaration.name not in ROOT_PROPERTIES:
        return (f"{declaration.name} on the root: only {sorted(ROOT_PROPERTIES)} and tokens go there; "
                "a font-size rescales every rem token, and text there escapes the body rule")
    if RESET_SELECTOR in declaration.selectors and declaration.name in SHOWING_PROPERTIES:
        return f"{declaration.name} on {RESET_SELECTOR} could show head, title or markers on the root"
    return None


def usage_problem(declaration: Declaration) -> str | None:
    token = only_token(declaration)
    if problem := keyword_problem(declaration) or placement_of_rule_problem(declaration):
        return problem
    if declaration.name == "font-family" and declaration.text != INHERIT and token != FONT_TOKEN:
        return f"font-family is {declaration.text}; use var({FONT_TOKEN})"
    if (declaration.name == "font-size" and declaration.text != INHERIT
            and not (token and token.startswith(SIZE_PREFIX))):
        return f"font-size is {declaration.text}; use exactly var({SIZE_PREFIX}...)"
    if (declaration.name == "color" and declaration.text != INHERIT
            and not (token and token.startswith(COLOR_PREFIX))):
        return f"color is {declaration.text}; use exactly var({COLOR_PREFIX}...)"
    if any(is_color_literal(part) for part in walk(declaration.value)):
        return f"{declaration.name} is {declaration.text}; use a var({COLOR_PREFIX}...) token"
    return None


def darkens(part) -> bool:
    if part.type != "function" or part.lower_name not in KEYFRAME_FUNCTIONS:
        return False
    arguments = tokens_of(part.arguments)
    if len(arguments) != 1 or arguments[0].type not in FULL_BRIGHTNESS:
        return False
    return 0 <= arguments[0].value <= FULL_BRIGHTNESS[arguments[0].type]


def frame_problem(declaration: Declaration) -> str | None:
    value = tokens_of(declaration.value)
    if declaration.name not in KEYFRAME_PROPERTIES or not value or not all(map(darkens, value)):
        return (f"{declaration.selector} sets {declaration.name}: {declaration.text}; "
                f"a frame only darkens, with filter: brightness() of at most 1")
    return None


def font_face_problem(declaration: Declaration) -> str | None:
    if declaration.name not in FONT_FACE_DESCRIPTORS:
        return f"{FONT_FACE} {declaration.name} is refused; it changes glyphs without changing --font"
    if any(part.type == "function" and part.lower_name != "format" for part in walk(declaration.value)):
        return f"{FONT_FACE} {declaration.name} is {declaration.text}; a face comes only from url()"
    return None


def var_problems(declaration: Declaration, defined: set[str]) -> list[str]:
    return [f"var({name}) is not defined in {TOKEN_SELECTOR}" if name
            else f"{declaration.text}: a var() names one token, without a fallback"
            for name in var_names(declaration.value) if name not in defined]


def chain_problems(declarations: list[Declaration]) -> list[str]:
    top = [declaration for declaration in declarations if declaration.condition == TOP_LEVEL]
    reset = {d.name for d in top if is_reset(d) and d.text == INHERIT}
    body = {d.name: only_token(d) or "" for d in top if d.selectors == [BODY_SELECTOR]}
    problems = [] if set(TYPE_PROPERTIES) <= reset else [
        f"no top-level `{RESET_SELECTOR}` rule sets {', '.join(TYPE_PROPERTIES)} to inherit"]
    problems += [f"the top-level `{BODY_SELECTOR}` rule must set {name} to a var({prefix}...) token"
                 for name, prefix in BODY_TOKENS.items() if not body.get(name, "").startswith(prefix)]
    return problems


def checks_for(declaration: Declaration) -> tuple:
    if declaration.selector.startswith(f"@{KEYFRAMES} "):
        return (frame_problem,)
    if declaration.selector == FONT_FACE:
        return (font_face_problem,)
    if declaration.name.startswith(CUSTOM_PREFIX):
        return (placement_problem, value_problem)
    return (usage_problem,)


def stylesheet_problems(css: bytes) -> list[str]:
    declarations, problems = parse(css)
    tokens = [declaration for declaration in declarations if declaration.name.startswith(CUSTOM_PREFIX)]
    defined = {token.name for token in tokens
               if token.selector == TOKEN_SELECTOR and token.condition == TOP_LEVEL}
    for declaration in declarations:
        check = checks_for(declaration)
        found = [problem(declaration) for problem in check] + var_problems(declaration, defined)
        problems += [f"{declaration.line}: {problem}" for problem in found if problem]
    return problems + count_problems(tokens=tokens) + chain_problems(declarations)


def site_problems(site: Path) -> list[str]:
    stylesheets = sorted(path for path in site.rglob("*") if path.suffix.lower() == ".css")
    if stylesheets != [site / STYLESHEET]:
        return [f"{site}: expected exactly one stylesheet, {STYLESHEET}; "
                f"found {[str(path) for path in stylesheets]}"]
    stylesheet = site / STYLESHEET
    try:
        problems = stylesheet_problems(stylesheet.read_bytes())
    except RecursionError:
        problems = ["nested too deeply to check"]
    return [f"{stylesheet}: {problem}" for problem in problems]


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
