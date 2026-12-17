"""Per-app Apple UX verification engine (Task P10: ios-app-ux & macos-app-ux)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from .apple_verify import (
    FORBIDDEN_SIGNING_PATTERNS,
    _macos_automation_mode_ready,
    _select_ios_simulator_udid,
    resolve_apple_build_root,
)
from .device_lab import FloorDevice
from .perf_history import RECORD_IDENTIFIER_PATTERNS
from .perf_runner import (
    REQUIRED_MOBILE_PRODUCT_TYPE,
    _resolve_development_team,
    acquire_device_lock,
    detect_floor_device,
)

AppPlatform = Literal["ios", "macos"]
CheckStatus = Literal["pass", "fail", "not_present"]

R1_INFERENCE_NEEDS: tuple[tuple[str, str, str], ...] = (
    ("agreement", "Mandatory R1 local-inference agreement screen", "032"),
    (
        "site-switches",
        "Per-site (X, Instagram) and global filtering switches in app and Safari extension",
        "042",
    ),
    (
        "filter-editor",
        "Per-domain filter editor (question, 2-5 answers, hiding answers, threshold)",
        "074",
    ),
    ("starter-library", "Starter filter library", "074"),
    ("try-it", "Try it on typed text before saving", "074"),
    ("decision-wait-settings", "Decision-wait timeout and behavior settings", "074"),
    ("dim-reveal-controls", "Dim/cover indicator and always-revealable reveal control", "042"),
)

REQUIRED_DECISION_FIELDS: tuple[str, ...] = (
    "screen",
    "element",
    "need",
    "native_option_tried",
    "concrete_shortfall",
    "evidence",
)
PLACEHOLDER_VALUES: frozenset[str] = frozenset({"", "tbd", "todo", "none", "n/a", "placeholder", "-"})

SWIFT_VIEW_DECL_RE = re.compile(
    r"(?:^|\n)\s*(?:@[A-Za-z_][A-Za-z0-9_]*(?:\([^)]*\))?\s+)*"
    r"(?:(?:public|internal|private|fileprivate)\s+)?struct\s+([A-Za-z_][A-Za-z0-9_]*)"
    r"(?:<[^>]+>)?\s*:\s*[^{]*\b(?:View|ToggleStyle|ButtonStyle|PrimitiveButtonStyle|ViewModifier|UIViewRepresentable|NSViewRepresentable)\b[^{]*\{"
)
SWIFT_EXTENSION_DECL_RE = re.compile(
    r"(?:^|\n)\s*(?:@[A-Za-z_][A-Za-z0-9_]*(?:\([^)]*\))?\s+)*"
    r"(?:(?:public|internal|private|fileprivate)\s+)?extension\s+([A-Za-z_][A-Za-z0-9_]*)[^{]*\{"
)
SWIFT_CUSTOM_STYLE_RE = re.compile(r":\s*[^{]*\b(?:ToggleStyle|ButtonStyle|PrimitiveButtonStyle)\b")
SWIFT_REPRESENTABLE_RE = re.compile(r":\s*[^{]*\b(?:UIViewRepresentable|NSViewRepresentable)\b")
ACCESSIBILITY_ID_RE = re.compile(r'\.accessibilityIdentifier\(\s*"([^"]+)"\s*\)')
ACCESSIBILITY_LABEL_RE = re.compile(r'\.accessibilityLabel\(\s*(?:Text\()?"([^"]*)"')
CUSTOM_SHAPE_PRIMITIVE_RE = re.compile(r"\b(?:Capsule|RoundedRectangle|Circle|Rectangle)\s*\(")
CUSTOM_GESTURE_RE = re.compile(
    r"\.onTapGesture\b|\.(?:gesture|simultaneousGesture|highPriorityGesture)\(\s*(?:TapGesture|DragGesture)\b"
)
TOGGLE_MUTATION_RE = re.compile(
    r"\.toggle\(\s*\)|\b[A-Za-z_][A-Za-z0-9_]*\s*=\s*!\s*[A-Za-z_][A-Za-z0-9_]*|\bisOn\s*=|\bselected\w*\s*=|\btoggle[A-Z]\w*\s*\("
)
BUTTON_HEAD_RE = re.compile(r"\bButton\s*(?:\(|\{)")
ROW_MUTATION_RE = re.compile(
    r"\.onDelete\b|\.remove\(\s*at(?:Offsets)?\s*:|\.removeAll\s*(?:\(|\{)|\.removeFirst\(|\.removeLast\(|"
    r"\bdeleteRow\b|\bremoveFilter\b|\bdeleteFilter\b|\breveal\w*\s*\(|\brefresh\w*\s*\(|\bsaveFilter\w*\s*\(|\beditFilter\w*\s*\("
)
ON_DELETE_PERFORM_RE = re.compile(r"\.onDelete\(\s*perform\s*:\s*([A-Za-z_][A-Za-z0-9_.]*)\s*\)")
FOCUS_STATE_DECL_RE = re.compile(
    r"@(?:Accessibility)?FocusState\b[^=\n]*\bvar\s+([A-Za-z_][A-Za-z0-9_]*)\s*:\s*([^\n=]+)"
)
FOCUS_NOTIFICATION_RE = re.compile(
    r"AccessibilityNotification\.(?:LayoutChanged|ScreenChanged)\s*\(\s*(?!nil\s*\))[^)]+\)|"
    r"NSAccessibility\.post\([^)]*focusedUIElementChanged"
)
EXPLICIT_FOCUS_DROP_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(?:nil|false)\b")
SWIPE_ACTIONS_RE = re.compile(r"\.swipeActions\b")
CONTEXT_MENU_RE = re.compile(r"\.contextMenu\b")
LONG_PRESS_RE = re.compile(r"\.onLongPressGesture\b")
HOVER_ACTION_RE = re.compile(r"\.onHover\b")
ACTION_BUTTON_LABEL_RE = re.compile(
    r'Button\(\s*"([^"]+)"|Label\(\s*"([^"]+)"|Text\(\s*"([^"]+)"|Button\(\s*role\s*:\s*\.destructive\b'
)
ACTION_CALL_RE = re.compile(r"\b(?:[A-Za-z_][A-Za-z0-9_]*\.)?([a-z][A-Za-z0-9_]*)\s*\(")
FIXED_FONT_RE = re.compile(r"\.font\(\s*\.system\(\s*size\s*:")
SCALED_METRIC_RE = re.compile(r"@ScaledMetric\b|relativeTo\s*:")
BLOCKING_DEFAULT_BUTTON_RE = re.compile(r'Button\(\s*"(?:Sign In|Log In|Subscribe|Buy|Upgrade)"', re.IGNORECASE)
TEXT_KEY_RE = re.compile(r'\bText\(\s*"([a-z][a-z0-9]*(?:\.[a-z0-9_-]+)+)"\s*\)')

SHARED_APP_EXTENSION_NEEDS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "site-switches",
        re.compile(
            r"(?:sites?[._\-\s]?(?:switch|toggle)|SiteSwitch(?:es)?|siteEnabled|sites?Filter|Filter\s+X\b|Filter\s+Instagram\b)",
            re.IGNORECASE,
        ),
    ),
    (
        "global-filtering",
        re.compile(r"(?:global[._\-\s]?filter|filteringEnabled|allFilteringSwitch)", re.IGNORECASE),
    ),
    (
        "dim-reveal-controls",
        re.compile(r"(?:dim[._\-\s]?reveal|DimReveal|revealControl|revealButton)", re.IGNORECASE),
    ),
)

NEED_MATCHERS: dict[str, re.Pattern[str]] = {
    "agreement": re.compile(r"ux-screen:\s*agreement\b|unpolar\.agreement\b|\b(?:Consent)?Agreement\w*View\b"),
    "site-switches": re.compile(
        r"ux-screen:\s*site-switches\b|unpolar\.sites?\.(?:switch|toggle|list)\b|\bSiteSwitch(?:es)?\w*View\b|\bsite-switch\b"
    ),
    "filter-editor": re.compile(r"ux-screen:\s*filter-editor\b|unpolar\.filter\.editor\b|\bFilterEditor\w*View\b"),
    "starter-library": re.compile(
        r"ux-screen:\s*starter-library\b|unpolar\.starter\.library\b|\bStarterLibrary\w*View\b"
    ),
    "try-it": re.compile(r"ux-screen:\s*try-it\b|unpolar\.filter\.tryit\b|\bTryIt\w*View\b"),
    "decision-wait-settings": re.compile(
        r"ux-screen:\s*decision-wait-settings\b|unpolar\.settings\.decisionWait\b|\bDecisionWait\w*View\b"
    ),
    "dim-reveal-controls": re.compile(
        r"ux-screen:\s*dim-reveal-controls\b|unpolar\.dim\.reveal\b|\bDimReveal\w*View\b"
    ),
}

HTML_NON_NATIVE_TAG_RE = re.compile(r"<(?P<tag>div|span|a|li|label)\b(?P<attrs>[^>]*)>", re.IGNORECASE)
HTML_CUSTOM_ATTR_RE = re.compile(
    r"(?:\bonclick\s*=|\bonClick\s*=|\brole\s*=\s*[\"'](?:switch|checkbox|button|slider|listbox)[\"']|"
    r"\baria-(?:checked|pressed)\s*=|\btabindex\s*=\s*[\"']0[\"']|\btabIndex\s*=\s*\{?\s*0\s*\}?)",
    re.IGNORECASE,
)
JS_DIRECT_LISTENER_RE = re.compile(
    r"(?:getElementById\(\s*['\"]([^'\"]+)['\"]\s*\)|querySelector\(\s*['\"]#([A-Za-z0-9_-]+)['\"]\s*\))"
    r"(?:\s*(?:as\s+[A-Za-z0-9_<>| ]+|!))*\s*\??\.(?:addEventListener\(\s*['\"](?:click|keydown|keyup)['\"]|onclick\s*=)",
    re.IGNORECASE,
)
JS_VAR_BIND_RE = re.compile(
    r"\b(?:const|let|var)\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*"
    r"document\.(?:getElementById\(\s*['\"]([^'\"]+)['\"]\s*\)|querySelector\(\s*['\"]#([A-Za-z0-9_-]+)['\"]\s*\))",
    re.IGNORECASE,
)
JS_VAR_LISTENER_RE = re.compile(
    r"\b([A-Za-z_$][A-Za-z0-9_$]*)(?:\s*!)?\s*\??\.(?:addEventListener\(\s*['\"](?:click|keydown|keyup)['\"]|onclick\s*=)",
    re.IGNORECASE,
)
HTML_ID_RE = re.compile(r'\bid\s*=\s*["\']([^"\']+)["\']', re.IGNORECASE)
HTML_SELECT_RE = re.compile(r"<select\b[^>]*>", re.IGNORECASE)
HTML_RADIO_RE = re.compile(r'<input\b(?=[^>]*type=["\']radio["\'])[^>]*>', re.IGNORECASE)
HTML_CHECKBOX_RE = re.compile(r'<input\b(?=[^>]*type=["\']checkbox["\'])[^>]*>', re.IGNORECASE)
HTML_BUTTON_RE = re.compile(r"<button\b[^>]*>", re.IGNORECASE)
DECISION_HEADING_RE = re.compile(r"^###\s+(.+?)\s*$")
DECISION_FIELD_RE = re.compile(r"^-\s+\*\*([^*:]+?):\*\*\s*(.+?)\s*$")
DEVICE_UDID_RE = re.compile(r"\b[0-9A-Fa-f]{8}-[0-9A-Fa-f]{16}\b")
DEVICE_NAME_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("name:<redacted-device>", re.compile(r"\bname:[^,}\n]+")),
    ("Preparing <redacted-device>", re.compile(r"\bPreparing\s+[^)\n]+")),
    ("Device is busy (<redacted-device>)", re.compile(r"\bDevice is busy\s*\([^)\n]+\)")),
    ("team '<redacted-team>'", re.compile(r"\bteam\s+'[^'\n]+'")),
)
PRIVACY_PATH_RE = re.compile(r"/(?:Users|home|Volumes|private|var|tmp)/[^\s\"')]+")
REDACTED_MANIFEST_KEYS: frozenset[str] = frozenset({"deviceId", "deviceName", "deviceUDID"})


@dataclass(frozen=True)
class UXDecisionEntry:
    """One justified custom-control entry parsed from an app's UX-DECISIONS.md."""

    control: str
    screen: str
    element: str
    need: str
    native_option_tried: str
    concrete_shortfall: str
    evidence: str


@dataclass(frozen=True)
class SwiftViewBlock:
    """Extracted SwiftUI View/Style struct or View-returning extension."""

    name: str
    file_rel: str
    start_line: int
    header: str
    body: str


@dataclass(frozen=True)
class UXCheckResult:
    """One structured check row in a per-app UX report."""

    check_id: str
    status: CheckStatus
    screen: str
    element: str
    rule: str
    evidence: str

    def to_dict(self) -> dict[str, str]:
        return {
            "id": self.check_id,
            "status": self.status,
            "screen": self.screen,
            "element": self.element,
            "rule": self.rule,
            "evidence": self.evidence,
        }


@dataclass(frozen=True)
class UXAuditPolicy:
    """Target app identity for non-bypassable UX verification."""

    app: AppPlatform
    skill_name: str


def sanitize_evidence_text(text: str, *, extra_roots: tuple[Path, ...] = ()) -> str:
    """Redact local paths, device IDs, device names, CoreDevice hosts, Team IDs, signing identities, and UUIDs."""
    cleaned = text
    for path in (Path.home(), *extra_roots):
        cleaned = cleaned.replace(str(path), "<redacted-path>")
    for _, pattern in FORBIDDEN_SIGNING_PATTERNS:
        cleaned = pattern.sub("<redacted-signing>", cleaned)
    for _, pattern in RECORD_IDENTIFIER_PATTERNS:
        cleaned = pattern.sub("<redacted-id>", cleaned)
    cleaned = DEVICE_UDID_RE.sub("<redacted-id>", cleaned)
    for replacement, pattern in DEVICE_NAME_PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)
    return PRIVACY_PATH_RE.sub("<redacted-path>", cleaned)


def _normalize_field_key(raw: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", raw.strip().lower()).strip("_")


def _strip_backticks(value: str) -> str:
    stripped = value.strip()
    if len(stripped) >= 2 and stripped.startswith("`") and stripped.endswith("`"):
        return stripped[1:-1].strip()
    return stripped


def parse_ux_decisions(decisions_path: Path) -> tuple[list[UXDecisionEntry], list[str]]:
    """Parse platform/apple/<app>/UX-DECISIONS.md into validated entries."""
    if not decisions_path.is_file():
        return [], [f"Missing required {decisions_path.name}"]

    text = decisions_path.read_text(encoding="utf-8")
    sections: list[tuple[str, dict[str, str]]] = []
    current_name: str | None = None
    current_fields: dict[str, str] = {}

    for raw_line in text.splitlines():
        heading = DECISION_HEADING_RE.match(raw_line)
        if heading:
            if current_name is not None:
                sections.append((current_name, current_fields))
            current_name = _strip_backticks(heading.group(1))
            current_fields = {}
            continue
        if current_name is None:
            continue
        field = DECISION_FIELD_RE.match(raw_line)
        if field:
            key = _normalize_field_key(field.group(1))
            current_fields[key] = _strip_backticks(field.group(2))

    if current_name is not None:
        sections.append((current_name, current_fields))

    entries: list[UXDecisionEntry] = []
    errors: list[str] = []
    for name, fields in sections:
        missing = [
            req
            for req in REQUIRED_DECISION_FIELDS
            if fields.get(req, "").strip().lower() in PLACEHOLDER_VALUES
        ]
        if missing:
            errors.append(
                f"UX-DECISIONS.md entry '{name}' is missing required non-empty fields: {', '.join(missing)}"
            )
            continue
        entries.append(
            UXDecisionEntry(
                control=name,
                screen=fields["screen"],
                element=fields["element"],
                need=fields["need"],
                native_option_tried=fields["native_option_tried"],
                concrete_shortfall=fields["concrete_shortfall"],
                evidence=fields["evidence"],
            )
        )
    return entries, errors


def _match_ux_decision(entries: list[UXDecisionEntry], screen: str, element: str) -> UXDecisionEntry | None:
    """Require an exact screen match AND matching element/control name."""
    screen_l = screen.lower()
    elem_l = element.lower()
    for entry in entries:
        if entry.screen.lower() != screen_l:
            continue
        if entry.element.lower() == elem_l or entry.control.lower() == elem_l:
            return entry
    return None


def _strip_swift_comments(text: str) -> str:
    """Strip Swift // and nested /* */ comments while preserving string literals and \\(...) interpolations."""
    out: list[str] = []
    n = len(text)
    i = 0
    block_depth = 0
    # Stack frames: ("str", False), ("mstr", False), or ("interp", paren_depth)
    stack: list[list[Any]] = []
    escaped = False

    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if block_depth > 0:
            if ch == "/" and nxt == "*":
                block_depth += 1
                i += 2
            elif ch == "*" and nxt == "/":
                block_depth -= 1
                i += 2
            else:
                if ch == "\n":
                    out.append("\n")
                i += 1
            continue

        top = stack[-1] if stack else None
        if top is not None and top[0] in ("str", "mstr"):
            if not escaped and ch == "\\" and nxt == "(":
                out.append("\\(")
                stack.append(["interp", 1])
                i += 2
                continue
            if top[0] == "mstr" and not escaped and text[i : i + 3] == '"""':
                out.append('"""')
                stack.pop()
                i += 3
                continue
            if top[0] == "str" and not escaped and ch == '"':
                out.append('"')
                stack.pop()
                i += 1
                continue
            escaped = (ch == "\\") and not escaped
            out.append(ch)
            i += 1
            continue

        # Code context (top-level or inside string interpolation)
        if top is not None and top[0] == "interp":
            if ch == "(":
                top[1] += 1
            elif ch == ")":
                top[1] -= 1
                if top[1] == 0:
                    stack.pop()
                    escaped = False
                    out.append(ch)
                    i += 1
                    continue

        if text[i : i + 3] == '"""':
            stack.append(["mstr", 0])
            escaped = False
            out.append('"""')
            i += 3
        elif ch == '"':
            stack.append(["str", 0])
            escaped = False
            out.append('"')
            i += 1
        elif ch == "/" and nxt == "/":
            i += 2
            while i < n and text[i] != "\n":
                i += 1
        elif ch == "/" and nxt == "*":
            block_depth = 1
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _extract_balanced_delim(text: str, open_idx: int, open_ch: str, close_ch: str) -> str:
    depth = 0
    in_string = False
    escaped = False
    for idx in range(open_idx, len(text)):
        ch = text[idx]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return text[open_idx : idx + 1]
    return text[open_idx:]


def _extract_balanced_block(text: str, open_brace_idx: int) -> str:
    return _extract_balanced_delim(text, open_brace_idx, "{", "}")


def _extract_balanced_parens(text: str, open_paren_idx: int) -> str:
    return _extract_balanced_delim(text, open_paren_idx, "(", ")")


def discover_swift_views(root: Path, app: AppPlatform) -> list[SwiftViewBlock]:
    """Extract SwiftUI View/Style structs and View-returning extensions for app, shared UI, and features."""
    dirs = [
        root / "platform/apple" / app / "App",
        root / "platform/apple/shared/UI",
        *(sorted((root / "features").glob("*/swift/UI")) if (root / "features").is_dir() else ()),
    ]
    views: list[SwiftViewBlock] = []
    for base in dirs:
        if not base.is_dir():
            continue
        for swift_file in sorted(base.rglob("*.swift")):
            raw = swift_file.read_text(encoding="utf-8")
            clean = _strip_swift_comments(raw)
            rel = swift_file.relative_to(root).as_posix()
            for match in SWIFT_VIEW_DECL_RE.finditer(clean):
                brace_idx = match.end() - 1
                start_line = clean[: match.start()].count("\n") + 1
                body = _extract_balanced_block(clean, brace_idx)
                views.append(
                    SwiftViewBlock(
                        name=match.group(1),
                        file_rel=rel,
                        start_line=start_line,
                        header=match.group(0),
                        body=body,
                    )
                )
            for match in SWIFT_EXTENSION_DECL_RE.finditer(clean):
                brace_idx = match.end() - 1
                body = _extract_balanced_block(clean, brace_idx)
                if "some View" not in body:
                    continue
                start_line = clean[: match.start()].count("\n") + 1
                views.append(
                    SwiftViewBlock(
                        name=match.group(1),
                        file_rel=rel,
                        start_line=start_line,
                        header=match.group(0),
                        body=body,
                    )
                )
    return views


def _discover_extension_ui_files(root: Path, app: AppPlatform) -> list[tuple[str, str]]:
    dirs = [
        root / "platform/apple" / app / "Extension/Resources",
        root / "platform/web-extension",
        *(sorted((root / "features").glob("*/ts/src")) if (root / "features").is_dir() else ()),
    ]
    found: list[tuple[str, str]] = []
    for base in dirs:
        if not base.is_dir():
            continue
        for ext in ("*.html", "*.htm", "*.js", "*.ts", "*.tsx", "*.jsx"):
            for path in sorted(base.rglob(ext)):
                found.append((path.relative_to(root).as_posix(), path.read_text(encoding="utf-8")))
    return found


def _primary_element_id(view: SwiftViewBlock) -> str:
    match = ACCESSIBILITY_ID_RE.search(view.body)
    return match.group(1) if match else view.name


def _chained_modifier_slice(body: str, expr_end: int) -> str:
    """Return modifier chain text immediately following an expression (stopping before the next sibling)."""
    pos = expr_end
    n = len(body)
    while pos < n:
        ws = re.match(r"\s*", body[pos:])
        next_pos = pos + (len(ws.group(0)) if ws else 0)
        if next_pos >= n or body[next_pos] != ".":
            break
        dot_head = re.match(r"\.[A-Za-z_][A-Za-z0-9_]*", body[next_pos:])
        if not dot_head:
            break
        cursor = next_pos + len(dot_head.group(0))
        while cursor < n and body[cursor] in " \t":
            cursor += 1
        if cursor < n and body[cursor] == "(":
            cursor += len(_extract_balanced_parens(body, cursor))
            while cursor < n and body[cursor] in " \t":
                cursor += 1
        if cursor < n and body[cursor] == "{":
            cursor += len(_extract_balanced_block(body, cursor))
        pos = cursor
    return body[expr_end:pos]


def _parse_button_call(body: str, start_idx: int) -> tuple[int, str, str] | None:
    """Parse any SwiftUI Button form into (end_idx, action_text, label_text)."""
    idx = start_idx + len("Button")
    while idx < len(body) and body[idx].isspace():
        idx += 1
    if idx >= len(body):
        return None

    action_text = ""
    label_text = ""
    if body[idx] == "{":
        action_block = _extract_balanced_block(body, idx)
        action_text = action_block
        end = idx + len(action_block)
        tail_match = re.match(r"\s*label\s*:\s*\{", body[end:])
        if tail_match:
            lbl_start = end + tail_match.end() - 1
            label_block = _extract_balanced_block(body, lbl_start)
            label_text = label_block
            end = lbl_start + len(label_block)
        return end, action_text, label_text

    if body[idx] == "(":
        paren_block = _extract_balanced_parens(body, idx)
        end = idx + len(paren_block)
        action_text = paren_block
        lbl_in_paren = re.search(r"\blabel\s*:\s*\{", paren_block)
        if lbl_in_paren:
            label_text = _extract_balanced_block(paren_block, lbl_in_paren.end() - 1)
        else:
            trailing = re.match(r"\s*(?:label\s*:\s*)?\{", body[end:])
            if trailing:
                t_start = end + trailing.end() - 1
                t_block = _extract_balanced_block(body, t_start)
                if "action:" in paren_block:
                    label_text = t_block
                else:
                    action_text = f"{paren_block} {t_block}"
                end = t_start + len(t_block)
        return end, action_text, label_text
    return None


def _is_custom_button_control(action_text: str, label_text: str) -> bool:
    """Return True when Button draws custom toggle/control shapes instead of native Toggle/Label."""
    if not label_text or not CUSTOM_SHAPE_PRIMITIVE_RE.search(label_text):
        return False
    has_text_or_label = bool(re.search(r"\b(?:Text|Label)\s*\(", label_text))
    if not has_text_or_label:
        return True
    return bool(TOGGLE_MUTATION_RE.search(action_text))


def _find_swift_custom_controls_in_view(view: SwiftViewBlock) -> list[tuple[str, str, str, bool]]:
    """Return list of (screen, element, location, has_label) for every custom control inside `view`."""
    found: list[tuple[str, str, str, bool]] = []
    used_spans: list[tuple[int, int]] = []
    counter = 0

    if SWIFT_REPRESENTABLE_RE.search(view.header) or (
        SWIFT_CUSTOM_STYLE_RE.search(view.header) and CUSTOM_SHAPE_PRIMITIVE_RE.search(view.body)
    ):
        counter += 1
        elem = _primary_element_id(view)
        has_lbl = bool(ACCESSIBILITY_LABEL_RE.search(view.body) or re.search(r"\b(?:Text|Label)\s*\(", view.body))
        found.append((view.name, elem, f"{view.file_rel}:{view.start_line}", has_lbl))
        return found

    # 1. Custom Button-wrapped controls (all SwiftUI Button syntactic forms).
    for match in BUTTON_HEAD_RE.finditer(view.body):
        parsed = _parse_button_call(view.body, match.start())
        if parsed is None:
            continue
        end_idx, action_text, label_text = parsed
        if not _is_custom_button_control(action_text, label_text):
            continue
        mod_slice = _chained_modifier_slice(view.body, end_idx)
        full_slice = view.body[match.start() : end_idx] + mod_slice
        used_spans.append((match.start(), end_idx + len(mod_slice)))
        counter += 1
        id_match = ACCESSIBILITY_ID_RE.search(full_slice)
        elem = id_match.group(1) if id_match else f"{view.name}.customButton#{counter}"
        line_no = view.start_line + view.body[: match.start()].count("\n")
        has_lbl = bool(ACCESSIBILITY_LABEL_RE.search(full_slice) or re.search(r"\b(?:Text|Label)\s*\(", label_text))
        found.append((view.name, elem, f"{view.file_rel}:{line_no}", has_lbl))

    # 2. Gesture-driven custom controls (.onTapGesture / .gesture(TapGesture|DragGesture)).
    for match in CUSTOM_GESTURE_RE.finditer(view.body):
        if any(s <= match.start() < e for s, e in used_spans):
            continue
        g_end = match.end()
        tail = view.body[g_end:]
        if tail.startswith("("):
            g_end += len(_extract_balanced_parens(view.body, g_end))
        ws = re.match(r"\s*", view.body[g_end:])
        brace_pos = g_end + (len(ws.group(0)) if ws else 0)
        handler_block = ""
        if brace_pos < len(view.body) and view.body[brace_pos] == "{":
            handler_block = _extract_balanced_block(view.body, brace_pos)
            g_end = brace_pos + len(handler_block)

        preceding = view.body[max(0, match.start() - 320) : match.start()]
        has_shape = bool(CUSTOM_SHAPE_PRIMITIVE_RE.search(preceding))
        has_toggle = bool(TOGGLE_MUTATION_RE.search(handler_block))
        if not (has_shape or has_toggle):
            continue

        mod_slice = _chained_modifier_slice(view.body, g_end)
        local_slice = preceding + view.body[match.start() : g_end] + mod_slice
        counter += 1
        id_match = ACCESSIBILITY_ID_RE.search(mod_slice) or ACCESSIBILITY_ID_RE.search(view.body[match.start() : g_end])
        if id_match is None:
            # Fallback to identifier immediately attached to the same view only when the view has one control.
            all_ids = ACCESSIBILITY_ID_RE.findall(view.body)
            elem = all_ids[0] if len(all_ids) == 1 and counter == 1 else f"{view.name}.customControl#{counter}"
        else:
            elem = id_match.group(1)
        line_no = view.start_line + view.body[: match.start()].count("\n")
        has_lbl = bool(
            ACCESSIBILITY_LABEL_RE.search(mod_slice)
            or ACCESSIBILITY_LABEL_RE.search(preceding)
            or re.search(r"\b(?:Text|Label)\s*\(", local_slice)
        )
        found.append((view.name, elem, f"{view.file_rel}:{line_no}", has_lbl))
    return found


def _detect_custom_controls_in_views(
    views: list[SwiftViewBlock],
    ext_files: list[tuple[str, str]],
) -> list[tuple[str, str, str]]:
    """Return list of (screen, element, location) for every custom interactive control."""
    detected: list[tuple[str, str, str]] = []
    for view in views:
        for screen, elem, loc, _ in _find_swift_custom_controls_in_view(view):
            detected.append((screen, elem, loc))

    js_listener_ids: set[str] = set()
    for rel, content in ext_files:
        if not rel.endswith((".js", ".ts", ".tsx", ".jsx")):
            continue
        for match in JS_DIRECT_LISTENER_RE.finditer(content):
            target = match.group(1) or match.group(2)
            if target:
                js_listener_ids.add(target)
        var_to_id: dict[str, str] = {}
        for match in JS_VAR_BIND_RE.finditer(content):
            var_name = match.group(1)
            elem_id = match.group(2) or match.group(3)
            if var_name and elem_id:
                var_to_id[var_name] = elem_id
        for match in JS_VAR_LISTENER_RE.finditer(content):
            bound_id = var_to_id.get(match.group(1))
            if bound_id:
                js_listener_ids.add(bound_id)

    for rel, content in ext_files:
        if not rel.endswith((".html", ".htm", ".tsx", ".jsx")):
            continue
        for match in HTML_NON_NATIVE_TAG_RE.finditer(content):
            attrs = match.group("attrs")
            id_match = HTML_ID_RE.search(attrs)
            elem_id = id_match.group(1) if id_match else None
            is_custom_html = bool(HTML_CUSTOM_ATTR_RE.search(attrs)) or (
                elem_id is not None and elem_id in js_listener_ids
            )
            if is_custom_html:
                line_no = content[: match.start()].count("\n") + 1
                elem = elem_id or f"<{match.group('tag')}>"
                detected.append(("SafariExtensionPopup", elem, f"{rel}:{line_no}"))
    return detected


def _check_native_first(
    root: Path,
    policy: UXAuditPolicy,
    views: list[SwiftViewBlock],
    ext_files: list[tuple[str, str]],
) -> list[UXCheckResult]:
    decisions_rel = f"platform/apple/{policy.app}/UX-DECISIONS.md"
    entries, parse_errors = parse_ux_decisions(root / decisions_rel)
    results: list[UXCheckResult] = [
        UXCheckResult(
            check_id=f"native-decisions-schema-{idx}",
            status="fail",
            screen="UX-DECISIONS.md",
            element=decisions_rel,
            rule="native-first-justification",
            evidence=err,
        )
        for idx, err in enumerate(parse_errors, start=1)
    ]

    custom_controls = _detect_custom_controls_in_views(views, ext_files)
    if not custom_controls:
        if not results:
            launch_view = _find_launch_view(views)
            results.append(
                UXCheckResult(
                    check_id="native-first-shell",
                    status="pass",
                    screen=launch_view.name if launch_view else "AppShell",
                    element=_primary_element_id(launch_view) if launch_view else "app.root",
                    rule="native-first-justification",
                    evidence=(
                        f"All inspected views ({len(views)} SwiftUI views, {len(ext_files)} extension UI files) "
                        f"use native Apple controls; {decisions_rel} validated."
                    ),
                )
            )
        return results

    for idx, (screen, element, loc) in enumerate(custom_controls, start=1):
        matched = _match_ux_decision(entries, screen, element)
        if matched is not None:
            results.append(
                UXCheckResult(
                    check_id=f"native-first-custom-{idx}",
                    status="pass",
                    screen=screen,
                    element=element,
                    rule="native-first-justification",
                    evidence=(
                        f"Justified custom control at {loc} via {decisions_rel} entry '{matched.control}' "
                        f"(screen: {matched.screen}; native tried: {matched.native_option_tried}; "
                        f"shortfall: {matched.concrete_shortfall}; evidence: {matched.evidence})."
                    ),
                )
            )
        else:
            results.append(
                UXCheckResult(
                    check_id=f"native-first-custom-{idx}",
                    status="fail",
                    screen=screen,
                    element=element,
                    rule="native-first-justification",
                    evidence=(
                        f"Custom control '{element}' on screen '{screen}' ({loc}) replaces a native Apple control "
                        f"without a matching (screen + element) justification entry in {decisions_rel}."
                    ),
                )
            )
    return results


def _enclosing_closure_for_offset(body: str, offset: int) -> str:
    """Return the innermost `{ ... }` closure surrounding `offset` inside `body`."""
    stack: list[int] = []
    in_string = False
    escaped = False
    for idx in range(offset):
        ch = body[idx]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            stack.append(idx)
        elif ch == "}" and stack:
            stack.pop()
    if not stack:
        return body
    return _extract_balanced_block(body, stack[-1])


def _extract_method_body(view_body: str, method_name: str) -> str | None:
    match = re.search(rf"\bfunc\s+{re.escape(method_name)}\s*\([^)]*\)[^{{]*\{{", view_body)
    if match is None:
        return None
    return _extract_balanced_block(view_body, match.end() - 1)


def _row_focus_variables(view_body: str) -> tuple[list[str], list[str]]:
    """Return (all_focus_vars, row_scoped_focus_vars) rejecting unrelated Bool search/input focus vars."""
    all_vars: list[str] = []
    row_vars: list[str] = []
    for var_name, type_expr in FOCUS_STATE_DECL_RE.findall(view_body):
        all_vars.append(var_name)
        is_bool_only = type_expr.strip().startswith("Bool")
        bound_on_textfield = bool(
            re.search(rf"TextField\([^)]*\)[^\n]*\n?\s*\.focused\(\s*\${re.escape(var_name)}\b", view_body)
        )
        bound_with_equals = bool(
            re.search(rf"\.(?:accessibilityFocused|focused)\(\s*\${re.escape(var_name)}\s*,\s*equals\s*:", view_body)
        )
        if bound_with_equals or (not is_bool_only and not bound_on_textfield):
            row_vars.append(var_name)
    return all_vars, row_vars


def _handler_restores_focus(handler_block: str, row_focus_vars: list[str]) -> bool:
    """Confirm the mutating handler assigns a row-scoped non-nil/non-false focus target or posts a focus notification."""
    if FOCUS_NOTIFICATION_RE.search(handler_block):
        return True
    for var_name in row_focus_vars:
        assigns = re.findall(rf"\b{re.escape(var_name)}\s*=\s*([^\n;}}]+)", handler_block)
        if assigns and all(val.strip() not in ("nil", "false") for val in assigns):
            return True
    return False


def _check_focus_preservation(views: list[SwiftViewBlock]) -> list[UXCheckResult]:
    results: list[UXCheckResult] = []
    mutating_found = False
    for view in views:
        elem = _primary_element_id(view)
        all_focus_vars, row_focus_vars = _row_focus_variables(view.body)
        mutations = list(ROW_MUTATION_RE.finditer(view.body))
        explicit_drops = [
            m.group(0)
            for m in EXPLICIT_FOCUS_DROP_RE.finditer(view.body)
            if m.group(1) in all_focus_vars
            and TOGGLE_MUTATION_RE.search(_enclosing_closure_for_offset(view.body, m.start()))
        ]
        if not mutations and not explicit_drops:
            continue
        mutating_found = True
        unprotected: list[str] = []
        for match in mutations:
            token = match.group(0)
            handler_block = _enclosing_closure_for_offset(view.body, match.start())
            if token == ".onDelete":
                perf_match = ON_DELETE_PERFORM_RE.match(view.body[match.start() :])
                if perf_match:
                    target_expr = perf_match.group(1)
                    if "." in target_expr:
                        handler_block = perf_match.group(0)
                    else:
                        fn_body = _extract_method_body(view.body, target_expr)
                        handler_block = fn_body if fn_body is not None else perf_match.group(0)
            if not _handler_restores_focus(handler_block, row_focus_vars):
                unprotected.append(token)
        unprotected.extend(explicit_drops)

        if not unprotected:
            results.append(
                UXCheckResult(
                    check_id=f"focus-preservation-{view.name}",
                    status="pass",
                    screen=view.name,
                    element=elem,
                    rule="focus-preservation",
                    evidence=(
                        f"{view.file_rel}:{view.start_line} updates row/item focus state to an adjacent/valid "
                        "target or posts a focus notification inside every mutating handler."
                    ),
                )
            )
        else:
            results.append(
                UXCheckResult(
                    check_id=f"focus-preservation-{view.name}",
                    status="fail",
                    screen=view.name,
                    element=elem,
                    rule="focus-preservation",
                    evidence=(
                        f"{view.file_rel}:{view.start_line} performs {', '.join(dict.fromkeys(unprotected))} "
                        "without preserving VoiceOver/keyboard focus on or next to the acted-on element."
                    ),
                )
            )

    if not mutating_found:
        launch_view = _find_launch_view(views)
        results.append(
            UXCheckResult(
                check_id="focus-preservation-shell",
                status="pass",
                screen=launch_view.name if launch_view else "AppShell",
                element=_primary_element_id(launch_view) if launch_view else "app.root",
                rule="focus-preservation",
                evidence="No mutating list/toggle/reveal/refresh views drop VoiceOver or keyboard focus in the current shell.",
            )
        )
    return results


def _extract_modifier_blocks(body: str, modifier_re: re.Pattern[str]) -> tuple[list[str], str]:
    """Extract all `{ ... }` blocks belonging to `modifier_re` and return (blocks, remaining_body)."""
    blocks: list[str] = []
    out: list[str] = []
    pos = 0
    for match in modifier_re.finditer(body):
        out.append(body[pos : match.start()])
        brace = body.find("{", match.end())
        if brace == -1:
            pos = match.end()
            continue
        block = _extract_balanced_block(body, brace)
        blocks.append(block)
        pos = brace + len(block)
    out.append(body[pos:])
    return blocks, "".join(out)


def _extract_action_keywords(block: str) -> set[str]:
    keywords: set[str] = set()
    for m in ACTION_BUTTON_LABEL_RE.finditer(block):
        raw = m.group(1) or m.group(2) or m.group(3)
        if raw:
            keywords.add(raw.strip().lower().split()[0])
        elif ".destructive" in m.group(0):
            keywords.add("delete")
    if not keywords:
        for call in ACTION_CALL_RE.findall(block):
            if call not in ("withAnimation", "print", "if", "for", "guard"):
                keywords.add(call.lower())
    return keywords


def _has_visible_matching_action(visible_body: str, required_keywords: set[str]) -> bool:
    if not required_keywords:
        return False
    visible_keywords = _extract_action_keywords(visible_body)
    if re.search(r"\bEditButton\(\s*\)", visible_body):
        visible_keywords.update({"delete", "edit", "remove"})
    return required_keywords.issubset(visible_keywords)


def _is_purely_visual_hover(blocks: list[str]) -> bool:
    """Return True when .onHover only toggles hover visual state (P12 styling) without hiding an action."""
    for blk in blocks:
        if re.search(r"\bButton\s*(?:\(|\{)|\bMenu\s*(?:\(|\{)", blk) or ROW_MUTATION_RE.search(blk):
            return False
    return True


def _check_discoverability(views: list[SwiftViewBlock]) -> list[UXCheckResult]:
    results: list[UXCheckResult] = []
    for view in views:
        elem = _primary_element_id(view)

        for rule_slug, mod_re, desc in (
            ("swipe", SWIPE_ACTIONS_RE, ".swipeActions"),
            ("contextmenu", CONTEXT_MENU_RE, ".contextMenu"),
            ("longpress", LONG_PRESS_RE, ".onLongPressGesture"),
            ("hover", HOVER_ACTION_RE, ".onHover"),
        ):
            blocks, outside = _extract_modifier_blocks(view.body, mod_re)
            if not blocks:
                continue
            if rule_slug == "hover" and _is_purely_visual_hover(blocks):
                continue
            hidden_keywords = set().union(*(_extract_action_keywords(b) for b in blocks))
            if not _has_visible_matching_action(outside, hidden_keywords):
                results.append(
                    UXCheckResult(
                        check_id=f"discoverability-{rule_slug}-{view.name}",
                        status="fail",
                        screen=view.name,
                        element=elem,
                        rule="discoverable-labeled-controls",
                        evidence=(
                            f"{view.file_rel}:{view.start_line} hides action(s) "
                            f"{sorted(hidden_keywords) or ['gesture']} inside {desc} without a matching "
                            "visible, labeled control on screen."
                        ),
                    )
                )

        empty_label = re.search(r'\bButton\(\s*""\s*,|\bToggle\(\s*""\s*,', view.body)
        if empty_label and not ACCESSIBILITY_LABEL_RE.search(view.body):
            results.append(
                UXCheckResult(
                    check_id=f"discoverability-label-{view.name}",
                    status="fail",
                    screen=view.name,
                    element=elem,
                    rule="discoverable-labeled-controls",
                    evidence=f"{view.file_rel}:{view.start_line} contains an unlabeled interactive control.",
                )
            )

        for screen, ctrl_elem, loc, has_label in _find_swift_custom_controls_in_view(view):
            if not has_label:
                results.append(
                    UXCheckResult(
                        check_id=f"discoverability-custom-label-{ctrl_elem}",
                        status="fail",
                        screen=screen,
                        element=ctrl_elem,
                        rule="discoverable-labeled-controls",
                        evidence=f"{loc} renders custom interactive control '{ctrl_elem}' without a visible or accessibility label.",
                    )
                )

    if not results:
        launch_view = _find_launch_view(views)
        results.append(
            UXCheckResult(
                check_id="discoverability-shell",
                status="pass",
                screen=launch_view.name if launch_view else "AppShell",
                element=_primary_element_id(launch_view) if launch_view else "app.root",
                rule="discoverable-labeled-controls",
                evidence="All inspected actions are exposed through visible, labeled controls (zero swipe-only, context-menu-only, long-press-only, or unlabeled controls).",
            )
        )
    return results


def _classify_app_interactions(
    views: list[SwiftViewBlock],
    need_pattern: re.Pattern[str],
) -> tuple[set[str], list[str]]:
    """Collect ALL interaction kinds matching `need_pattern` across app views (never stop at first match)."""
    kinds: set[str] = set()
    locs: list[str] = []
    for view in views:
        loc = f"{view.file_rel}:{view.start_line}"
        view_name_matches = bool(need_pattern.search(view.name))
        view_kinds: set[str] = set()

        for kind, ctrl_re in (("switch", re.compile(r"\bToggle\s*\(")), ("picker", re.compile(r"\bPicker\s*\("))):
            for m in ctrl_re.finditer(view.body):
                paren = _extract_balanced_parens(view.body, m.end() - 1)
                end = m.end() - 1 + len(paren)
                tail_brace = re.match(r"\s*\{", view.body[end:])
                block = ""
                if tail_brace:
                    b_start = end + tail_brace.end() - 1
                    block = _extract_balanced_block(view.body, b_start)
                    end = b_start + len(block)
                mods = _chained_modifier_slice(view.body, end)
                if need_pattern.search(f"{paren}{block}{mods}"):
                    view_kinds.add(kind)

        for _, ctrl_elem, _, _ in _find_swift_custom_controls_in_view(view):
            if need_pattern.search(ctrl_elem) or view_name_matches:
                view_kinds.add("custom-control")

        for m in BUTTON_HEAD_RE.finditer(view.body):
            parsed = _parse_button_call(view.body, m.start())
            if parsed is None:
                continue
            end_idx, action_text, label_text = parsed
            mods = _chained_modifier_slice(view.body, end_idx)
            if need_pattern.search(f"{action_text}{label_text}{mods}"):
                view_kinds.add(
                    "custom-control" if _is_custom_button_control(action_text, label_text) else "action-buttons"
                )

        if not view_kinds and view_name_matches:
            if re.search(r"\bPicker\s*\(", view.body):
                view_kinds.add("picker")
            if re.search(r"\bToggle\s*\(", view.body):
                view_kinds.add("switch")
            if re.search(r"\bButton\s*(?:\(|\{)", view.body):
                view_kinds.add("action-buttons")

        if view_kinds:
            kinds.update(view_kinds)
            locs.append(loc)
    return kinds, locs


def _classify_extension_interactions(
    ext_files: list[tuple[str, str]],
    need_pattern: re.Pattern[str],
) -> tuple[set[str], list[str]]:
    """Collect ALL interaction kinds matching `need_pattern` across extension UI markup (never stop at first match)."""
    tag_classifiers: tuple[tuple[str, re.Pattern[str]], ...] = (
        ("switch", HTML_CHECKBOX_RE),
        ("picker", HTML_SELECT_RE),
        ("radio-group", HTML_RADIO_RE),
        ("action-buttons", HTML_BUTTON_RE),
    )
    kinds: set[str] = set()
    locs: list[str] = []
    for rel, content in ext_files:
        if not rel.endswith((".html", ".htm", ".tsx", ".jsx")):
            continue
        file_kinds: set[str] = set()
        for kind, tag_re in tag_classifiers:
            for match in tag_re.finditer(content):
                if need_pattern.search(match.group(0)):
                    file_kinds.add(kind)
        for match in HTML_NON_NATIVE_TAG_RE.finditer(content):
            if need_pattern.search(match.group(0)) and HTML_CUSTOM_ATTR_RE.search(match.group("attrs")):
                file_kinds.add("custom-control")
        if file_kinds:
            kinds.update(file_kinds)
            locs.append(rel)
    return kinds, locs


def _check_shared_interaction_parity(
    views: list[SwiftViewBlock],
    ext_files: list[tuple[str, str]],
) -> list[UXCheckResult]:
    results: list[UXCheckResult] = []
    for need_id, need_pattern in SHARED_APP_EXTENSION_NEEDS:
        app_kinds, app_locs = _classify_app_interactions(views, need_pattern)
        ext_kinds, ext_locs = _classify_extension_interactions(ext_files, need_pattern)
        if not app_kinds and not ext_kinds:
            continue
        app_desc = "+".join(sorted(app_kinds)) or "missing"
        ext_desc = "+".join(sorted(ext_kinds)) or "missing"
        app_loc_str = ", ".join(app_locs) or "none"
        ext_loc_str = ", ".join(ext_locs) or "none"
        if len(app_kinds) == 1 and app_kinds == ext_kinds:
            results.append(
                UXCheckResult(
                    check_id=f"shared-interaction-parity-{need_id}",
                    status="pass",
                    screen="App + SafariExtensionPopup",
                    element=need_id,
                    rule="shared-interaction-parity",
                    evidence=(
                        f"App ({app_loc_str}) and Safari extension popup ({ext_loc_str}) share the same "
                        f"'{app_desc}' interaction for '{need_id}'."
                    ),
                )
            )
        else:
            results.append(
                UXCheckResult(
                    check_id=f"shared-interaction-parity-{need_id}",
                    status="fail",
                    screen="App + SafariExtensionPopup",
                    element=need_id,
                    rule="shared-interaction-parity",
                    evidence=(
                        f"Divergent '{need_id}' interaction across app ({app_desc} at {app_loc_str}) "
                        f"and Safari extension popup ({ext_desc} at {ext_loc_str}); "
                        "one user need must use one consistent interaction."
                    ),
                )
            )

    if not results:
        results.append(
            UXCheckResult(
                check_id="shared-interaction-parity",
                status="pass",
                screen="App + SafariExtension",
                element="shared-needs",
                rule="shared-interaction-parity",
                evidence="App and Safari extension are both in matching inert skeleton state with zero divergent interactions.",
            )
        )
    return results


def _find_launch_view(views: list[SwiftViewBlock]) -> SwiftViewBlock | None:
    return next((v for v in views if v.name == "UnpolarInertStatusView"), views[0] if views else None)


def _check_platform_conventions_and_defaults(
    root: Path,
    app: AppPlatform,
    views: list[SwiftViewBlock],
) -> list[UXCheckResult]:
    results: list[UXCheckResult] = []
    app_entry = (
        root / "platform/apple/ios/App/UnpolarIOSApp.swift"
        if app == "ios"
        else root / "platform/apple/macos/App/UnpolarMacOSApp.swift"
    )
    app_text = app_entry.read_text(encoding="utf-8") if app_entry.is_file() else ""
    conv_issues: list[str] = []

    if "@main" not in app_text or ": App" not in app_text:
        conv_issues.append(f"{app_entry.relative_to(root).as_posix()} does not declare a native SwiftUI @main App")
    if app == "macos" and "minWidth:" not in app_text:
        conv_issues.append("macOS WindowGroup root view is missing an explicit minWidth/minHeight window convention")
    if app == "ios" and "import AppKit" in app_text:
        conv_issues.append("iOS app imports macOS-only AppKit")
    if app == "macos" and "import UIKit" in app_text:
        conv_issues.append("macOS app imports iOS-only UIKit")

    for view in views:
        if FIXED_FONT_RE.search(view.body) and not SCALED_METRIC_RE.search(view.body):
            conv_issues.append(
                f"{view.file_rel}:{view.start_line} uses fixed .font(.system(size:)) instead of Dynamic Type text styles"
            )

    manifest_path = root / "platform/apple" / app / "Extension/Resources/manifest.json"
    if not manifest_path.is_file():
        conv_issues.append(f"Missing Safari extension manifest at {manifest_path.relative_to(root).as_posix()}")
    else:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("manifest_version") != 3:
            conv_issues.append("Safari extension manifest_version must be 3")
        if "optional_host_permissions" in manifest:
            conv_issues.append("R1 Safari extension manifest must not declare optional_host_permissions")

    results.append(
        UXCheckResult(
            check_id="platform-conventions",
            status="fail" if conv_issues else "pass",
            screen=app_entry.stem,
            element=f"platform-apple-{app}",
            rule="platform-conventions",
            evidence="; ".join(conv_issues)
            if conv_issues
            else f"{app} native SwiftUI @main App, Dynamic Type styles, and MV3 Safari extension manifest follow platform conventions.",
        )
    )

    default_issues: list[str] = []
    referenced_keys: set[str] = set()
    for view in views:
        if BLOCKING_DEFAULT_BUTTON_RE.search(view.body):
            default_issues.append(
                f"{view.file_rel}:{view.start_line} adds blocking account/purchase control to default launch"
            )
        referenced_keys.update(TEXT_KEY_RE.findall(view.body))

    xcstrings = root / "platform/apple/shared/Resources/Localizable.xcstrings"
    if not xcstrings.is_file():
        default_issues.append("Missing Localizable.xcstrings localization catalog")
    else:
        catalog = json.loads(xcstrings.read_text(encoding="utf-8"))
        strings_map = catalog.get("strings", {})
        for key in sorted(referenced_keys):
            locs = strings_map.get(key, {}).get("localizations", {})
            if "en" not in locs or "pl" not in locs:
                default_issues.append(f"Localizable.xcstrings missing EN/PL localization for '{key}'")

    launch_view = _find_launch_view(views)
    results.append(
        UXCheckResult(
            check_id="usable-defaults",
            status="fail" if default_issues else "pass",
            screen=launch_view.name if launch_view else "AppShell",
            element=_primary_element_id(launch_view) if launch_view else "app.root",
            rule="usable-defaults",
            evidence="; ".join(default_issues)
            if default_issues
            else (
                f"App launches into usable default state with EN/PL localizations "
                f"({len(referenced_keys)} keys verified) and zero blocking sign-in, purchase, or setup prompts."
            ),
        )
    )
    return results


def _check_r1_screen_presence(
    views: list[SwiftViewBlock],
    ext_files: list[tuple[str, str]],
) -> list[UXCheckResult]:
    """Check presence only in UI sources (SwiftUI views and HTML/TSX/JSX markup, never non-UI TS/JS relay code)."""
    ui_ext = [content for rel, content in ext_files if rel.endswith((".html", ".htm", ".tsx", ".jsx"))]
    corpus = "\n".join([*(f"{v.name}\n{v.body}" for v in views), *ui_ext])
    results: list[UXCheckResult] = []
    for need_id, description, task_card in R1_INFERENCE_NEEDS:
        matcher = NEED_MATCHERS[need_id]
        if matcher.search(corpus):
            results.append(
                UXCheckResult(
                    check_id=f"r1-need-{need_id}",
                    status="pass",
                    screen=need_id,
                    element=f"unpolar.{need_id}",
                    rule="r1-screen-presence",
                    evidence=f"R1 screen need '{need_id}' ({description}) is present in inspected app/extension sources.",
                )
            )
        else:
            results.append(
                UXCheckResult(
                    check_id=f"r1-need-{need_id}",
                    status="not_present",
                    screen="not_present",
                    element="none",
                    rule="r1-screen-presence",
                    evidence=(
                        f"R1 screen need '{need_id}' ({description}) has no screen yet in the current shell "
                        f"(awaiting task {task_card}); reported as not_present."
                    ),
                )
            )
    return results


def _sanitize_capture_manifest(
    node: Any,
    *,
    extra_roots: tuple[Path, ...] = (),
) -> Any:
    """Recursively strip deviceId/deviceName keys and redact sensitive strings from xcresult manifest."""
    if isinstance(node, dict):
        return {
            key: _sanitize_capture_manifest(val, extra_roots=extra_roots)
            for key, val in node.items()
            if key not in REDACTED_MANIFEST_KEYS
        }
    if isinstance(node, list):
        return [_sanitize_capture_manifest(item, extra_roots=extra_roots) for item in node]
    if isinstance(node, str):
        return sanitize_evidence_text(node, extra_roots=extra_roots)
    return node


def _canonical_attachment_filename(suggested: str, suffix: str, index: int, used: set[str]) -> str:
    """Return a stable, UUID-free filename for an exported xcresult attachment."""
    stem = Path(suggested).stem if suggested else f"attachment-{index}"
    stem = re.sub(
        r"_\d+_[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$",
        "",
        stem,
    )
    stem = re.sub(r"[^A-Za-z0-9._-]+", "-", stem).strip("-") or f"attachment-{index}"
    ext = suffix.lower()
    if "ux-accessibility-snapshot" in stem and ext == ".txt":
        ext = ".json"
    candidate = f"{stem}{ext}"
    if candidate in used:
        candidate = f"{stem}-{index}{ext}"
    used.add(candidate)
    return candidate


def _evaluate_captured_accessibility(
    route_name: str,
    capture_dir: Path,
    report_dir: Path,
    *,
    extra_roots: tuple[Path, ...] = (),
) -> tuple[list[UXCheckResult], list[dict[str, str]]]:
    """Validate exported XCUITest accessibility tree & screenshot attachments."""
    results: list[UXCheckResult] = []
    captured_screens: list[dict[str, str]] = []

    manifest_path = capture_dir / "manifest.json"
    if not manifest_path.is_file():
        return (
            [
                UXCheckResult(
                    check_id=f"runtime-capture-{route_name}",
                    status="fail",
                    screen="AppLaunch",
                    element=route_name,
                    rule="runtime-accessibility-capture",
                    evidence=f"Missing exported xcresult attachment manifest for route '{route_name}'.",
                )
            ],
            [],
        )

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    # Rename UUID-named xcresult exports to stable UUID-free filenames and sanitize contents
    # BEFORE sanitizing/writing manifest.json so incomplete captures uploaded with `if: always()`
    # never leak deviceId/deviceName/UUIDs/paths and complete captures resolve cleanly.
    exported_files: dict[str, Path] = {}
    used_names: set[str] = set()
    att_idx = 0
    for test_entry in manifest if isinstance(manifest, list) else []:
        if not isinstance(test_entry, dict):
            continue
        for att in test_entry.get("attachments", []):
            if not isinstance(att, dict):
                continue
            att_idx += 1
            suggested = str(att.get("suggestedHumanReadableName", ""))
            exported_name = Path(str(att.get("exportedFileName", ""))).name
            exported_path = capture_dir / exported_name if exported_name else None
            if exported_path is not None and exported_path.is_file():
                canonical = _canonical_attachment_filename(suggested, exported_path.suffix, att_idx, used_names)
                target_path = capture_dir / canonical
                if exported_path != target_path:
                    if target_path.exists():
                        target_path.unlink()
                    exported_path.rename(target_path)
                    exported_path = target_path
                if exported_path.suffix.lower() in (".txt", ".json"):
                    raw_text = exported_path.read_text(encoding="utf-8", errors="replace")
                    exported_path.write_text(
                        sanitize_evidence_text(raw_text, extra_roots=extra_roots),
                        encoding="utf-8",
                    )
                att["exportedFileName"] = canonical
                att["suggestedHumanReadableName"] = canonical
                exported_files[canonical] = exported_path

    sanitized_manifest = _sanitize_capture_manifest(manifest, extra_roots=extra_roots)
    manifest_path.write_text(json.dumps(sanitized_manifest, indent=2) + "\n", encoding="utf-8")

    tree_file = next((p for name, p in exported_files.items() if "ux-accessibility-tree" in name), None)
    snap_file = next((p for name, p in exported_files.items() if "ux-accessibility-snapshot" in name), None)
    png_file = next((p for name, p in exported_files.items() if "ux-screen-" in name and p.suffix == ".png"), None)

    if tree_file is None or snap_file is None or png_file is None:
        return (
            [
                UXCheckResult(
                    check_id=f"runtime-capture-{route_name}",
                    status="fail",
                    screen="AppLaunch",
                    element=route_name,
                    rule="runtime-accessibility-capture",
                    evidence=(
                        f"Incomplete XCUITest capture on '{route_name}': "
                        f"tree={tree_file is not None}, snapshot={snap_file is not None}, screenshot={png_file is not None}."
                    ),
                )
            ],
            [],
        )

    snap_data = json.loads(snap_file.read_text(encoding="utf-8"))
    screen_name = str(snap_data.get("screen", "AppRoot"))
    elements = snap_data.get("elements", [])
    rel_png = png_file.relative_to(report_dir).as_posix()
    rel_tree = tree_file.relative_to(report_dir).as_posix()
    captured_screens.append(
        {
            "screen": screen_name,
            "route": route_name,
            "screenshot_file": rel_png,
            "accessibility_tree_file": rel_tree,
        }
    )

    unlabeled = [
        el
        for el in elements
        if el.get("interactive") is True and not str(el.get("label", "")).strip()
    ]
    unpolar_root = next(
        (str(el.get("identifier")) for el in elements if str(el.get("identifier", "")).startswith("unpolar.")),
        None,
    )
    has_readable_text = any(
        el.get("type") == "staticText" and str(el.get("label", "")).strip() for el in elements
    )
    if unpolar_root is None or not has_readable_text:
        results.append(
            UXCheckResult(
                check_id=f"runtime-capture-{route_name}",
                status="fail",
                screen=screen_name,
                element=unpolar_root or "app.root",
                rule="runtime-accessibility-capture",
                evidence=(
                    f"Live accessibility snapshot on '{route_name}' lacked an identifiable unpolar.* root "
                    f"or readable text ({rel_tree})."
                ),
            )
        )
    elif unlabeled:
        results.append(
            UXCheckResult(
                check_id=f"runtime-capture-labels-{route_name}",
                status="fail",
                screen=screen_name,
                element=str(unlabeled[0].get("identifier") or unlabeled[0].get("type", "control")),
                rule="discoverable-labeled-controls",
                evidence=f"Live accessibility capture on '{route_name}' found unlabeled interactive control ({rel_tree}).",
            )
        )
    else:
        results.append(
            UXCheckResult(
                check_id=f"runtime-capture-{route_name}",
                status="pass",
                screen=screen_name,
                element=unpolar_root,
                rule="runtime-accessibility-capture",
                evidence=(
                    f"Captured live accessibility tree ({len(elements)} elements) and screen capture "
                    f"on '{route_name}' ({rel_png}, {rel_tree})."
                ),
            )
        )
    return results, captured_screens


def _run_cmd(
    cmd: list[str],
    *,
    cwd: Path,
    timeout: int = 360,
    detach_tty: bool = False,
) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            cmd,
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=timeout,
            start_new_session=detach_tty,
            check=False,
        )
    except FileNotFoundError as exc:
        return subprocess.CompletedProcess(cmd, 127, stdout="", stderr=str(exc))
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 124, stdout="", stderr=f"Timed out after {timeout}s")


def _select_ios_simulator(root: Path) -> tuple[str | None, str | None]:
    sim_udid, sim_label, _ = _select_ios_simulator_udid(root)
    return sim_udid, sim_label


def _select_ipad_air_m3_device(root: Path) -> tuple[str | None, str | None, str | None]:
    descriptor, err = detect_floor_device(root, FloorDevice.FLOOR_MOBILE)
    if err or descriptor is None:
        return None, None, err or f"Required physical device {REQUIRED_MOBILE_PRODUCT_TYPE} is unavailable."
    label = (
        f"iPad Air M3 ({descriptor.device_model}, {descriptor.os_version['name']} "
        f"{descriptor.os_version['version']}, {descriptor.transport})"
    )
    return descriptor.xcode_destination, label, None


def _export_xcresult_attachments(root: Path, xcresult: Path, capture_dir: Path) -> str | None:
    if capture_dir.exists():
        shutil.rmtree(capture_dir)
    capture_dir.mkdir(parents=True, exist_ok=True)
    proc = _run_cmd(
        [
            "xcrun",
            "xcresulttool",
            "export",
            "attachments",
            "--path",
            str(xcresult),
            "--output-path",
            str(capture_dir),
        ],
        cwd=root,
        timeout=60,
    )
    return None if proc.returncode == 0 else proc.stderr.strip()


def run_runtime_capture(
    root: Path,
    app: AppPlatform,
    route: Literal["simulator", "device", "macos"],
    output_dir: Path,
) -> tuple[list[UXCheckResult], list[dict[str, str]], dict[str, Any]]:
    """Run the app's native XCUITest accessibility capture and export screenshots + tree dumps."""
    if sys.platform != "darwin":
        err = f"Runtime capture route '{route}' requires macOS with Xcode."
        return (
            [
                UXCheckResult(
                    check_id=f"runtime-capture-{route}",
                    status="fail",
                    screen="AppLaunch",
                    element=route,
                    rule="runtime-accessibility-capture",
                    evidence=err,
                )
            ],
            [],
            {"route": route, "status": "unavailable", "detail": err},
        )

    build_root = resolve_apple_build_root(root).parent / f"ux-verify-{app}"
    dd = build_root / "DerivedData"
    xcresult = build_root / f"{app}-{route}.xcresult"
    build_root.mkdir(parents=True, exist_ok=True)
    if xcresult.exists():
        shutil.rmtree(xcresult)

    proj = str(root / "Unpolar.xcodeproj")
    if app == "ios" and route == "simulator":
        sim_udid, sim_name = _select_ios_simulator(root)
        if not sim_udid:
            msg = "No available iOS Simulator runtime found."
            return (
                [
                    UXCheckResult(
                        check_id="runtime-capture-simulator",
                        status="fail",
                        screen="AppLaunch",
                        element="simulator",
                        rule="runtime-accessibility-capture",
                        evidence=msg,
                    )
                ],
                [],
                {"route": "simulator", "status": "unavailable", "detail": msg},
            )
        cmd = [
            "xcodebuild",
            "-project",
            proj,
            "-scheme",
            "UnpolarIOS",
            "-configuration",
            "Debug",
            "-destination",
            f"platform=iOS Simulator,id={sim_udid}",
            "-derivedDataPath",
            str(dd),
            "-resultBundlePath",
            str(xcresult),
            "-only-testing:UnpolarIOSUITests/UnpolarIOSUXAccessibilityTests",
            "test",
        ]
        route_meta: dict[str, Any] = {"route": "simulator", "target": sim_name or "iOS Simulator"}
        proc = _run_cmd(cmd, cwd=root, timeout=600, detach_tty=True)
    elif app == "ios" and route == "device":
        dev_dest, dev_label, dev_err = _select_ipad_air_m3_device(root)
        resolved_team = _resolve_development_team(None)
        if not dev_dest or not resolved_team:
            msg = dev_err or "Paired iPad Air M3 or Apple Development Team ID unavailable."
            return (
                [
                    UXCheckResult(
                        check_id="runtime-capture-device",
                        status="fail",
                        screen="AppLaunch",
                        element="floor-mobile",
                        rule="runtime-accessibility-capture",
                        evidence=msg,
                    )
                ],
                [],
                {"route": "device", "status": "blocked", "detail": msg},
            )
        cmd = [
            "xcodebuild",
            "test",
            "-project",
            proj,
            "-scheme",
            "UnpolarIOS",
            "-configuration",
            "Debug",
            "-destination",
            dev_dest,
            "-derivedDataPath",
            str(dd),
            "-resultBundlePath",
            str(xcresult),
            "-only-testing:UnpolarIOSUITests/UnpolarIOSUXAccessibilityTests",
            "-allowProvisioningUpdates",
            "CODE_SIGN_STYLE=Automatic",
            "CODE_SIGN_IDENTITY=Apple Development",
            f"DEVELOPMENT_TEAM={resolved_team}",
        ]
        route_meta = {"route": "device", "target": dev_label or REQUIRED_MOBILE_PRODUCT_TYPE}
        with acquire_device_lock("floor-mobile"):
            proc = _run_cmd(cmd, cwd=root, timeout=600, detach_tty=True)
    else:
        cmd = [
            "xcodebuild",
            "-project",
            proj,
            "-scheme",
            "UnpolarMacOS",
            "-configuration",
            "Debug",
            "-destination",
            "platform=macOS,arch=arm64",
            "-derivedDataPath",
            str(dd),
            "-resultBundlePath",
            str(xcresult),
            "-only-testing:UnpolarMacOSUITests/UnpolarMacOSUXAccessibilityTests",
            "test",
        ]
        route_meta = {"route": "macos", "target": "macOS arm64"}
        proc = _run_cmd(cmd, cwd=root, timeout=600, detach_tty=True)

    if proc.returncode != 0:
        tail = "\n".join(f"{proc.stdout}\n{proc.stderr}".strip().splitlines()[-15:])
        route_meta["status"] = "failed"
        return (
            [
                UXCheckResult(
                    check_id=f"runtime-capture-{route}",
                    status="fail",
                    screen="AppLaunch",
                    element=route,
                    rule="runtime-accessibility-capture",
                    evidence=sanitize_evidence_text(
                        f"xcodebuild UX accessibility test failed (exit {proc.returncode}): {tail}",
                        extra_roots=(root, build_root.parent),
                    ),
                )
            ],
            [],
            route_meta,
        )

    capture_dir = output_dir / "captures" / route
    export_err = _export_xcresult_attachments(root, xcresult, capture_dir)
    if export_err is not None:
        route_meta["status"] = "failed"
        return (
            [
                UXCheckResult(
                    check_id=f"runtime-capture-{route}",
                    status="fail",
                    screen="AppLaunch",
                    element=route,
                    rule="runtime-accessibility-capture",
                    evidence=sanitize_evidence_text(
                        f"xcresulttool attachment export failed: {export_err}",
                        extra_roots=(root, build_root.parent),
                    ),
                )
            ],
            [],
            route_meta,
        )

    checks, screens = _evaluate_captured_accessibility(
        route,
        capture_dir,
        output_dir,
        extra_roots=(root, build_root.parent),
    )
    route_meta["status"] = "passed" if all(c.status == "pass" for c in checks) else "failed"
    return checks, screens, route_meta


def render_markdown_report(report: dict[str, Any]) -> str:
    """Render one privacy-safe human-readable Markdown UX report for GitHub Actions/trail attachment."""
    summary = report["summary"]
    lines = [
        f"# UX Verification Report: {report['app']} (`{report['skill']}`)",
        "",
        f"- **Overall status:** `{report['overall_status']}`",
        f"- **Summary:** `pass={summary['pass']}`, `fail={summary['fail']}`, `not_present={summary['not_present']}`",
        f"- **Routes:** `{json.dumps(report['routes'], sort_keys=True)}`",
        "",
        "## Checks",
        "",
        "| ID | Status | Screen | Element | Rule | Evidence |",
        "|---|---|---|---|---|---|",
    ]
    for chk in report["checks"]:
        ev = str(chk["evidence"]).replace("|", "\\|").replace("\n", " ")
        lines.append(
            f"| `{chk['id']}` | `{chk['status']}` | `{chk['screen']}` | `{chk['element']}` | `{chk['rule']}` | {ev} |"
        )
    if report["screens_captured"]:
        lines.extend(["", "## Captured Screens", ""])
        for cap in report["screens_captured"]:
            lines.append(
                f"- `{cap['screen']}` (`{cap['route']}`): screenshot `{cap['screenshot_file']}`, "
                f"accessibility tree `{cap['accessibility_tree_file']}`"
            )
    return "\n".join(lines) + "\n"


def run_ux_audit(
    root: Path,
    policy: UXAuditPolicy,
    *,
    output_dir: Path,
    routes: tuple[Literal["simulator", "device", "macos"], ...] = (),
) -> tuple[int, dict[str, Any]]:
    """Run static UX checks + optional live accessibility captures and write one JSON + MD report."""
    output_dir.mkdir(parents=True, exist_ok=True)
    views = discover_swift_views(root, policy.app)
    ext_files = _discover_extension_ui_files(root, policy.app)

    checks: list[UXCheckResult] = [
        *_check_native_first(root, policy, views, ext_files),
        *_check_focus_preservation(views),
        *_check_discoverability(views),
        *_check_shared_interaction_parity(views, ext_files),
        *_check_platform_conventions_and_defaults(root, policy.app, views),
        *_check_r1_screen_presence(views, ext_files),
    ]

    screens_captured: list[dict[str, str]] = []
    routes_info: dict[str, Any] = {"mode": "runtime+static" if routes else "static"}
    for route in routes:
        rt_checks, rt_screens, rt_meta = run_runtime_capture(root, policy.app, route, output_dir)
        checks.extend(rt_checks)
        screens_captured.extend(rt_screens)
        routes_info[route] = rt_meta

    summary = {
        "pass": sum(1 for c in checks if c.status == "pass"),
        "fail": sum(1 for c in checks if c.status == "fail"),
        "not_present": sum(1 for c in checks if c.status == "not_present"),
    }
    overall_status: Literal["pass", "fail"] = "fail" if summary["fail"] > 0 else "pass"

    report: dict[str, Any] = {
        "schema_version": 1,
        "app": policy.app,
        "skill": policy.skill_name,
        "overall_status": overall_status,
        "routes": routes_info,
        "screens_captured": screens_captured,
        "summary": summary,
        "checks": [c.to_dict() for c in checks],
    }

    json_path = output_dir / f"{policy.skill_name}-report.json"
    md_path = output_dir / f"{policy.skill_name}-report.md"
    json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown_report(report), encoding="utf-8")
    return (0 if overall_status == "pass" else 1), report


def run_ux_doctor(root: Path, app: AppPlatform) -> tuple[int, dict[str, Any]]:
    """Read-only doctor check for ios-app-ux or macos-app-ux readiness."""
    decisions_rel = f"platform/apple/{app}/UX-DECISIONS.md"
    _, decision_errors = parse_ux_decisions(root / decisions_rel)
    info: dict[str, Any] = {
        "app": app,
        "ux_decisions": "ok" if not decision_errors else f"invalid: {'; '.join(decision_errors)}",
        "xcodeproj_present": (root / "Unpolar.xcodeproj").is_dir(),
        "darwin": sys.platform == "darwin",
    }
    if sys.platform == "darwin":
        if app == "ios":
            sim_udid, sim_name = _select_ios_simulator(root)
            dev_dest, dev_label, dev_err = _select_ipad_air_m3_device(root)
            info["simulator"] = sim_name if sim_udid else "unavailable"
            info["floor_mobile_device"] = dev_label if dev_dest else f"unavailable ({dev_err})"
        else:
            info["macos_automation_ready"] = _macos_automation_mode_ready(root)
    ok = not decision_errors and bool(info["xcodeproj_present"])
    return (0 if ok else 1), info
