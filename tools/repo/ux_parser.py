"""SwiftUI, MV3 extension, and UX-DECISIONS.md source parsers for UX verification (Task P10)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .ux_runtime import AppPlatform, SwiftViewBlock, UXDecisionEntry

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
DECISION_HEADING_RE = re.compile(r"^###\s+(.+?)\s*$")
DECISION_FIELD_RE = re.compile(r"^-\s+\*\*([^*:]+?):\*\*\s*(.+?)\s*$")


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
        missing = [req for req in REQUIRED_DECISION_FIELDS if fields.get(req, "").strip().lower() in PLACEHOLDER_VALUES]
        if missing:
            errors.append(f"UX-DECISIONS.md entry '{name}' is missing required non-empty fields: {', '.join(missing)}")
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
                rel = path.relative_to(root).as_posix()
                parts = set(path.relative_to(base).parts)
                if parts & {"dist", "node_modules", "test", "tests", "__tests__"}:
                    continue
                found.append((rel, path.read_text(encoding="utf-8")))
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
                if not label_text:
                    tail_lbl = re.match(r"\s*label\s*:\s*\{", body[end:])
                    if tail_lbl:
                        lbl_start = end + tail_lbl.end() - 1
                        label_text = _extract_balanced_block(body, lbl_start)
                        end = lbl_start + len(label_text)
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

    for match in CUSTOM_GESTURE_RE.finditer(view.body):
        if any(s <= match.start() < e for s, e in used_spans):
            continue
        matched_text = match.group(0)
        handler_parts: list[str] = []
        if "(" in matched_text:
            # `.gesture(TapGesture().onEnded { ... })` — extract the entire outer gesture(...) call.
            open_paren = view.body.find("(", match.start())
            gesture_paren = _extract_balanced_parens(view.body, open_paren)
            handler_parts.append(gesture_paren)
            g_end = open_paren + len(gesture_paren)
        else:
            g_end = match.end()
            if g_end < len(view.body) and view.body[g_end] == "(":
                paren_args = _extract_balanced_parens(view.body, g_end)
                handler_parts.append(paren_args)
                g_end += len(paren_args)
            ws = re.match(r"\s*", view.body[g_end:])
            brace_pos = g_end + (len(ws.group(0)) if ws else 0)
            if brace_pos < len(view.body) and view.body[brace_pos] == "{":
                closure = _extract_balanced_block(view.body, brace_pos)
                handler_parts.append(closure)
                g_end = brace_pos + len(closure)

        handler_block = " ".join(handler_parts)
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
