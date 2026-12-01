"""Check the static site before it is published.

The site runs no script, holds no form, embed or inline CSS, loads nothing
from another host and has no broken relative link or anchor.

Usage: python3 scripts/check_site.py SITE_DIR
"""

import re
import sys
from enum import Enum
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

import tinycss2

# <style> is refused so that all CSS lives in stylesheets, where the checks read it.
FORBIDDEN_TAGS = frozenset({"script", "form", "iframe", "frame", "embed", "object", "style"})
# Attributes whose URL the browser fetches by itself while rendering the page.
FETCHED_ATTRIBUTES = frozenset({"src", "poster", "data"})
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


class Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: set[str] = set()
        self.followed: list[str] = []
        self.fetched: list[str] = []
        self.forbidden: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in FORBIDDEN_TAGS:
            self.forbidden.append(f"<{tag}>")
        for name, value in attrs:
            self.record_attribute(tag=tag, name=name, value=value or "")

    def record_attribute(self, tag: str, name: str, value: str) -> None:
        if name == "id":
            self.ids.add(value)
        elif name.startswith("on") or name == "style":
            self.forbidden.append(f"{name} attribute")
        elif name == "href":
            (self.fetched if tag == "link" else self.followed).append(value)
        elif name == "srcset":
            self.fetched.extend(part.split()[0] for part in value.split(",") if part.strip())
        elif name in FETCHED_ATTRIBUTES:
            self.fetched.append(value)


def parse_page(path: Path) -> Page:
    page = Page()
    page.feed(path.read_text(encoding="utf-8"))
    return page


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
    if target.is_dir():
        target = target / "index.html"
    if site not in target.parents or not target.is_file():
        return f"broken link {url}"
    if parts.fragment and target in pages and parts.fragment not in pages[target].ids:
        return f"missing anchor {url}"
    return None


def reference_problem(url: str, fetched: bool, source: Path, site: Path,
                      pages: dict[Path, Page]) -> str | None:
    kind = reference_kind(url)
    if kind is Kind.SCRIPT:
        return f"script URL {url}"
    if kind is Kind.REMOTE and fetched:
        return f"loads {url} from another host"
    if kind is Kind.LOCAL:
        return local_problem(url=url, source=source, site=site, pages=pages)
    return None


def page_references(page: Page) -> list[tuple[str, bool]]:
    return [(url, False) for url in page.followed] + [(url, True) for url in page.fetched]


def site_problems(site: Path) -> list[str]:
    site = site.resolve()
    pages = {path: parse_page(path) for path in site.rglob("*.html")}
    if not pages:
        return [f"{site}: no HTML page"]
    references = [(path, url, fetched) for path, page in pages.items()
                  for url, fetched in page_references(page)]
    references += [(path, url, True) for path in site.rglob("*.css")
                   for url in css_references(path.read_text(encoding="utf-8"))]
    problems = [f"{path}: {item}" for path, page in pages.items() for item in page.forbidden]
    for path, url, fetched in references:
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
