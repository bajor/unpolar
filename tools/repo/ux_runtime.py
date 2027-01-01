"""Runtime XCUITest accessibility capture, privacy sanitization, and report rendering (Task P10)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from .apple_audit_policy import FORBIDDEN_SIGNING_PATTERNS
from .apple_verify import (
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

DEVICE_UDID_RE = re.compile(r"\b[0-9A-Fa-f]{8}-[0-9A-Fa-f]{16}\b")
DEVICE_NAME_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("name:<redacted-device>", re.compile(r'\bname:[^,}\n"]+')),
    ("(Preparing <redacted-device>)", re.compile(r'\(Preparing\s+[^)\n"]+\)')),
    (
        "Preparing <redacted-device>",
        re.compile(r'\bPreparing\s+[^)\n"]*(?:iPad|iPhone|MacBook|iMac|Mac\b|Apple\s+Watch)[^)\n"]*'),
    ),
    ("Device is busy (<redacted-device>)", re.compile(r'\bDevice is busy\s*\([^)\n"]+\)')),
    ("team '<redacted-team>'", re.compile(r"\bteam\s+(?:id\s+)?'[^'\n]+'", re.IGNORECASE)),
    ('team "<redacted-team>"', re.compile(r'\bteam\s+(?:id\s+)?"[^"\n]+"', re.IGNORECASE)),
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


def _sanitize_capture_manifest(
    node: Any,
    *,
    extra_roots: tuple[Path, ...] = (),
) -> Any:
    """Recursively strip deviceId/deviceName keys and redact sensitive strings in JSON structures."""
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


def _sanitize_exported_file(path: Path, *, extra_roots: tuple[Path, ...] = ()) -> None:
    """Sanitize exported text/JSON attachments structurally for JSON so quotes are never corrupted."""
    suffix = path.suffix.lower()
    if suffix not in (".txt", ".json"):
        return
    raw_text = path.read_text(encoding="utf-8", errors="replace")
    if suffix == ".json":
        try:
            parsed = json.loads(raw_text)
        except json.JSONDecodeError:
            path.write_text(sanitize_evidence_text(raw_text, extra_roots=extra_roots), encoding="utf-8")
            return
        sanitized_obj = _sanitize_capture_manifest(parsed, extra_roots=extra_roots)
        path.write_text(json.dumps(sanitized_obj, indent=2) + "\n", encoding="utf-8")
        return
    path.write_text(sanitize_evidence_text(raw_text, extra_roots=extra_roots), encoding="utf-8")


def _evaluate_captured_accessibility(
    route_name: str,
    capture_dir: Path,
    report_dir: Path,
    *,
    extra_roots: tuple[Path, ...] = (),
) -> tuple[list[UXCheckResult], list[dict[str, str]]]:
    """Validate exported XCUITest accessibility tree & screenshot attachments without ever crashing."""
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

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raw = manifest_path.read_text(encoding="utf-8", errors="replace")
        manifest_path.write_text(sanitize_evidence_text(raw, extra_roots=extra_roots), encoding="utf-8")
        return (
            [
                UXCheckResult(
                    check_id=f"runtime-capture-{route_name}",
                    status="fail",
                    screen="AppLaunch",
                    element=route_name,
                    rule="runtime-accessibility-capture",
                    evidence=sanitize_evidence_text(
                        f"Malformed exported xcresult manifest for '{route_name}': {exc}",
                        extra_roots=extra_roots,
                    ),
                )
            ],
            [],
        )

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
                _sanitize_exported_file(exported_path, extra_roots=extra_roots)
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

    try:
        snap_data = json.loads(snap_file.read_text(encoding="utf-8"))
        if not isinstance(snap_data, dict):
            raise TypeError("accessibility snapshot root must be a JSON object")
    except (OSError, json.JSONDecodeError, TypeError) as exc:
        return (
            [
                UXCheckResult(
                    check_id=f"runtime-capture-{route_name}",
                    status="fail",
                    screen="AppLaunch",
                    element=route_name,
                    rule="runtime-accessibility-capture",
                    evidence=sanitize_evidence_text(
                        f"Malformed accessibility snapshot JSON on '{route_name}': {exc}",
                        extra_roots=extra_roots,
                    ),
                )
            ],
            [],
        )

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
        if isinstance(el, dict) and el.get("interactive") is True and not str(el.get("label", "")).strip()
    ]
    unpolar_root = next(
        (
            str(el.get("identifier"))
            for el in elements
            if isinstance(el, dict) and str(el.get("identifier", "")).startswith("unpolar.")
        ),
        None,
    )
    has_readable_text = any(
        isinstance(el, dict) and el.get("type") == "staticText" and str(el.get("label", "")).strip() for el in elements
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


def _select_floor_mobile_device(root: Path) -> tuple[str | None, str | None, str | None]:
    descriptor, err = detect_floor_device(root, FloorDevice.FLOOR_MOBILE)
    if err or descriptor is None:
        return None, None, err or "Required physical floor-mobile (iPhone Air or fallback iPad Air M3) is unavailable."
    marketing = "iPhone Air" if descriptor.device_model == "iPhone18,4" else "iPad Air M3"
    label = (
        f"{marketing} ({descriptor.device_model}, {descriptor.os_version['name']} "
        f"{descriptor.os_version['version']}, {descriptor.transport})"
    )
    return descriptor.xcode_destination, label, None


_select_ipad_air_m3_device = _select_floor_mobile_device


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

    shared_dd = resolve_apple_build_root(root)
    build_root = shared_dd.parent / f"ux-verify-{app}"
    extra_roots = (root, shared_dd.parent)
    dd = shared_dd
    xcresult = build_root / f"{app}-{route}.xcresult"
    dd.mkdir(parents=True, exist_ok=True)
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
        dev_dest, dev_label, dev_err = _select_floor_mobile_device(root)
        resolved_team = _resolve_development_team(None)
        if not dev_dest or not resolved_team:
            msg = sanitize_evidence_text(
                dev_err
                or "Paired floor-mobile (iPhone Air or fallback iPad Air M3) or Apple Development Team ID unavailable.",
                extra_roots=extra_roots,
            )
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
                        extra_roots=extra_roots,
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
                        extra_roots=extra_roots,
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
        extra_roots=extra_roots,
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
