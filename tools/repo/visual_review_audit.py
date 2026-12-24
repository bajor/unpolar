"""Visual review criteria, AST source checks, and screenshot evaluation (Task P12)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

import tree_sitter

from .visual_check import _collect_app_swift_files, _collect_extension_css_files
from .visual_check_css import CSS_PARSER_SCRIPT_REL, invoke_postcss_parser
from .visual_check_swift import _iter_tree, _node_text, _swift_language
from .visual_review_image import SquintMetrics, generate_squint_copy_and_metrics, is_saturated_rgb

SATURATED_BG_RATIO_LIMIT = 0.35
SATURATED_SWIFT_COLORS: frozenset[str] = frozenset(
    {
        "red",
        "orange",
        "yellow",
        "green",
        "mint",
        "teal",
        "cyan",
        "blue",
        "indigo",
        "purple",
        "pink",
        "magenta",
        "accentColor",
    }
)
SATURATED_CSS_COLOR_NAMES: frozenset[str] = frozenset(
    {
        "red",
        "blue",
        "green",
        "yellow",
        "orange",
        "purple",
        "pink",
        "magenta",
        "cyan",
        "aqua",
        "lime",
        "fuchsia",
        "crimson",
        "coral",
        "gold",
        "tomato",
        "deeppink",
        "hotpink",
        "dodgerblue",
        "orangered",
        "blueviolet",
        "springgreen",
        "chartreuse",
        "turquoise",
    }
)
NEUTRAL_SWIFT_STYLES: frozenset[str] = frozenset(
    {"primary", "secondary", "tertiary", "quaternary", "black", "white", "gray"}
)
COLOR_CALL_RE = re.compile(r"Color\s*\(\s*red\s*:\s*([0-9.]+)\s*,\s*green\s*:\s*([0-9.]+)\s*,\s*blue\s*:\s*([0-9.]+)")
HEX_COLOR_RE = re.compile(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
RGB_COLOR_RE = re.compile(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)")
HSL_COLOR_RE = re.compile(r"hsla?\(\s*\d+\s*,\s*(\d+)%\s*,\s*(\d+)%")
SPACING_ZERO_RE = re.compile(r"\b(?:VStack|HStack)\s*\([^)]*spacing\s*:\s*0(?:\.0)?\b")
BG_ARG_COLOR_RE = re.compile(r"\.([A-Za-z_][A-Za-z0-9_]*)\b")
ROW_SELECTOR_RE = re.compile(r"(?:^|[\s,>+~])(?:li|tr|\.row|\.item|\.card|\.cell|\.list-item)\b", re.IGNORECASE)
CONTAINER_SELECTOR_RE = re.compile(
    r"(?:^|[\s,>+~])(?:html|body|main|\.popup-root|\.container|\.screen)\b", re.IGNORECASE
)


class VisualCriterion(Enum):
    """Closed set of P12 visual review criteria (zero UX/behavior criteria; A2)."""

    HIERARCHY = "hierarchy"
    GROUPING = "grouping"
    SATURATED_COLOR = "saturated-color"
    BORDERS = "borders"
    NO_TRUNCATED_TEXT = "no-truncated-text"
    SQUINT_TEST = "squint-test"


VALID_VISUAL_CRITERIA: frozenset[str] = frozenset(item.value for item in VisualCriterion)


@dataclass(frozen=True)
class VisualFinding:
    """One structured P12 visual finding naming screenshot, region, criterion, and change."""

    screenshot: str
    region: str
    criterion: VisualCriterion
    concrete_change: str
    evidence: str

    def to_dict(self) -> dict[str, str]:
        return {
            "screenshot": self.screenshot,
            "region": self.region,
            "criterion": self.criterion.value,
            "concrete_change": self.concrete_change,
            "evidence": self.evidence,
        }


@dataclass(frozen=True)
class _TextStyleSpec:
    line: int
    font_token: str | None
    weight: str | None
    color: str | None


def _is_saturated_css_value(value: str) -> bool:
    low = value.lower()
    if any(re.search(rf"\b{name}\b", low) for name in SATURATED_CSS_COLOR_NAMES):
        return True
    for match in HEX_COLOR_RE.finditer(value):
        raw = match.group(1)
        if len(raw) == 3:
            r, g, b = (int(ch * 2, 16) / 255.0 for ch in raw)
        else:
            r, g, b = int(raw[0:2], 16) / 255.0, int(raw[2:4], 16) / 255.0, int(raw[4:6], 16) / 255.0
        if is_saturated_rgb(r, g, b):
            return True
    for match in RGB_COLOR_RE.finditer(value):
        if is_saturated_rgb(int(match.group(1)) / 255.0, int(match.group(2)) / 255.0, int(match.group(3)) / 255.0):
            return True
    for match in HSL_COLOR_RE.finditer(value):
        sat = int(match.group(1))
        light = int(match.group(2))
        if sat >= 45 and 15 <= light <= 85:
            return True
    return False


def _is_saturated_swift_expr(expr: str) -> bool:
    for match in COLOR_CALL_RE.finditer(expr):
        if is_saturated_rgb(float(match.group(1)), float(match.group(2)), float(match.group(3))):
            return True
    return any(match.group(1) in SATURATED_SWIFT_COLORS for match in BG_ARG_COLOR_RE.finditer(expr))


def _extract_view_structs(source: bytes) -> list[tuple[str, tree_sitter.Node]]:
    parser = tree_sitter.Parser(_swift_language())
    tree = parser.parse(source)
    views: list[tuple[str, tree_sitter.Node]] = []
    for node in _iter_tree(tree.root_node):
        if node.type != "class_declaration":
            continue
        header = _node_text(node, source).split("{", 1)[0]
        if not re.search(r":\s*.*\bView\b", header):
            continue
        ident = next((c for c in node.children if c.type == "type_identifier"), None)
        name = _node_text(ident, source).strip() if ident is not None else "UnnamedView"
        views.append((name, node))
    return views


def _extract_text_chains(view_node: tree_sitter.Node, source: bytes) -> list[_TextStyleSpec]:
    """Extract top-level Text(...) modifier chains inside a SwiftUI View AST."""
    specs: list[_TextStyleSpec] = []
    seen_ranges: set[tuple[int, int]] = set()
    for node in _iter_tree(view_node):
        if node.type != "call_expression":
            continue
        text = _node_text(node, source)
        if not re.match(r"^\s*(?:SwiftUI\.)?Text\s*\(", text):
            continue
        cur: tree_sitter.Node = node
        while cur.parent is not None and cur.parent.type in ("navigation_expression", "call_expression"):
            cur = cur.parent
        span = (cur.start_byte, cur.end_byte)
        if span in seen_ranges:
            continue
        seen_ranges.add(span)
        chain = _node_text(cur, source)
        font_m = re.search(r"\.unpolarFont\s*\(\s*\.([A-Za-z0-9_]+)\s*\)", chain)
        weight_m = re.search(r"\.fontWeight\s*\(\s*\.([A-Za-z0-9_]+)\s*\)", chain)
        weight = weight_m.group(1) if weight_m else ("bold" if re.search(r"\.bold\s*\(", chain) else None)
        color_m = re.search(r"\.foreground(?:Style|Color)\s*\(\s*([^)]+)\)", chain)
        color = color_m.group(1).strip() if color_m else None
        specs.append(
            _TextStyleSpec(
                line=node.start_point.row + 1,
                font_token=font_m.group(1) if font_m else None,
                weight=weight,
                color=color,
            )
        )
    return specs


def _normalize_swift_color(raw: str | None) -> str | None:
    if not raw:
        return None
    cleaned = re.sub(r"\s+", "", raw).removeprefix("Color.")
    cleaned = cleaned.removeprefix(".")
    return cleaned


def _audit_swift_view_hierarchy(
    view_name: str,
    view_node: tree_sitter.Node,
    source: bytes,
    rel_path: str,
    screenshot_ref: str,
) -> list[VisualFinding]:
    specs = _extract_text_chains(view_node, source)
    if len(specs) < 2:
        return []
    distinct_fonts = {s.font_token for s in specs}
    distinct_weights = {s.weight for s in specs}
    all_colors = {_normalize_swift_color(s.color) for s in specs}
    non_neutral_colors = {c for c in all_colors if c is not None and c not in NEUTRAL_SWIFT_STYLES}
    if len(distinct_fonts) <= 1 and len(distinct_weights) <= 1 and len(all_colors) >= 2 and non_neutral_colors:
        color_labels = sorted(c or "default" for c in all_colors)
        return [
            VisualFinding(
                screenshot=screenshot_ref,
                region=f"{view_name} ({rel_path}:{specs[0].line})",
                criterion=VisualCriterion.HIERARCHY,
                concrete_change=(
                    "Establish hierarchy through font token scale and weight "
                    "(e.g. `.unpolarFont(.title).fontWeight(.semibold)` over `.unpolarFont(.text)`) "
                    "and semantic contrast (`.primary` / `.secondary`), not foreground color alone."
                ),
                evidence=(
                    f"View '{view_name}' renders {len(specs)} Text elements with identical size/weight "
                    f"distinguished only by foreground colors {color_labels}."
                ),
            )
        ]
    return []


def _audit_swift_view_borders(
    view_name: str,
    view_node: tree_sitter.Node,
    source: bytes,
    rel_path: str,
    screenshot_ref: str,
) -> list[VisualFinding]:
    view_text = _node_text(view_node, source)
    border_hits = 0
    for node in _iter_tree(view_node):
        if node.type != "navigation_suffix":
            continue
        ident = next((c for c in node.children if c.type == "simple_identifier"), None)
        if ident is not None and _node_text(ident, source).strip() in ("border", "stroke", "strokeBorder"):
            border_hits += 1
    has_repeated_rows = bool(re.search(r"\b(?:ForEach|List)\b", view_text))
    if (has_repeated_rows and border_hits >= 1) or border_hits >= 3:
        return [
            VisualFinding(
                screenshot=screenshot_ref,
                region=f"{view_name} rows ({rel_path})",
                criterion=VisualCriterion.BORDERS,
                concrete_change=(
                    "Remove per-row `.border(...)` / `.overlay(...stroke(...))` chrome and separate rows "
                    "using layout spacing (`VStack(spacing:)` or native `List` section insets)."
                ),
                evidence=(
                    f"View '{view_name}' applies {border_hits} border/stroke modifier(s) "
                    f"(repeated_rows={has_repeated_rows}), boxing every row instead of grouping through spacing."
                ),
            )
        ]
    return []


def _direct_modifier_call(node: tree_sitter.Node, source: bytes) -> tuple[str, tree_sitter.Node, str] | None:
    """Return (modifier_name, receiver_node, args_text) when `node` is a `<recv>.<modifier>(...)` call."""
    if node.type != "call_expression" or len(node.children) < 2:
        return None
    callee = node.children[0]
    if callee.type != "navigation_expression" or len(callee.children) < 2:
        return None
    suffix = callee.children[-1]
    if suffix.type != "navigation_suffix":
        return None
    ident = next((c for c in suffix.children if c.type == "simple_identifier"), None)
    if ident is None:
        return None
    args_text = _node_text(node.children[1], source)
    return _node_text(ident, source).strip(), callee.children[0], args_text


def _chain_base_node(node: tree_sitter.Node, source: bytes) -> tuple[str, tree_sitter.Node]:
    """Walk down chained `.modifier(...)` calls and return `(base_name, base_node)`."""
    cur = node
    while True:
        if cur.type == "call_expression" and cur.children:
            first = cur.children[0]
            if first.type == "navigation_expression" and first.children:
                recv = first.children[0]
                if recv.type == "simple_identifier" and _node_text(recv, source).strip() == "SwiftUI":
                    return _node_text(first, source).strip().rsplit(".", 1)[-1], cur
                cur = recv
                continue
            return _node_text(first, source).strip().rsplit(".", 1)[-1], cur
        if cur.type == "navigation_expression" and cur.children:
            recv = cur.children[0]
            if recv.type == "simple_identifier" and _node_text(recv, source).strip() == "SwiftUI":
                return _node_text(cur, source).strip().rsplit(".", 1)[-1], cur
            cur = recv
            continue
        return _node_text(cur, source).strip().split("(", 1)[0].rsplit(".", 1)[-1], cur


def _chain_base_name(node: tree_sitter.Node, source: bytes) -> str:
    """Walk down chained `.modifier(...)` calls to return the base SwiftUI view identifier (e.g. 'Text', 'Button')."""
    return _chain_base_node(node, source)[0]


def _is_direct_button_call(node: tree_sitter.Node, source: bytes) -> bool:
    """Return True only for a direct `Button(...)` or `SwiftUI.Button(...)` call, never a modifier chained onto it."""
    if node.type != "call_expression" or not node.children:
        return False
    callee = node.children[0]
    if callee.type == "simple_identifier":
        return _node_text(callee, source).strip() == "Button"
    if callee.type == "navigation_expression" and callee.children:
        recv = callee.children[0]
        return (
            recv.type == "simple_identifier"
            and _node_text(recv, source).strip() == "SwiftUI"
            and _node_text(callee, source).strip().rsplit(".", 1)[-1] == "Button"
        )
    return False


def _enclosing_button_node(
    node: tree_sitter.Node, stop_node: tree_sitter.Node, source: bytes
) -> tree_sitter.Node | None:
    """Return the enclosing `Button(...)` call node when `node` sits in its arguments or label closure."""
    child = node
    cur = node.parent
    while cur is not None and cur != stop_node:
        if _is_direct_button_call(cur, source) and cur.children and child != cur.children[0]:
            return cur
        child = cur
        cur = cur.parent
    return None


def _audit_swift_view_saturated_bg(
    view_name: str,
    view_node: tree_sitter.Node,
    source: bytes,
    rel_path: str,
    screenshot_ref: str,
) -> list[VisualFinding]:
    """Flag saturated backgrounds on containers/screens, permitting one primary Button action (P12)."""
    button_sat_hits: dict[tuple[int, int], tuple[int, str]] = {}
    for node in _iter_tree(view_node):
        mod = _direct_modifier_call(node, source)
        if mod is None:
            continue
        mod_name, receiver, args_text = mod
        if mod_name not in ("background", "backgroundStyle"):
            continue
        if not _is_saturated_swift_expr(args_text):
            continue
        bg_line = node.children[0].children[-1].start_point.row + 1
        arg_display = args_text.strip().strip("()")
        base_name, base_node = _chain_base_node(receiver, source)
        button_node = base_node if base_name == "Button" else _enclosing_button_node(node, view_node, source)
        if button_node is not None:
            button_sat_hits.setdefault((button_node.start_byte, button_node.end_byte), (bg_line, arg_display))
            continue
        return [
            VisualFinding(
                screenshot=screenshot_ref,
                region=f"{view_name} background ({rel_path}:{bg_line})",
                criterion=VisualCriterion.SATURATED_COLOR,
                concrete_change=(
                    "Replace saturated container/screen background with a neutral system surface "
                    "and reserve saturated color strictly for status indicators or one primary action."
                ),
                evidence=f"Saturated background modifier '.{mod_name}({arg_display})' found in '{view_name}'.",
            )
        ]
    if len(button_sat_hits) >= 2:
        first_line, first_arg = next(iter(button_sat_hits.values()))
        return [
            VisualFinding(
                screenshot=screenshot_ref,
                region=f"{view_name} actions ({rel_path}:{first_line})",
                criterion=VisualCriterion.SATURATED_COLOR,
                concrete_change="Keep saturated accent fill on at most one primary action per screen.",
                evidence=f"Found {len(button_sat_hits)} saturated Button backgrounds (first: '.background({first_arg})').",
            )
        ]
    return []


def _audit_swift_view_truncation(
    view_name: str,
    view_node: tree_sitter.Node,
    source: bytes,
    rel_path: str,
    screenshot_ref: str,
) -> list[VisualFinding]:
    reasons: list[str] = []
    for node in _iter_tree(view_node):
        mod = _direct_modifier_call(node, source)
        if mod is None:
            continue
        mod_name, receiver, args_text = mod
        if mod_name == "lineLimit" and re.search(r"\b\d+\b", args_text):
            reasons.append(f".lineLimit{args_text.strip()}")
        elif mod_name == "truncationMode":
            reasons.append(".truncationMode(...)")
        elif mod_name == "frame" and _chain_base_name(receiver, source) == "Text":
            frame_m = re.search(r"(?:\bwidth|\bheight|\bmaxHeight)\s*:\s*([0-9.]+)", args_text)
            if frame_m is not None:
                reasons.append(f".frame(fixed={frame_m.group(1)})")
    if not reasons:
        return []
    unique_reasons = list(dict.fromkeys(reasons))
    return [
        VisualFinding(
            screenshot=screenshot_ref,
            region=f"{view_name} text layout ({rel_path})",
            criterion=VisualCriterion.NO_TRUNCATED_TEXT,
            concrete_change=(
                "Remove fixed `.lineLimit(...)`, `.truncationMode(...)`, and fixed `.frame(width:/height:)` bounds "
                "on text views so text wraps and expands cleanly inside a scrollable container at AccessibilityXXXL."
            ),
            evidence=f"View '{view_name}' uses {', '.join(unique_reasons)}, which truncates or clips largest accessibility text.",
        )
    ]


def _audit_swift_view_grouping(
    view_name: str,
    view_text: str,
    rel_path: str,
    screenshot_ref: str,
) -> list[VisualFinding]:
    if SPACING_ZERO_RE.search(view_text) and ".padding(" not in view_text:
        return [
            VisualFinding(
                screenshot=screenshot_ref,
                region=f"{view_name} stack layout ({rel_path})",
                criterion=VisualCriterion.GROUPING,
                concrete_change="Add explicit stack spacing (e.g. `VStack(spacing: 12)`) and container `.padding(...)` to group elements visually.",
                evidence=f"View '{view_name}' uses zero stack spacing with no padding.",
            )
        ]
    return []


def audit_swift_sources(root: Path, app: str, default_screenshot: str, ax_screenshot: str) -> list[VisualFinding]:
    """Audit SwiftUI views belonging to `app` against all P12 visual criteria."""
    findings: list[VisualFinding] = []
    for rel_path in _collect_app_swift_files(root, app):
        source = (root / rel_path).read_bytes()
        for view_name, view_node in _extract_view_structs(source):
            view_text = _node_text(view_node, source)
            findings.extend(_audit_swift_view_hierarchy(view_name, view_node, source, rel_path, default_screenshot))
            findings.extend(_audit_swift_view_borders(view_name, view_node, source, rel_path, default_screenshot))
            findings.extend(_audit_swift_view_saturated_bg(view_name, view_node, source, rel_path, default_screenshot))
            findings.extend(_audit_swift_view_truncation(view_name, view_node, source, rel_path, ax_screenshot))
            findings.extend(_audit_swift_view_grouping(view_name, view_text, rel_path, default_screenshot))
    return findings


def audit_extension_css_sources(
    root: Path,
    default_popup_screenshot: str,
    ax_popup_screenshot: str,
) -> tuple[list[VisualFinding], str | None]:
    """Audit extension popup CSS via PostCSS AST against P12 visual criteria."""
    css_files = _collect_extension_css_files(root)
    if not css_files:
        return [], None
    script_path = Path(__file__).resolve().parents[2] / CSS_PARSER_SCRIPT_REL
    payload, err = invoke_postcss_parser(root, css_files, script_path)
    if err is not None or payload is None:
        return [], err or "PostCSS parser failed during visual review"
    findings: list[VisualFinding] = []
    for file_entry in payload.get("files", []):
        rel_css = str(file_entry.get("file", ""))
        if rel_css.endswith("tokens.css"):
            continue
        decls_by_sel: dict[str, dict[str, tuple[str, int]]] = {}
        for decl in file_entry.get("declarations", []):
            sel = str(decl.get("selector", "")).strip()
            prop = str(decl.get("prop", "")).strip().lower()
            val = str(decl.get("value", "")).strip()
            line = int(decl.get("line", 1))
            decls_by_sel.setdefault(sel, {})[prop] = (val, line)
            if (
                prop in ("background", "background-color")
                and CONTAINER_SELECTOR_RE.search(sel)
                and _is_saturated_css_value(val)
            ):
                findings.append(
                    VisualFinding(
                        screenshot=default_popup_screenshot,
                        region=f"{sel} ({rel_css}:{line})",
                        criterion=VisualCriterion.SATURATED_COLOR,
                        concrete_change=(
                            "Use neutral system background (`color-scheme: light dark`) on the popup container "
                            "and reserve saturated color for state or one primary action."
                        ),
                        evidence=f"Saturated CSS '{prop}: {val}' on container selector '{sel}'.",
                    )
                )
            if prop.startswith("border") and val not in ("none", "0", "0px") and ROW_SELECTOR_RE.search(sel):
                findings.append(
                    VisualFinding(
                        screenshot=default_popup_screenshot,
                        region=f"{sel} ({rel_css}:{line})",
                        criterion=VisualCriterion.BORDERS,
                        concrete_change="Remove per-row CSS borders and separate rows using vertical spacing (`gap` / `margin`).",
                        evidence=f"Per-row border declaration '{prop}: {val}' on '{sel}'.",
                    )
                )
        for sel, props in decls_by_sel.items():
            ov = props.get("overflow", ("", 1))[0].lower()
            to = props.get("text-overflow", ("", 1))[0].lower()
            ws = props.get("white-space", ("", 1))[0].lower()
            if (
                to == "ellipsis"
                or (ws == "nowrap" and ov == "hidden")
                or (ov == "hidden" and ("height" in props or "max-height" in props))
            ):
                line = props.get("text-overflow", props.get("overflow", ("", 1)))[1]
                findings.append(
                    VisualFinding(
                        screenshot=ax_popup_screenshot,
                        region=f"{sel} ({rel_css}:{line})",
                        criterion=VisualCriterion.NO_TRUNCATED_TEXT,
                        concrete_change="Remove `overflow: hidden` / `text-overflow: ellipsis` / `white-space: nowrap` so popup text wraps cleanly at 32px root text size.",
                        evidence=f"CSS selector '{sel}' clips or truncates scaled text (overflow={ov!r}, text-overflow={to!r}, white-space={ws!r}).",
                    )
                )
    return findings, None


def evaluate_captured_screenshot(
    png_path: Path,
    squint_path: Path,
    screenshot_rel: str,
    screen_name: str,
    metrics_payload: dict[str, Any] | None = None,
) -> tuple[SquintMetrics, list[VisualFinding]]:
    """Run squint blur, pixel saturation check, and runtime truncation metrics on one PNG capture."""
    squint = generate_squint_copy_and_metrics(png_path, squint_path)
    findings: list[VisualFinding] = []
    if squint.background_saturation_ratio >= SATURATED_BG_RATIO_LIMIT:
        findings.append(
            VisualFinding(
                screenshot=screenshot_rel,
                region=f"{screen_name} canvas background",
                criterion=VisualCriterion.SATURATED_COLOR,
                concrete_change=(
                    "Replace saturated canvas background with a neutral system light/dark surface "
                    "so saturated color highlights only state or one primary action."
                ),
                evidence=(
                    f"Captured screenshot border/background saturation ratio is "
                    f"{squint.background_saturation_ratio:.2f} (limit < {SATURATED_BG_RATIO_LIMIT:.2f})."
                ),
            )
        )
    if not squint.squint_identifiable:
        findings.append(
            VisualFinding(
                screenshot=screenshot_rel,
                region=f"{screen_name} blurred squint copy",
                criterion=VisualCriterion.SQUINT_TEST,
                concrete_change=(
                    "Increase typographic weight/contrast and group spacing so primary content groups "
                    "remain identifiable on the squint-blurred screenshot."
                ),
                evidence=(
                    f"Squint copy contrast range={squint.squint_contrast_range:.4f}, "
                    f"luminance bands={squint.distinct_luminance_bands} (insufficient visual separation)."
                ),
            )
        )
    for el in (metrics_payload or {}).get("elements", []):
        if isinstance(el, dict) and (el.get("clipped") or el.get("truncated") or el.get("overflowsContainer")):
            ident = str(el.get("identifier") or el.get("id") or "text")
            findings.append(
                VisualFinding(
                    screenshot=screenshot_rel,
                    region=f"{screen_name} / {ident}",
                    criterion=VisualCriterion.NO_TRUNCATED_TEXT,
                    concrete_change=(
                        "Allow multi-line wrapping without fixed line limits or clipping bounds "
                        "inside a scrollable container so text stays readable at the largest accessibility size."
                    ),
                    evidence=f"Runtime layout metrics flagged truncated/clipped element '{ident}' ({el}).",
                )
            )
    return squint, findings
