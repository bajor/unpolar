"""Physical floor-device benchmark runner and call-path profile sanitizer (Task P09, PERF-09)."""

from __future__ import annotations

import datetime as dt
import fcntl
import hashlib
import json
import math
import os
import plistlib
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .apple_verify import resolve_apple_build_root
from .device_lab import FloorDevice
from .git_ops import normalize_rel_path, run_git
from .perf_history import (
    DEVICE_CAP_MIB,
    MEASUREMENTS_DIR_REL,
    compute_code_tree_hash,
    find_record_identifiers,
    is_metric_regression,
    load_measurement_records,
    lookup_metric_budget,
    main_history_record_paths,
    metric_direction,
    select_device_baseline,
)
from .perf_validators import MIB_BYTES
from .r1_performance import validate_budgets

LOCK_DIR = Path("/tmp/unpolar-device-locks")
LOCK_DIR_ENV = "UNPOLAR_DEVICE_LOCK_DIR"
LOCK_HELD_ENV = "UNPOLAR_DEVICE_LOCK_HELD"
# ADR-0099: single physical floor-mobile priority order: iPhone Air first, iPad Air M3 fallback.
MOBILE_FLOOR_CANDIDATES: tuple[tuple[str, str, str], ...] = (
    ("iPhone18,4", "iPhone Air", "iOS"),
    ("iPad15,3", "iPad Air M3", "iPadOS"),
)
REQUIRED_MOBILE_PRODUCT_TYPE = MOBILE_FLOOR_CANDIDATES[0][0]
LAUNCH_IDLE_WORKLOAD = "launch_idle"
INERT_BRIDGE_WORKLOAD = "inert_extension_bridge"
SUPPORTED_WORKLOADS: tuple[str, ...] = (LAUNCH_IDLE_WORKLOAD, INERT_BRIDGE_WORKLOAD)
WORKLOAD_FIXTURE_IDENTITIES: dict[str, str] = {
    LAUNCH_IDLE_WORKLOAD: "unpolar-inert-app-launch-v1",
    INERT_BRIDGE_WORKLOAD: "loopback-127.0.0.1:41973-synthetic-v1",
}
EXPLORATION_MARKER_RE = re.compile(r"\[026A-EXPLORATION\]\s+(\{.*\})")


@dataclass(frozen=True)
class DeviceDescriptor:
    """Privacy-safe hardware/OS metadata for one physical floor device (never persists UDIDs)."""

    device_class: str
    device_model: str
    os_version: dict[str, str]
    transport: str
    xcode_destination: str


@dataclass(frozen=True)
class PerfRunResult:
    """Outcome of running or checking physical floor-device benchmarks."""

    exit_code: int
    status: str
    message: str
    record_path: Path | None = None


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
        return subprocess.CompletedProcess(cmd, 127, stdout="", stderr=f"executable not found: {exc}")
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout if isinstance(exc.stdout, str) else (exc.stdout or b"").decode("utf-8", errors="replace")
        err = exc.stderr if isinstance(exc.stderr, str) else (exc.stderr or b"").decode("utf-8", errors="replace")
        return subprocess.CompletedProcess(
            cmd,
            124,
            stdout=out,
            stderr=f"{err}\ncommand timed out after {timeout}s".strip(),
        )


@contextmanager
def acquire_device_lock(device_class: str) -> Iterator[Path]:
    """Acquire shared per-device advisory OS lock matching tools/device-lock (/tmp/unpolar-device-locks)."""
    lock_dir = Path(os.environ.get(LOCK_DIR_ENV, str(LOCK_DIR)))
    lock_dir.mkdir(parents=True, exist_ok=True)
    lock_path = lock_dir / f"{device_class}.lock"
    if os.environ.get(LOCK_HELD_ENV) == device_class:
        yield lock_path
        return
    with lock_path.open("a+", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield lock_path
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def detect_tool_versions(root: Path) -> tuple[dict[str, str] | None, str | None]:
    """Read local Xcode and Swift versions for baseline matching."""
    xc_proc = _run_cmd(["xcodebuild", "-version"], cwd=root, timeout=20)
    if xc_proc.returncode != 0:
        return None, f"PERF-09: BLOCKED — xcodebuild -version failed: {xc_proc.stderr.strip()}"
    lines = [ln.strip() for ln in xc_proc.stdout.splitlines() if ln.strip()]
    xcode_ver = lines[0].removeprefix("Xcode ").strip() if lines else ""
    xcode_build = lines[1].removeprefix("Build version ").strip() if len(lines) > 1 else ""
    if not xcode_ver:
        return None, "PERF-09: BLOCKED — unable to parse Xcode version"

    sw_proc = _run_cmd(["swift", "--version"], cwd=root, timeout=20)
    if sw_proc.returncode != 0:
        return None, f"PERF-09: BLOCKED — swift --version failed: {sw_proc.stderr.strip()}"
    sw_match = re.search(r"Apple Swift version\s+([0-9]+(?:\.[0-9]+)+)", sw_proc.stdout)
    swift_ver = sw_match.group(1) if sw_match else sw_proc.stdout.splitlines()[0].strip()
    return {"xcode": f"{xcode_ver} ({xcode_build})" if xcode_build else xcode_ver, "swift": swift_ver}, None


def _detect_floor_mac(root: Path) -> tuple[DeviceDescriptor | None, str | None]:
    if sys.platform != "darwin":
        return None, "PERF-09: BLOCKED — floor-mac requires a physical Apple silicon macOS host"
    model = _run_cmd(["sysctl", "-n", "hw.model"], cwd=root, timeout=10).stdout.strip()
    os_ver = _run_cmd(["sw_vers", "-productVersion"], cwd=root, timeout=10).stdout.strip()
    os_build = _run_cmd(["sw_vers", "-buildVersion"], cwd=root, timeout=10).stdout.strip()
    if not model or not os_ver or not os_build:
        return None, "PERF-09: BLOCKED — failed to read floor-mac hardware/OS metadata"
    auto = _run_cmd(["automationmodetool"], cwd=root, timeout=10)
    auto_txt = f"{auto.stdout}\n{auto.stderr}".lower()
    if "does not require user authentication" not in auto_txt and "automation mode is enabled" not in auto_txt:
        return None, (
            "PERF-09: BLOCKED — floor-mac Automation Mode requires interactive authentication "
            "(run 'automationmodetool enable-automationmode-without-authentication')"
        )
    return (
        DeviceDescriptor(
            device_class=FloorDevice.FLOOR_MAC.value,
            device_model=model,
            os_version={"name": "macOS", "version": os_ver, "build": os_build},
            transport="local_host",
            xcode_destination="platform=macOS,arch=arm64",
        ),
        None,
    )


def _match_physical_ios_destination(showdestinations_output: str, candidate_ids: set[str]) -> str | None:
    """Match an eligible physical iOS destination in xcodebuild -showdestinations by UDID or CoreDevice ID."""
    normalized = {item.lower() for item in candidate_ids if item}
    if not normalized:
        return None
    avail = showdestinations_output.split("Ineligible destinations", 1)[0]
    for line in avail.splitlines():
        if "platform:iOS," not in line or "iOS Simulator" in line or "placeholder" in line.lower():
            continue
        match = re.search(r"\bid:([^,}\s]+)", line)
        if match and match.group(1).strip().lower() in normalized:
            return f"platform=iOS,id={match.group(1).strip()}"
    return None


def _detect_floor_mobile(
    root: Path,
    *,
    devicectl_json: Path | None = None,
) -> tuple[DeviceDescriptor | None, str | None]:
    if sys.platform != "darwin" and devicectl_json is None:
        return None, "PERF-09: BLOCKED — floor-mobile physical runs require macOS with CoreDevice/devicectl"

    payload: dict[str, Any]
    if devicectl_json is not None:
        if not devicectl_json.is_file():
            return None, f"PERF-09: BLOCKED — devicectl fixture '{devicectl_json}' does not exist"
        payload = json.loads(devicectl_json.read_text(encoding="utf-8"))
    else:
        with tempfile.TemporaryDirectory(prefix="unpolar-devicectl-") as tmp:
            out_json = Path(tmp) / "devices.json"
            proc = _run_cmd(
                ["xcrun", "devicectl", "list", "devices", "--json-output", str(out_json)],
                cwd=root,
                timeout=30,
            )
            if proc.returncode != 0 or not out_json.is_file():
                return None, f"PERF-09: BLOCKED — xcrun devicectl list devices failed: {proc.stderr.strip()}"
            payload = json.loads(out_json.read_text(encoding="utf-8"))

    devices = payload.get("result", {}).get("devices", [])
    by_product: dict[str, list[dict[str, Any]]] = {}
    for dev in devices:
        if not isinstance(dev, dict):
            continue
        hw = dev.get("hardwareProperties", {})
        if str(hw.get("reality") or "physical").lower() != "physical":
            continue
        if "simulator" in str(hw.get("platform") or "").lower():
            continue
        product = str(hw.get("productType") or "")
        if product:
            by_product.setdefault(product, []).append(dev)

    showdestinations_output: str | None = None
    reasons: list[str] = []

    for product_type, marketing_name, os_name in MOBILE_FLOOR_CANDIDATES:
        matched_devs = by_product.get(product_type, [])
        if not matched_devs:
            reasons.append(f"{marketing_name} ({product_type}): unpaired/not listed")
            continue

        for selected in matched_devs:
            hw = selected.get("hardwareProperties", {})
            dev_props = selected.get("deviceProperties", {})
            conn_props = selected.get("connectionProperties", {})
            pairing = str(conn_props.get("pairingState") or "").strip().lower()
            if pairing and pairing != "paired":
                reasons.append(f"{marketing_name} ({product_type}): pairingState={pairing!r}")
                continue
            if dev_props.get("developerModeStatus") != "enabled":
                reasons.append(f"{marketing_name} ({product_type}): Developer Mode disabled")
                continue

            os_ver = str(dev_props.get("osVersionNumber") or "").strip()
            os_build = str(dev_props.get("osBuildUpdate") or "").strip()
            if not os_ver or not os_build:
                reasons.append(f"{marketing_name} ({product_type}): missing OS version/build")
                continue
            transport = str(conn_props.get("transportType") or "localNetwork").strip()

            if devicectl_json is None:
                core_id = str(selected.get("identifier") or "").strip()
                udid = str(hw.get("udid") or "").strip()
                if not core_id:
                    reasons.append(f"{marketing_name} ({product_type}): missing CoreDevice identifier")
                    continue
                with tempfile.TemporaryDirectory(prefix="unpolar-lockstate-") as tmp:
                    lock_json = Path(tmp) / "lock.json"
                    lock_proc = _run_cmd(
                        [
                            "xcrun",
                            "devicectl",
                            "device",
                            "info",
                            "lockState",
                            "--device",
                            core_id,
                            "--json-output",
                            str(lock_json),
                        ],
                        cwd=root,
                        timeout=20,
                    )
                    if lock_proc.returncode != 0 or not lock_json.is_file():
                        reasons.append(f"{marketing_name} ({product_type}): unreachable over USB/LAN")
                        continue
                    lock_res = json.loads(lock_json.read_text(encoding="utf-8")).get("result", {})
                    if lock_res.get("passcodeRequired") is True:
                        reasons.append(f"{marketing_name} ({product_type}): locked (unlock with Auto-Lock off)")
                        continue

                if showdestinations_output is None:
                    dest_proc = _run_cmd(
                        [
                            "xcodebuild",
                            "-project",
                            str(root / "Unpolar.xcodeproj"),
                            "-scheme",
                            "UnpolarIOS",
                            "-showdestinations",
                        ],
                        cwd=root,
                        timeout=60,
                    )
                    showdestinations_output = f"{dest_proc.stdout}\n{dest_proc.stderr}"
                xcode_dest = _match_physical_ios_destination(showdestinations_output, {udid, core_id})
                if xcode_dest is None:
                    reasons.append(f"{marketing_name} ({product_type}): not eligible in xcodebuild -showdestinations")
                    continue
            else:
                xcode_dest = "platform=iOS,id=fixture"

            return (
                DeviceDescriptor(
                    device_class=FloorDevice.FLOOR_MOBILE.value,
                    device_model=product_type,
                    os_version={"name": os_name, "version": os_ver, "build": os_build},
                    transport="local_network" if transport == "localNetwork" else transport,
                    xcode_destination=xcode_dest,
                ),
                None,
            )

    detail = "; ".join(reasons) if reasons else "no paired iPhone Air (iPhone18,4) or iPad Air M3 (iPad15,3)"
    return None, (
        "PERF-09: BLOCKED — required physical floor-mobile (iPhone Air iPhone18,4 or fallback iPad Air M3 iPad15,3) "
        f"is unavailable ({detail}; never substitute an iOS Simulator)"
    )


def _check_devtools_security(root: Path) -> str | None:
    if sys.platform != "darwin":
        return None
    proc = _run_cmd(["DevToolsSecurity", "-status"], cwd=root, timeout=10)
    if proc.returncode == 0 and "currently disabled" in proc.stdout.lower():
        return (
            "PERF-09: BLOCKED — macOS DevToolsSecurity is disabled "
            "(run 'sudo DevToolsSecurity -enable' so xcodebuild UI Automation does not prompt for Password:)"
        )
    return None


def detect_floor_device(
    root: Path,
    device: FloorDevice,
    *,
    devicectl_json: Path | None = None,
) -> tuple[DeviceDescriptor | None, str | None]:
    """Discover physical floor device readiness without exposing device identifiers."""
    if devicectl_json is None:
        sec_err = _check_devtools_security(root)
        if sec_err is not None:
            return None, sec_err
    if device is FloorDevice.FLOOR_MAC:
        return _detect_floor_mac(root)
    return _detect_floor_mobile(root, devicectl_json=devicectl_json)


def _resolve_development_team(explicit_team: str | None) -> str | None:
    if explicit_team and explicit_team.strip():
        return explicit_team.strip()
    env_team = os.environ.get("UNPOLAR_DEV_TEAM", "").strip()
    if env_team:
        return env_team
    profiles_dir = Path.home() / "Library/Developer/Xcode/UserData/Provisioning Profiles"
    if not profiles_dir.is_dir():
        return None
    for path in sorted(profiles_dir.glob("*.mobileprovision")) + sorted(profiles_dir.glob("*.provisionprofile")):
        proc = subprocess.run(
            ["security", "cms", "-D", "-i", str(path)],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            check=False,
        )
        if proc.returncode != 0:
            continue
        try:
            pl = plistlib.loads(proc.stdout)
        except (plistlib.InvalidFileException, ValueError):
            continue
        teams = pl.get("TeamIdentifier")
        if isinstance(teams, list) and teams and isinstance(teams[0], str) and len(teams[0]) == 10:
            return teams[0]
    return None


def compute_samples_statistics(samples: list[float]) -> dict[str, Any]:
    """Compute deterministic summary statistics from measured raw samples."""
    ordered = sorted(samples)
    count = len(ordered)
    median_val = float(statistics.median(ordered))
    mean_val = float(statistics.fmean(ordered))
    p95_idx = min(count - 1, max(0, math.ceil(0.95 * count) - 1))
    stddev_val = float(statistics.stdev(ordered)) if count > 1 else 0.0
    cv_pct = round((stddev_val / abs(mean_val)) * 100.0, 2) if mean_val > 0 else 0.0
    return {
        "count": count,
        "min": round(ordered[0], 4),
        "median": round(median_val, 4),
        "mean": round(mean_val, 4),
        "p95": round(ordered[p95_idx], 4),
        "max": round(ordered[-1], 4),
        "stddev": round(stddev_val, 4),
        "cv_pct": cv_pct,
    }


def compute_bundle_digest(app_bundle: Path) -> str:
    """Compute SHA-256 build digest over the built app, embedded .appex plugins, and frameworks."""
    hasher = hashlib.sha256()
    candidate_files: list[Path] = []
    for sub in sorted(app_bundle.rglob("*")):
        if not sub.is_file():
            continue
        rel = sub.relative_to(app_bundle).as_posix()
        is_plist = sub.name == "Info.plist"
        is_macho = (
            "/MacOS/" in f"/{rel}"
            or sub.name == app_bundle.stem
            or sub.parent.suffix in (".app", ".appex", ".framework")
        )
        if is_plist or (is_macho and os.access(sub, os.X_OK)):
            candidate_files.append(sub)
    for path in sorted(set(candidate_files)):
        rel = path.relative_to(app_bundle).as_posix()
        hasher.update(rel.encode("utf-8"))
        hasher.update(b"\0")
        hasher.update(path.read_bytes())
    if not candidate_files:
        raise FileNotFoundError(f"Built app executable missing under {app_bundle}")
    return f"sha256:{hasher.hexdigest()}"


def _detect_power_state(root: Path, device: FloorDevice, transport: str) -> str:
    if device is FloorDevice.FLOOR_MAC and sys.platform == "darwin":
        batt = _run_cmd(["pmset", "-g", "batt"], cwd=root, timeout=10).stdout.lower()
        if "ac power" in batt:
            return "ac_power"
        if "battery power" in batt:
            return "battery"
        return "unknown"
    return "wired_usb" if transport == "wired" else "wireless_unplugged_or_unknown"


def _convert_memory_samples_mib(raw: list[float], unit: str) -> list[float]:
    if unit == "kB":
        return [round((v * 1000.0) / MIB_BYTES, 4) for v in raw]
    if unit == "MB":
        return [round((v * 1_000_000.0) / MIB_BYTES, 4) for v in raw]
    return [round(v, 4) for v in raw]


def _extract_exploration_summary(xcodebuild_output: str) -> dict[str, Any] | None:
    matches = EXPLORATION_MARKER_RE.findall(xcodebuild_output)
    if not matches:
        return None
    try:
        parsed = json.loads(matches[-1])
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _load_xcresult_metrics_entries(xcresult_path: Path) -> tuple[list[Any], list[str]]:
    proc = _run_cmd(
        ["xcrun", "xcresulttool", "get", "test-results", "metrics", "--path", str(xcresult_path), "--compact"],
        cwd=xcresult_path.parent,
        timeout=60,
    )
    if proc.returncode != 0:
        return [], [f"PERF-09: xcresulttool metrics extraction failed: {proc.stderr.strip()}"]
    try:
        entries = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return [], [f"PERF-09: xcresulttool returned invalid JSON: {exc}"]
    if not isinstance(entries, list):
        return [], ["PERF-09: xcresulttool metrics output must be a list"]
    return entries, []


def _iter_xcresult_metrics(entries: list[Any]) -> Iterator[tuple[str, str, str, list[float]]]:
    for entry in entries:
        test_id = str(entry.get("testIdentifier") or "")
        for run in entry.get("testRuns", []):
            for metric in run.get("metrics", []):
                m_id = str(metric.get("identifier") or "")
                unit = str(metric.get("unitOfMeasurement") or "")
                raw = [float(x) for x in metric.get("measurements", []) if isinstance(x, (int, float))]
                if raw:
                    yield test_id, m_id, unit, raw


def extract_inert_extension_bridge_metrics(
    xcresult_path: Path,
    xcodebuild_output: str,
) -> tuple[dict[str, tuple[list[float], str]], dict[str, Any] | None, list[str]]:
    """Extract inert_extension_bridge metrics and repeated-lifecycle exploratory record."""
    entries, errs = _load_xcresult_metrics_entries(xcresult_path)
    if errs:
        return {}, None, errs
    extracted: dict[str, tuple[list[float], str]] = {}
    for test_id, m_id, unit, raw in _iter_xcresult_metrics(entries):
        scale = 1000.0 if unit == "s" else 1.0
        if "testInertExtensionLoadSmokeMetric" in test_id and "Clock" in m_id:
            extracted["inert_extension_load_ms"] = ([round(v * scale, 4) for v in raw], "ms")
        elif "testSyntheticBridgeRoundtripSmokeMetric" in test_id and "Clock" in m_id:
            extracted["synthetic_bridge_roundtrip_ms"] = ([round(v * scale, 4) for v in raw], "ms")
        elif "testRepeatedInertExtensionLifecycleTransitionsExploration" in test_id and m_id.endswith(".physical_peak"):
            extracted["lifecycle_retained_memory_mib"] = (_convert_memory_samples_mib(raw, unit), "MiB")
    exploration = _extract_exploration_summary(xcodebuild_output)
    if exploration is not None and isinstance(exploration.get("message_count"), int):
        extracted["lifecycle_message_count"] = ([float(exploration["message_count"])], "count")
    return extracted, exploration, []


def build_blocked_measurement_record(
    *,
    device_class: str,
    device_model: str,
    os_version: dict[str, str],
    tool_versions: dict[str, str],
    workload: str,
    measured_commit: str,
    code_tree_hash: str,
    blocked_reason: str,
    recorded_at_utc: str | None = None,
) -> dict[str, Any]:
    """Build an explicit blocked record without fabricating zero-cost metric values (026a-bdd B5)."""
    timestamp = recorded_at_utc or dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    safe_ts = timestamp.replace(":", "").replace("-", "")
    return {
        "schema": 1,
        "record_id": f"{safe_ts}-{device_class}-{workload}-{measured_commit[:7]}-blocked",
        "recorded_at_utc": timestamp,
        "device_class": device_class,
        "device_model": device_model,
        "os_version": os_version,
        "tool_versions": tool_versions,
        "fixture_identity": WORKLOAD_FIXTURE_IDENTITIES.get(workload, workload),
        "workload": workload,
        "measured_commit": measured_commit,
        "code_tree_hash": code_tree_hash,
        "build_digest": None,
        "baseline_record": None,
        "baseline_reason": "blocked",
        "outcome": "blocked",
        "blocked_reason": blocked_reason,
        "values": [],
    }


def extract_launch_idle_metrics(xcresult_path: Path) -> tuple[dict[str, tuple[list[float], str]], list[str]]:
    """Extract app_launch_cold_ms, app_launch_warm_ms, and app_idle_memory_mib from xcresult."""
    entries, errs = _load_xcresult_metrics_entries(xcresult_path)
    if errs:
        return {}, errs
    extracted: dict[str, tuple[list[float], str]] = {}
    for test_id, m_id, unit, raw in _iter_xcresult_metrics(entries):
        scale = 1000.0 if unit == "s" else 1.0
        if "testApplicationLaunchSmokeMetric" in test_id and (
            "ApplicationLaunch" in m_id or ("Clock" in m_id and "app_launch_cold_ms" not in extracted)
        ):
            extracted["app_launch_cold_ms"] = ([round(v * scale, 4) for v in raw], "ms")
        elif "testApplicationWarmLaunchSmokeMetric" in test_id and "Clock" in m_id:
            extracted["app_launch_warm_ms"] = ([round(v * scale, 4) for v in raw], "ms")
        elif "testApplicationIdleMemorySmokeMetric" in test_id and m_id.endswith(".physical_peak"):
            extracted["app_idle_memory_mib"] = (_convert_memory_samples_mib(raw, unit), "MiB")
    return extracted, []


def build_measurement_record(
    *,
    root: Path,
    descriptor: DeviceDescriptor,
    tool_versions: dict[str, str],
    workload: str,
    measured_commit: str,
    code_tree_hash: str,
    build_digest: str,
    metric_samples: dict[str, tuple[list[float], str]],
    budgets: dict[str, Any],
    command: str,
    cause: dict[str, Any] | str | None = None,
    exploratory_check: dict[str, Any] | None = None,
    recorded_at_utc: str | None = None,
) -> tuple[dict[str, Any], bool]:
    """Assemble one P09/P01a measurement record compared against the matching device baseline."""
    timestamp = recorded_at_utc or dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    history_dir = root / MEASUREMENTS_DIR_REL
    existing_records: list[Any] = []
    if history_dir.is_dir():
        existing_records, _ = load_measurement_records(history_dir, root)

    main_paths = main_history_record_paths(root)
    baseline = select_device_baseline(
        existing_records,
        device_class=descriptor.device_class,
        os_version=descriptor.os_version,
        tool_versions=tool_versions,
        workload=workload,
        allowed_rel_paths=main_paths,
    )
    has_any_main_record_for_dev_wl = bool(
        main_paths
        and any(
            normalize_rel_path(r.rel_path) in main_paths
            and str(r.data.get("device_class") or "") == descriptor.device_class
            and str(r.data.get("workload") or "") == workload
            for r in existing_records
        )
    )
    if baseline is None and not has_any_main_record_for_dev_wl:
        # Initial bootstrap before origin/main holds any record for this device/workload.
        baseline = select_device_baseline(
            existing_records,
            device_class=descriptor.device_class,
            os_version=descriptor.os_version,
            tool_versions=tool_versions,
            workload=workload,
            allowed_rel_paths=None,
        )
    has_other_env_baseline = any(
        str(r.data.get("device_class") or "") == descriptor.device_class
        and str(r.data.get("workload") or "") == workload
        for r in existing_records
    )
    baseline_reason = (
        "matched_baseline"
        if baseline is not None
        else ("os_or_tool_version_changed" if has_other_env_baseline else "initial_baseline")
    )
    base_values: dict[str, float] = {}
    if baseline is not None:
        for val_item in baseline.data.get("values", []):
            if isinstance(val_item, dict) and isinstance(val_item.get("metric"), str):
                base_values[val_item["metric"].strip()] = float(val_item["value"])

    values_list: list[dict[str, Any]] = []
    any_failed = False
    hard_cap_failed = False
    cap_mib = DEVICE_CAP_MIB[descriptor.device_class]

    for metric_name in sorted(metric_samples):
        samples, unit = metric_samples[metric_name]
        stats = compute_samples_statistics(samples)
        median_val = float(stats["median"])
        budget_entry = lookup_metric_budget(budgets, descriptor.device_class, metric_name) or {}
        budget_max = budget_entry.get("max")
        threshold_pct = budget_entry.get("max_regression_pct")
        threshold_field: float | str = float(threshold_pct) if isinstance(threshold_pct, (int, float)) else "none"

        base_val = base_values.get(metric_name)
        delta_pct: float | None = None
        verdict = "new baseline"
        metric_outcome = "pass"

        if baseline is not None and base_val is not None and base_val > 0:
            delta_pct = round(((median_val - base_val) / abs(base_val)) * 100.0, 2)
            direction = metric_direction(metric_name)
            if isinstance(threshold_field, float) and direction in ("lower", "higher"):
                if is_metric_regression(metric_name, delta_pct, threshold_field):
                    verdict = "regression"
                elif abs(delta_pct) > threshold_field:
                    verdict = "improvement"
                else:
                    verdict = "within threshold"
            else:
                verdict = "unclassified"
            if verdict == "regression":
                metric_outcome = "fail"
                any_failed = True

        if isinstance(budget_max, (int, float)) and median_val > float(budget_max):
            metric_outcome = "fail"
            any_failed = True
            hard_cap_failed = True
        if unit == "MiB" and median_val > cap_mib:
            metric_outcome = "fail"
            any_failed = True
            hard_cap_failed = True

        values_list.append(
            {
                "metric": metric_name,
                "statistic": "median",
                "unit": unit,
                "value": median_val,
                "raw_samples": samples,
                "statistics": stats,
                "command": command,
                "budget_max": budget_max,
                "threshold_pct": threshold_field,
                "baseline_record": baseline.rel_path if (baseline is not None and base_val is not None) else None,
                "baseline_value": base_val if (baseline is not None and base_val is not None) else None,
                "delta_pct": delta_pct,
                "verdict": verdict,
                "outcome": metric_outcome,
            }
        )

    safe_ts = timestamp.replace(":", "").replace("-", "")
    record_id = f"{safe_ts}-{descriptor.device_class}-{workload}-{measured_commit[:7]}"
    record: dict[str, Any] = {
        "schema": 1,
        "record_id": record_id,
        "recorded_at_utc": timestamp,
        "device_class": descriptor.device_class,
        "device_model": descriptor.device_model,
        "os_version": descriptor.os_version,
        "tool_versions": tool_versions,
        "environment": {
            "transport": descriptor.transport,
            "power_state": _detect_power_state(root, FloorDevice(descriptor.device_class), descriptor.transport),
            "thermal_state": "unmeasured",
        },
        "fixture_identity": WORKLOAD_FIXTURE_IDENTITIES.get(workload, workload),
        "workload": workload,
        "measured_commit": measured_commit,
        "code_tree_hash": code_tree_hash,
        "build_digest": build_digest,
        "baseline_record": baseline.rel_path if baseline is not None else None,
        "baseline_reason": baseline_reason,
        "outcome": "fail" if any_failed else "pass",
        "values": values_list,
    }
    if cause is not None:
        record["cause"] = cause
    if exploratory_check is not None:
        record["exploratory_check"] = exploratory_check
    # ADR-0073: R1 slowdown regressions past max_regression_pct are informational (exit 0)
    # while preserving outcome="fail" so degraded runs never replace the accepted baseline.
    return record, not hard_cap_failed


def _write_blocked_record(
    root: Path,
    *,
    device: FloorDevice,
    workload: str,
    reason: str,
    tool_versions: dict[str, str] | None,
    output_dir: Path | None,
) -> Path | None:
    measured_commit = run_git(root, ["rev-parse", "HEAD"]).stdout.decode("utf-8").strip()
    code_tree_hash, _ = compute_code_tree_hash(root, ref="HEAD", include_worktree=True)
    if len(measured_commit) != 40 or code_tree_hash is None:
        return None
    record = build_blocked_measurement_record(
        device_class=device.value,
        device_model="unavailable",
        os_version={
            "name": "iOS" if device is FloorDevice.FLOOR_MOBILE else "macOS",
            "version": "unavailable",
            "build": "unavailable",
        },
        tool_versions=tool_versions or {"xcode": "unavailable", "swift": "unavailable"},
        workload=workload,
        measured_commit=measured_commit,
        code_tree_hash=code_tree_hash,
        blocked_reason=reason,
    )
    target_dir = output_dir or (root / MEASUREMENTS_DIR_REL)
    target_dir.mkdir(parents=True, exist_ok=True)
    ts_slug = record["recorded_at_utc"].replace(":", "").replace("T", "-")
    path = target_dir / f"{ts_slug}-{device.value}-{workload}-{record['measured_commit'][:7]}-blocked.json"
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return path


def _workload_only_testing_flags(ui_target: str, workload: str) -> list[str]:
    if workload == INERT_BRIDGE_WORKLOAD:
        return [
            f"-only-testing:{ui_target}/InertExtensionBridgeBenchmarks/testInertExtensionLoadSmokeMetric",
            f"-only-testing:{ui_target}/InertExtensionBridgeBenchmarks/testSyntheticBridgeRoundtripSmokeMetric",
            f"-only-testing:{ui_target}/InertExtensionBridgeBenchmarks/testRepeatedInertExtensionLifecycleTransitionsExploration",
        ]
    return [
        f"-only-testing:{ui_target}/LaunchIdleSmokeBenchmarks/testApplicationLaunchSmokeMetric",
        f"-only-testing:{ui_target}/LaunchIdleSmokeBenchmarks/testApplicationWarmLaunchSmokeMetric",
        f"-only-testing:{ui_target}/LaunchIdleSmokeBenchmarks/testApplicationIdleMemorySmokeMetric",
    ]


def run_physical_benchmark(
    root: Path,
    *,
    device: FloorDevice,
    workload: str = LAUNCH_IDLE_WORKLOAD,
    output_dir: Path | None = None,
    team_id: str | None = None,
    doctor_only: bool = False,
    devicectl_json: Path | None = None,
    cause: dict[str, Any] | str | None = None,
    exploratory_check: dict[str, Any] | None = None,
    write_blocked_record: bool = False,
) -> PerfRunResult:
    """Execute physical floor-device benchmarks under per-device OS lock and write a P09/026a record."""
    if workload not in SUPPORTED_WORKLOADS:
        allowed = ", ".join(SUPPORTED_WORKLOADS)
        return PerfRunResult(1, "fail", f"PERF-09: unsupported R1 workload '{workload}' (expected one of: {allowed})")

    budgets, budget_errs = validate_budgets(root)
    if budget_errs or budgets is None:
        return PerfRunResult(1, "fail", "\n".join(budget_errs))

    def blocked(reason: str, tools: dict[str, str] | None) -> PerfRunResult:
        rec_path = (
            _write_blocked_record(
                root,
                device=device,
                workload=workload,
                reason=reason,
                tool_versions=tools,
                output_dir=output_dir,
            )
            if write_blocked_record
            else None
        )
        return PerfRunResult(2, "blocked", reason, record_path=rec_path)

    tool_versions, tool_err = detect_tool_versions(root)
    if tool_err or tool_versions is None:
        return blocked(tool_err or "PERF-09: BLOCKED — missing Xcode/Swift tools", None)

    with acquire_device_lock(device.value):
        descriptor, dev_err = detect_floor_device(root, device, devicectl_json=devicectl_json)
        if dev_err or descriptor is None:
            return blocked(dev_err or f"PERF-09: BLOCKED — {device.value} unavailable", tool_versions)

        if doctor_only:
            return PerfRunResult(
                0,
                "ready",
                (
                    f"PERF-09 doctor OK: device={descriptor.device_class} model={descriptor.device_model} "
                    f"os={descriptor.os_version['name']} {descriptor.os_version['version']} "
                    f"({descriptor.os_version['build']}) xcode={tool_versions['xcode']} "
                    f"swift={tool_versions['swift']} transport={descriptor.transport}"
                ),
            )

        resolved_team = _resolve_development_team(team_id)
        if not resolved_team:
            return blocked(
                "PERF-09: BLOCKED — unable to resolve Apple Development Team ID "
                "(pass --team-id or set UNPOLAR_DEV_TEAM)",
                tool_versions,
            )

        measured_commit = run_git(root, ["rev-parse", "HEAD"]).stdout.decode("utf-8").strip()
        code_tree_hash, tree_err = compute_code_tree_hash(root, ref="HEAD", include_worktree=True)
        if tree_err or code_tree_hash is None:
            return PerfRunResult(1, "fail", tree_err or "PERF-09: failed to compute code_tree_hash")

        build_root = resolve_apple_build_root(root).parent / f"perf-run-{device.value}"
        dd = build_root / "DerivedData"
        xcresult = build_root / f"{device.value}-{workload}.xcresult"
        if xcresult.exists():
            shutil.rmtree(xcresult)
        build_root.mkdir(parents=True, exist_ok=True)

        scheme = "UnpolarIOS" if device is FloorDevice.FLOOR_MOBILE else "UnpolarMacOS"
        ui_target = "UnpolarIOSUITests" if device is FloorDevice.FLOOR_MOBILE else "UnpolarMacOSUITests"
        cmd = [
            "xcodebuild",
            "test",
            "-project",
            str(root / "Unpolar.xcodeproj"),
            "-scheme",
            scheme,
            "-destination",
            descriptor.xcode_destination,
            "-configuration",
            "Debug",
            "-derivedDataPath",
            str(dd),
            "-resultBundlePath",
            str(xcresult),
            *_workload_only_testing_flags(ui_target, workload),
            "-allowProvisioningUpdates",
            "CODE_SIGN_STYLE=Automatic",
            "CODE_SIGN_IDENTITY=Apple Development",
            f"DEVELOPMENT_TEAM={resolved_team}",
        ]
        proc = _run_cmd(cmd, cwd=root, timeout=900, detach_tty=True)
        if proc.returncode != 0:
            tail = "\n".join(f"{proc.stdout}\n{proc.stderr}".strip().splitlines()[-30:])
            return PerfRunResult(1, "fail", f"PERF-09: xcodebuild test failed on {device.value}:\n{tail}")

        products_subdir = "Debug-iphoneos" if device is FloorDevice.FLOOR_MOBILE else "Debug"
        app_bundle = dd / "Build" / "Products" / products_subdir / "Unpolar.app"
        build_digest = compute_bundle_digest(app_bundle)

        effective_exploratory = exploratory_check
        if workload == INERT_BRIDGE_WORKLOAD:
            extracted, raw_exp, ext_errs = extract_inert_extension_bridge_metrics(
                xcresult, f"{proc.stdout}\n{proc.stderr}"
            )
            required_metrics: tuple[str, ...] = (
                "inert_extension_load_ms",
                "synthetic_bridge_roundtrip_ms",
                "lifecycle_retained_memory_mib",
                "lifecycle_message_count",
            )
            if raw_exp is not None and "lifecycle_retained_memory_mib" in extracted:
                mem_samples = extracted["lifecycle_retained_memory_mib"][0]
                mem_stats = compute_samples_statistics(mem_samples)
                effective_exploratory = {
                    **raw_exp,
                    "measurement_scope": "containing_app_physical_peak_and_loopback_bridge_requests",
                    "hypothesis": (
                        "Repeated inert-extension lifecycle transitions keep containing-app physical peak memory "
                        "stable (iOS XCTMemoryMetric samples Unpolar.app, not the separate .appex process) with "
                        "1 loopback bridge-probe request per cycle."
                    ),
                    "retained_memory_mib": mem_stats["median"],
                    "retained_memory_delta_mib": round(mem_samples[-1] - mem_samples[0], 4) if mem_samples else 0.0,
                    "measured_commit": measured_commit,
                    "code_tree_hash": code_tree_hash,
                    "build_digest": build_digest,
                    "outcome": "pass"
                    if raw_exp.get("message_count") == raw_exp.get("expected_message_count")
                    else "fail",
                }
        else:
            extracted, ext_errs = extract_launch_idle_metrics(xcresult)
            required_metrics = ("app_launch_cold_ms", "app_launch_warm_ms", "app_idle_memory_mib")
        if ext_errs:
            return PerfRunResult(1, "fail", "\n".join(ext_errs))
        missing_metrics = [m for m in required_metrics if m not in extracted]
        if missing_metrics:
            return PerfRunResult(
                1,
                "fail",
                f"PERF-09: {device.value} xcresult missing expected metrics: {', '.join(missing_metrics)}",
            )

        repro_cmd = f"tools/repo perf-run --device {device.value} --workload {workload}"
        record, passed = build_measurement_record(
            root=root,
            descriptor=descriptor,
            tool_versions=tool_versions,
            workload=workload,
            measured_commit=measured_commit,
            code_tree_hash=code_tree_hash,
            build_digest=build_digest,
            metric_samples=extracted,
            budgets=budgets,
            command=repro_cmd,
            cause=cause,
            exploratory_check=effective_exploratory,
        )

        serialized = json.dumps(record, indent=2) + "\n"
        bad_ids = find_record_identifiers(serialized)
        if bad_ids:
            return PerfRunResult(
                1,
                "fail",
                f"PERF-09: generated record contains forbidden identifiers ({', '.join(bad_ids)}); refusing to write",
            )

        target_dir = output_dir or (root / MEASUREMENTS_DIR_REL)
        target_dir.mkdir(parents=True, exist_ok=True)
        ts_slug = record["recorded_at_utc"].replace(":", "").replace("T", "-")
        filename = f"{ts_slug}-{device.value}-{workload}-{measured_commit[:7]}.json"
        record_path = target_dir / filename
        record_path.write_text(serialized, encoding="utf-8")

        summary_rows = [
            f"  - {v['metric']}: {v['value']} {v['unit']} (verdict={v['verdict']}, delta={v['delta_pct']})"
            for v in record["values"]
        ]
        resolved_rec = record_path.resolve()
        resolved_root = root.resolve()
        rel_out = (
            resolved_rec.relative_to(resolved_root).as_posix()
            if resolved_rec.is_relative_to(resolved_root)
            else str(record_path)
        )
        msg = (
            f"PERF-09: recorded {rel_out} (device={device.value}, outcome={record['outcome']}, "
            f"baseline={record['baseline_record'] or 'new baseline'})\n" + "\n".join(summary_rows)
        )
        if record["outcome"] == "fail" and passed:
            msg += (
                "\nPERF-09 INFO [R1 informational, ADR-0073]: slowdown past threshold detected "
                "(non-blocking in R1; record 'cause' before committing; merge-blocking deferred to R2 PERF-R2-01)"
            )
        return PerfRunResult(0 if passed else 1, record["outcome"], msg, record_path=record_path)
