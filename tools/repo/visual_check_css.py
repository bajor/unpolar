"""PostCSS AST and HTML typography scanner for STYLE-01 `make visual-check` (Task P11)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from .tokens_gen import CSS_TOKENS_REL, MAX_TYPOGRAPHY_SIZES, REM_VALUE_RE, TOKENS_SOURCE_REL, TokenSpec
from .visual_check_types import SizeUsage, VisualViolation

CSS_PARSER_SCRIPT_REL = Path("tools/repo/css_visual_parse.mjs")
EXTENSION_STATIC_DIR_REL = "platform/web-extension/static"

EXACT_VAR_RE = re.compile(r"^var\(\s*(--[A-Za-z0-9_-]+)\s*\)$")
SAFE_NON_ROOT_SELECTOR_RE = re.compile(
    r"^(?:[.#][A-Za-z_-][A-Za-z0-9_-]*|(?!html(?![A-Za-z0-9_-]))[a-z][a-z0-9-]*)", re.IGNORECASE
)
ROOT_PSEUDO_OR_HTML_RE = re.compile(r"(?::root|(?<![A-Za-z0-9_.#-])html)(?![A-Za-z0-9_-])", re.IGNORECASE)
REFUSED_CSS_PROPS: frozenset[str] = frozenset(
    {"font", "all", "zoom", "font-size-adjust", "text-size-adjust", "-webkit-text-size-adjust"}
)
REFUSED_CSS_KEYWORDS: frozenset[str] = frozenset({"initial", "unset", "revert", "revert-layer"})
UA_SIZED_HTML_TAGS: frozenset[str] = frozenset(
    {"h1", "h2", "h3", "h4", "h5", "h6", "small", "big", "sub", "sup", "button", "input", "select", "textarea"}
)
UA_FONT_FAMILY_HTML_TAGS: frozenset[str] = frozenset(
    {"code", "pre", "kbd", "samp", "tt", "button", "input", "select", "textarea"}
)


@dataclass
class _CssScanCtx:
    app: str
    valid_size_vars: dict[str, str]
    usages: list[SizeUsage]
    violations: list[VisualViolation]
    defined_sizes: dict[str, tuple[str, int]]


def invoke_postcss_parser(
    root: Path, css_files: list[str], parser_script: Path
) -> tuple[dict[str, Any] | None, str | None]:
    """Run pinned PostCSS AST parser over CSS files and return parsed JSON payload."""
    if shutil.which("node") is None:
        return None, "STYLE-01: missing required tool 'node' for PostCSS CSS AST parser"
    proc = subprocess.run(
        ["node", str(parser_script), "--root", str(root), *css_files],
        cwd=parser_script.parent.parent.parent,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        return None, f"STYLE-01: PostCSS AST parser failed (exit {proc.returncode}): {detail}"
    try:
        return json.loads(proc.stdout), None
    except json.JSONDecodeError as exc:
        return None, f"STYLE-01: malformed PostCSS AST JSON output ({exc})"


def _is_safe_non_root_selector(selector: str) -> bool:
    """Allow only unescaped, non-namespaced selectors that cannot match :root or <html>."""
    stripped = selector.strip()
    if not stripped or "\\" in stripped or "|" in stripped or ROOT_PSEUDO_OR_HTML_RE.search(stripped):
        return False
    return bool(SAFE_NON_ROOT_SELECTOR_RE.match(stripped))


def _check_css_token_definition(
    ctx: _CssScanCtx, rel_file: str, line: int, selector: str, condition: str, raw_prop: str, value: str
) -> None:
    if rel_file != CSS_TOKENS_REL:
        sizes = (f"{raw_prop}:{value}",) if raw_prop.startswith("--size-") else ()
        msg = f"typography token '{raw_prop}' may be defined only in '{CSS_TOKENS_REL}'"
        ctx.violations.append(VisualViolation(ctx.app, rel_file, line, msg, sizes))
        return
    if selector != ":root":
        ctx.violations.append(VisualViolation(ctx.app, rel_file, line, f"token '{raw_prop}' defined outside ':root'"))
        return
    if condition:
        msg = f"token '{raw_prop}' cannot change under {condition}"
        ctx.violations.append(VisualViolation(ctx.app, rel_file, line, msg))
        return
    if raw_prop.startswith("--size-"):
        if not REM_VALUE_RE.match(value) or float(value[:-3]) <= 0:
            msg = f"size token '{raw_prop}: {value}' must use a positive relative rem unit"
            ctx.violations.append(VisualViolation(ctx.app, rel_file, line, msg, (f"{raw_prop}:{value}",)))
        else:
            ctx.defined_sizes[raw_prop] = (rel_file, line)


def _check_css_font_size_decl(ctx: _CssScanCtx, rel_file: str, line: int, value: str) -> None:
    if value.lower() == "inherit":
        return
    m_var = EXACT_VAR_RE.fullmatch(value)
    if m_var is None or not m_var.group(1).startswith("--size-"):
        msg = f"non-token or fixed CSS 'font-size: {value}' must be 'var(--size-...)'"
        ctx.violations.append(VisualViolation(ctx.app, rel_file, line, msg, (f"css:{value}",)))
        return
    css_var = m_var.group(1)
    if css_var not in ctx.valid_size_vars:
        size_id = css_var.removeprefix("--size-")
        ctx.usages.append(SizeUsage(rel_file, line, size_id))
        msg = f"unknown CSS size token '{css_var}' (not defined in {TOKENS_SOURCE_REL})"
        ctx.violations.append(VisualViolation(ctx.app, rel_file, line, msg, (size_id,)))
    else:
        ctx.usages.append(SizeUsage(rel_file, line, ctx.valid_size_vars[css_var]))


def _check_css_font_family_decl(ctx: _CssScanCtx, rel_file: str, line: int, value: str) -> None:
    if value.lower() == "inherit":
        return
    m_var = EXACT_VAR_RE.fullmatch(value)
    if m_var is None or m_var.group(1) != "--font":
        msg = f"CSS 'font-family: {value}' must be 'var(--font)'"
        ctx.violations.append(VisualViolation(ctx.app, rel_file, line, msg))


def _check_css_decl(ctx: _CssScanCtx, rel_file: str, decl: dict[str, Any]) -> None:
    selector = str(decl.get("selector", ""))
    raw_prop = str(decl.get("prop", ""))
    prop = raw_prop.lower()
    value = str(decl.get("value", "")).strip()
    line = int(decl.get("line", 1))
    condition = str(decl.get("condition", ""))
    selectors = [part.strip() for part in selector.split(",") if part.strip()]

    if "\\" in raw_prop:
        msg = f"escaped CSS property name '{raw_prop}' is forbidden (STYLE-01)"
        ctx.violations.append(VisualViolation(ctx.app, rel_file, line, msg))
        return
    if raw_prop.startswith("--size-") or raw_prop == "--font":
        _check_css_token_definition(ctx, rel_file, line, selector, condition, raw_prop, value)
        return
    if prop == "@import":
        msg = f"CSS '@import {value}' bypasses scanned local token stylesheets (STYLE-01)"
        ctx.violations.append(VisualViolation(ctx.app, rel_file, line, msg))
        return
    base_prop = re.sub(r"^-(?:webkit|moz|ms|o)-", "", prop)
    if prop in REFUSED_CSS_PROPS or base_prop in REFUSED_CSS_PROPS:
        msg = f"refused CSS property '{prop}' bypasses token rules"
        ctx.violations.append(VisualViolation(ctx.app, rel_file, line, msg))
        return
    if selector.strip().lower() == "@font-face":
        msg = "CSS '@font-face' declares custom font rules outside shared typography tokens (STYLE-01)"
        ctx.violations.append(VisualViolation(ctx.app, rel_file, line, msg))
        return
    if base_prop in ("font-size", "font-family"):
        if value.lower() in REFUSED_CSS_KEYWORDS:
            ctx.violations.append(
                VisualViolation(ctx.app, rel_file, line, f"refused CSS keyword '{value}' on '{prop}'")
            )
            return
        if value.lower() != "inherit" and (not selectors or not all(_is_safe_non_root_selector(s) for s in selectors)):
            msg = f"selector '{selector}' may match root <html> and override '{prop}' (breaks rem token scaling)"
            ctx.violations.append(VisualViolation(ctx.app, rel_file, line, msg))
            return
        if base_prop == "font-size":
            _check_css_font_size_decl(ctx, rel_file, line, value)
        else:
            _check_css_font_family_decl(ctx, rel_file, line, value)


def inspect_css_ast(
    app: str,
    parsed_files: list[dict[str, Any]],
    spec: TokenSpec,
) -> tuple[list[SizeUsage], list[VisualViolation], bool]:
    """Inspect parsed PostCSS AST entries for STYLE-01 typography compliance."""
    ctx = _CssScanCtx(app, {item.css_var: item.token_id for item in spec.sizes}, [], [], {})
    for entry in parsed_files:
        rel_file = str(entry.get("file", ""))
        parse_err = entry.get("parse_error")
        if isinstance(parse_err, dict):
            line = int(parse_err.get("line", 1))
            msg = str(parse_err.get("message", "CSS syntax error"))
            ctx.violations.append(VisualViolation(app, rel_file, line, f"unparseable CSS file (PostCSS: {msg})"))
            continue
        for decl in entry.get("declarations", []):
            _check_css_decl(ctx, rel_file, decl)

    css_size_overflow = len(ctx.defined_sizes) > MAX_TYPOGRAPHY_SIZES
    if css_size_overflow:
        fourth_file, fourth_line = list(ctx.defined_sizes.values())[MAX_TYPOGRAPHY_SIZES]
        sizes = tuple(sorted(k.removeprefix("--size-") for k in ctx.defined_sizes))
        msg = f"CSS defines {len(ctx.defined_sizes)} size tokens (max {MAX_TYPOGRAPHY_SIZES})"
        ctx.violations.append(VisualViolation(app, fourth_file, fourth_line, msg, sizes))
    return ctx.usages, ctx.violations, css_size_overflow


class _InlineStyleHtmlScanner(HTMLParser):
    def __init__(self, allowed_stylesheets: frozenset[str]) -> None:
        super().__init__(convert_charrefs=False)
        self.allowed_stylesheets = allowed_stylesheets
        self.findings: list[tuple[int, str]] = []
        self.ua_sized_elements: list[tuple[int, str, frozenset[str]]] = []
        self.ua_font_elements: list[tuple[int, str, frozenset[str]]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        line = self.getpos()[0]
        lower_tag = tag.lower()
        if lower_tag == "style":
            self.findings.append((line, "inline <style> element bypasses CSS token checks (STYLE-01)"))
        elif lower_tag == "font":
            self.findings.append((line, "presentational <font> element bypasses CSS typography tokens (STYLE-01)"))
        attr_map = self._scan_attrs(line, tag, lower_tag, attrs)
        classes = frozenset(part for part in attr_map.get("class", "").split() if part)
        if lower_tag in UA_SIZED_HTML_TAGS:
            self.ua_sized_elements.append((line, lower_tag, classes))
        if lower_tag in UA_FONT_FAMILY_HTML_TAGS:
            self.ua_font_elements.append((line, lower_tag, classes))
        if lower_tag == "link" and "stylesheet" in set(attr_map.get("rel", "").lower().split()):
            href = attr_map.get("href", "")
            if not href or href not in self.allowed_stylesheets:
                self.findings.append(
                    (line, f"unverified stylesheet link href='{href}' bypasses CSS token checks (STYLE-01)")
                )

    def _scan_attrs(self, line: int, tag: str, lower_tag: str, attrs: list[tuple[str, str | None]]) -> dict[str, str]:
        attr_map: dict[str, str] = {}
        for attr_name, attr_val in attrs:
            lower_attr = attr_name.lower()
            attr_map[lower_attr] = (attr_val or "").strip()
            if lower_attr == "style":
                self.findings.append((line, f"inline style attribute on <{tag}> bypasses CSS token checks (STYLE-01)"))
            elif lower_attr == "font-size":
                msg = f"presentational font-size attribute on <{tag}> bypasses CSS typography tokens (STYLE-01)"
                self.findings.append((line, msg))
            elif lower_tag == "html" and lower_attr in ("class", "id"):
                msg = f"attribute '{lower_attr}' on <html> may allow non-root selectors to override root font-size"
                self.findings.append((line, msg))
        return attr_map


def _collect_styled_selectors(parsed_css_files: list[dict[str, Any]]) -> tuple[set[str], set[str], bool, bool]:
    sized_selectors: set[str] = set()
    font_selectors: set[str] = set()
    body_has_token_size = False
    body_has_token_font = False
    for entry in parsed_css_files:
        for decl in entry.get("declarations", []):
            if str(decl.get("condition", "")):
                continue
            prop = str(decl.get("prop", "")).lower()
            value = str(decl.get("value", "")).strip()
            selectors = [part.strip() for part in str(decl.get("selector", "")).split(",") if part.strip()]
            m_var = EXACT_VAR_RE.fullmatch(value)
            if prop == "font-size" and (value.lower() == "inherit" or m_var is not None):
                sized_selectors.update(selectors)
                if "body" in selectors and m_var is not None and m_var.group(1).startswith("--size-"):
                    body_has_token_size = True
            elif prop == "font-family" and (value.lower() == "inherit" or m_var is not None):
                font_selectors.update(selectors)
                if "body" in selectors and m_var is not None and m_var.group(1) == "--font":
                    body_has_token_font = True
    return sized_selectors, font_selectors, body_has_token_size, body_has_token_font


def _element_matches_selectors(tag: str, classes: frozenset[str], selectors: set[str]) -> bool:
    if "*" in selectors or tag in selectors:
        return True
    return any(f".{cls}" in selectors for cls in classes)


def inspect_extension_html(
    app: str,
    root: Path,
    css_files: list[str],
    parsed_css_files: list[dict[str, Any]],
) -> list[VisualViolation]:
    """Scan extension HTML pages for inline styles, universal inheritance, UA typography tags, and stylesheet links."""
    html_dir = root / EXTENSION_STATIC_DIR_REL
    if not html_dir.is_dir():
        return []
    allowed_hrefs = frozenset(Path(p).name for p in css_files)
    sized_selectors, font_selectors, body_has_token_size, body_has_token_font = _collect_styled_selectors(
        parsed_css_files
    )
    css_parse_failed = any(isinstance(entry.get("parse_error"), dict) for entry in parsed_css_files)
    violations: list[VisualViolation] = []
    for html_path in sorted(html_dir.rglob("*.html")):
        if html_path.is_symlink():
            continue
        rel = html_path.relative_to(root).as_posix()
        if not css_parse_failed and not body_has_token_size:
            msg = "extension CSS missing universal inheritance: 'body' must declare 'font-size: var(--size-...)'"
            violations.append(VisualViolation(app, rel, 1, msg))
        if not css_parse_failed and not body_has_token_font:
            msg = "extension CSS missing universal inheritance: 'body' must declare 'font-family: var(--font)'"
            violations.append(VisualViolation(app, rel, 1, msg))
        scanner = _InlineStyleHtmlScanner(allowed_hrefs)
        scanner.feed(html_path.read_text(encoding="utf-8", errors="replace"))
        for line, msg in scanner.findings:
            violations.append(VisualViolation(app, rel, line, msg))
        for line, tag, classes in scanner.ua_sized_elements:
            if not _element_matches_selectors(tag, classes, sized_selectors):
                msg = f"unstyled <{tag}> uses browser UA default font-size outside shared typography tokens (STYLE-01)"
                violations.append(VisualViolation(app, rel, line, msg, (f"ua:{tag}",)))
        for line, tag, classes in scanner.ua_font_elements:
            if not _element_matches_selectors(tag, classes, font_selectors):
                msg = f"unstyled <{tag}> uses browser UA default font-family outside var(--font) (STYLE-01)"
                violations.append(VisualViolation(app, rel, line, msg))
    return violations
