"""Native Apple build, test, binary, entitlement, and project-drift verification (Task 018, B1-B3, A1)."""

from __future__ import annotations

import fcntl
import hashlib
import http.client
import json
import os
import plistlib
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .toolchain import (
    XCODEGEN_VER_RE,
    VersionRange,
    build_version_range,
    load_toolchain_config,
)

PROJECT_SPEC_REL = Path("project.yml")
XCODEPROJ_REL = Path("Unpolar.xcodeproj")
PBXPROJ_REL = XCODEPROJ_REL / "project.pbxproj"

XCODEGEN_VERSION = "2.44.1"
XCODEGEN_ARCHIVE_URL = (
    f"https://github.com/yonaskolb/XcodeGen/releases/download/{XCODEGEN_VERSION}/xcodegen.artifactbundle.zip"
)
XCODEGEN_ARCHIVE_SHA256 = "cfa4e1ee82fc4c95bf7bd8f7db1fda6bd073605c76a8d5cbce50c54a81867eb2"
XCODEGEN_BUNDLE_BIN_REL = Path(f"xcodegen.artifactbundle/xcodegen-{XCODEGEN_VERSION}-macosx/bin/xcodegen")
SIMULATOR_DISCOVERY_ATTEMPTS = 4
IOS_SIMULATOR_TEST_TIMEOUT_SECS = 600
DEVICE_ONLY_PERF_BENCHMARKS: tuple[str, ...] = (
    "LaunchIdleSmokeBenchmarks/testApplicationLaunchSmokeMetric",
    "LaunchIdleSmokeBenchmarks/testApplicationWarmLaunchSmokeMetric",
    "LaunchIdleSmokeBenchmarks/testApplicationIdleMemorySmokeMetric",
)

FORBIDDEN_SIGNING_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("concrete DEVELOPMENT_TEAM", re.compile(r'DEVELOPMENT_TEAM\s*[:=]\s*"?[A-Z0-9]{10}"?')),
    (
        "private Apple signing identity",
        re.compile(r"Apple (?:Development|Distribution):\s*[^\"'\n]+"),
    ),
    (
        "private iPhone/Mac certificate",
        re.compile(r"(?:iPhone|Mac|3rd Party Mac) (?:Developer|Distribution):\s*[^\"'\n]+"),
    ),
    (
        "provisioning profile specifier",
        re.compile(r'PROVISIONING_PROFILE_SPECIFIER\s*[:=]\s*"?[A-Za-z0-9._-]+"?'),
    ),
)

FORBIDDEN_LINK_MARKERS: tuple[str, ...] = (
    "StoreKit.framework",
    "CloudKit.framework",
    "/Network.framework",
)

FORBIDDEN_SYMBOL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("NSURLSession symbol", re.compile(r"\b_OBJC_CLASS_\$_NSURLSession\b")),
    ("CKContainer symbol", re.compile(r"\b_OBJC_CLASS_\$_CKContainer\b")),
    ("StoreKit symbol", re.compile(r"\bSKPaymentQueue\b|\$s8StoreKit")),
    ("NWConnection symbol", re.compile(r"\bnw_connection_create\b")),
)

MACOS_DEBUG_ALLOWED_ENTITLEMENTS: frozenset[str] = frozenset(
    {
        "com.apple.security.app-sandbox",
        "com.apple.security.application-groups",
        "com.apple.security.get-task-allow",
        "com.apple.security.temporary-exception.files.absolute-path.read-only",
        "com.apple.security.temporary-exception.mach-lookup.global-name",
    }
)
MACOS_DEBUG_ALLOWED_MACH_EXCEPTIONS: frozenset[str] = frozenset(
    {
        "com.apple.testmanagerd",
        "com.apple.dt.testmanagerd.runner",
        "com.apple.coresymbolicationd",
    }
)
MACOS_RELEASE_ALLOWED_ENTITLEMENTS: frozenset[str] = frozenset(
    {
        "com.apple.security.app-sandbox",
        "com.apple.security.application-groups",
        "com.apple.security.get-task-allow",
    }
)
IOS_MACHO_ALLOWED_ENTITLEMENTS: frozenset[str] = frozenset(
    {
        "application-identifier",
        "com.apple.security.application-groups",
        "keychain-access-groups",
        "get-task-allow",
    }
)
MACOS_SOURCE_PLISTS: tuple[str, ...] = (
    "platform/apple/macos/App/Info.plist",
    "platform/apple/macos/Extension/Info.plist",
    "platform/apple/macos/InferenceXPC/Info.plist",
)


@dataclass(frozen=True)
class AppleVerifyResult:
    """Structured outcome from running check-apple verification."""

    errors: tuple[str, ...]
    summary: str
    simulator_destination: str
    derived_data: str


def _run(cmd: list[str], *, cwd: Path, timeout: int = 360) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            cmd,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout if isinstance(exc.stdout, str) else (exc.stdout or b"").decode("utf-8", errors="replace")
        err = exc.stderr if isinstance(exc.stderr, str) else (exc.stderr or b"").decode("utf-8", errors="replace")
        return subprocess.CompletedProcess(
            cmd,
            124,
            stdout=out,
            stderr=f"{err}\ncommand timed out after {timeout}s".strip(),
        )


def scan_private_signing_identities(text: str) -> list[str]:
    """Return labels of any concrete signing identity, Team ID, or profile specifier found in text."""
    return [label for label, pattern in FORBIDDEN_SIGNING_PATTERNS if pattern.search(text)]


def resolve_apple_build_root(root: Path) -> Path:
    """Use apple-dev external build storage when installed, otherwise repo build/apple."""
    if shutil.which("apple-dev") is not None:
        proc = _run(["apple-dev", "paths"], cwd=root, timeout=15)
        if proc.returncode == 0:
            try:
                paths = json.loads(proc.stdout)
                build_root = paths.get("APPLE_DEV_BUILD_ROOT")
                if isinstance(build_root, str) and build_root.strip():
                    return Path(build_root) / "check-apple-018"
            except json.JSONDecodeError:
                pass
    return root / "build" / "apple" / "check-apple-018"


def _xcodegen_cache_dir() -> Path:
    override = os.environ.get("UNPOLAR_XCODEGEN_CACHE_DIR", "").strip()
    if override:
        return Path(override)
    return Path.home() / ".cache" / "unpolar" / "xcodegen" / f"v{XCODEGEN_VERSION}"


def _load_xcodegen_version_range(root: Path) -> tuple[VersionRange | None, str | None]:
    cfg, errs = load_toolchain_config(root)
    if errs or cfg is None:
        return None, "; ".join(errs) if errs else "APPLE-01: failed to load toolchain.json"
    apple_cfg = cfg.get("apple")
    xg_spec = apple_cfg.get("xcodegen") if isinstance(apple_cfg, dict) else None
    if not isinstance(xg_spec, dict):
        return None, "APPLE-01: toolchain.json missing apple.xcodegen pin"
    return build_version_range(xg_spec, "apple.xcodegen")


def _xcodegen_matches_range(binary: str, ver_range: VersionRange) -> bool:
    proc = _run([binary, "--version"], cwd=Path("."), timeout=15)
    if proc.returncode != 0:
        return False
    match = XCODEGEN_VER_RE.search(f"{proc.stdout}\n{proc.stderr}")
    if match is None:
        return False
    patch = int(match.group(3)) if match.group(3) is not None else 0
    return ver_range.contains((int(match.group(1)), int(match.group(2)), patch))


def _resolve_xcodegen_bin(root: Path, *, allow_download: bool) -> tuple[str | None, str | None]:
    ver_range, range_err = _load_xcodegen_version_range(root)
    if range_err or ver_range is None:
        return None, range_err

    found = shutil.which("xcodegen")
    if found is not None and _xcodegen_matches_range(found, ver_range):
        return found, None
    if sys.platform != "darwin":
        return None, f"APPLE-01: xcodegen ({ver_range.spec}) is not installed on this platform"

    cache_dir = _xcodegen_cache_dir()
    cached_bin = cache_dir / XCODEGEN_BUNDLE_BIN_REL
    if cached_bin.is_file() and os.access(cached_bin, os.X_OK) and _xcodegen_matches_range(str(cached_bin), ver_range):
        return str(cached_bin), None
    if not allow_download:
        return None, (
            f"APPLE-01: xcodegen ({ver_range.spec}) is required for Unpolar.xcodeproj drift verification"
        )

    cache_dir.mkdir(parents=True, exist_ok=True)
    with (cache_dir / ".download.lock").open("w", encoding="utf-8") as lock_fh:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
        if cached_bin.is_file() and os.access(cached_bin, os.X_OK) and _xcodegen_matches_range(str(cached_bin), ver_range):
            return str(cached_bin), None
        archive_path = cache_dir / f"xcodegen-{XCODEGEN_VERSION}.zip"
        try:
            with urllib.request.urlopen(XCODEGEN_ARCHIVE_URL, timeout=60) as resp:
                archive_path.write_bytes(resp.read())
            digest = hashlib.sha256(archive_path.read_bytes()).hexdigest()
            if digest != XCODEGEN_ARCHIVE_SHA256:
                archive_path.unlink(missing_ok=True)
                return None, (
                    f"APPLE-01: xcodegen {XCODEGEN_VERSION} archive SHA-256 mismatch "
                    f"(got {digest}, expected {XCODEGEN_ARCHIVE_SHA256})"
                )
            with zipfile.ZipFile(archive_path) as zf:
                for member in zf.infolist():
                    dest = (cache_dir / member.filename).resolve()
                    if not str(dest).startswith(str(cache_dir.resolve())):
                        return None, f"APPLE-01: unsafe archive path in xcodegen bundle: {member.filename}"
                zf.extractall(cache_dir)
            archive_path.unlink(missing_ok=True)
        except (OSError, http.client.HTTPException, zipfile.BadZipFile) as exc:
            archive_path.unlink(missing_ok=True)
            return None, f"APPLE-01: failed to fetch pinned xcodegen {XCODEGEN_VERSION}: {exc}"

        if not cached_bin.is_file():
            return None, f"APPLE-01: extracted xcodegen bundle missing {XCODEGEN_BUNDLE_BIN_REL}"
        cached_bin.chmod(cached_bin.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        if not _xcodegen_matches_range(str(cached_bin), ver_range):
            return None, (
                f"APPLE-01: downloaded xcodegen {XCODEGEN_VERSION} does not satisfy "
                f"toolchain.json range ({ver_range.spec})"
            )
        return str(cached_bin), None


def check_xcodeproj_drift(
    root: Path,
    *,
    require_tool: bool = False,
    allow_download: bool = True,
) -> list[str]:
    """Verify committed Unpolar.xcodeproj matches project.yml without drift."""
    spec_path = root / PROJECT_SPEC_REL
    proj_path = root / XCODEPROJ_REL
    if not spec_path.is_file():
        return [f"APPLE-01: missing {PROJECT_SPEC_REL.as_posix()}"]
    if not (proj_path / "project.pbxproj").is_file():
        return [f"APPLE-01: missing {PBXPROJ_REL.as_posix()}"]

    xcodegen_bin, tool_err = _resolve_xcodegen_bin(root, allow_download=allow_download)
    if xcodegen_bin is None:
        return [tool_err or "APPLE-01: xcodegen is required"] if require_tool else []

    with tempfile.TemporaryDirectory(prefix="unpolar-xcodegen-check-") as tmp:
        tmp_dir = Path(tmp)
        shutil.copy2(spec_path, tmp_dir / PROJECT_SPEC_REL)
        for child in root.iterdir():
            if child.name in {PROJECT_SPEC_REL.name, XCODEPROJ_REL.name, ".git", "build", ".venv"}:
                continue
            (tmp_dir / child.name).symlink_to(child)

        proc = _run(
            [xcodegen_bin, "generate", "--spec", PROJECT_SPEC_REL.name],
            cwd=tmp_dir,
            timeout=60,
        )
        if proc.returncode != 0:
            return [f"APPLE-01: xcodegen drift check failed: {(proc.stderr or proc.stdout).strip()}"]

        generated_proj = tmp_dir / XCODEPROJ_REL
        errors: list[str] = []
        gen_pbx = generated_proj / "project.pbxproj"
        cur_pbx = proj_path / "project.pbxproj"
        if not gen_pbx.is_file():
            return ["APPLE-01: xcodegen did not produce Unpolar.xcodeproj/project.pbxproj"]
        if gen_pbx.read_text(encoding="utf-8") != cur_pbx.read_text(encoding="utf-8"):
            errors.append(
                "APPLE-01: Unpolar.xcodeproj/project.pbxproj drifted from project.yml; run 'make generate-project'"
            )

        gen_schemes_dir = generated_proj / "xcshareddata" / "xcschemes"
        cur_schemes_dir = proj_path / "xcshareddata" / "xcschemes"
        gen_names = {p.name for p in gen_schemes_dir.glob("*.xcscheme")} if gen_schemes_dir.is_dir() else set()
        cur_names = {p.name for p in cur_schemes_dir.glob("*.xcscheme")} if cur_schemes_dir.is_dir() else set()
        if gen_names != cur_names:
            errors.append(
                f"APPLE-01: xcschemes drifted from project.yml (committed={sorted(cur_names)}, generated={sorted(gen_names)})"
            )
        for name in sorted(gen_names & cur_names):
            if (gen_schemes_dir / name).read_text(encoding="utf-8") != (cur_schemes_dir / name).read_text(encoding="utf-8"):
                errors.append(
                    f"APPLE-01: Unpolar.xcodeproj/xcshareddata/xcschemes/{name} drifted from project.yml; run 'make generate-project'"
                )
        return errors


def _select_ios_simulator_from_simctl(root: Path) -> tuple[str | None, str]:
    proc = _run(["xcrun", "simctl", "list", "devices", "available", "-j"], cwd=root, timeout=30)
    if proc.returncode != 0:
        return None, ""
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return None, ""

    gaming_tier_tokens = ("iPad Air", "iPad Pro", "iPad mini", "iPhone 16", "iPhone 17", "iPhone Air")
    candidates: list[tuple[tuple[int, int, int, int, int], str, str]] = []
    for runtime_id, devices in payload.get("devices", {}).items():
        if "SimRuntime.iOS-" not in runtime_id:
            continue
        ver_match = re.search(r"iOS-(\d+)-(\d+)(?:-(\d+))?", runtime_id)
        major = int(ver_match.group(1)) if ver_match else 0
        minor = int(ver_match.group(2)) if ver_match else 0
        patch = int(ver_match.group(3)) if (ver_match and ver_match.group(3)) else 0
        if major < 26:
            continue
        for dev in devices:
            if not dev.get("isAvailable", False):
                continue
            name = str(dev.get("name", ""))
            udid = str(dev.get("udid", ""))
            if not udid or not any(tok in name for tok in gaming_tier_tokens):
                continue
            is_ipad_air = 1 if "iPad Air" in name else 0
            is_ipad = 1 if "iPad" in name else 0
            ver_label = f"{major}.{minor}.{patch}" if patch else f"{major}.{minor}"
            candidates.append(((major, minor, patch, is_ipad_air, is_ipad), udid, f"{name} (iOS {ver_label})"))
    if not candidates:
        return None, ""
    candidates.sort(reverse=True)
    _, udid, label = candidates[0]
    return udid, label


def _select_ios_simulator_udid(root: Path) -> tuple[str | None, str, str | None]:
    dest_re = re.compile(
        r"\{\s*platform:iOS Simulator,(?:\s*arch:[^,]+,)?\s*id:([^,]+),\s*OS:(\d+)\.(\d+)(?:\.(\d+))?,\s*name:([^}]+?)\s*\}"
    )
    last_tail = ""
    for attempt in range(SIMULATOR_DISCOVERY_ATTEMPTS):
        proc = _run(
            [
                "xcodebuild",
                "-project",
                str(root / XCODEPROJ_REL),
                "-scheme",
                "UnpolarIOS",
                "-showdestinations",
            ],
            cwd=root,
            timeout=60,
        )
        if proc.returncode != 0:
            return None, "", f"APPLE-01: xcodebuild -showdestinations failed: {proc.stderr.strip()}"

        candidates: list[tuple[tuple[int, int, int, int, int], str, str]] = []
        combined = f"{proc.stdout}\n{proc.stderr}"
        for line in combined.splitlines():
            match = dest_re.search(line)
            if not match:
                continue
            udid = match.group(1).strip()
            if "placeholder" in udid.lower():
                continue
            major = int(match.group(2))
            minor = int(match.group(3))
            patch = int(match.group(4)) if match.group(4) is not None else 0
            name = match.group(5).strip()
            if major < 26:
                continue
            is_ipad_air = 1 if "iPad Air" in name else 0
            is_ipad = 1 if "iPad" in name else 0
            ver_label = f"{major}.{minor}.{patch}" if patch else f"{major}.{minor}"
            candidates.append(((major, minor, patch, is_ipad_air, is_ipad), udid, f"{name} (iOS {ver_label})"))

        if candidates:
            candidates.sort(reverse=True)
            _, udid, label = candidates[0]
            return udid, label, None

        fallback_udid, fallback_label = _select_ios_simulator_from_simctl(root)
        if fallback_udid is not None:
            return fallback_udid, fallback_label, None

        last_tail = "\n".join(combined.strip().splitlines()[-15:])
        if attempt < SIMULATOR_DISCOVERY_ATTEMPTS - 1:
            time.sleep(10.0)

    return (
        None,
        "",
        f"APPLE-01: no eligible iOS 26+ simulator found via xcodebuild -showdestinations or simctl:\n{last_tail}",
    )


def _macos_screen_is_locked(root: Path) -> bool:
    """Return True when the local macOS GUI console session is screen-locked."""
    proc = _run(["ioreg", "-n", "Root", "-d1", "-a"], cwd=root, timeout=10)
    if proc.returncode != 0 or not proc.stdout:
        return False
    try:
        data = plistlib.loads(proc.stdout.encode("utf-8", errors="ignore"))
    except (plistlib.InvalidFileException, ValueError):
        return False
    entries = data.get("IOConsoleUsers", []) if isinstance(data, dict) else []
    return any(isinstance(entry, dict) and entry.get("CGSSessionScreenIsLocked") is True for entry in entries)


def _macos_automation_mode_ready(root: Path) -> bool:
    """Return True when macOS XCUITest can run non-interactively without a Touch ID / password prompt."""
    if os.environ.get("CI", "").lower() == "true":
        return True
    if shutil.which("automationmodetool") is None or _macos_screen_is_locked(root):
        return False
    proc = _run(["automationmodetool"], cwd=root, timeout=10)
    combined = f"{proc.stdout}\n{proc.stderr}".lower()
    return "does not require user authentication" in combined or "automation mode is enabled" in combined


def _run_direct_macos_launch_smoke(app_bundle: Path) -> list[str]:
    """Launch built macOS Unpolar.app directly with Debug fixture override and verify inertness."""
    exe = app_bundle / "Contents" / "MacOS" / "Unpolar"
    if not exe.is_file():
        return [f"APPLE-01: missing macOS executable for direct launch smoke: {exe}"]
    with tempfile.TemporaryDirectory(prefix="unpolar-macos-smoke-") as tmp:
        tmp_path = Path(tmp)
        proc = subprocess.Popen(
            [str(exe), "--unpolar-fixture-mode", "--unpolar-app-group-temp-dir", str(tmp_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        try:
            time.sleep(2.0)
            if proc.poll() is not None:
                _, err_bytes = proc.communicate(timeout=5)
                err_txt = err_bytes.decode("utf-8", errors="replace").strip()
                return [f"APPLE-01: macOS Unpolar.app exited unexpectedly ({proc.returncode}): {err_txt}"]
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)

        leftover = [str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*")]
        if leftover:
            return [f"REL-01: macOS inert launch wrote files into App Group fixture container: {leftover}"]
    return []


def _inspect_binary_linkage_and_arch(
    binary: Path,
    *,
    expect_arm64_only: bool,
    expect_rpath_framework: bool = False,
    forbid_debug_fixture_strings: bool = False,
) -> list[str]:
    if not binary.is_file():
        return [f"APPLE-01: expected built binary missing: {binary.name}"]
    errors: list[str] = []

    targets_to_scan = [binary]
    debug_dylib = binary.parent / f"{binary.name}.debug.dylib"
    if debug_dylib.is_file():
        targets_to_scan.append(debug_dylib)

    combined_otool = ""
    for item in targets_to_scan:
        if expect_arm64_only:
            file_proc = _run(["file", str(item)], cwd=item.parent, timeout=15)
            if "arm64" not in file_proc.stdout or "x86_64" in file_proc.stdout:
                errors.append(f"DEV-01: {item.name} is not arm64-only: {file_proc.stdout.strip()}")

        otool_proc = _run(["otool", "-L", str(item)], cwd=item.parent, timeout=15)
        if otool_proc.returncode != 0:
            errors.append(f"APPLE-01: otool -L failed for {item.name}: {otool_proc.stderr.strip()}")
        else:
            combined_otool += f"\n{otool_proc.stdout}"
            for marker in FORBIDDEN_LINK_MARKERS:
                if marker in otool_proc.stdout:
                    errors.append(f"REL-01: {item.name} links forbidden framework '{marker}'")

        nm_proc = _run(["nm", "-u", str(item)], cwd=item.parent, timeout=15)
        if nm_proc.returncode != 0:
            errors.append(f"APPLE-01: nm -u failed for {item.name}: {nm_proc.stderr.strip()}")
        else:
            for label, pat in FORBIDDEN_SYMBOL_PATTERNS:
                if pat.search(nm_proc.stdout):
                    errors.append(f"REL-01: {item.name} references forbidden symbol ({label})")

        if forbid_debug_fixture_strings:
            str_proc = _run(["strings", str(item)], cwd=item.parent, timeout=15)
            if str_proc.returncode != 0:
                errors.append(f"APPLE-01: strings failed for {item.name}: {str_proc.stderr.strip()}")
            else:
                for token in ("--unpolar-fixture-mode", "--unpolar-app-group-temp-dir"):
                    if token in str_proc.stdout:
                        errors.append(f"REL-01: Release binary {item.name} leaked Debug fixture token '{token}'")

    if expect_rpath_framework and "@rpath/UnpolarBundledModel.framework" not in combined_otool:
        errors.append(f"APPLE-01: {binary.name} does not link @rpath/UnpolarBundledModel.framework")
    return errors


def _inspect_signed_entitlements(
    bundle: Path,
    *,
    allowed_keys: frozenset[str],
    require_sandbox: bool,
) -> list[str]:
    proc = _run(["codesign", "-d", "--entitlements", "-", "--xml", str(bundle)], cwd=bundle.parent, timeout=15)
    if proc.returncode != 0 or not proc.stdout.strip():
        return [f"APPLE-01: codesign entitlement inspection failed for {bundle.name}: {proc.stderr.strip()}"]
    try:
        ent = plistlib.loads(proc.stdout.encode("utf-8"))
    except (plistlib.InvalidFileException, ValueError) as exc:
        return [f"APPLE-01: failed to parse signed entitlements for {bundle.name}: {exc}"]
    if not isinstance(ent, dict):
        return [f"APPLE-01: signed entitlements for {bundle.name} is not a dict"]

    errors: list[str] = []
    unexpected = sorted(set(ent.keys()) - allowed_keys)
    if unexpected:
        errors.append(f"REL-01: {bundle.name} has disallowed signed entitlement keys: {unexpected}")
    mach_exc = ent.get("com.apple.security.temporary-exception.mach-lookup.global-name")
    if isinstance(mach_exc, list):
        bad_mach = sorted(str(s) for s in mach_exc if str(s) not in MACOS_DEBUG_ALLOWED_MACH_EXCEPTIONS)
        if bad_mach:
            errors.append(f"REL-01: {bundle.name} has disallowed mach-lookup exceptions: {bad_mach}")
    if require_sandbox and ent.get("com.apple.security.app-sandbox") is not True:
        errors.append(f"SEC-01: {bundle.name} missing com.apple.security.app-sandbox = true")
    if "com.apple.security.application-groups" not in ent:
        errors.append(f"APPLE-01: {bundle.name} missing com.apple.security.application-groups entitlement")
    return errors


def _inspect_macho_entitlements(
    binary: Path,
    *,
    allowed_keys: frozenset[str],
    expected_groups: list[str],
) -> list[str]:
    """Parse iOS Simulator entitlements embedded in Mach-O __TEXT,__entitlements section."""
    proc = _run(["otool", "-arch", "arm64", "-X", "-s", "__TEXT", "__entitlements", str(binary)], cwd=binary.parent, timeout=15)
    if proc.returncode != 0:
        return [f"APPLE-01: otool __TEXT,__entitlements failed for {binary.name}: {proc.stderr.strip()}"]
    raw = bytearray()
    for line in proc.stdout.splitlines():
        parts = line.strip().split("\t", 1)
        if len(parts) != 2:
            continue
        for tok in parts[1].split():
            if len(tok) == 2:
                raw.append(int(tok, 16))
            elif len(tok) % 2 == 0:
                raw.extend(bytes.fromhex(tok)[::-1])
    data = bytes(raw).rstrip(b"\x00")
    if not data:
        return [f"APPLE-01: {binary.name} missing embedded __TEXT,__entitlements plist"]
    try:
        ent = plistlib.loads(data)
    except (plistlib.InvalidFileException, ValueError) as exc:
        return [f"APPLE-01: failed to parse Mach-O entitlements in {binary.name}: {exc}"]
    if not isinstance(ent, dict):
        return [f"APPLE-01: Mach-O entitlements in {binary.name} is not a dict"]

    errors: list[str] = []
    unexpected = sorted(set(ent.keys()) - allowed_keys)
    if unexpected:
        errors.append(f"REL-01: {binary.name} has disallowed embedded iOS entitlement keys: {unexpected}")
    if ent.get("com.apple.security.application-groups") != expected_groups:
        errors.append(
            f"APPLE-01: {binary.name} embedded application-groups="
            f"{ent.get('com.apple.security.application-groups')!r}, expected {expected_groups!r}"
        )
    return errors


def _inspect_plist_values(plist_path: Path, expected: dict[str, Any]) -> list[str]:
    if not plist_path.is_file():
        return [f"APPLE-01: missing built Info.plist at {plist_path}"]
    data = plistlib.loads(plist_path.read_bytes())
    errors: list[str] = []
    for key, exp_val in expected.items():
        if data.get(key) != exp_val:
            errors.append(f"APPLE-01: {plist_path.parent.name} Info.plist {key}={data.get(key)!r}, expected {exp_val!r}")
    return errors


def _inspect_macos_products(products_dir: Path, *, is_release: bool) -> list[str]:
    app = products_dir / "Unpolar.app"
    ext = app / "Contents" / "PlugIns" / "UnpolarSafariExtension.appex"
    xpc = app / "Contents" / "XPCServices" / "app.unpolar.macos.inference-xpc.xpc"
    fw = app / "Contents" / "Frameworks" / "UnpolarBundledModel.framework"

    errors: list[str] = []
    for req_bundle in (app, ext, xpc, fw):
        if not req_bundle.is_dir():
            errors.append(f"APPLE-01: missing built macOS bundle {req_bundle.name} in {products_dir.name}")
    if errors:
        return errors

    if (ext / "Contents" / "Frameworks").exists():
        errors.append("ITMS-90206: macOS .appex must not contain nested Frameworks/")
    if (xpc / "Contents" / "Frameworks").exists():
        errors.append("ITMS-90206: macOS .xpc must not contain nested Frameworks/")
    if not (fw / "Versions" / "A" / "Resources" / "BundledModelManifest.json").is_file():
        errors.append("APPLE-01: macOS UnpolarBundledModel.framework missing Versions/A/Resources/BundledModelManifest.json")
    for gguf in app.rglob("*.gguf"):
        errors.append(f"REL-01: unscheduled model weight in macOS skeleton product: {gguf.name}")

    allowed_ent = MACOS_RELEASE_ALLOWED_ENTITLEMENTS if is_release else MACOS_DEBUG_ALLOWED_ENTITLEMENTS
    for bundle in (app, ext, xpc):
        errors.extend(_inspect_signed_entitlements(bundle, allowed_keys=allowed_ent, require_sandbox=True))

    errors.extend(
        _inspect_binary_linkage_and_arch(
            app / "Contents" / "MacOS" / "Unpolar",
            expect_arm64_only=True,
            forbid_debug_fixture_strings=is_release,
        )
    )
    errors.extend(
        _inspect_binary_linkage_and_arch(
            ext / "Contents" / "MacOS" / "UnpolarSafariExtension",
            expect_arm64_only=True,
            expect_rpath_framework=True,
            forbid_debug_fixture_strings=is_release,
        )
    )
    errors.extend(
        _inspect_binary_linkage_and_arch(
            xpc / "Contents" / "MacOS" / "app.unpolar.macos.inference-xpc",
            expect_arm64_only=True,
            expect_rpath_framework=True,
            forbid_debug_fixture_strings=is_release,
        )
    )
    errors.extend(
        _inspect_binary_linkage_and_arch(
            fw / "Versions" / "A" / "UnpolarBundledModel",
            expect_arm64_only=True,
        )
    )

    errors.extend(
        _inspect_plist_values(
            app / "Contents" / "Info.plist",
            {
                "CFBundleIdentifier": "app.unpolar.macos",
                "ITSAppUsesNonExemptEncryption": False,
                "LSApplicationCategoryType": "public.app-category.utilities",
                "LSMinimumSystemVersion": "26.0",
            },
        )
    )
    errors.extend(
        _inspect_plist_values(
            ext / "Contents" / "Info.plist",
            {
                "CFBundleIdentifier": "app.unpolar.macos.safari",
                "ITSAppUsesNonExemptEncryption": False,
            },
        )
    )
    errors.extend(
        _inspect_plist_values(
            xpc / "Contents" / "Info.plist",
            {
                "CFBundleIdentifier": "app.unpolar.macos.inference-xpc",
                "CFBundlePackageType": "XPC!",
                "ITSAppUsesNonExemptEncryption": False,
            },
        )
    )
    for priv in (
        app / "Contents" / "Resources" / "PrivacyInfo.xcprivacy",
        ext / "Contents" / "Resources" / "PrivacyInfo.xcprivacy",
        xpc / "Contents" / "Resources" / "PrivacyInfo.xcprivacy",
        fw / "Versions" / "A" / "Resources" / "PrivacyInfo.xcprivacy",
    ):
        if not priv.is_file():
            errors.append(f"APPLE-01: missing built PrivacyInfo.xcprivacy at {priv.relative_to(app)}")
    for lproj in ("en.lproj", "pl.lproj"):
        if not (app / "Contents" / "Resources" / lproj).is_dir():
            errors.append(f"APPLE-01: missing compiled localization '{lproj}' in macOS Unpolar.app")
    return errors


def _inspect_ios_products(products_dir: Path, *, is_release: bool) -> list[str]:
    app = products_dir / "Unpolar.app"
    ext = app / "PlugIns" / "UnpolarSafariExtension.appex"
    fw = app / "Frameworks" / "UnpolarBundledModel.framework"

    errors: list[str] = []
    for req_bundle in (app, ext, fw):
        if not req_bundle.is_dir():
            errors.append(f"APPLE-01: missing built iOS bundle {req_bundle.name} in {products_dir.name}")
    if errors:
        return errors

    if (ext / "Frameworks").exists():
        errors.append("ITMS-90206: iOS .appex must not contain nested Frameworks/")
    if not (fw / "BundledModelManifest.json").is_file():
        errors.append("APPLE-01: iOS UnpolarBundledModel.framework missing BundledModelManifest.json")
    for gguf in app.rglob("*.gguf"):
        errors.append(f"REL-01: unscheduled model weight in iOS skeleton product: {gguf.name}")

    for ios_bin in (app / "Unpolar", ext / "UnpolarSafariExtension"):
        errors.extend(
            _inspect_macho_entitlements(
                ios_bin,
                allowed_keys=IOS_MACHO_ALLOWED_ENTITLEMENTS,
                expected_groups=["group.app.unpolar.shared"],
            )
        )

    errors.extend(
        _inspect_binary_linkage_and_arch(
            app / "Unpolar",
            expect_arm64_only=False,
            forbid_debug_fixture_strings=is_release,
        )
    )
    errors.extend(
        _inspect_binary_linkage_and_arch(
            ext / "UnpolarSafariExtension",
            expect_arm64_only=False,
            expect_rpath_framework=True,
            forbid_debug_fixture_strings=is_release,
        )
    )
    errors.extend(
        _inspect_plist_values(
            app / "Info.plist",
            {
                "CFBundleIdentifier": "app.unpolar.ios",
                "ITSAppUsesNonExemptEncryption": False,
                "MinimumOSVersion": "26.0",
                "UIRequiredDeviceCapabilities": ["iphone-performance-gaming-tier"],
            },
        )
    )
    errors.extend(
        _inspect_plist_values(
            ext / "Info.plist",
            {
                "CFBundleIdentifier": "app.unpolar.ios.safari",
                "ITSAppUsesNonExemptEncryption": False,
            },
        )
    )
    for priv in (
        app / "PrivacyInfo.xcprivacy",
        ext / "PrivacyInfo.xcprivacy",
        fw / "PrivacyInfo.xcprivacy",
    ):
        if not priv.is_file():
            errors.append(f"APPLE-01: missing built PrivacyInfo.xcprivacy in {priv.parent.name}")
    for lproj in ("en.lproj", "pl.lproj"):
        if not (app / lproj).is_dir():
            errors.append(f"APPLE-01: missing compiled localization '{lproj}' in iOS Unpolar.app")
    return errors


def _scan_shared_settings_and_logs(root: Path, log_chunks: list[str]) -> list[str]:
    errors: list[str] = []
    shared_files = [
        root / PROJECT_SPEC_REL,
        root / PBXPROJ_REL,
        *sorted((root / XCODEPROJ_REL / "xcshareddata" / "xcschemes").glob("*.xcscheme")),
    ]
    for path in shared_files:
        if not path.is_file():
            continue
        hits = scan_private_signing_identities(path.read_text(encoding="utf-8", errors="replace"))
        if hits:
            errors.append(f"APPLE-01 (A1): private signing identity in {path.relative_to(root).as_posix()}: {hits}")

    for mac_plist_rel in MACOS_SOURCE_PLISTS:
        plist_path = root / mac_plist_rel
        if plist_path.is_file() and "TeamIdentifierPrefix" in plist_path.read_text(encoding="utf-8", errors="replace"):
            errors.append(f"APPLE-01: source {mac_plist_rel} contains forbidden TeamIdentifierPrefix")

    for idx, chunk in enumerate(log_chunks, start=1):
        hits = scan_private_signing_identities(chunk)
        if hits:
            errors.append(f"APPLE-01 (A1): private signing identity leaked in xcodebuild log #{idx}: {hits}")
    return errors


def _format_command_failure_excerpt(combined: str) -> str:
    lines = combined.strip().splitlines()
    diag = [
        ln
        for ln in lines
        if any(tok in ln for tok in ("Test Case", "failed (", "XCTAssert", "error:", "Failing tests:", "Assertion"))
    ][-25:]
    tail = lines[-20:]
    return "\n".join(dict.fromkeys([*diag, *tail]))


def check_apple(root: Path, *, derived_data: Path | None = None) -> AppleVerifyResult:
    """Run native Apple drift check, Debug/Release builds, Swift Testing + XCUITest, and product audits."""
    if sys.platform != "darwin":
        return AppleVerifyResult(
            errors=("APPLE-01: check-apple requires macOS (darwin) with full Xcode",),
            summary="",
            simulator_destination="",
            derived_data="",
        )

    errors = check_xcodeproj_drift(root, require_tool=True, allow_download=True)
    if errors:
        return AppleVerifyResult(tuple(errors), "", "", "")

    dd = derived_data or resolve_apple_build_root(root)
    dd.mkdir(parents=True, exist_ok=True)
    proj = str(root / XCODEPROJ_REL)

    run_macos_xcuitest = _macos_automation_mode_ready(root)
    macos_commands: list[tuple[str, list[str]]] = []
    if run_macos_xcuitest:
        macos_skip_flags = [
            f"-skip-testing:UnpolarMacOSUITests/{bench}" for bench in DEVICE_ONLY_PERF_BENCHMARKS
        ]
        macos_commands.append(
            (
                "macOS Debug test (unit + XCUITest)",
                [
                    "xcodebuild", "-project", proj, "-scheme", "UnpolarMacOS",
                    "-configuration", "Debug", "-destination", "platform=macOS,arch=arm64",
                    "-derivedDataPath", str(dd), *macos_skip_flags, "test",
                ],
            )
        )
    else:
        macos_commands.append(
            (
                "macOS Debug build-for-testing (unit + XCUITest)",
                [
                    "xcodebuild", "-project", proj, "-scheme", "UnpolarMacOS",
                    "-configuration", "Debug", "-destination", "platform=macOS,arch=arm64",
                    "-derivedDataPath", str(dd), "build-for-testing",
                ],
            )
        )
        macos_commands.append(
            (
                "macOS Debug unit tests (Swift Testing)",
                [
                    "xcodebuild", "-project", proj, "-scheme", "UnpolarMacOS",
                    "-configuration", "Debug", "-destination", "platform=macOS,arch=arm64",
                    "-derivedDataPath", str(dd), "test-without-building",
                    "-only-testing:UnpolarMacOSTests",
                ],
            )
        )
    macos_commands.append(
        (
            "macOS Release build",
            [
                "xcodebuild", "-project", proj, "-scheme", "UnpolarMacOS",
                "-configuration", "Release", "-destination", "platform=macOS,arch=arm64",
                "-derivedDataPath", str(dd), "build",
            ],
        )
    )

    log_chunks: list[str] = []
    for label, cmd in macos_commands:
        proc = _run(cmd, cwd=root, timeout=360)
        combined = f"{proc.stdout}\n{proc.stderr}"
        log_chunks.append(combined)
        if proc.returncode != 0:
            excerpt = _format_command_failure_excerpt(combined)
            errors.append(f"APPLE-01: {label} failed (exit {proc.returncode}):\n{excerpt}")
            return AppleVerifyResult(tuple(errors), "", "", str(dd))

    # Select iOS Simulator after macOS builds so CoreSimulatorService has warmed up on fresh CI VMs.
    sim_udid, sim_label, sim_err = _select_ios_simulator_udid(root)
    if sim_err or sim_udid is None:
        return AppleVerifyResult((sim_err or "APPLE-01: no iOS Simulator available",), "", "", str(dd))

    ios_skip_flags = [
        f"-skip-testing:UnpolarIOSUITests/{bench}" for bench in DEVICE_ONLY_PERF_BENCHMARKS
    ]
    ios_commands: list[tuple[str, list[str], int]] = [
        (
            f"iOS Simulator Debug test ({sim_label})",
            [
                "xcodebuild", "-project", proj, "-scheme", "UnpolarIOS",
                "-configuration", "Debug", "-destination", f"platform=iOS Simulator,id={sim_udid}",
                "-derivedDataPath", str(dd), *ios_skip_flags, "test",
            ],
            IOS_SIMULATOR_TEST_TIMEOUT_SECS,
        ),
        (
            "iOS Simulator Release build",
            [
                "xcodebuild", "-project", proj, "-scheme", "UnpolarIOS",
                "-configuration", "Release", "-destination", "generic/platform=iOS Simulator",
                "-derivedDataPath", str(dd), "build",
            ],
            360,
        ),
    ]

    for label, cmd, cmd_timeout in ios_commands:
        proc = _run(cmd, cwd=root, timeout=cmd_timeout)
        combined = f"{proc.stdout}\n{proc.stderr}"
        log_chunks.append(combined)
        if proc.returncode != 0:
            excerpt = _format_command_failure_excerpt(combined)
            errors.append(f"APPLE-01: {label} failed (exit {proc.returncode}):\n{excerpt}")
            return AppleVerifyResult(tuple(errors), "", sim_label, str(dd))

    products = dd / "Build" / "Products"
    if not run_macos_xcuitest:
        ui_runner = products / "Debug" / "UnpolarMacOSUITests-Runner.app"
        if not ui_runner.is_dir():
            errors.append(f"APPLE-01: expected macOS XCUITest runner bundle missing: {ui_runner.name}")
        errors.extend(_run_direct_macos_launch_smoke(products / "Debug" / "Unpolar.app"))

    errors.extend(_inspect_macos_products(products / "Debug", is_release=False))
    errors.extend(_inspect_macos_products(products / "Release", is_release=True))
    errors.extend(_inspect_ios_products(products / "Debug-iphonesimulator", is_release=False))
    errors.extend(_inspect_ios_products(products / "Release-iphonesimulator", is_release=True))
    errors.extend(_scan_shared_settings_and_logs(root, log_chunks))

    if errors:
        return AppleVerifyResult(tuple(errors), "", sim_label, str(dd))

    macos_ui_note = (
        "macOS Swift Testing + XCUITest passed"
        if run_macos_xcuitest
        else "macOS Swift Testing + direct Unpolar.app launch smoke passed (XCUITest built; skipped locally while screen is locked or Automation Mode requires interactive auth)"
    )
    return AppleVerifyResult(
        errors=(),
        summary=(
            f"APPLE-01: OK (macOS Debug+Release & iOS Simulator Debug+Release [{sim_label}] built with "
            f"warnings as errors; iOS Swift Testing + XCUITest passed; {macos_ui_note}; "
            "XcodeGen drift, binaries, Mach-O/codesign entitlements, and logs verified)"
        ),
        simulator_destination=sim_label,
        derived_data=str(dd),
    )
