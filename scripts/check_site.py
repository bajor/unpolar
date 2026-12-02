"""Check the static site before it is published.

Pages are canonical HTML that uses only the tags and attributes listed here,
runs scripts only from files of this site, fetches nothing from another host
and has no broken relative link or anchor. Every page carries one Content
Security Policy, so the browser also refuses what a script would fetch. Every
file is a page, a stylesheet, a script, a PNG or an SVG image; an SVG uses only
listed elements and attributes and refers only to itself, and a vendored
script is byte for byte the release it names.
Where Python's parser and a browser could read a file differently, the file
is refused, so the check never passes what the browser would run.

Usage: python3 scripts/check_site.py SITE_DIR
"""

import hashlib
import html.entities
import re
import sys
import xml.etree.ElementTree as ElementTree
from enum import Enum
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

import tinycss2

# Allowlists, because a denylist cannot be complete: <base>, inline <svg>,
# ping, background and http-equiv all make the browser fetch.
GLOBAL_ATTRIBUTES = frozenset({"id", "class", "aria-label"})
PAGE_TAGS = {
    "html": {"lang"}, "head": set(), "meta": {"charset", "name", "content", "http-equiv"},
    "title": set(), "link": {"rel", "href", "type"}, "body": set(),
    "header": set(), "nav": set(), "main": set(), "section": set(), "footer": set(),
    "h1": set(), "h2": set(), "h3": set(), "p": set(), "ol": set(), "ul": set(),
    "li": set(), "a": {"href"}, "strong": set(), "code": set(), "div": set(), "span": set(),
    "img": {"src", "alt", "width", "height"}, "picture": set(), "source": {"srcset", "media"},
    "script": {"src"},
}
FETCHED = frozenset({("link", "href"), ("img", "src"), ("source", "srcset"), ("script", "src")})
# A script is a file of this site: inline code would run unchecked. Counted on the
# raw text, so no spelling Python's parser reads differently can add one.
SCRIPT_MARKER = "<script"
SCRIPT_TAG = re.compile(r'<script src="[^"<>&]+"></script>')
SCRIPT_SUFFIX = ".js"
# Browsers enforce this whatever a script does: files of this site only, no
# connection, no inline script or style, no <base> and no form target.
POLICY_EQUIV = "Content-Security-Policy"
POLICY = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
          "base-uri 'none'; form-action 'none'")
# A policy applies only to what follows it, and only in <head>: text, a
# reference or an end tag before it makes browsers start <body> and ignore it.
# So the page opens with this exact text, whitespace aside.
POLICY_PREFIX = re.compile(
    r'<!DOCTYPE html>\s*<html(?: lang="[a-z]{2}(?:-[A-Z]{2})?")?>\s*<head>\s*'
    r'(?:<meta charset="utf-8">\s*)?<meta http-equiv="Content-Security-Policy" content="'
    + re.escape(POLICY) + '">')
# The published release of each vendored script, by SHA-256 of its bytes.
VENDORED = {"vendor/p5.min.js": "e9df7d05fd7c3ff028fc09a312a43101241f23c43143b387bf89d96b2e4e0849"}
# A srcset here holds exactly one URL; a candidate list could hide a second URL
# in what this check reads as the first one's query or fragment.
SRCSET_SEPARATORS = re.compile(r"[ \t\n\r\f,]")
# Python decodes the longest known prefix of an unknown name, such as "&not" in
# "&notes;", while browsers keep the text; so every name must be a known one.
CHARACTER_REFERENCE = re.compile(r"&([A-Za-z][A-Za-z0-9]*);")
# Other rel values fetch on their own terms: a manifest loads icons from any host.
LINK_RELS = frozenset({"stylesheet", "icon"})
STYLESHEET_SUFFIX = ".css"
FOLLOWED = frozenset({("a", "href")})
# One spelling of a start tag that Python and browsers split the same way:
# ASCII spaces, a single "=", and double-quoted values without < > or ", whose
# every & starts a complete reference, since browsers keep "&not" without ";".
CANONICAL_START_TAG = re.compile(
    r'<[a-z][a-z0-9]*(?:[ \t\n\r\f]+[a-z][a-z-]*'
    r'(?:="(?:[^"<>&]|&(?:[A-Za-z][A-Za-z0-9]*|#[0-9]+|#[xX][0-9A-Fa-f]+);)*")?)*[ \t\n\r\f]*/?>')
DOCTYPE = "<!DOCTYPE html>"
# Python's parser has ended comments where browsers do not, and back; these
# raw markers catch what such a difference would hide, whatever the version.
HIDDEN_MARKUP = ("<![", "--!>", "<!-->", "<!--->")
SVG_NAMESPACE = "{http://www.w3.org/2000/svg}"
SVG_ELEMENTS = frozenset({
    "svg", "title", "desc", "defs", "g", "path", "rect", "circle", "ellipse", "line",
    "polyline", "polygon", "linearGradient", "radialGradient", "stop", "mask", "clipPath"})
SVG_ATTRIBUTES = frozenset({
    "id", "viewBox", "width", "height", "x", "y", "x1", "y1", "x2", "y2", "cx", "cy",
    "r", "rx", "ry", "d", "points", "transform", "fill", "fill-opacity", "fill-rule",
    "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin", "stroke-opacity",
    "opacity", "clip-path", "clip-rule", "mask", "maskUnits", "offset", "stop-color",
    "stop-opacity", "gradientUnits", "gradientTransform"})
# A document type can declare entities, and only the leading XML declaration may be a <?...?>.
SVG_REFUSED_MARKUP = ("<!doctype", "<!entity")
XML_DECLARATION = "<?xml "
# GitHub Pages serves SVG without a charset, so browsers follow the declared
# encoding while this check reads UTF-8.
XML_ENCODING = re.compile(r"""encoding\s*=\s*["']([^"']*)["']""")
UTF_8_NAMES = frozenset({"utf-8", "utf8"})
# Functions an SVG attribute may hold: url() to a fragment, and transforms.
SVG_FUNCTIONS = frozenset({"url", "translate", "scale", "rotate", "matrix", "skewx", "skewy"})
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
FILE_SUFFIXES = frozenset({".html", ".css", ".svg", ".png", ".js"})
# url() is the only way the site's CSS fetches; these can fetch through var() too.
REFUSED_CSS_FUNCTIONS = frozenset({"image-set", "-webkit-image-set", "src"})
SHOWN_LENGTH = 60
USAGE_ERROR = 2


class Kind(Enum):
    LOCAL = "a file of this site"
    REMOTE = "another host or protocol"
    INLINE = "bytes carried inside the URL"
    SCRIPT = "code the browser runs"


def reference_kind(url: str) -> Kind:
    # Browsers drop surrounding spaces and every tab or newline inside a URL,
    # so " java\tscript:" still runs.
    parts = urlsplit(re.sub(r"[\t\n\r]", "", url).strip().lower())
    if parts.scheme == "javascript":
        return Kind.SCRIPT
    if parts.scheme == "data":
        return Kind.INLINE
    if parts.scheme or parts.netloc:
        return Kind.REMOTE
    return Kind.LOCAL


class Page(HTMLParser):
    def __init__(self) -> None:
        # Character references stay unconverted, so a "<" in text is a real one.
        super().__init__(convert_charrefs=False)
        self.problems: list[str] = []
        self.ids: set[str] = set()
        self.followed: list[str] = []
        self.fetched: list[str] = []

    def handle_starttag(self, tag, attrs):
        text = self.get_starttag_text() or ""
        self.problems += start_tag_problems(text=text, names=[name for name, _ in attrs])
        allowed = PAGE_TAGS.get(tag)
        if allowed is None:
            self.problems.append(f"<{tag}> is not an allowed tag")
            return
        for name, value in attrs:
            if name in allowed or name in GLOBAL_ATTRIBUTES:
                self.record(tag=tag, name=name, value=value or "")
            else:
                self.problems.append(f"{name} on <{tag}> is not an allowed attribute")
        if tag == "link":
            self.problems += link_problems(dict(attrs))
        if tag == "meta" and "http-equiv" in dict(attrs):
            self.problems += policy_problems(dict(attrs))

    def handle_data(self, data):
        if "<" in data:
            self.problems.append("a < in text; write &lt;")

    def handle_comment(self, data):
        if "<" in data or ">" in data:
            self.problems.append("markup inside a comment")

    def handle_decl(self, decl):
        if f"<!{decl}>" != DOCTYPE:
            self.problems.append(f"declaration <!{decl}>")

    def handle_pi(self, data):
        self.problems.append("a processing instruction")

    def record(self, tag: str, name: str, value: str) -> None:
        if name == "id":
            self.ids.add(value)
        elif (tag, name) in FETCHED:
            if name == "srcset" and SRCSET_SEPARATORS.search(value):
                self.problems.append(f'srcset="{value[:SHOWN_LENGTH]}" must be exactly one URL')
            parts = urlsplit(value)
            if tag == "script" and (parts.query or parts.fragment or not parts.path.endswith(SCRIPT_SUFFIX)):
                self.problems.append(f'<script src="{value[:SHOWN_LENGTH]}"> must name a {SCRIPT_SUFFIX} file')
            self.fetched.append(value)
        elif (tag, name) in FOLLOWED:
            self.followed.append(value)


def start_tag_problems(text: str, names: list[str]) -> list[str]:
    problems = [] if CANONICAL_START_TAG.fullmatch(text) else [
        f"{text[:SHOWN_LENGTH]} is not a canonical start tag"]
    problems += [f"&{name}; is not a known character reference"
                 for name in CHARACTER_REFERENCE.findall(text) if f"{name};" not in html.entities.html5]
    if len(set(names)) != len(names):
        problems.append(f"{text[:SHOWN_LENGTH]} repeats an attribute; browsers keep the first, Python the last")
    return problems


def link_problems(attributes: dict) -> list[str]:
    rel = (attributes.get("rel") or "").lower()
    if rel not in LINK_RELS:
        return [f'<link rel="{rel}"> is not allowed; allowed are {sorted(LINK_RELS)}']
    if rel == "stylesheet" and not (attributes.get("href") or "").endswith(STYLESHEET_SUFFIX):
        return [f"a stylesheet link must point to a {STYLESHEET_SUFFIX} file"]
    return []


def policy_problems(attributes: dict) -> list[str]:
    if attributes.get("http-equiv") != POLICY_EQUIV:
        return [f'<meta http-equiv="{attributes.get("http-equiv")}"> is not allowed; only {POLICY_EQUIV}']
    if attributes.get("content") != POLICY:
        return [f'the {POLICY_EQUIV} must be exactly "{POLICY}"']
    return []


def script_problems(text: str) -> list[str]:
    if text.lower().count(SCRIPT_MARKER) == len(SCRIPT_TAG.findall(text)):
        return []
    return ['a <script> that is not exactly <script src="FILE.js"></script>']


def parse_page(path: Path) -> Page:
    text = path.read_text(encoding="utf-8")
    page = Page()
    if not text.startswith(DOCTYPE):
        page.problems.append(f"the page must start with {DOCTYPE}, or browsers use quirks mode")
    page.problems += [f"{marker} may hide markup from this check"
                      for marker in HIDDEN_MARKUP if marker in text.lower()]
    page.problems += script_problems(text)
    if not POLICY_PREFIX.match(text):
        page.problems.append(f'the page must open with <!DOCTYPE html><html><head>, an optional '
                             f'<meta charset="utf-8"> and <meta http-equiv="{POLICY_EQUIV}" '
                             f'content="{POLICY}">, with only whitespace between')
    page.feed(text)
    page.close()
    return page


def svg_problems(text: str) -> list[str]:
    problems = [f"{marker} is not allowed in an SVG image"
                for marker in SVG_REFUSED_MARKUP if marker in text.lower()]
    if text.count("<?") > (1 if text.startswith(XML_DECLARATION) else 0):
        problems.append("a processing instruction in an SVG image")
    declared = XML_ENCODING.search(text.split("?>", 1)[0]) if text.startswith(XML_DECLARATION) else None
    if declared and declared.group(1).lower() not in UTF_8_NAMES:
        problems.append(f"the SVG declares encoding {declared.group(1)}; only UTF-8 reads the same here")
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError as error:
        return problems + [f"not well-formed XML: {error}"]
    if root.tag != f"{SVG_NAMESPACE}svg":
        problems.append(f"the root element is {root.tag}, not an SVG <svg>")
    for element in root.iter():
        name = element.tag.removeprefix(SVG_NAMESPACE)
        if name not in SVG_ELEMENTS:
            problems.append(f"element {element.tag} is not allowed in an SVG image")
        problems += [problem for attribute, value in element.attrib.items()
                     if (problem := svg_attribute_problem(name=attribute, value=value))]
    return problems


def svg_attribute_problem(name: str, value: str) -> str | None:
    if name not in SVG_ATTRIBUTES:
        return f"attribute {name} is not allowed in an SVG image"
    nodes = tinycss2.parse_component_value_list(value, skip_comments=True)
    if any(node.type == "function" and node.lower_name not in SVG_FUNCTIONS for node in walk_nodes(nodes)):
        return f"{name}={value[:SHOWN_LENGTH]} uses a function that is not allowed in an SVG image"
    if any(not url.startswith("#") for url in references_in(nodes)):
        return f"{name}={value[:SHOWN_LENGTH]} refers outside itself"
    return None


def walk_nodes(nodes: list):
    for node in nodes:
        yield node
        yield from walk_nodes([child for field in ("prelude", "content", "arguments")
                               for child in getattr(node, field, None) or []])


def references_in(nodes: list) -> list[str]:
    urls = []
    for node in walk_nodes(nodes):
        if node.type == "url":
            urls.append(node.value)
        elif node.type == "function" and node.lower_name == "url":
            urls += [token.value for token in node.arguments if token.type == "string"]
        elif node.type == "at-rule" and node.lower_at_keyword == "import":
            urls += [token.value for token in node.prelude if token.type == "string"]
    return urls


def css_problems(css: bytes) -> tuple[list[str], list[str]]:
    """The URLs a stylesheet fetches, and what in it this check refuses."""
    # Bytes, so a byte-order mark is stripped as browsers strip it.
    nodes, _ = tinycss2.parse_stylesheet_bytes(css, protocol_encoding="utf-8",
                                               skip_comments=True, skip_whitespace=True)
    refused = [f"{node.lower_name}() is not allowed in CSS; use url()" for node in walk_nodes(nodes)
               if node.type == "function" and node.lower_name in REFUSED_CSS_FUNCTIONS]
    refused += [f"a rule that does not parse: {node.message}" for node in nodes if node.type == "error"]
    return references_in(nodes), refused


def local_problem(url: str, source: Path, site: Path, pages: dict[Path, Page]) -> str | None:
    parts = urlsplit(url)
    if parts.path.startswith("/"):
        return f"root-absolute path {url}; GitHub Pages serves the site under /unpolar/"
    target = (source.parent / unquote(parts.path)).resolve() if parts.path else source
    if site not in target.parents:
        return f"{url} leaves the site"
    if target.is_dir():
        target = target / "index.html"
    if not target.is_file():
        return f"broken link {url}"
    if parts.fragment and target in pages and unquote(parts.fragment) not in pages[target].ids:
        return f"missing anchor {url}"
    return None


def reference_problem(url: str, fetched: bool, source: Path, site: Path,
                      pages: dict[Path, Page]) -> str | None:
    kind = reference_kind(url)
    if "\\" in url:
        return f"a backslash in {url}; browsers read it as /"
    if kind is Kind.SCRIPT:
        return f"script URL {url}"
    if kind is Kind.INLINE:
        return f"data: URL {url[:SHOWN_LENGTH]}; its content is not checked"
    if kind is Kind.REMOTE and fetched:
        return f"loads {url} from another host"
    if kind is Kind.LOCAL:
        return local_problem(url=url, source=source, site=site, pages=pages)
    return None


def vendored_problems(site: Path) -> list[str]:
    problems = []
    for name, digest in VENDORED.items():
        path = site / name
        if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            problems.append(f"{path}: not the vendored release; its SHA-256 must be {digest}")
    return problems


def file_problems(files: list[Path]) -> list[str]:
    problems = [f"{path}: a symbolic link; it is published but not checked"
                for path in files if path.is_symlink()]
    problems += [f"{path}: file type is not allowed; allowed are {sorted(FILE_SUFFIXES)}"
                 for path in files if path.is_file() and path.suffix not in FILE_SUFFIXES]
    problems += [f"{path}: not a PNG image" for path in files
                 if path.suffix == ".png" and path.is_file()
                 and not path.read_bytes().startswith(PNG_SIGNATURE)]
    problems += [f"{path}: {problem}" for path in files if path.suffix == ".svg" and path.is_file()
                 for problem in svg_problems(path.read_text(encoding="utf-8"))]
    return problems


def site_references(pages: dict[Path, Page], stylesheets: list[Path]) -> tuple[list, list[str]]:
    references = [(path, url, False) for path, page in pages.items() for url in page.followed]
    references += [(path, url, True) for path, page in pages.items() for url in page.fetched]
    refused = []
    for path in stylesheets:
        urls, problems = css_problems(path.read_bytes())
        references += [(path, url, True) for url in urls]
        refused += [f"{path}: {problem}" for problem in problems]
    return references, refused


def site_problems(site: Path) -> list[str]:
    site = site.resolve()
    files = list(site.rglob("*"))
    problems = file_problems(files=files) + vendored_problems(site)
    files = [path for path in files if path.is_file() and not path.is_symlink()]
    pages = {path: parse_page(path) for path in files if path.suffix == ".html"}
    if not pages:
        return problems + [f"{site}: no HTML page"]
    problems += [f"{path}: {problem}" for path, page in pages.items() for problem in page.problems]
    stylesheets = [path for path in files if path.suffix == ".css"]
    references, refused = site_references(pages=pages, stylesheets=stylesheets)
    for path, url, fetched in references:
        problem = reference_problem(url=url, fetched=fetched, source=path, site=site, pages=pages)
        if problem:
            problems.append(f"{path}: {problem}")
    return problems + refused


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
