"""Native Apple build, test, binary, entitlement, and project-drift verification (Task 018, B1-B3, A1)."""

from __future__ import annotations

import json
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PROJECT_SPEC_REL = Path("project.yml")
XCODEPROJ_REL = Path("Unpolar.xcodeproj")
PBXPROJ_REL = XCODEPROJ_REL / "project.pbxproj"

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


@dataclass(frozen=True)
class AppleVerifyResult:
    """Structured outcome from running check-apple verification."""

    errors: tuple[str, ...]
    summary: str
    simulator_destination: str
    derived_data: str


def _run(cmd: list[str], *, cwd: Path, timeout: int = 600) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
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


def check_xcodeproj_drift(root: Path) -> list[str]:
    """Verify committed Unpolar.xcodeproj matches project.yml without drift when xcodegen is installed."""
    spec_path = root / PROJECT_SPEC_REL
    proj_path = root / XCODEPROJ_REL
    if not spec_path.is_file():
        return [f"APPLE-01: missing {PROJECT_SPEC_REL.as_posix()}"]
    if not (proj_path / "project.pbxproj").is_file():
        return [f"APPLE-01: missing {PBXPROJ_REL.as_posix()}"]
    if shutil.which("xcodegen") is None:
        return []

    with tempfile.TemporaryDirectory(prefix="unpolar-xcodegen-check-") as tmp:
        tmp_dir = Path(tmp)
        shutil.copy2(spec_path, tmp_dir / PROJECT_SPEC_REL)
        for child in root.iterdir():
            if child.name in {PROJECT_SPEC_REL.name, XCODEPROJ_REL.name, ".git", "build", ".venv"}:
                continue
            (tmp_dir / child.name).symlink_to(child)

        proc = _run(
            ["xcodegen", "generate", "--spec", PROJECT_SPEC_REL.name],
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


def _select_ios_simulator_udid(root: Path) -> tuple[str | None, str, str | None]:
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

    dest_re = re.compile(
        r"\{\s*platform:iOS Simulator,\s*arch:[^,]+,\s*id:([^,]+),\s*OS:(\d+)\.(\d+),\s*name:([^}]+?)\s*\}"
    )
    candidates: list[tuple[tuple[int, int, int, int], str, str]] = []
    for line in f"{proc.stdout}\n{proc.stderr}".splitlines():
        match = dest_re.search(line)
        if not match:
            continue
        udid = match.group(1).strip()
        if "placeholder" in udid.lower():
            continue
        major = int(match.group(2))
        minor = int(match.group(3))
        name = match.group(4).strip()
        if major < 26:
            continue
        is_ipad_air = 1 if "iPad Air" in name else 0
        is_ipad = 1 if "iPad" in name else 0
        candidates.append(((major, minor, is_ipad_air, is_ipad), udid, f"{name} (iOS {major}.{minor})"))

    if not candidates:
        return None, "", "APPLE-01: no eligible iOS 26+ simulator found via xcodebuild -showdestinations"
    candidates.sort(reverse=True)
    _, udid, label = candidates[0]
    return udid, label, None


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
            errors.append(f"APPLE-01: otool -L failed for {item.name}")
        else:
            combined_otool += f"\n{otool_proc.stdout}"
            for marker in FORBIDDEN_LINK_MARKERS:
                if marker in otool_proc.stdout:
                    errors.append(f"REL-01: {item.name} links forbidden framework '{marker}'")

        nm_proc = _run(["nm", "-u", str(item)], cwd=item.parent, timeout=15)
        if nm_proc.returncode == 0:
            for label, pat in FORBIDDEN_SYMBOL_PATTERNS:
                if pat.search(nm_proc.stdout):
                    errors.append(f"REL-01: {item.name} references forbidden symbol ({label})")

        if forbid_debug_fixture_strings:
            str_proc = _run(["strings", str(item)], cwd=item.parent, timeout=15)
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
    proc = _run(["codesign", "-d", "--entitlements", ":-", str(bundle)], cwd=bundle.parent, timeout=15)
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


def _inspect_plist_values(plist_path: Path, expected: dict[str, Any], *, forbid_team_prefix: bool = False) -> list[str]:
    if not plist_path.is_file():
        return [f"APPLE-01: missing built Info.plist at {plist_path}"]
    raw = plist_path.read_bytes()
    if forbid_team_prefix and b"TeamIdentifierPrefix" in raw:
        return [f"APPLE-01: {plist_path} contains forbidden TeamIdentifierPrefix"]
    data = plistlib.loads(raw)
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
            forbid_team_prefix=True,
        )
    )
    errors.extend(
        _inspect_plist_values(
            ext / "Contents" / "Info.plist",
            {
                "CFBundleIdentifier": "app.unpolar.macos.safari",
                "ITSAppUsesNonExemptEncryption": False,
            },
            forbid_team_prefix=True,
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
            forbid_team_prefix=True,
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

    for idx, chunk in enumerate(log_chunks, start=1):
        hits = scan_private_signing_identities(chunk)
        if hits:
            errors.append(f"APPLE-01 (A1): private signing identity leaked in xcodebuild log #{idx}: {hits}")
    return errors


def check_apple(root: Path, *, derived_data: Path | None = None) -> AppleVerifyResult:
    """Run native Apple drift check, Debug/Release builds, Swift Testing + XCUITest, and product audits."""
    if sys.platform != "darwin":
        return AppleVerifyResult(
            errors=("APPLE-01: check-apple requires macOS (darwin) with full Xcode",),
            summary="",
            simulator_destination="",
            derived_data="",
        )

    errors = check_xcodeproj_drift(root)
    if errors:
        return AppleVerifyResult(tuple(errors), "", "", "")

    dd = derived_data or resolve_apple_build_root(root)
    dd.mkdir(parents=True, exist_ok=True)
    proj = str(root / XCODEPROJ_REL)

    sim_udid, sim_label, sim_err = _select_ios_simulator_udid(root)
    if sim_err or sim_udid is None:
        return AppleVerifyResult((sim_err or "APPLE-01: no iOS Simulator available",), "", "", str(dd))

    commands: list[tuple[str, list[str]]] = [
        (
            "macOS Debug test",
            [
                "xcodebuild", "-project", proj, "-scheme", "UnpolarMacOS",
                "-configuration", "Debug", "-destination", "platform=macOS,arch=arm64",
                "-derivedDataPath", str(dd), "test",
            ],
        ),
        (
            "macOS Release build",
            [
                "xcodebuild", "-project", proj, "-scheme", "UnpolarMacOS",
                "-configuration", "Release", "-destination", "platform=macOS,arch=arm64",
                "-derivedDataPath", str(dd), "build",
            ],
        ),
        (
            f"iOS Simulator Debug test ({sim_label})",
            [
                "xcodebuild", "-project", proj, "-scheme", "UnpolarIOS",
                "-configuration", "Debug", "-destination", f"platform=iOS Simulator,id={sim_udid}",
                "-derivedDataPath", str(dd), "test",
            ],
        ),
        (
            "iOS Simulator Release build",
            [
                "xcodebuild", "-project", proj, "-scheme", "UnpolarIOS",
                "-configuration", "Release", "-destination", "generic/platform=iOS Simulator",
                "-derivedDataPath", str(dd), "build",
            ],
        ),
    ]

    log_chunks: list[str] = []
    for label, cmd in commands:
        proc = _run(cmd, cwd=root, timeout=600)
        combined = f"{proc.stdout}\n{proc.stderr}"
        log_chunks.append(combined)
        if proc.returncode != 0:
            tail = "\n".join(combined.strip().splitlines()[-20:])
            errors.append(f"APPLE-01: {label} failed (exit {proc.returncode}):\n{tail}")
            return AppleVerifyResult(tuple(errors), "", sim_label, str(dd))

    products = dd / "Build" / "Products"
    errors.extend(_inspect_macos_products(products / "Debug", is_release=False))
    errors.extend(_inspect_macos_products(products / "Release", is_release=True))
    errors.extend(_inspect_ios_products(products / "Debug-iphonesimulator", is_release=False))
    errors.extend(_inspect_ios_products(products / "Release-iphonesimulator", is_release=True))
    errors.extend(_scan_shared_settings_and_logs(root, log_chunks))

    if errors:
        return AppleVerifyResult(tuple(errors), "", sim_label, str(dd))
    return AppleVerifyResult(
        errors=(),
        summary=(
            f"APPLE-01: OK (macOS Debug+Release & iOS Simulator Debug+Release [{sim_label}] built with "
            "warnings as errors, Swift Testing + XCUITest passed, binaries/entitlements/logs verified)"
        ),
        simulator_destination=sim_label,
        derived_data=str(dd),
    )
