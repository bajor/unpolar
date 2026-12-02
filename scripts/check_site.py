"""Check the static site before it is published.

Pages use only the tags and attributes listed here, run no script, fetch
nothing from another host and have no broken relative link or anchor. Every
file is a page, a stylesheet or an image, and an SVG image runs no script and
refers to nothing outside itself.

Usage: python3 scripts/check_site.py SITE_DIR
"""

import re
import sys
from enum import Enum
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

import tinycss2

# An allowlist, because a denylist cannot be complete: <base>, inline <svg>,
# ping, background and http-equiv all make the browser fetch.
GLOBAL_ATTRIBUTES = frozenset({"id", "class", "aria-label"})
PAGE_TAGS = {
    "html": {"lang"}, "head": set(), "meta": {"charset", "name", "content"},
    "title": set(), "link": {"rel", "href", "type"}, "body": set(),
    "header": set(), "nav": set(), "main": set(), "section": set(), "footer": set(),
    "h1": set(), "h2": set(), "h3": set(), "p": set(), "ol": set(), "ul": set(),
    "li": set(), "a": {"href"}, "strong": set(), "code": set(),
    "img": {"src", "alt", "width", "height"},
}
FETCHED = frozenset({("link", "href"), ("img", "src")})
FOLLOWED = frozenset({("a", "href")})
SVG_FORBIDDEN_TAGS = frozenset({"script", "foreignobject", "style"})
SVG_REFERENCE_ATTRIBUTES = frozenset({"href", "xlink:href"})
SVG_URL = re.compile(r"url\(\s*['\"]?([^'\")\s]*)")
FILE_SUFFIXES = frozenset({".html", ".css", ".svg", ".png"})
# Python's parser has ended comments where browsers do not, and back; these
# raw markers catch what such a difference would hide, whatever the version.
HIDDEN_MARKUP = ("<script", "<![", "--!>", "<!-->", "<!--->")
DOCTYPE = "doctype html"
# CSS functions whose string arguments the browser fetches.
FETCHING_FUNCTIONS = frozenset({"url", "src", "image-set", "-webkit-image-set"})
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


class Markup(HTMLParser):
    """What pages and SVG images share: no hidden sections or markup in comments."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.problems: list[str] = []

    def handle_comment(self, data):
        if "<" in data or ">" in data:
            self.problems.append("markup inside a comment")

    def unknown_decl(self, data):
        self.problems.append("a <![...]> section")

    def handle_decl(self, decl):
        if decl.lower() != DOCTYPE:
            self.problems.append(f"declaration <!{decl}>")


class Page(Markup):
    def __init__(self) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.followed: list[str] = []
        self.fetched: list[str] = []

    def handle_starttag(self, tag, attrs):
        allowed = PAGE_TAGS.get(tag)
        if allowed is None:
            self.problems.append(f"<{tag}> is not an allowed tag")
            return
        for name, value in attrs:
            if name in allowed or name in GLOBAL_ATTRIBUTES:
                self.record(tag=tag, name=name, value=value or "")
            else:
                self.problems.append(f"{name} on <{tag}> is not an allowed attribute")

    def handle_pi(self, data):
        self.problems.append("a processing instruction")

    def record(self, tag: str, name: str, value: str) -> None:
        if name == "id":
            self.ids.add(value)
        elif (tag, name) in FETCHED:
            self.fetched.append(value)
        elif (tag, name) in FOLLOWED:
            self.followed.append(value)


class SvgImage(Markup):
    def handle_starttag(self, tag, attrs):
        if tag in SVG_FORBIDDEN_TAGS:
            self.problems.append(f"<{tag}> is not allowed in an SVG image")
        for name, value in attrs:
            self.check_attribute(name=name, value=value or "")

    def check_attribute(self, name: str, value: str) -> None:
        if name.startswith("on"):
            self.problems.append(f"{name} is not allowed in an SVG image")
        references = [value] if name in SVG_REFERENCE_ATTRIBUTES else SVG_URL.findall(value)
        if any(not reference.startswith("#") for reference in references):
            self.problems.append(f"{name}={value[:60]} refers outside itself")


def parse[ParserT: Markup](parser: ParserT, path: Path) -> ParserT:
    text = path.read_text(encoding="utf-8")
    parser.problems += [f"{marker} may hide markup from this check"
                        for marker in HIDDEN_MARKUP if marker in text.lower()]
    parser.feed(text)
    parser.close()
    return parser


def css_references(css: str) -> list[str]:
    nodes = tinycss2.parse_stylesheet(css, skip_comments=True, skip_whitespace=True)
    return [url for node in nodes for url in node_references(node)]


def node_references(node) -> list[str]:
    if node.type == "url":
        return [node.value]
    own = []
    if node.type == "function" and node.lower_name in FETCHING_FUNCTIONS:
        own = [token.value for token in node.arguments if token.type == "string"]
    elif node.type == "at-rule" and node.lower_at_keyword == "import":
        own = [token.value for token in node.prelude if token.type == "string"]
    children = [child for name in ("prelude", "content", "arguments")
                for child in getattr(node, name, None) or []]
    return own + [url for child in children for url in node_references(child)]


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
    if kind is Kind.SCRIPT:
        return f"script URL {url}"
    if kind is Kind.INLINE:
        return f"data: URL {url[:40]}; its content is not checked"
    if kind is Kind.REMOTE and fetched:
        return f"loads {url} from another host"
    if kind is Kind.LOCAL:
        return local_problem(url=url, source=source, site=site, pages=pages)
    return None


def site_references(pages: dict[Path, Page], site: Path) -> list[tuple[Path, str, bool]]:
    references = [(path, url, False) for path, page in pages.items() for url in page.followed]
    references += [(path, url, True) for path, page in pages.items() for url in page.fetched]
    references += [(path, url, True) for path in site.rglob("*.css")
                   for url in css_references(path.read_text(encoding="utf-8"))]
    return references


def site_problems(site: Path) -> list[str]:
    site = site.resolve()
    files = [path for path in site.rglob("*") if path.is_file()]
    problems = [f"{path}: file type is not allowed; allowed are {sorted(FILE_SUFFIXES)}"
                for path in files if path.suffix not in FILE_SUFFIXES]
    pages = {path: parse(Page(), path) for path in files if path.suffix == ".html"}
    if not pages:
        return problems + [f"{site}: no HTML page"]
    images = {path: parse(SvgImage(), path) for path in files if path.suffix == ".svg"}
    problems += [f"{path}: {problem}" for path, parser in {**pages, **images}.items()
                 for problem in parser.problems]
    for path, url, fetched in site_references(pages=pages, site=site):
        problem = reference_problem(url=url, fetched=fetched, source=path, site=site, pages=pages)
        if problem:
            problems.append(f"{path}: {problem}")
    return problems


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
