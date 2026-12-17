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
    _macos_automation_mode_ready,
    _select_ios_simulator_udid,
    resolve_apple_build_root,
)
from .device_lab import FloorDevice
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

SWIFT_VIEW_STRUCT_RE = re.compile(
    r"(?:^|\n)\s*(?:(?:public|internal|private|fileprivate)\s+)?struct\s+([A-Za-z_][A-Za-z0-9_]*)\s*:\s*[^{]*\bView\b[^{]*\{"
)
ACCESSIBILITY_ID_RE = re.compile(r'\.accessibilityIdentifier\(\s*"([^"]+)"\s*\)')
ACCESSIBILITY_LABEL_RE = re.compile(r'\.accessibilityLabel\(\s*(?:Text\()?"([^"]*)"')
CUSTOM_PRIMITIVE_RE = re.compile(r"\b(?:Capsule|RoundedRectangle|Circle|Rectangle|ZStack|HStack|Color)\s*\(")
CUSTOM_GESTURE_RE = re.compile(r"\.onTapGesture\b|\.gesture\(\s*(?:TapGesture|DragGesture)\b")
TOGGLE_MUTATION_RE = re.compile(r"\.toggle\(\s*\)|\bisOn\s*=|\bselected\w*\s*=")
ROW_MUTATION_RE = re.compile(
    r"\.onDelete\b|\.remove\(\s*at(?:Offsets)?\s*:|\.removeAll\(\s*where\s*:|\.removeFirst\(|\.removeLast\(|"
    r"\bdeleteRow\b|\bremoveFilter\b"
)
FOCUS_RESTORE_RE = re.compile(
    r"@AccessibilityFocusState\b|@FocusState\b|AccessibilityNotification\.(?:LayoutChanged|ScreenChanged)|"
    r"NSAccessibility\.post\([^)]*focusedUIElementChanged"
)
SWIPE_ACTIONS_RE = re.compile(r"\.swipeActions\b")
LONG_PRESS_RE = re.compile(r"\.onLongPressGesture\b")
HOVER_ACTION_RE = re.compile(r"\.onHover\b")
VISIBLE_DELETE_BUTTON_RE = re.compile(
    r'Button\(\s*(?:"[^"]*(?:Delete|Remove|Usuń)[^"]*"|role:\s*\.destructive)|'
    r'Label\(\s*"[^"]*(?:Delete|Remove|Usuń)[^"]*"|\bEditButton\(\s*\)'
)
FIXED_FONT_RE = re.compile(r"\.font\(\s*\.system\(\s*size\s*:")
SCALED_METRIC_RE = re.compile(r"@ScaledMetric\b|relativeTo\s*:")
BLOCKING_DEFAULT_BUTTON_RE = re.compile(r'Button\(\s*"(?:Sign In|Log In|Subscribe|Buy|Upgrade)"', re.IGNORECASE)
SITE_SWITCH_HINT_RE = re.compile(
    r"(?:sites?[._\-\s]?(?:switch|toggle)|SiteSwitch(?:es)?|siteEnabled|sites?Filter)",
    re.IGNORECASE,
)
NEED_MATCHERS: dict[str, re.Pattern[str]] = {
    "agreement": re.compile(r"unpolar\.agreement\b|\bAgreementView\b|\bConsentAgreementView\b"),
    "site-switches": re.compile(r"unpolar\.sites?\.(?:switch|toggle|list)\b|\bSiteSwitch(?:es)?View\b|\bsite-switch\b"),
    "filter-editor": re.compile(r"unpolar\.filter\.editor\b|\bFilterEditorView\b"),
    "starter-library": re.compile(r"unpolar\.starter\.library\b|\bStarterLibraryView\b"),
    "try-it": re.compile(r"unpolar\.filter\.tryit\b|\bTryItView\b"),
    "decision-wait-settings": re.compile(r"unpolar\.settings\.decisionWait\b|\bDecisionWaitSettingsView\b"),
    "dim-reveal-controls": re.compile(r"unpolar\.dim\.reveal\b|\bDimRevealControlsView\b"),
}
HTML_CUSTOM_CONTROL_RE = re.compile(
    r"<(?P<tag>div|span)\b(?P<attrs>[^>]*(?:onclick=|role=[\"'](?:switch|checkbox|button)[\"'])[^>]*)>",
    re.IGNORECASE,
)
HTML_ID_RE = re.compile(r'\bid\s*=\s*["\']([^"\']+)["\']', re.IGNORECASE)
HTML_SELECT_SITE_RE = re.compile(r"<select\b[^>]*(?:site|filter)[^>]*>", re.IGNORECASE)
HTML_RADIO_SITE_RE = re.compile(
    r'<input\b(?=[^>]*type=["\']radio["\'])(?=[^>]*(?:site|filter|switch))[^>]*>',
    re.IGNORECASE,
)
HTML_CHECKBOX_SITE_RE = re.compile(
    r'<input\b(?=[^>]*type=["\']checkbox["\'])(?=[^>]*(?:site|filter|switch))[^>]*>',
    re.IGNORECASE,
)
HTML_BUTTON_SITE_RE = re.compile(
    r"<button\b[^>]*(?:site|enable|disable)[^>]*>",
    re.IGNORECASE,
)
DECISION_HEADING_RE = re.compile(r"^###\s+(.+?)\s*$")
DECISION_FIELD_RE = re.compile(r"^-\s+\*\*([^*:]+?):\*\*\s*(.+?)\s*$")
PRIVACY_PATH_RE = re.compile(r"/(?:Users|home|Volumes|private|var|tmp)/[^\s\"')]+")
UUID_RE = re.compile(r"\b[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}\b")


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
    """Extracted SwiftUI View struct from an app or shared UI source file."""

    name: str
    file_rel: str
    start_line: int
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
    """Per-skill audit configuration supplied by ios-app-ux or macos-app-ux."""

    app: AppPlatform
    skill_name: str
    enforce_ux_decisions: bool = True
    unbuilt_need_status: CheckStatus = "not_present"


def _sanitize_text(text: str, *, extra_roots: tuple[Path, ...] = ()) -> str:
    cleaned = text
    for path in (Path.home(), *extra_roots):
        cleaned = cleaned.replace(str(path), "<redacted-path>")
    cleaned = PRIVACY_PATH_RE.sub("<redacted-path>", cleaned)
    return UUID_RE.sub("<redacted-id>", cleaned)


def _normalize_field_key(raw: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", raw.strip().lower()).strip("_")


def _strip_backticks(value: str) -> str:
    stripped = value.strip()
    if len(stripped) >= 2 and stripped.startswith("`") and stripped.endswith("`"):
        return stripped[1:-1].strip()
    return stripped


def parse_ux_decisions(decisions_path: Path) -> tuple[dict[str, UXDecisionEntry], list[str]]:
    """Parse platform/apple/<app>/UX-DECISIONS.md into validated entries keyed by control/element."""
    if not decisions_path.is_file():
        return {}, [f"Missing required {decisions_path.name}"]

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

    entries: dict[str, UXDecisionEntry] = {}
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
        entry = UXDecisionEntry(
            control=name,
            screen=fields["screen"],
            element=fields["element"],
            need=fields["need"],
            native_option_tried=fields["native_option_tried"],
            concrete_shortfall=fields["concrete_shortfall"],
            evidence=fields["evidence"],
        )
        entries[name.lower()] = entry
        entries[entry.element.lower()] = entry
    return entries, errors


def _extract_balanced_block(text: str, open_brace_idx: int) -> str:
    depth = 0
    in_string = False
    escaped = False
    for idx in range(open_brace_idx, len(text)):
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
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[open_brace_idx : idx + 1]
    return text[open_brace_idx:]


def _strip_swift_comments(text: str) -> str:
    no_block = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.DOTALL)
    return re.sub(r"//[^\n]*", "", no_block)


def discover_swift_views(root: Path, app: AppPlatform) -> list[SwiftViewBlock]:
    """Extract SwiftUI View structs belonging to the target app and shared Apple UI."""
    dirs = [
        root / "platform/apple" / app / "App",
        root / "platform/apple/shared/UI",
    ]
    views: list[SwiftViewBlock] = []
    for base in dirs:
        if not base.is_dir():
            continue
        for swift_file in sorted(base.rglob("*.swift")):
            raw = swift_file.read_text(encoding="utf-8")
            clean = _strip_swift_comments(raw)
            rel = swift_file.relative_to(root).as_posix()
            for match in SWIFT_VIEW_STRUCT_RE.finditer(clean):
                brace_idx = match.end() - 1
                start_line = clean[: match.start()].count("\n") + 1
                body = _extract_balanced_block(clean, brace_idx)
                views.append(
                    SwiftViewBlock(
                        name=match.group(1),
                        file_rel=rel,
                        start_line=start_line,
                        body=body,
                    )
                )
    return views


def _discover_extension_ui_files(root: Path, app: AppPlatform) -> list[tuple[str, str]]:
    res_dir = root / "platform/apple" / app / "Extension/Resources"
    if not res_dir.is_dir():
        return []
    found: list[tuple[str, str]] = []
    for ext in ("*.html", "*.htm", "*.js", "*.ts", "*.tsx", "*.jsx"):
        for path in sorted(res_dir.rglob(ext)):
            found.append((path.relative_to(root).as_posix(), path.read_text(encoding="utf-8")))
    return found


def _primary_element_id(view: SwiftViewBlock) -> str:
    match = ACCESSIBILITY_ID_RE.search(view.body)
    return match.group(1) if match else view.name


def _detect_custom_controls_in_views(
    views: list[SwiftViewBlock],
    ext_files: list[tuple[str, str]],
) -> list[tuple[str, str, str]]:
    """Return list of (screen, element, location) for custom interactive controls."""
    detected: list[tuple[str, str, str]] = []
    for view in views:
        has_gesture = bool(CUSTOM_GESTURE_RE.search(view.body))
        has_primitive = bool(CUSTOM_PRIMITIVE_RE.search(view.body))
        has_toggle_mutation = bool(TOGGLE_MUTATION_RE.search(view.body))
        looks_custom_control = has_gesture and (has_primitive or has_toggle_mutation)
        if looks_custom_control:
            elem = _primary_element_id(view)
            detected.append((view.name, elem, f"{view.file_rel}:{view.start_line}"))

    for rel, content in ext_files:
        for match in HTML_CUSTOM_CONTROL_RE.finditer(content):
            line_no = content[: match.start()].count("\n") + 1
            attrs = match.group("attrs")
            id_match = HTML_ID_RE.search(attrs)
            elem = id_match.group(1) if id_match else f"<{match.group('tag')}>"
            detected.append(("SafariExtensionPopup", elem, f"{rel}:{line_no}"))
    return detected


def _check_native_first(
    root: Path,
    policy: UXAuditPolicy,
    views: list[SwiftViewBlock],
    ext_files: list[tuple[str, str]],
) -> list[UXCheckResult]:
    decisions_rel = f"platform/apple/{policy.app}/UX-DECISIONS.md"
    decisions_path = root / decisions_rel
    entries, parse_errors = parse_ux_decisions(decisions_path)
    results: list[UXCheckResult] = []

    if policy.enforce_ux_decisions:
        for idx, err in enumerate(parse_errors, start=1):
            results.append(
                UXCheckResult(
                    check_id=f"native-decisions-schema-{idx}",
                    status="fail",
                    screen="UX-DECISIONS.md",
                    element=decisions_rel,
                    rule="native-first-justification",
                    evidence=err,
                )
            )

    custom_controls = _detect_custom_controls_in_views(views, ext_files)
    if not custom_controls:
        if not results:
            results.append(
                UXCheckResult(
                    check_id="native-first-shell",
                    status="pass",
                    screen=views[0].name if views else "AppShell",
                    element=_primary_element_id(views[0]) if views else "app.root",
                    rule="native-first-justification",
                    evidence=(
                        f"All inspected views ({len(views)} SwiftUI views, {len(ext_files)} extension UI files) "
                        f"use native Apple controls; {decisions_rel} validated."
                    ),
                )
            )
        return results

    for idx, (screen, element, loc) in enumerate(custom_controls, start=1):
        if not policy.enforce_ux_decisions:
            results.append(
                UXCheckResult(
                    check_id=f"native-first-custom-{idx}",
                    status="pass",
                    screen=screen,
                    element=element,
                    rule="native-first-justification",
                    evidence=f"UX-DECISIONS.md enforcement disabled by skill config for {loc}",
                )
            )
            continue
        matched = entries.get(screen.lower()) or entries.get(element.lower())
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
                        f"(native tried: {matched.native_option_tried}; shortfall: {matched.concrete_shortfall}; "
                        f"evidence: {matched.evidence})."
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
                        f"without a complete justification entry in {decisions_rel}."
                    ),
                )
            )
    return results


def _check_focus_preservation(views: list[SwiftViewBlock]) -> list[UXCheckResult]:
    results: list[UXCheckResult] = []
    mutating_found = False
    for view in views:
        if not ROW_MUTATION_RE.search(view.body):
            continue
        mutating_found = True
        elem = _primary_element_id(view)
        has_focus_restore = bool(FOCUS_RESTORE_RE.search(view.body))
        explicitly_clears_focus = bool(re.search(r"focus\w*\s*=\s*nil\b", view.body, re.IGNORECASE))
        if has_focus_restore and not explicitly_clears_focus:
            results.append(
                UXCheckResult(
                    check_id=f"focus-preservation-{view.name}",
                    status="pass",
                    screen=view.name,
                    element=elem,
                    rule="focus-preservation",
                    evidence=(
                        f"{view.file_rel}:{view.start_line} preserves VoiceOver/keyboard focus via explicit "
                        "focus restoration after row/item mutation."
                    ),
                )
            )
        else:
            reason = (
                "clears focus to nil after row removal"
                if explicitly_clears_focus
                else "removes/mutates rows without restoring @AccessibilityFocusState / @FocusState or posting a focus target"
            )
            results.append(
                UXCheckResult(
                    check_id=f"focus-preservation-{view.name}",
                    status="fail",
                    screen=view.name,
                    element=elem,
                    rule="focus-preservation",
                    evidence=f"{view.file_rel}:{view.start_line} {reason}.",
                )
            )

    if not mutating_found:
        results.append(
            UXCheckResult(
                check_id="focus-preservation-shell",
                status="pass",
                screen=views[0].name if views else "AppShell",
                element=_primary_element_id(views[0]) if views else "app.root",
                rule="focus-preservation",
                evidence="No mutating list/toggle/reveal views drop VoiceOver or keyboard focus in the current shell.",
            )
        )
    return results


def _strip_swipe_action_blocks(body: str) -> str:
    out: list[str] = []
    pos = 0
    for match in SWIPE_ACTIONS_RE.finditer(body):
        out.append(body[pos : match.start()])
        brace = body.find("{", match.end())
        if brace == -1:
            pos = match.end()
            continue
        block = _extract_balanced_block(body, brace)
        pos = brace + len(block)
    out.append(body[pos:])
    return "".join(out)


def _check_discoverability(views: list[SwiftViewBlock]) -> list[UXCheckResult]:
    results: list[UXCheckResult] = []
    for view in views:
        elem = _primary_element_id(view)
        if SWIPE_ACTIONS_RE.search(view.body):
            without_swipe = _strip_swipe_action_blocks(view.body)
            if not VISIBLE_DELETE_BUTTON_RE.search(without_swipe):
                results.append(
                    UXCheckResult(
                        check_id=f"discoverability-swipe-{view.name}",
                        status="fail",
                        screen=view.name,
                        element=elem,
                        rule="discoverable-labeled-controls",
                        evidence=(
                            f"{view.file_rel}:{view.start_line} defines swipe-only action (.swipeActions) "
                            "without a visible, labeled control on screen."
                        ),
                    )
                )
        if LONG_PRESS_RE.search(view.body) and not re.search(r"\bButton\s*\(|\bMenu\s*\(", view.body):
            results.append(
                UXCheckResult(
                    check_id=f"discoverability-longpress-{view.name}",
                    status="fail",
                    screen=view.name,
                    element=elem,
                    rule="discoverable-labeled-controls",
                    evidence=(
                        f"{view.file_rel}:{view.start_line} relies on .onLongPressGesture without a visible, labeled control."
                    ),
                )
            )
        if HOVER_ACTION_RE.search(view.body) and not re.search(r"\bButton\s*\(|\bMenu\s*\(", view.body):
            results.append(
                UXCheckResult(
                    check_id=f"discoverability-hover-{view.name}",
                    status="fail",
                    screen=view.name,
                    element=elem,
                    rule="discoverable-labeled-controls",
                    evidence=f"{view.file_rel}:{view.start_line} gates actions behind .onHover without a visible control.",
                )
            )
        empty_label = re.search(r'\bButton\(\s*""\s*,|\bToggle\(\s*""\s*,', view.body)
        unlabeled_custom = (
            bool(CUSTOM_GESTURE_RE.search(view.body))
            and not ACCESSIBILITY_LABEL_RE.search(view.body)
            and not re.search(r"\b(?:Text|Label)\s*\(", view.body)
        )
        if (empty_label and not ACCESSIBILITY_LABEL_RE.search(view.body)) or unlabeled_custom:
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

    if not results:
        results.append(
            UXCheckResult(
                check_id="discoverability-shell",
                status="pass",
                screen=views[0].name if views else "AppShell",
                element=_primary_element_id(views[0]) if views else "app.root",
                rule="discoverable-labeled-controls",
                evidence="All inspected actions are exposed through visible, labeled controls (zero swipe-only, long-press-only, or unlabeled controls).",
            )
        )
    return results


def _classify_app_site_switch(views: list[SwiftViewBlock]) -> tuple[str | None, str | None]:
    for view in views:
        if not SITE_SWITCH_HINT_RE.search(f"{view.name}\n{view.body}"):
            continue
        loc = f"{view.file_rel}:{view.start_line}"
        if re.search(r"\bToggle\s*\(", view.body):
            return "switch", loc
        if re.search(r"\bPicker\s*\(", view.body):
            return "picker", loc
        if re.search(r"\bButton\s*\(", view.body):
            return "action-buttons", loc
        if CUSTOM_GESTURE_RE.search(view.body):
            return "custom-control", loc
    return None, None


def _classify_extension_site_switch(ext_files: list[tuple[str, str]]) -> tuple[str | None, str | None]:
    for rel, content in ext_files:
        if not SITE_SWITCH_HINT_RE.search(content) and not re.search(r"popup", rel, re.IGNORECASE):
            continue
        if HTML_CHECKBOX_SITE_RE.search(content):
            return "switch", rel
        if HTML_SELECT_SITE_RE.search(content):
            return "picker", rel
        if HTML_RADIO_SITE_RE.search(content):
            return "radio-group", rel
        if HTML_BUTTON_SITE_RE.search(content):
            return "action-buttons", rel
        if HTML_CUSTOM_CONTROL_RE.search(content):
            return "custom-control", rel
    return None, None


def _check_shared_interaction_parity(
    views: list[SwiftViewBlock],
    ext_files: list[tuple[str, str]],
) -> list[UXCheckResult]:
    app_kind, app_loc = _classify_app_site_switch(views)
    ext_kind, ext_loc = _classify_extension_site_switch(ext_files)
    if app_kind is None and ext_kind is None:
        return [
            UXCheckResult(
                check_id="shared-interaction-parity",
                status="pass",
                screen="App + SafariExtension",
                element="site-switches",
                rule="shared-interaction-parity",
                evidence="App and Safari extension are both in matching inert skeleton state with zero divergent interactions.",
            )
        ]
    if app_kind is not None and ext_kind is not None and app_kind == ext_kind:
        return [
            UXCheckResult(
                check_id="shared-interaction-parity",
                status="pass",
                screen="App + SafariExtensionPopup",
                element="site-switches",
                rule="shared-interaction-parity",
                evidence=f"App ({app_loc}) and Safari extension popup ({ext_loc}) share the same '{app_kind}' interaction for site switches.",
            )
        ]
    return [
        UXCheckResult(
            check_id="shared-interaction-parity",
            status="fail",
            screen="App + SafariExtensionPopup",
            element="site-switches",
            rule="shared-interaction-parity",
            evidence=(
                f"Divergent site-switch interaction across app ({app_kind or 'missing'} at {app_loc or 'none'}) "
                f"and Safari extension popup ({ext_kind or 'missing'} at {ext_loc or 'none'}); "
                "one user need must use one consistent interaction."
            ),
        )
    ]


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
    for view in views:
        if BLOCKING_DEFAULT_BUTTON_RE.search(view.body):
            default_issues.append(f"{view.file_rel}:{view.start_line} adds blocking account/purchase control to default launch")
    xcstrings = root / "platform/apple/shared/Resources/Localizable.xcstrings"
    if not xcstrings.is_file():
        default_issues.append("Missing Localizable.xcstrings localization catalog")
    else:
        catalog = json.loads(xcstrings.read_text(encoding="utf-8"))
        strings_map = catalog.get("strings", {})
        for key in ("app.title", "app.skeleton.status", "app.skeleton.privacy"):
            locs = strings_map.get(key, {}).get("localizations", {})
            if "en" not in locs or "pl" not in locs:
                default_issues.append(f"Localizable.xcstrings missing EN/PL localization for '{key}'")

    launch_view = next((v for v in views if v.name == "UnpolarInertStatusView"), views[0] if views else None)
    results.append(
        UXCheckResult(
            check_id="usable-defaults",
            status="fail" if default_issues else "pass",
            screen=launch_view.name if launch_view else "AppShell",
            element=_primary_element_id(launch_view) if launch_view else "app.root",
            rule="usable-defaults",
            evidence="; ".join(default_issues)
            if default_issues
            else "App launches into usable inert status with localized EN/PL copy and zero blocking sign-in, purchase, or setup prompts.",
        )
    )
    return results


def _check_r1_screen_presence(
    policy: UXAuditPolicy,
    views: list[SwiftViewBlock],
    ext_files: list[tuple[str, str]],
) -> list[UXCheckResult]:
    corpus = "\n".join(
        [*(f"{v.name}\n{v.body}" for v in views), *(content for _, content in ext_files)]
    )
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
                    status=policy.unbuilt_need_status,
                    screen="not_present",
                    element="none",
                    rule="r1-screen-presence",
                    evidence=(
                        f"R1 screen need '{need_id}' ({description}) has no screen yet in the current shell "
                        f"(awaiting task {task_card}); reported as {policy.unbuilt_need_status}."
                    ),
                )
            )
    return results


def _evaluate_captured_accessibility(
    route_name: str,
    capture_dir: Path,
    report_dir: Path,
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
    exported_files: dict[str, Path] = {}
    for test_entry in manifest if isinstance(manifest, list) else []:
        for att in test_entry.get("attachments", []):
            suggested = str(att.get("suggestedHumanReadableName", ""))
            exported = str(att.get("exportedFileName", ""))
            if exported and (capture_dir / exported).is_file():
                exported_files[suggested] = capture_dir / exported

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
    screen_name = str(snap_data.get("screen", "UnpolarInertStatusView"))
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

    # Sanitize exported accessibility tree in place so no local paths or UDIDs leak into evidence.
    tree_text = _sanitize_text(tree_file.read_text(encoding="utf-8", errors="replace"))
    tree_file.write_text(tree_text, encoding="utf-8")

    unlabeled = [
        el
        for el in elements
        if el.get("interactive") is True and not str(el.get("label", "")).strip()
    ]
    has_status = any(el.get("identifier") == "unpolar.inert.status" for el in elements)
    if not has_status:
        results.append(
            UXCheckResult(
                check_id=f"runtime-capture-{route_name}",
                status="fail",
                screen=screen_name,
                element="unpolar.inert.status",
                rule="runtime-accessibility-capture",
                evidence=f"Live accessibility snapshot on '{route_name}' did not contain 'unpolar.inert.status' ({rel_tree}).",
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
                element="unpolar.inert.status",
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
                    evidence=_sanitize_text(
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
                    evidence=_sanitize_text(f"xcresulttool attachment export failed: {export_err}"),
                )
            ],
            [],
            route_meta,
        )

    checks, screens = _evaluate_captured_accessibility(route, capture_dir, output_dir)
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
        *_check_r1_screen_presence(policy, views, ext_files),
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
            dev_udid, dev_label, dev_err = _select_ipad_air_m3_device(root)
            info["simulator"] = sim_name if sim_udid else "unavailable"
            info["floor_mobile_device"] = dev_label if dev_udid else f"unavailable ({dev_err})"
        else:
            info["macos_automation_ready"] = _macos_automation_mode_ready(root)
    ok = not decision_errors and bool(info["xcodeproj_present"])
    return (0 if ok else 1), info
