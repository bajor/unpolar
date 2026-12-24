"""Per-app visual screenshot capture, squint review, and report orchestration (Task P12)."""

from __future__ import annotations

import json
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from .apple_verify import _macos_automation_mode_ready, resolve_apple_build_root
from .ux_runtime import (
    _canonical_attachment_filename,
    _export_xcresult_attachments,
    _run_cmd,
    _sanitize_capture_manifest,
    _select_ipad_air_m3_device,
    sanitize_evidence_text,
)
from .visual_check import run_visual_check
from .visual_review_audit import (
    VALID_VISUAL_CRITERIA,
    VisualFinding,
    audit_extension_css_sources,
    audit_swift_sources,
    evaluate_captured_screenshot,
)

AppPlatform = Literal["ios", "macos"]
VisualRoute = Literal["simulator", "device", "macos"]

MACOS_TEXT_SIZE_NOTE = (
    "MacOSX26.5.sdk exposes no public third-party API for macOS System Settings Text Size "
    "(P11 Deliver item 1); macOS shell uses pure native Font.TextStyle in light and dark mode, "
    "and extension popup rem scaling is captured at 16px default and 32px largest text size."
)


@dataclass(frozen=True)
class VisualAuditPolicy:
    """Target app identity for per-app visual review."""

    app: AppPlatform
    skill_name: str


@dataclass(frozen=True)
class ScreenshotSlot:
    """One required screenshot slot in a per-app P12 visual capture matrix."""

    slot_id: str
    screen: str
    form_factor: str
    appearance: Literal["light", "dark"]
    text_size: Literal["default", "accessibility-max"]
    expected_png_stem: str
    expected_metrics_stem: str


def expected_screenshot_slots(app: AppPlatform) -> tuple[ScreenshotSlot, ...]:
    """Return the complete mandatory screenshot matrix for `app` (P12 Deliver #2, B4)."""
    popup_slots = (
        ScreenshotSlot(
            "popup-light-default",
            "SafariExtensionPopup",
            "extension-popup",
            "light",
            "default",
            "visual-popup-light-default",
            "visual-metrics-popup-light-default",
        ),
        ScreenshotSlot(
            "popup-light-ax",
            "SafariExtensionPopup",
            "extension-popup",
            "light",
            "accessibility-max",
            "visual-popup-light-accessibility-max",
            "visual-metrics-popup-light-accessibility-max",
        ),
        ScreenshotSlot(
            "popup-dark-default",
            "SafariExtensionPopup",
            "extension-popup",
            "dark",
            "default",
            "visual-popup-dark-default",
            "visual-metrics-popup-dark-default",
        ),
        ScreenshotSlot(
            "popup-dark-ax",
            "SafariExtensionPopup",
            "extension-popup",
            "dark",
            "accessibility-max",
            "visual-popup-dark-accessibility-max",
            "visual-metrics-popup-dark-accessibility-max",
        ),
    )
    if app == "ios":
        return (
            ScreenshotSlot(
                "iphone-light-default",
                "UnpolarInertStatusView",
                "iphone",
                "light",
                "default",
                "visual-iphone-inert-status-light-default",
                "visual-metrics-iphone-inert-status-light-default",
            ),
            ScreenshotSlot(
                "iphone-light-ax",
                "UnpolarInertStatusView",
                "iphone",
                "light",
                "accessibility-max",
                "visual-iphone-inert-status-light-accessibility-max",
                "visual-metrics-iphone-inert-status-light-accessibility-max",
            ),
            ScreenshotSlot(
                "iphone-dark-default",
                "UnpolarInertStatusView",
                "iphone",
                "dark",
                "default",
                "visual-iphone-inert-status-dark-default",
                "visual-metrics-iphone-inert-status-dark-default",
            ),
            ScreenshotSlot(
                "iphone-dark-ax",
                "UnpolarInertStatusView",
                "iphone",
                "dark",
                "accessibility-max",
                "visual-iphone-inert-status-dark-accessibility-max",
                "visual-metrics-iphone-inert-status-dark-accessibility-max",
            ),
            ScreenshotSlot(
                "ipad-light-default",
                "UnpolarInertStatusView",
                "ipad",
                "light",
                "default",
                "visual-ipad-inert-status-light-default",
                "visual-metrics-ipad-inert-status-light-default",
            ),
            ScreenshotSlot(
                "ipad-light-ax",
                "UnpolarInertStatusView",
                "ipad",
                "light",
                "accessibility-max",
                "visual-ipad-inert-status-light-accessibility-max",
                "visual-metrics-ipad-inert-status-light-accessibility-max",
            ),
            ScreenshotSlot(
                "ipad-dark-default",
                "UnpolarInertStatusView",
                "ipad",
                "dark",
                "default",
                "visual-ipad-inert-status-dark-default",
                "visual-metrics-ipad-inert-status-dark-default",
            ),
            ScreenshotSlot(
                "ipad-dark-ax",
                "UnpolarInertStatusView",
                "ipad",
                "dark",
                "accessibility-max",
                "visual-ipad-inert-status-dark-accessibility-max",
                "visual-metrics-ipad-inert-status-dark-accessibility-max",
            ),
            *popup_slots,
        )
    return (
        ScreenshotSlot(
            "mac-light-default",
            "UnpolarInertStatusView",
            "mac",
            "light",
            "default",
            "visual-mac-inert-status-light-default",
            "visual-metrics-mac-inert-status-light-default",
        ),
        ScreenshotSlot(
            "mac-dark-default",
            "UnpolarInertStatusView",
            "mac",
            "dark",
            "default",
            "visual-mac-inert-status-dark-default",
            "visual-metrics-mac-inert-status-dark-default",
        ),
        *popup_slots,
    )


SIM_DEST_RE = re.compile(
    r"\{\s*platform:iOS Simulator,(?:\s*arch:[^,]+,)?\s*id:([^,]+),\s*OS:(\d+)\.(\d+)(?:\.(\d+))?,\s*name:([^}]+?)\s*\}"
)


def _simctl_cmd() -> list[str]:
    system_xcrun = Path("/usr/bin/xcrun")
    return [str(system_xcrun) if system_xcrun.is_file() else "xcrun", "simctl"]


def _select_ios_simulator_pair(
    root: Path,
) -> tuple[tuple[str, str, str] | None, tuple[str, str, str] | None]:
    """Select latest iOS 26+ (udid, name, runtime) for iPhone and iPad from xcodebuild -showdestinations."""
    proc = _run_cmd(
        ["xcodebuild", "-project", str(root / "Unpolar.xcodeproj"), "-scheme", "UnpolarIOS", "-showdestinations"],
        cwd=root,
        timeout=60,
    )
    output = f"{proc.stdout}\n{proc.stderr}"
    iphones: list[tuple[tuple[int, int, int, int], str, str, str]] = []
    ipads: list[tuple[tuple[int, int, int, int], str, str, str]] = []
    for match in SIM_DEST_RE.finditer(output):
        udid = match.group(1).strip()
        major, minor = int(match.group(2)), int(match.group(3))
        patch = int(match.group(4)) if match.group(4) else 0
        name = match.group(5).strip()
        if major < 26 or "placeholder" in udid:
            continue
        os_label = f"iOS {major}.{minor}.{patch}" if patch else f"iOS {major}.{minor}"
        if name.startswith("iPhone"):
            pref = 2 if "iPhone Air" in name else (1 if "iPhone 17" in name else 0)
            iphones.append(((major, minor, patch, pref), udid, name, os_label))
        elif name.startswith("iPad"):
            pref = 2 if "iPad Air" in name else (1 if "iPad Pro" in name else 0)
            ipads.append(((major, minor, patch, pref), udid, name, os_label))
    iphones.sort(reverse=True)
    ipads.sort(reverse=True)
    iphone = (iphones[0][1], iphones[0][2], iphones[0][3]) if iphones else None
    ipad = (ipads[0][1], ipads[0][2], ipads[0][3]) if ipads else None
    return iphone, ipad


def _export_and_flatten_attachments(
    root: Path,
    xcresult: Path,
    dest_dir: Path,
    *,
    prefix_override: str | None = None,
    extra_roots: tuple[Path, ...] = (),
) -> tuple[dict[str, Path], str | None]:
    raw_dir = dest_dir / "_export_tmp"
    err = _export_xcresult_attachments(root, xcresult, raw_dir)
    if err is not None:
        return {}, err
    manifest_path = raw_dir / "manifest.json"
    if not manifest_path.is_file():
        return {}, "Missing manifest.json in exported xcresult attachments"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    exported: dict[str, Path] = {}
    used: set[str] = set()
    idx = 0
    for test_entry in manifest if isinstance(manifest, list) else []:
        if not isinstance(test_entry, dict):
            continue
        for att in test_entry.get("attachments", []):
            if not isinstance(att, dict):
                continue
            idx += 1
            suggested = str(att.get("suggestedHumanReadableName", ""))
            raw_name = Path(str(att.get("exportedFileName", ""))).name
            src_path = raw_dir / raw_name if raw_name else None
            if src_path is None or not src_path.is_file():
                continue
            canonical = _canonical_attachment_filename(suggested, src_path.suffix, idx, used)
            if canonical.endswith(".txt") and "visual-metrics-" in canonical:
                canonical = canonical[:-4] + ".json"
            if prefix_override and canonical.startswith("visual-ios-"):
                canonical = canonical.replace("visual-ios-", f"visual-{prefix_override}-", 1)
            elif prefix_override and canonical.startswith("visual-metrics-ios-"):
                canonical = canonical.replace("visual-metrics-ios-", f"visual-metrics-{prefix_override}-", 1)
            target = dest_dir / canonical
            shutil.copy2(src_path, target)
            if target.suffix == ".json":
                try:
                    parsed = json.loads(target.read_text(encoding="utf-8"))
                    sanitized = _sanitize_capture_manifest(parsed, extra_roots=extra_roots)
                    target.write_text(json.dumps(sanitized, indent=2) + "\n", encoding="utf-8")
                except json.JSONDecodeError:
                    pass
            exported[target.stem] = target
    shutil.rmtree(raw_dir, ignore_errors=True)
    return exported, None


def _run_ios_simulator_capture(
    root: Path,
    captures_dir: Path,
    *,
    extra_roots: tuple[Path, ...],
) -> tuple[dict[str, Path], list[dict[str, Any]], list[str]]:
    """Capture iPhone + iPad (simulated per ADR-0078) + extension popup in light & dark modes."""
    iphone_sim, ipad_sim = _select_ios_simulator_pair(root)
    if iphone_sim is None or ipad_sim is None:
        return (
            {},
            [],
            ["Missing iOS 26+ Simulator destinations for iPhone and/or iPad in xcodebuild -showdestinations."],
        )

    shared_dd = resolve_apple_build_root(root)
    build_root = shared_dd.parent / "visual-review-ios"
    build_root.mkdir(parents=True, exist_ok=True)
    proj = str(root / "Unpolar.xcodeproj")
    simctl = _simctl_cmd()
    files_by_stem: dict[str, Path] = {}
    route_records: list[dict[str, Any]] = []
    errors: list[str] = []

    sim_targets = (
        ("iphone", iphone_sim, True),
        ("ipad", ipad_sim, False),
    )
    for form_factor, (udid, sim_name, os_label), capture_popup in sim_targets:
        _run_cmd([*simctl, "boot", udid], cwd=root, timeout=60)
        _run_cmd([*simctl, "bootstatus", udid, "-b"], cwd=root, timeout=120)
        try:
            for appearance, test_name in (
                ("light", "UnpolarIOSUITests/UnpolarIOSVisualCaptureTests/testCaptureInertShellLight"),
                ("dark", "UnpolarIOSUITests/UnpolarIOSVisualCaptureTests/testCaptureInertShellDark"),
            ):
                _run_cmd([*simctl, "ui", udid, "appearance", appearance], cwd=root, timeout=20)
                xcresult = build_root / f"ios-{form_factor}-{appearance}.xcresult"
                if xcresult.exists():
                    shutil.rmtree(xcresult)
                cmd = [
                    "xcodebuild",
                    "-project",
                    proj,
                    "-scheme",
                    "UnpolarIOS",
                    "-configuration",
                    "Debug",
                    "-destination",
                    f"platform=iOS Simulator,id={udid}",
                    "-derivedDataPath",
                    str(shared_dd),
                    "-resultBundlePath",
                    str(xcresult),
                    f"-only-testing:{test_name}",
                    "test",
                ]
                proc = _run_cmd(cmd, cwd=root, timeout=420, detach_tty=True)
                if proc.returncode != 0:
                    errors.append(
                        sanitize_evidence_text(
                            f"iOS {form_factor} {appearance} capture failed (rc={proc.returncode}): {proc.stderr[-600:]}",
                            extra_roots=extra_roots,
                        )
                    )
                    continue
                exported, exp_err = _export_and_flatten_attachments(
                    root,
                    xcresult,
                    captures_dir,
                    prefix_override=form_factor,
                    extra_roots=extra_roots,
                )
                if exp_err:
                    errors.append(exp_err)
                files_by_stem.update(exported)

            if capture_popup:
                xcresult = build_root / "ios-popup.xcresult"
                if xcresult.exists():
                    shutil.rmtree(xcresult)
                cmd = [
                    "xcodebuild",
                    "-project",
                    proj,
                    "-scheme",
                    "UnpolarIOS",
                    "-configuration",
                    "Debug",
                    "-destination",
                    f"platform=iOS Simulator,id={udid}",
                    "-derivedDataPath",
                    str(shared_dd),
                    "-resultBundlePath",
                    str(xcresult),
                    "-only-testing:UnpolarIOSTests/UnpolarIOSPopupVisualTests/testCaptureExtensionPopupVisualMatrix",
                    "test",
                ]
                proc = _run_cmd(cmd, cwd=root, timeout=420, detach_tty=True)
                if proc.returncode != 0:
                    errors.append(
                        sanitize_evidence_text(
                            f"iOS extension popup visual capture failed (rc={proc.returncode}): {proc.stderr[-600:]}",
                            extra_roots=extra_roots,
                        )
                    )
                else:
                    exported, exp_err = _export_and_flatten_attachments(
                        root,
                        xcresult,
                        captures_dir,
                        extra_roots=extra_roots,
                    )
                    if exp_err:
                        errors.append(exp_err)
                    files_by_stem.update(exported)
        finally:
            _run_cmd([*simctl, "ui", udid, "appearance", "light"], cwd=root, timeout=20)

        route_records.append(
            {
                "route": f"simulator-{form_factor}",
                "capture_mode": "simulated",
                "device_type": sim_name,
                "runtime": os_label,
                "status": "pass" if not errors else "fail",
            }
        )

    return files_by_stem, route_records, errors


def _run_macos_capture(
    root: Path,
    captures_dir: Path,
    *,
    extra_roots: tuple[Path, ...],
) -> tuple[dict[str, Path], list[dict[str, Any]], list[str]]:
    """Capture macOS shell (light & dark) + Safari extension popup (light & dark, 16px & 32px)."""
    if sys.platform != "darwin":
        return {}, [], ["macOS visual capture route requires macOS with Xcode."]
    shared_dd = resolve_apple_build_root(root)
    build_root = shared_dd.parent / "visual-review-macos"
    build_root.mkdir(parents=True, exist_ok=True)
    xcresult = build_root / "macos-visual.xcresult"
    if xcresult.exists():
        shutil.rmtree(xcresult)
    cmd = [
        "xcodebuild",
        "-project",
        str(root / "Unpolar.xcodeproj"),
        "-scheme",
        "UnpolarMacOS",
        "-configuration",
        "Debug",
        "-destination",
        "platform=macOS,arch=arm64",
        "-derivedDataPath",
        str(shared_dd),
        "-resultBundlePath",
        str(xcresult),
        "-only-testing:UnpolarMacOSUITests/UnpolarMacOSVisualCaptureTests",
        "test",
    ]
    proc = _run_cmd(cmd, cwd=root, timeout=420, detach_tty=True)
    if proc.returncode != 0:
        err = sanitize_evidence_text(
            f"macOS visual capture failed (rc={proc.returncode}): {proc.stderr[-600:]}",
            extra_roots=extra_roots,
        )
        return {}, [{"route": "macos", "capture_mode": "native-macos", "status": "fail", "detail": err}], [err]
    exported, exp_err = _export_and_flatten_attachments(root, xcresult, captures_dir, extra_roots=extra_roots)
    if exp_err:
        return (
            exported,
            [{"route": "macos", "capture_mode": "native-macos", "status": "fail", "detail": exp_err}],
            [exp_err],
        )
    return exported, [{"route": "macos", "capture_mode": "native-macos", "status": "pass"}], []


def _render_visual_report_md(report: dict[str, Any]) -> str:
    lines = [
        f"# Visual Review Report: {report['app']}",
        "",
        f"- **Skill:** `{report['skill']}`",
        f"- **Overall status:** `{report['overall_status']}`",
        f"- **STYLE-01 `make visual-check`:** `{report['visual_check']['status']}`",
        f"- **Screenshots reviewed:** `{len(report['screenshots_reviewed'])}`",
        f"- **Findings:** `{len(report['findings'])}`",
    ]
    if report.get("platform_note"):
        lines.append(f"- **Platform note:** {report['platform_note']}")
    lines.append("")
    if report["visual_check"]["errors"]:
        lines.extend(["## `make visual-check` Failures (Review Stopped Early)", ""])
        lines.extend(f"- {err}" for err in report["visual_check"]["errors"])
        lines.append("")
    lines.extend(
        [
            "## Screenshots Reviewed",
            "",
            "| ID | Screen | Form Factor | Appearance | Text Size | Mode | Status | Screenshot | Squint Copy |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
    )
    for item in report["screenshots_reviewed"]:
        lines.append(
            f"| `{item['id']}` | `{item['screen']}` | `{item['form_factor']}` | `{item['appearance']}` | "
            f"`{item['text_size']}` | `{item['capture_mode']}` | `{item['status']}` | "
            f"`{item['screenshot_file']}` | `{item['squint_file']}` |"
        )
    lines.extend(["", "## Findings", ""])
    if not report["findings"]:
        lines.append("None.")
    else:
        lines.extend(
            [
                "| Screenshot | Region | Criterion | Concrete Change | Evidence |",
                "|---|---|---|---|---|",
            ]
        )
        for f in report["findings"]:
            lines.append(
                f"| `{f['screenshot']}` | {f['region']} | `{f['criterion']}` | {f['concrete_change']} | {f['evidence']} |"
            )
    return "\n".join(lines) + "\n"


def _write_reports(output_dir: Path, app: AppPlatform, report: dict[str, Any]) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / f"{app}-app-visual-report.json"
    md_path = output_dir / f"{app}-app-visual-report.md"
    json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(_render_visual_report_md(report), encoding="utf-8")


def run_visual_doctor(root: Path, app: AppPlatform) -> tuple[int, dict[str, Any]]:
    """Read-only doctor check for ios-app-visual or macos-app-visual readiness."""
    proj_ok = (root / "Unpolar.xcodeproj").is_dir()
    vc_report = run_visual_check(root, apps=(app,))
    info: dict[str, Any] = {
        "app": app,
        "xcodeproj_present": proj_ok,
        "visual_check_ok": vc_report.ok,
        "visual_check_errors": list(vc_report.errors),
        "platform": sys.platform,
    }
    if app == "ios" and sys.platform == "darwin":
        iphone_sim, ipad_sim = _select_ios_simulator_pair(root)
        _, ipad_label, ipad_err = _select_ipad_air_m3_device(root)
        info["iphone_simulator"] = f"{iphone_sim[1]} ({iphone_sim[2]})" if iphone_sim else None
        info["ipad_simulator"] = f"{ipad_sim[1]} ({ipad_sim[2]})" if ipad_sim else None
        info["physical_ipad_air_m3"] = ipad_label if ipad_label else "unavailable"
        if ipad_err:
            info["physical_ipad_note"] = "Fallback to iPad Air Simulator (ADR-0078) when offline."
    elif app == "macos" and sys.platform == "darwin":
        info["macos_automation_mode_ready"] = _macos_automation_mode_ready(root)
        info["platform_note"] = MACOS_TEXT_SIZE_NOTE
    return (0 if proj_ok and vc_report.ok else 1), info


def run_visual_review(
    root: Path,
    policy: VisualAuditPolicy,
    *,
    output_dir: Path,
    routes: tuple[VisualRoute, ...] = (),
    captures_dir: Path | None = None,
) -> tuple[int, dict[str, Any]]:
    """Run make visual-check first (B3), capture/review screenshots, and emit one per-app report."""
    app = policy.app
    extra_roots = (root, resolve_apple_build_root(root).parent)

    # Gate 1 (mandatory, B3): run STYLE-01 visual-check before reviewing any screenshot.
    vc_report = run_visual_check(root, apps=(app,))
    if not vc_report.ok:
        sanitized_errors = [sanitize_evidence_text(err, extra_roots=extra_roots) for err in vc_report.errors]
        report: dict[str, Any] = {
            "app": app,
            "skill": policy.skill_name,
            "overall_status": "fail",
            "visual_check": {"status": "fail", "errors": sanitized_errors},
            "routes": [],
            "screenshots_reviewed": [],
            "findings": [],
            "platform_note": MACOS_TEXT_SIZE_NOTE if app == "macos" else None,
            "summary": {
                "screenshots_total": 0,
                "screenshots_passed": 0,
                "screenshots_failed": 0,
                "findings_count": 0,
            },
        }
        _write_reports(output_dir, app, report)
        return 1, report

    # Collect runtime screenshots when live routes or pre-captured directory are requested.
    active_captures_dir = captures_dir or (output_dir / "captures")
    squint_dir = output_dir / "squint"
    files_by_stem: dict[str, Path] = {}
    route_records: list[dict[str, Any]] = []
    capture_errors: list[str] = []

    if captures_dir is not None and captures_dir.is_dir():
        for fpath in sorted(captures_dir.rglob("*")):
            if fpath.is_file() and fpath.suffix.lower() in (".png", ".json"):
                files_by_stem[fpath.stem] = fpath
        route_records.append({"route": "captures-dir", "capture_mode": "captured-png", "status": "pass"})
    elif routes:
        active_captures_dir.mkdir(parents=True, exist_ok=True)
        if app == "ios" and any(r in ("simulator", "device") for r in routes):
            files_by_stem, route_records, capture_errors = _run_ios_simulator_capture(
                root,
                active_captures_dir,
                extra_roots=extra_roots,
            )
        elif app == "macos" and "macos" in routes:
            files_by_stem, route_records, capture_errors = _run_macos_capture(
                root,
                active_captures_dir,
                extra_roots=extra_roots,
            )

    slots = expected_screenshot_slots(app)
    use_png_evaluation = bool(routes) or (captures_dir is not None)
    default_shell_slot = slots[0]
    ax_shell_slot = next(
        (s for s in slots if s.screen == "UnpolarInertStatusView" and s.text_size == "accessibility-max"),
        default_shell_slot,
    )
    default_popup_slot = next(s for s in slots if s.screen == "SafariExtensionPopup" and s.text_size == "default")
    ax_popup_slot = next(s for s in slots if s.screen == "SafariExtensionPopup" and s.text_size == "accessibility-max")

    findings: list[VisualFinding] = []
    findings.extend(
        audit_swift_sources(
            root,
            app,
            default_screenshot=f"{default_shell_slot.expected_png_stem}.png",
            ax_screenshot=f"{ax_shell_slot.expected_png_stem}.png",
        )
    )
    findings.extend(
        audit_extension_css_sources(
            root,
            default_popup_screenshot=f"{default_popup_slot.expected_png_stem}.png",
            ax_popup_screenshot=f"{ax_popup_slot.expected_png_stem}.png",
        )
    )

    screenshots_reviewed: list[dict[str, Any]] = []
    missing_slots: list[str] = []
    for slot in slots:
        png_path = files_by_stem.get(slot.expected_png_stem)
        metrics_path = files_by_stem.get(slot.expected_metrics_stem)
        metrics_payload: dict[str, Any] | None = None
        if metrics_path is not None and metrics_path.is_file():
            try:
                loaded_metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
                if isinstance(loaded_metrics, dict):
                    metrics_payload = loaded_metrics
            except json.JSONDecodeError:
                pass

        if png_path is not None and png_path.is_file():
            squint_path = squint_dir / f"squint-{slot.expected_png_stem}.png"
            try:
                rel_png = png_path.relative_to(output_dir).as_posix()
            except ValueError:
                rel_png = png_path.name
            rel_squint = squint_path.relative_to(output_dir).as_posix()
            sq_metrics, png_findings = evaluate_captured_screenshot(
                png_path,
                squint_path,
                rel_png,
                slot.screen,
                metrics_payload=metrics_payload,
            )
            findings.extend(png_findings)
            appearance_mismatch = sq_metrics.background_saturation_ratio < 0.35 and (
                (slot.appearance == "light" and sq_metrics.mean_luminance <= 0.50)
                or (slot.appearance == "dark" and sq_metrics.mean_luminance >= 0.50)
            )
            if appearance_mismatch:
                capture_errors.append(
                    f"Appearance mismatch on {slot.slot_id}: expected {slot.appearance} "
                    f"canvas but mean_luminance={sq_metrics.mean_luminance:.4f}"
                )
            slot_failed = appearance_mismatch or any(
                f.screenshot in (rel_png, f"{slot.expected_png_stem}.png") for f in findings
            )
            mode = (
                "simulated"
                if app == "ios" and slot.form_factor in ("iphone", "ipad")
                else ("native-webkit" if slot.form_factor == "extension-popup" else "native-macos")
            )
            screenshots_reviewed.append(
                {
                    "id": slot.slot_id,
                    "screen": slot.screen,
                    "form_factor": slot.form_factor,
                    "appearance": slot.appearance,
                    "text_size": slot.text_size,
                    "capture_mode": mode,
                    "screenshot_file": rel_png,
                    "squint_file": rel_squint,
                    "squint_metrics": sq_metrics.to_dict(),
                    "status": "fail" if slot_failed else "pass",
                }
            )
        elif use_png_evaluation:
            missing_slots.append(slot.slot_id)
            screenshots_reviewed.append(
                {
                    "id": slot.slot_id,
                    "screen": slot.screen,
                    "form_factor": slot.form_factor,
                    "appearance": slot.appearance,
                    "text_size": slot.text_size,
                    "capture_mode": "missing",
                    "screenshot_file": f"{slot.expected_png_stem}.png",
                    "squint_file": "missing",
                    "squint_metrics": None,
                    "status": "fail",
                }
            )
        else:
            slot_png_name = f"{slot.expected_png_stem}.png"
            slot_failed = any(f.screenshot == slot_png_name for f in findings)
            screenshots_reviewed.append(
                {
                    "id": slot.slot_id,
                    "screen": slot.screen,
                    "form_factor": slot.form_factor,
                    "appearance": slot.appearance,
                    "text_size": slot.text_size,
                    "capture_mode": "static-source-audit",
                    "screenshot_file": slot_png_name,
                    "squint_file": f"squint-{slot_png_name} (requires runtime capture)",
                    "squint_metrics": None,
                    "status": "fail" if slot_failed else "pass",
                }
            )

    if missing_slots:
        capture_errors.append(f"Missing required screenshot capture(s) for {app}: {', '.join(missing_slots)}")

    # Enforce closed P12 criterion invariant (A2): zero UX/behavior criteria may appear.
    for finding in findings:
        if finding.criterion.value not in VALID_VISUAL_CRITERIA:
            raise ValueError(f"Invalid P12 visual criterion: {finding.criterion.value}")

    finding_dicts = [
        {k: sanitize_evidence_text(v, extra_roots=extra_roots) for k, v in f.to_dict().items()} for f in findings
    ]
    overall_ok = (not finding_dicts) and (not capture_errors)
    passed_count = sum(1 for s in screenshots_reviewed if s["status"] == "pass")
    failed_count = len(screenshots_reviewed) - passed_count
    report = {
        "app": app,
        "skill": policy.skill_name,
        "overall_status": "pass" if overall_ok else "fail",
        "visual_check": {"status": "pass", "errors": []},
        "routes": route_records,
        "capture_errors": [sanitize_evidence_text(e, extra_roots=extra_roots) for e in capture_errors],
        "screenshots_reviewed": screenshots_reviewed,
        "findings": finding_dicts,
        "platform_note": MACOS_TEXT_SIZE_NOTE if app == "macos" else None,
        "summary": {
            "screenshots_total": len(screenshots_reviewed),
            "screenshots_passed": passed_count,
            "screenshots_failed": failed_count,
            "findings_count": len(finding_dicts),
        },
    }
    _write_reports(output_dir, app, report)
    return (0 if overall_ok else 1), report
