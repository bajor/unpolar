"""Explicit-destination Apple build/test (APL-01) and observable smoke (SMK-01) runners (Task 022)."""

from __future__ import annotations

import argparse
import functools
import hashlib
import json
import os
import re
import shutil
import sys
from dataclasses import asdict, dataclass
from enum import Enum
from pathlib import Path
from typing import Any

import yaml

from .apple_audit_policy import DEVICE_ONLY_IOS_TESTS, DEVICE_ONLY_MACOS_TESTS
from .apple_verify import (
    IOS_SIMULATOR_TEST_TIMEOUT_SECS,
    PROJECT_SPEC_REL,
    XCODEPROJ_REL,
    _format_command_failure_excerpt,
    _macos_automation_mode_ready,
    _run,
    _run_direct_macos_launch_smoke,
    _select_ios_simulator_udid,
    check_xcodeproj_drift,
    resolve_apple_build_root,
)
from .bundled_models import BUNDLED_MODELS_LOCK_REL, fetch_bundled_models
from .device_lab import DEVICE_LAB_ENABLED
from .git_ops import run_git
from .web_extension import build_and_check_web_extension

XCRESULT_ROOT_REL = Path("build/xcresult")
MACOS_EXPLICIT_DESTINATION = "platform=macOS,arch=arm64"
IOS_SMOKE_SELECTORS: tuple[str, ...] = (
    "UnpolarIOSTests/UnpolarIOSSmokeBridgeTests",
    "UnpolarIOSUITests/UnpolarIOSSmokeTests",
)
MACOS_SMOKE_UNIT_SELECTORS: tuple[str, ...] = ("UnpolarMacOSTests/UnpolarMacOSSmokeBridgeTests",)
MACOS_SMOKE_UI_SELECTORS: tuple[str, ...] = ("UnpolarMacOSUITests/UnpolarMacOSSmokeTests",)
TCC_CANARY_MARKERS: tuple[str, ...] = (
    "not allowed assistive access",
    "kaxerrorapidisabled",
    "ui testing failure - failed to authorize",
    "automation mode is not enabled",
    "requires user authentication",
    "unable to find a graphical session",
    "cannot run ui tests without an active aqua session",
)
ASSERTION_FAILURE_MARKERS: tuple[str, ...] = (
    "xctest assertion failed",
    "xctassert",
    "expectation failed",
    "issue recorded",
)
COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
WARNING_AS_ERROR_SETTINGS: tuple[str, ...] = (
    "SWIFT_TREAT_WARNINGS_AS_ERRORS",
    "GCC_TREAT_WARNINGS_AS_ERRORS",
)
XCODEBUILD_WERROR_FLAGS: tuple[str, ...] = (
    "SWIFT_TREAT_WARNINGS_AS_ERRORS=YES",
    "SWIFT_SUPPRESS_WARNINGS=NO",
    "GCC_TREAT_WARNINGS_AS_ERRORS=YES",
)


class AppleJobTarget(Enum):
    """Supported destination groups for apple-test and apple-smoke."""

    ALL = "all"
    IOS_SIMULATOR = "ios-simulator"
    MACOS = "macos"


@dataclass(frozen=True)
class DestinationRunRecord:
    """Structured per-destination run record preserving commit, exit status, raw log, and xcresult ID."""

    gate: str
    target: str
    scheme: str
    destination: str
    destination_label: str
    ipad_destination_covered: bool
    commit: str
    dirty: bool
    exit_code: int
    status: str
    xcresult_path: str | None
    xcresult_id: str | None
    raw_log_path: str
    executed_tests: int
    passed_tests: int
    failed_tests: int
    skipped_tests: int
    canary_mode: str | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize record into deterministic JSON mapping."""
        return {"schema_version": 1, **asdict(self)}


@dataclass(frozen=True)
class AppleJobResult:
    """Aggregate result of an apple-test or apple-smoke invocation."""

    gate: str
    commit: str
    records: tuple[DestinationRunRecord, ...]
    errors: tuple[str, ...]
    summary: str


def _resolve_commit_and_dirty(
    root: Path, explicit_commit: str | None, *, gate: str
) -> tuple[str | None, bool, str | None]:
    head_proc = run_git(root, ["rev-parse", "HEAD"], check=False)
    if head_proc.returncode != 0:
        return None, True, f"{gate}: failed to resolve exact HEAD commit SHA"
    head_sha = head_proc.stdout.decode("utf-8", errors="replace").strip()
    if not COMMIT_SHA_RE.match(head_sha):
        return None, True, f"{gate}: unexpected HEAD commit SHA '{head_sha}'"

    if explicit_commit is not None and explicit_commit.strip():
        candidate = explicit_commit.strip()
        if not COMMIT_SHA_RE.match(candidate):
            return None, True, f"{gate}: invalid commit SHA '{candidate}' (expected 40 lowercase hex chars)"
        if candidate != head_sha:
            return None, True, f"{gate}: --commit '{candidate}' does not match HEAD '{head_sha}'"

    status_proc = run_git(root, ["status", "--porcelain"], check=False)
    dirty = bool(status_proc.stdout.decode("utf-8", errors="replace").strip()) if status_proc.returncode == 0 else True
    is_ci = os.environ.get("CI", "").lower() == "true"
    if dirty and (is_ci or (explicit_commit is not None and explicit_commit.strip())):
        return head_sha, True, f"{gate}: refusing to stamp commit '{head_sha}' on a dirty working tree"
    return head_sha, dirty, None


def _check_werror_scope(scope_label: str, scope_map: Any) -> list[str]:
    if not isinstance(scope_map, dict):
        return []
    errors: list[str] = []
    for raw_key, val in scope_map.items():
        base_key = str(raw_key).split("[", 1)[0].strip()
        if base_key in WARNING_AS_ERROR_SETTINGS and val not in (True, "YES"):
            errors.append(f"APL-01: {scope_label} disabled {raw_key}={val!r}")
    return errors


def validate_warnings_as_errors_config(root: Path) -> list[str]:
    """Verify warnings-as-errors flags stay enabled across all scopes in the Xcode project spec."""
    spec_path = root / PROJECT_SPEC_REL
    if not spec_path.is_file():
        return [f"APL-01: missing {PROJECT_SPEC_REL.as_posix()}"]
    try:
        doc = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        return [f"APL-01: failed to parse {PROJECT_SPEC_REL.as_posix()} ({exc})"]
    if not isinstance(doc, dict):
        return [f"APL-01: {PROJECT_SPEC_REL.as_posix()} must be a YAML mapping"]

    top_settings = doc.get("settings", {})
    base = top_settings.get("base", {}) if isinstance(top_settings, dict) else {}
    errors: list[str] = []
    for key in WARNING_AS_ERROR_SETTINGS:
        val = base.get(key) if isinstance(base, dict) else None
        if val not in (True, "YES"):
            errors.append(f"APL-01: {PROJECT_SPEC_REL.as_posix()} must enable {key}=YES (got {val!r})")
    errors.extend(_check_werror_scope("settings.base", base))
    top_configs = top_settings.get("configs") if isinstance(top_settings, dict) else None
    if isinstance(top_configs, dict):
        for cfg_name, cfg_map in top_configs.items():
            errors.extend(_check_werror_scope(f"settings.configs.{cfg_name}", cfg_map))

    targets = doc.get("targets", {})
    if isinstance(targets, dict):
        for target_name, t_cfg in targets.items():
            t_settings = t_cfg.get("settings", {}) if isinstance(t_cfg, dict) else {}
            if not isinstance(t_settings, dict):
                continue
            errors.extend(_check_werror_scope(f"target '{target_name}' (base)", t_settings.get("base")))
            t_configs = t_settings.get("configs")
            if isinstance(t_configs, dict):
                for cfg_name, cfg_map in t_configs.items():
                    errors.extend(_check_werror_scope(f"target '{target_name}' ({cfg_name})", cfg_map))
    return errors


def validate_selectors(raw_selectors: list[str] | None, *, gate: str) -> tuple[tuple[str, ...] | None, str | None]:
    """Reject explicitly empty or whitespace-only test selectors (B3)."""
    if raw_selectors is None:
        return None, None
    if not raw_selectors:
        return None, f"{gate}: empty test selector list is forbidden (B3)"
    cleaned: list[str] = []
    for item in raw_selectors:
        val = item.strip()
        if not val:
            return None, f"{gate}: empty test selector is forbidden (B3)"
        cleaned.append(val)
    return tuple(cleaned), None


def validate_explicit_destination(
    raw_destination: str | None, *, gate: str, target: str
) -> tuple[str | None, str | None]:
    """Validate an explicit destination string override, rejecting empty or placeholder values (B3)."""
    if raw_destination is None:
        return None, None
    dest = raw_destination.strip()
    if not dest:
        return None, f"{gate}: empty destination for '{target}' is forbidden (B3)"
    lower = dest.lower()
    if "placeholder" in lower or "generic/" in lower:
        return None, f"{gate}: destination '{dest}' for '{target}' is not an explicit runnable destination (B3)"
    if target == "macos" and "platform=macos" not in lower:
        return None, f"{gate}: destination '{dest}' for 'macos' must specify 'platform=macOS' (B3)"
    if target == "ios-simulator" and "platform=ios simulator" not in lower:
        return None, f"{gate}: destination '{dest}' for 'ios-simulator' must specify 'platform=iOS Simulator' (B3)"
    return dest, None


def inspect_xcresult(
    root: Path,
    bundle_path: Path,
    *,
    commit: str,
    target: str,
) -> tuple[str | None, dict[str, int], str | None]:
    """Inspect an .xcresult bundle via xcresulttool and compute its exact-commit identity."""
    if not bundle_path.exists():
        return None, {"total": 0, "passed": 0, "failed": 0, "skipped": 0}, f"missing .xcresult bundle at {bundle_path}"

    meta_proc = _run(["xcrun", "xcresulttool", "metadata", "get", "--path", str(bundle_path)], cwd=root, timeout=30)
    summary_proc = _run(
        ["xcrun", "xcresulttool", "get", "test-results", "summary", "--path", str(bundle_path), "--compact"],
        cwd=root,
        timeout=30,
    )
    info_plist = bundle_path / "Info.plist"
    plist_bytes = info_plist.read_bytes() if info_plist.is_file() else b""
    meta_bytes = (
        meta_proc.stdout.encode("utf-8", errors="replace")
        if meta_proc.returncode == 0
        else summary_proc.stdout.encode("utf-8", errors="replace")
    )
    digest = hashlib.sha256(
        commit.encode("utf-8") + b":" + target.encode("utf-8") + b":" + plist_bytes + meta_bytes
    ).hexdigest()[:16]
    xcresult_id = f"{target}:{commit}:{digest}"

    counts = {"total": 0, "passed": 0, "failed": 0, "skipped": 0}
    if not plist_bytes and meta_proc.returncode != 0:
        return (
            xcresult_id,
            counts,
            f"xcresulttool metadata and Info.plist unavailable ({meta_proc.stderr.strip() or 'missing metadata'})",
        )
    if summary_proc.returncode != 0 or not summary_proc.stdout.strip():
        return (
            xcresult_id,
            counts,
            f"xcresulttool summary unavailable ({summary_proc.stderr.strip() or 'no test-results'})",
        )
    try:
        payload = json.loads(summary_proc.stdout)
    except json.JSONDecodeError as exc:
        return xcresult_id, counts, f"failed to parse xcresulttool summary JSON ({exc})"

    counts["total"] = int(payload.get("totalTestCount", 0) or 0)
    counts["passed"] = int(payload.get("passedTests", 0) or 0)
    counts["failed"] = int(payload.get("failedTests", 0) or 0)
    counts["skipped"] = int(payload.get("skippedTests", 0) or 0)
    return xcresult_id, counts, None


def is_hosted_macos_tcc_canary_failure(combined_log: str) -> bool:
    """Return True only when macOS XCUITest failed due to missing Aqua/TCC Accessibility, never on test assertions."""
    lower = combined_log.lower()
    if any(marker in lower for marker in ASSERTION_FAILURE_MARKERS):
        return False
    return any(marker in lower for marker in TCC_CANARY_MARKERS)


def _prepare_output_dir(out_dir: Path, bundle_name: str) -> tuple[Path, Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    bundle_path = out_dir / bundle_name
    if bundle_path.exists():
        shutil.rmtree(bundle_path)
    raw_log_path = out_dir / f"{bundle_path.stem}.raw.log"
    record_path = out_dir / f"{bundle_path.stem}.result.json"
    return bundle_path, raw_log_path, record_path


def _rel_or_str(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def _execute_xcodebuild_test(
    root: Path,
    *,
    gate: str,
    target: str,
    scheme: str,
    destination: str,
    destination_label: str,
    ipad_covered: bool,
    commit: str,
    dirty: bool,
    derived_data: Path,
    out_dir: Path,
    bundle_stem: str,
    only_testing: tuple[str, ...],
    skip_testing: tuple[str, ...],
    timeout: int,
    canary_mode: str | None = None,
) -> DestinationRunRecord:
    bundle_path, raw_log_path, record_path = _prepare_output_dir(out_dir, f"{bundle_stem}.xcresult")
    staging_dir = derived_data / "xcresult-staging" / target
    staging_dir.mkdir(parents=True, exist_ok=True)
    staging_bundle = staging_dir / f"{bundle_stem}.xcresult"
    if staging_bundle.exists():
        shutil.rmtree(staging_bundle)
    cmd = [
        "xcodebuild",
        "-project",
        str(root / XCODEPROJ_REL),
        "-scheme",
        scheme,
        "-configuration",
        "Debug",
        "-destination",
        destination,
        "-derivedDataPath",
        str(derived_data),
        "-resultBundlePath",
        str(staging_bundle),
        *XCODEBUILD_WERROR_FLAGS,
        *(f"-only-testing:{sel}" for sel in only_testing),
        *(f"-skip-testing:{sel}" for sel in skip_testing),
        "test",
    ]
    proc = _run(cmd, cwd=root, timeout=timeout)
    if staging_bundle.exists():
        shutil.copytree(staging_bundle, bundle_path)
        shutil.rmtree(staging_bundle, ignore_errors=True)
    combined = f"$ {' '.join(cmd)}\n\n{proc.stdout}\n{proc.stderr}"
    raw_log_path.write_text(combined, encoding="utf-8")

    xcresult_id, counts, inspect_err = inspect_xcresult(root, bundle_path, commit=commit, target=target)
    err_msg: str | None = None
    status = "pass"
    if proc.returncode != 0:
        status = "fail"
        excerpt = _format_command_failure_excerpt(combined)
        err_msg = (
            f"{gate} ({target}, destination={destination_label}, commit={commit}, "
            f"xcresult_id={xcresult_id or 'none'}): xcodebuild exited {proc.returncode}:\n{excerpt}"
        )
    elif inspect_err is not None:
        status = "fail"
        err_msg = f"{gate} ({target}, commit={commit}, xcresult_id={xcresult_id or 'none'}): {inspect_err}"
    elif counts["total"] <= 0:
        status = "fail"
        err_msg = (
            f"{gate} ({target}, destination={destination_label}, commit={commit}, "
            f"xcresult_id={xcresult_id or 'none'}): test selector executed 0 tests (B3)"
        )
    elif counts["failed"] > 0:
        status = "fail"
        err_msg = (
            f"{gate} ({target}, destination={destination_label}, commit={commit}, "
            f"xcresult_id={xcresult_id or 'none'}): {counts['failed']} failing test(s)"
        )
    elif counts["passed"] <= 0:
        status = "fail"
        err_msg = (
            f"{gate} ({target}, destination={destination_label}, commit={commit}, "
            f"xcresult_id={xcresult_id or 'none'}): 0 passing tests ({counts['skipped']} skipped)"
        )

    resolved_canary_mode = (
        ("macos-xcuitest-canary-pass" if status == "pass" else "macos-xcuitest-canary-fail")
        if canary_mode == "macos-xcuitest-canary"
        else canary_mode
    )
    record = DestinationRunRecord(
        gate=gate,
        target=target,
        scheme=scheme,
        destination=destination,
        destination_label=destination_label,
        ipad_destination_covered=ipad_covered,
        commit=commit,
        dirty=dirty,
        exit_code=proc.returncode,
        status=status,
        xcresult_path=_rel_or_str(root, bundle_path) if bundle_path.exists() else None,
        xcresult_id=xcresult_id,
        raw_log_path=_rel_or_str(root, raw_log_path),
        executed_tests=counts["total"],
        passed_tests=counts["passed"],
        failed_tests=counts["failed"],
        skipped_tests=counts["skipped"],
        canary_mode=resolved_canary_mode,
        error=err_msg,
    )
    record_path.write_text(json.dumps(record.to_dict(), indent=2) + "\n", encoding="utf-8")
    return record


def _resolve_ios_destination(
    root: Path,
    override: str | None,
    *,
    gate: str,
) -> tuple[str | None, str, bool, str | None]:
    explicit, dest_err = validate_explicit_destination(override, gate=gate, target="ios-simulator")
    if dest_err is not None:
        return None, "", False, dest_err
    if explicit is not None:
        lower = explicit.lower()
        if "name=" in lower and "ipad" not in lower:
            return (
                None,
                explicit,
                False,
                f"{gate}: explicit destination '{explicit}' does not cover floor-mobile iPad class (A1)",
            )
        return explicit, explicit, "ipad" in lower, None
    udid, label, sim_err = _select_ios_simulator_udid(root, prefer_ipad=True)
    if sim_err or udid is None:
        return None, "", False, f"{gate}: {sim_err or 'no eligible iOS 26+ simulator destination found (B3)'}"
    if "ipad" not in label.lower():
        return None, label, False, f"{gate}: selected simulator '{label}' does not cover floor-mobile iPad class (A1)"
    return f"platform=iOS Simulator,id={udid}", label, True, None


def _preflight_apple_job(
    root: Path,
    *,
    gate: str,
    commit_override: str | None,
    selectors: list[str] | None,
) -> tuple[str | None, bool, tuple[str, ...] | None, list[str]]:
    if sys.platform != "darwin":
        return None, True, None, [f"{gate}: requires macOS (darwin) with full Xcode"]
    commit, dirty, commit_err = _resolve_commit_and_dirty(root, commit_override, gate=gate)
    if commit_err or commit is None:
        return None, dirty, None, [commit_err or f"{gate}: failed to resolve commit SHA"]
    parsed_selectors, sel_err = validate_selectors(selectors, gate=gate)
    if sel_err is not None:
        return commit, dirty, None, [sel_err]
    errors = [
        *check_xcodeproj_drift(root, require_tool=True, allow_download=True),
        *validate_warnings_as_errors_config(root),
    ]
    if errors:
        return commit, dirty, parsed_selectors, errors
    if (root / "platform/web-extension/manifest.base.json").is_file():
        web_res = build_and_check_web_extension(root)
        if not web_res.ok:
            return commit, dirty, parsed_selectors, list(web_res.errors)
    if (root / BUNDLED_MODELS_LOCK_REL).is_file():
        _, fetch_errs = fetch_bundled_models(root)
        if fetch_errs:
            return commit, dirty, parsed_selectors, fetch_errs
    return commit, dirty, parsed_selectors, []


def _run_macos_with_canary(
    root: Path,
    *,
    gate: str,
    mac_dest: str,
    commit: str,
    dirty: bool,
    derived_data: Path,
    res_root: Path,
    base_stem: str,
    full_only_testing: tuple[str, ...],
    full_skip_testing: tuple[str, ...],
    unit_fallback_only_testing: tuple[str, ...],
    explicit_selectors: tuple[str, ...] | None,
    run_direct_launch_on_fallback: bool,
    device_lab_enabled: bool,
) -> tuple[list[DestinationRunRecord], list[str]]:
    """Run macOS suite with Aqua/TCC Accessibility canary, preserving canary + fallback bundles without overwriting."""
    run_mac = functools.partial(
        _execute_xcodebuild_test,
        root,
        gate=gate,
        target="macos",
        scheme="UnpolarMacOS",
        destination=mac_dest,
        destination_label=mac_dest,
        ipad_covered=False,
        commit=commit,
        dirty=dirty,
        derived_data=derived_data,
        out_dir=res_root / "macos",
        timeout=360,
    )
    if explicit_selectors is not None:
        rec = run_mac(bundle_stem=base_stem, only_testing=explicit_selectors, skip_testing=())
        return [rec], ([rec.error] if rec.error is not None else [])

    records: list[DestinationRunRecord] = []
    if _macos_automation_mode_ready(root):
        canary_rec = run_mac(
            bundle_stem=base_stem,
            only_testing=full_only_testing,
            skip_testing=full_skip_testing,
            canary_mode="macos-xcuitest-canary",
        )
        records.append(canary_rec)
        if canary_rec.status == "pass":
            return records, []
        raw_text = (root / canary_rec.raw_log_path).read_text(encoding="utf-8", errors="replace")
        is_ci = os.environ.get("CI", "").lower() == "true"
        if not (is_ci and is_hosted_macos_tcc_canary_failure(raw_text)):
            return records, ([canary_rec.error] if canary_rec.error is not None else [])

    # Preserve canary artifacts intact and run Swift unit/bridge fallback into a separate -fallback stem.
    # ponytail: Task 017b wires real device-lab floor-mac XCUITest dispatch returning an exact-commit .xcresult;
    # until that dispatch exists, never report PASS without executed macOS XCUITest evidence.
    fallback_mode = "blocked_device_lab_floor_mac_unwired" if device_lab_enabled else "blocked_missing_macos_gui_or_tcc"
    unit_rec = run_mac(
        bundle_stem=f"{base_stem}-fallback",
        only_testing=unit_fallback_only_testing,
        skip_testing=(),
        canary_mode=fallback_mode,
    )
    records.append(unit_rec)
    if unit_rec.error is not None:
        return records, [unit_rec.error]

    if run_direct_launch_on_fallback:
        launch_errs = _run_direct_macos_launch_smoke(derived_data / "Build" / "Products" / "Debug" / "Unpolar.app")
        if launch_errs:
            return records, launch_errs

    reason = (
        "device-lab floor-mac XCUITest dispatch is not wired yet (Swift unit/bridge fallback passed, "
        "but no floor-mac XCUITest .xcresult was produced)"
        if device_lab_enabled
        else "missing macOS Aqua GUI / TCC Accessibility prerequisite for XCUITest "
        "(Swift unit/bridge fallback passed, but device-lab floor-mac is not enabled until task 017b)"
    )
    blocked_err = f"{gate} (macos, commit={commit}, xcresult_id={unit_rec.xcresult_id}): blocked — {reason}"
    blocked_rec = DestinationRunRecord(
        **{**asdict(unit_rec), "status": "blocked", "error": blocked_err},
    )
    (res_root / "macos" / f"{base_stem}-fallback.result.json").write_text(
        json.dumps(blocked_rec.to_dict(), indent=2) + "\n",
        encoding="utf-8",
    )
    records[-1] = blocked_rec
    return records, [blocked_err]


def run_apple_test(
    root: Path,
    *,
    target: AppleJobTarget = AppleJobTarget.ALL,
    commit: str | None = None,
    selectors: list[str] | None = None,
    ios_destination: str | None = None,
    macos_destination: str | None = None,
    xcresult_root: Path | None = None,
    derived_data: Path | None = None,
    device_lab_enabled: bool = DEVICE_LAB_ENABLED,
) -> AppleJobResult:
    """Run APL-01 explicit-destination iOS simulator and macOS build/test jobs."""
    resolved_commit, dirty, only_sel, pre_errs = _preflight_apple_job(
        root,
        gate="APL-01",
        commit_override=commit,
        selectors=selectors,
    )
    if pre_errs or resolved_commit is None:
        return AppleJobResult("APL-01", resolved_commit or "", (), tuple(pre_errs), "")

    dd = derived_data or resolve_apple_build_root(root)
    res_root = xcresult_root or (root / XCRESULT_ROOT_REL)
    short_sha = resolved_commit[:12]

    records: list[DestinationRunRecord] = []
    errors: list[str] = []

    if target in (AppleJobTarget.ALL, AppleJobTarget.MACOS):
        mac_dest, mac_dest_err = validate_explicit_destination(
            MACOS_EXPLICIT_DESTINATION if macos_destination is None else macos_destination,
            gate="APL-01",
            target="macos",
        )
        if mac_dest_err or mac_dest is None:
            errors.append(mac_dest_err or "APL-01: missing macOS destination")
        else:
            mac_recs, mac_errs = _run_macos_with_canary(
                root,
                gate="APL-01",
                mac_dest=mac_dest,
                commit=resolved_commit,
                dirty=dirty,
                derived_data=dd,
                res_root=res_root,
                base_stem=f"UnpolarMacOS-{short_sha}",
                full_only_testing=(),
                full_skip_testing=tuple(f"UnpolarMacOSUITests/{t}" for t in DEVICE_ONLY_MACOS_TESTS),
                unit_fallback_only_testing=("UnpolarMacOSTests",),
                explicit_selectors=only_sel,
                run_direct_launch_on_fallback=False,
                device_lab_enabled=device_lab_enabled,
            )
            records.extend(mac_recs)
            errors.extend(mac_errs)

    if target in (AppleJobTarget.ALL, AppleJobTarget.IOS_SIMULATOR):
        ios_dest, ios_label, ipad_ok, ios_err = _resolve_ios_destination(root, ios_destination, gate="APL-01")
        if ios_err or ios_dest is None:
            errors.append(ios_err or "APL-01: missing iOS simulator destination")
        else:
            ios_only = only_sel or ()
            ios_skip = () if only_sel is not None else tuple(f"UnpolarIOSUITests/{t}" for t in DEVICE_ONLY_IOS_TESTS)
            rec = _execute_xcodebuild_test(
                root,
                gate="APL-01",
                target="ios-simulator",
                scheme="UnpolarIOS",
                destination=ios_dest,
                destination_label=ios_label,
                ipad_covered=ipad_ok,
                commit=resolved_commit,
                dirty=dirty,
                derived_data=dd,
                out_dir=res_root / "ios-simulator",
                bundle_stem=f"UnpolarIOS-{short_sha}",
                only_testing=ios_only,
                skip_testing=ios_skip,
                timeout=IOS_SIMULATOR_TEST_TIMEOUT_SECS,
            )
            records.append(rec)
            if rec.error is not None:
                errors.append(rec.error)

    summary = ""
    if not errors:
        parts = [
            f"{r.target}[{r.destination_label}, tests={r.executed_tests}, xcresult_id={r.xcresult_id}]" for r in records
        ]
        summary = f"APL-01: OK (commit={resolved_commit}, {', '.join(parts)})"
    return AppleJobResult("APL-01", resolved_commit, tuple(records), tuple(errors), summary)


def run_apple_smoke(
    root: Path,
    *,
    target: AppleJobTarget = AppleJobTarget.ALL,
    commit: str | None = None,
    selectors: list[str] | None = None,
    ios_destination: str | None = None,
    macos_destination: str | None = None,
    xcresult_root: Path | None = None,
    derived_data: Path | None = None,
    device_lab_enabled: bool = DEVICE_LAB_ENABLED,
) -> AppleJobResult:
    """Run SMK-01 observable smoke journey (inert launch, absent consent, typed CON-01 bridge, zero collection)."""
    resolved_commit, dirty, only_sel, pre_errs = _preflight_apple_job(
        root,
        gate="SMK-01",
        commit_override=commit,
        selectors=selectors,
    )
    if pre_errs or resolved_commit is None:
        return AppleJobResult("SMK-01", resolved_commit or "", (), tuple(pre_errs), "")

    dd = derived_data or resolve_apple_build_root(root)
    res_root = xcresult_root or (root / XCRESULT_ROOT_REL)
    short_sha = resolved_commit[:12]

    records: list[DestinationRunRecord] = []
    errors: list[str] = []

    if target in (AppleJobTarget.ALL, AppleJobTarget.IOS_SIMULATOR):
        ios_dest, ios_label, ipad_ok, ios_err = _resolve_ios_destination(root, ios_destination, gate="SMK-01")
        if ios_err or ios_dest is None:
            errors.append(ios_err or "SMK-01: missing iOS simulator destination")
        else:
            rec = _execute_xcodebuild_test(
                root,
                gate="SMK-01",
                target="ios-simulator",
                scheme="UnpolarIOS",
                destination=ios_dest,
                destination_label=ios_label,
                ipad_covered=ipad_ok,
                commit=resolved_commit,
                dirty=dirty,
                derived_data=dd,
                out_dir=res_root / "ios-simulator",
                bundle_stem=f"smoke-UnpolarIOS-{short_sha}",
                only_testing=only_sel if only_sel is not None else IOS_SMOKE_SELECTORS,
                skip_testing=(),
                timeout=IOS_SIMULATOR_TEST_TIMEOUT_SECS,
            )
            records.append(rec)
            if rec.error is not None:
                errors.append(rec.error)

    if target in (AppleJobTarget.ALL, AppleJobTarget.MACOS):
        mac_dest, mac_dest_err = validate_explicit_destination(
            MACOS_EXPLICIT_DESTINATION if macos_destination is None else macos_destination,
            gate="SMK-01",
            target="macos",
        )
        if mac_dest_err or mac_dest is None:
            errors.append(mac_dest_err or "SMK-01: missing macOS destination")
        else:
            mac_recs, mac_errs = _run_macos_with_canary(
                root,
                gate="SMK-01",
                mac_dest=mac_dest,
                commit=resolved_commit,
                dirty=dirty,
                derived_data=dd,
                res_root=res_root,
                base_stem=f"smoke-UnpolarMacOS-{short_sha}",
                full_only_testing=(*MACOS_SMOKE_UNIT_SELECTORS, *MACOS_SMOKE_UI_SELECTORS),
                full_skip_testing=(),
                unit_fallback_only_testing=MACOS_SMOKE_UNIT_SELECTORS,
                explicit_selectors=only_sel,
                run_direct_launch_on_fallback=True,
                device_lab_enabled=device_lab_enabled,
            )
            records.extend(mac_recs)
            errors.extend(mac_errs)

    summary = ""
    if not errors:
        parts = [
            f"{r.target}[{r.destination_label}, tests={r.executed_tests}, xcresult_id={r.xcresult_id}"
            + (f", canary={r.canary_mode}" if r.canary_mode else "")
            + "]"
            for r in records
        ]
        summary = f"SMK-01: OK (commit={resolved_commit}, {', '.join(parts)})"
    return AppleJobResult("SMK-01", resolved_commit, tuple(records), tuple(errors), summary)


def configure_apple_job_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI flags shared by `tools/repo apple-test` and `tools/repo apple-smoke`."""
    parser.add_argument(
        "--target",
        choices=[t.value for t in AppleJobTarget],
        default=AppleJobTarget.ALL.value,
        help="Destination group: all, ios-simulator, or macos",
    )
    parser.add_argument("--commit", default=None, help="Exact 40-char commit SHA to stamp on xcresult identity")
    parser.add_argument(
        "--selector",
        action="append",
        default=None,
        help="Explicit -only-testing selector (repeatable; empty string fails closed)",
    )
    parser.add_argument("--ios-destination", default=None, help="Override explicit iOS simulator destination")
    parser.add_argument("--macos-destination", default=None, help="Override explicit macOS destination")
    parser.add_argument("--xcresult-root", type=Path, default=None, help="Override build/xcresult output root")
    parser.add_argument("--derived-data", type=Path, default=None, help="Override DerivedData path")
    parser.add_argument("--json", action="store_true", help="Print structured JSON summary")


def _emit_apple_job_result(res: AppleJobResult, *, as_json: bool) -> int:
    if as_json:
        print(
            json.dumps(
                {
                    "gate": res.gate,
                    "ok": not res.errors,
                    "commit": res.commit,
                    "summary": res.summary,
                    "records": [r.to_dict() for r in res.records],
                    "errors": list(res.errors),
                },
                indent=2,
            )
        )
    elif res.errors:
        for err in res.errors:
            print(err, file=sys.stderr)
    else:
        print(res.summary)
    return 1 if res.errors else 0


def run_apple_test_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo apple-test` (APL-01)."""
    res = run_apple_test(
        root,
        target=AppleJobTarget(args.target),
        commit=args.commit,
        selectors=args.selector,
        ios_destination=args.ios_destination,
        macos_destination=args.macos_destination,
        xcresult_root=args.xcresult_root,
        derived_data=args.derived_data,
    )
    return _emit_apple_job_result(res, as_json=args.json)


def run_apple_smoke_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo apple-smoke` (SMK-01)."""
    res = run_apple_smoke(
        root,
        target=AppleJobTarget(args.target),
        commit=args.commit,
        selectors=args.selector,
        ios_destination=args.ios_destination,
        macos_destination=args.macos_destination,
        xcresult_root=args.xcresult_root,
        derived_data=args.derived_data,
    )
    return _emit_apple_job_result(res, as_json=args.json)
