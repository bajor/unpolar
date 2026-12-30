"""Per-app Apple UX verification engine (Task P10: ios-app-ux & macos-app-ux)."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Literal

from .apple_verify import _macos_automation_mode_ready
from .ux_parser import (
    ACCESSIBILITY_LABEL_RE,
    BUTTON_HEAD_RE,
    HTML_CUSTOM_ATTR_RE,
    HTML_NON_NATIVE_TAG_RE,
    TOGGLE_MUTATION_RE,
    _chained_modifier_slice,
    _detect_custom_controls_in_views,
    _discover_extension_ui_files,
    _extract_balanced_block,
    _extract_balanced_parens,
    _find_swift_custom_controls_in_view,
    _is_custom_button_control,
    _match_ux_decision,
    _parse_button_call,
    _primary_element_id,
    discover_swift_views,
    parse_ux_decisions,
)
from .ux_runtime import (
    AppPlatform,
    CheckStatus,
    SwiftViewBlock,
    UXAuditPolicy,
    UXCheckResult,
    UXDecisionEntry,
    _evaluate_captured_accessibility,
    _select_ios_simulator,
    _select_ipad_air_m3_device,
    render_markdown_report,
    run_runtime_capture,
    sanitize_evidence_text,
)

__all__ = [
    "AppPlatform",
    "CheckStatus",
    "SwiftViewBlock",
    "UXAuditPolicy",
    "UXCheckResult",
    "UXDecisionEntry",
    "_evaluate_captured_accessibility",
    "discover_swift_views",
    "parse_ux_decisions",
    "render_markdown_report",
    "run_runtime_capture",
    "run_ux_audit",
    "run_ux_doctor",
    "sanitize_evidence_text",
]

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

ROW_MUTATION_RE = re.compile(
    r"\.onDelete\b|\.remove\(\s*at(?:Offsets)?\s*:|\.removeAll\s*(?:\(|\{)|\.removeFirst\(|\.removeLast\(|"
    r"(?:^|(?<=[;\n{])|(?<=\bin\b))\s*(?!let\b|var\b)[A-Za-z_][A-Za-z0-9_.]*\s*=\s*[A-Za-z_][A-Za-z0-9_.]*\.filter\s*\{|"
    r"\.(?:delete|remove)\s*\(|"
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
HANDLER_WRAPPER_BEFORE_BRACE_RE = re.compile(
    r"(?:\bwithAnimation(?:\s*\((?:[^()]|\([^()]*\))*\))?|\bTask(?:\s*\([^)]*\))?|\bMainActor\.run|"
    r"\bDispatchQueue\.[A-Za-z0-9_.]+(?:\s*\([^)]*\))?|\bif\b[^{;\n]*|\belse\b|\bdo|\bcatch\b[^{;\n]*)\s*$"
)
SWIPE_ACTIONS_RE = re.compile(r"\.swipeActions\b")
CONTEXT_MENU_RE = re.compile(r"\.contextMenu\b")
LONG_PRESS_RE = re.compile(r"\.onLongPressGesture\b")
HOVER_ACTION_RE = re.compile(r"\.onHover\b")
BUTTON_TITLE_STRING_RE = re.compile(r'^\(\s*"([^"]+)"')
LABEL_IN_BUTTON_RE = re.compile(r'\b(?:Label|Text)\(\s*"([^"]+)"')
ACTION_CALL_RE = re.compile(r"\b(?:[A-Za-z_][A-Za-z0-9_]*\.)?([a-z][A-Za-z0-9_]*)\s*\(")
IGNORED_ACTION_CALLS: frozenset[str] = frozenset({"withAnimation", "print", "if", "for", "guard", "switch", "return"})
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

HTML_SELECT_RE = re.compile(r"<select\b[^>]*>", re.IGNORECASE)
HTML_RADIO_RE = re.compile(r'<input\b(?=[^>]*type=["\']radio["\'])[^>]*>', re.IGNORECASE)
HTML_CHECKBOX_RE = re.compile(r'<input\b(?=[^>]*type=["\']checkbox["\'])[^>]*>', re.IGNORECASE)
HTML_BUTTON_RE = re.compile(r"<button\b[^>]*>", re.IGNORECASE)


def _find_launch_view(views: list[SwiftViewBlock]) -> SwiftViewBlock | None:
    return next((v for v in views if v.name == "UnpolarInertStatusView"), views[0] if views else None)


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


def _enclosing_handler_for_offset(body: str, offset: int) -> str:
    """Return the enclosing action handler closure, stepping out of withAnimation/Task/if wrappers."""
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

    # Walk outward past nested animation/async/control wrappers (e.g., `withAnimation { ... }`)
    # without ever stepping out to the outer struct or `var body: some View`.
    pos = len(stack) - 1
    while pos > 1:
        brace_idx = stack[pos]
        prev_brace = stack[pos - 1]
        prefix = body[prev_brace + 1 : brace_idx]
        if HANDLER_WRAPPER_BEFORE_BRACE_RE.search(prefix):
            pos -= 1
            continue
        break
    return _extract_balanced_block(body, stack[pos])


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
            and TOGGLE_MUTATION_RE.search(_enclosing_handler_for_offset(view.body, m.start()))
        ]
        if not mutations and not explicit_drops:
            continue
        mutating_found = True
        unprotected: list[str] = []
        for match in mutations:
            token = match.group(0)
            handler_block = _enclosing_handler_for_offset(view.body, match.start())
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


def _normalize_action_label(raw: str) -> str:
    return " ".join(raw.strip().lower().split())


def _extract_button_signatures(block: str, *, include_bare_calls: bool = False) -> list[tuple[str | None, set[str]]]:
    """Extract (normalized_full_label, called_actions) strictly from Button controls (never bare Text)."""
    sigs: list[tuple[str | None, set[str]]] = []
    for m in BUTTON_HEAD_RE.finditer(block):
        parsed = _parse_button_call(block, m.start())
        if parsed is None:
            continue
        _, action_text, label_text = parsed
        label: str | None = None
        title_match = BUTTON_TITLE_STRING_RE.match(action_text.strip())
        if title_match:
            label = _normalize_action_label(title_match.group(1))
        elif label_text:
            lbl_match = LABEL_IN_BUTTON_RE.search(label_text)
            if lbl_match:
                label = _normalize_action_label(lbl_match.group(1))
        if label is None and ".destructive" in action_text:
            label = "delete"

        calls = {c.lower() for c in ACTION_CALL_RE.findall(action_text) if c not in IGNORED_ACTION_CALLS}
        sigs.append((label, calls))

    if not sigs and include_bare_calls:
        calls = {c.lower() for c in ACTION_CALL_RE.findall(block) if c not in IGNORED_ACTION_CALLS}
        if calls:
            sigs.append((None, calls))
    return sigs


def _has_visible_matching_action(visible_body: str, hidden_sigs: list[tuple[str | None, set[str]]]) -> bool:
    """Require every hidden action to match a visible interactive Button (exact label or shared action call) or EditButton."""
    if not hidden_sigs:
        return False
    visible_sigs = _extract_button_signatures(visible_body, include_bare_calls=False)
    visible_labels = {lbl for lbl, _ in visible_sigs if lbl}
    visible_calls: set[str] = set().union(*(calls for _, calls in visible_sigs)) if visible_sigs else set()
    if re.search(r"\bEditButton\(\s*\)", visible_body):
        visible_labels.update({"delete", "edit", "remove"})

    for req_label, req_calls in hidden_sigs:
        label_ok = req_label is not None and req_label in visible_labels
        call_ok = bool(req_calls) and bool(req_calls & visible_calls)
        if not (label_ok or call_ok):
            return False
    return True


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

        # Strip ALL hidden modifier blocks once so .swipeActions/.contextMenu/.onLongPressGesture/.onHover
        # can never mask one another as "visible" controls.
        hidden_entries: list[tuple[str, str, list[str]]] = []
        visible_outside = view.body
        for rule_slug, mod_re, desc in (
            ("swipe", SWIPE_ACTIONS_RE, ".swipeActions"),
            ("contextmenu", CONTEXT_MENU_RE, ".contextMenu"),
            ("longpress", LONG_PRESS_RE, ".onLongPressGesture"),
            ("hover", HOVER_ACTION_RE, ".onHover"),
        ):
            blocks, visible_outside = _extract_modifier_blocks(visible_outside, mod_re)
            if not blocks:
                continue
            if rule_slug == "hover" and _is_purely_visual_hover(blocks):
                continue
            hidden_entries.append((rule_slug, desc, blocks))

        for rule_slug, desc, blocks in hidden_entries:
            hidden_sigs = [sig for blk in blocks for sig in _extract_button_signatures(blk, include_bare_calls=True)]
            if not _has_visible_matching_action(visible_outside, hidden_sigs):
                described = sorted({lbl or ",".join(sorted(calls)) for lbl, calls in hidden_sigs if lbl or calls}) or [
                    "gesture"
                ]
                results.append(
                    UXCheckResult(
                        check_id=f"discoverability-{rule_slug}-{view.name}",
                        status="fail",
                        screen=view.name,
                        element=elem,
                        rule="discoverable-labeled-controls",
                        evidence=(
                            f"{view.file_rel}:{view.start_line} hides action(s) "
                            f"{described} inside {desc} without a matching visible, labeled control on screen."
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

        for kind, ctrl_re in (
            ("switch", re.compile(r"\bToggle\s*\(")),
            ("picker", re.compile(r"\bPicker\s*\(")),
        ):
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

    manifest_path = root / "platform/web-extension/manifest.json"
    if not manifest_path.is_file():
        conv_issues.append(f"Missing Safari extension manifest at {manifest_path.relative_to(root).as_posix()}")
    else:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("manifest_version") != 3:
            conv_issues.append("Safari extension manifest_version must be 3")
        if manifest.get("optional_host_permissions") != ["https://*/*"]:
            conv_issues.append(
                "R1 Safari extension manifest must declare exact optional_host_permissions ['https://*/*'] (ADR-0098)"
            )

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
            safe_err = sanitize_evidence_text(dev_err or "unavailable", extra_roots=(root,))
            info["floor_mobile_device"] = dev_label if dev_dest else f"unavailable ({safe_err})"
        else:
            info["macos_automation_ready"] = _macos_automation_mode_ready(root)
    ok = not decision_errors and bool(info["xcodeproj_present"])
    return (0 if ok else 1), info
