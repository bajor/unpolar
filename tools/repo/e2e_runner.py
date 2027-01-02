"""Local pre-push npx e2e selection and iOS/macOS runner (SMK-02, ADR-0078, ADR-0079, tasks 041b, 041c)."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .affected import select_affected
from .apple_verify import (
    PROJECT_SPEC_REL,
    XCODEPROJ_REL,
    _macos_screen_is_locked,
    _select_ios_simulator_from_simctl,
    _select_ios_simulator_udid,
    check_xcodeproj_drift,
    resolve_apple_build_root,
)
from .bundled_models import prepare_bundled_models_for_apple
from .git_ops import list_changed_files_strict, match_glob, normalize_rel_path, run_git
from .ownership import classify_path, load_module_registry
from .web_extension import build_and_check_web_extension

E2E_CONFIG_REL = "e2e.config.ts"
E2E_HELPERS_PREFIX = "tests/e2e/helpers/"
E2E_IOS_PREFIX = "tests/e2e/ios/"
E2E_MACOS_PREFIX = "tests/e2e/macos/"
DEFAULT_CACHE_DIR = ".e2e/cache"
XCODEBUILD_TIMEOUT_SECS = 600
E2E_DOCTOR_TIMEOUT_SECS = 120
E2E_RUN_TIMEOUT_SECS = 900

SHARED_APP_HARNESS_ROOT_FILES: frozenset[str] = frozenset(
    {
        "e2e.config.ts",
        "project.yml",
        "Package.swift",
        "Package.resolved",
    }
)
SHARED_APP_HARNESS_ROOT_GLOBS: tuple[str, ...] = ("*.xcodeproj/**",)
SWIFT_ROOT_TRIGGERS: frozenset[str] = frozenset(
    {
        "Package.swift",
        "Package.resolved",
        ".swift-format",
        ".swiftlint.yml",
    }
)
APPLE_XCODE_ROOT_TRIGGERS: frozenset[str] = frozenset({"project.yml"})
APPLE_XCODE_MODULE_IDS: frozenset[str] = frozenset(
    {"platform-apple", "platform-apple-ios", "platform-apple-macos", "platform-web-extension"}
)
MODEL_ROOT_TRIGGERS: frozenset[str] = frozenset({"perf/bundled-models.lock.json"})
MODEL_MODULE_IDS: frozenset[str] = frozenset({"model-management", "perf"})


@dataclass(frozen=True)
class PrePushAppleSelection:
    """Change-scoped selection for macOS pre-push Apple/Swift/model checks."""

    changed_files: tuple[str, ...]
    run_swift: bool
    run_apple: bool
    run_models: bool
    swift_reasons: tuple[str, ...]
    apple_reasons: tuple[str, ...]
    model_reasons: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        """Serialize selection for deterministic JSON inspection and unit tests."""
        return {
            "changed_files": list(self.changed_files),
            "run_swift": self.run_swift,
            "run_apple": self.run_apple,
            "run_models": self.run_models,
            "swift_reasons": list(self.swift_reasons),
            "apple_reasons": list(self.apple_reasons),
            "model_reasons": list(self.model_reasons),
        }


@dataclass(frozen=True)
class E2ESelection:
    """Platform-suite selection derived strictly from ADR-0079 Decision 2."""

    changed_files: tuple[str, ...]
    run_ios: bool
    run_macos: bool
    ios_reasons: tuple[str, ...]
    macos_reasons: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        """Serialize selection for deterministic JSON inspection and unit tests."""
        return {
            "changed_files": list(self.changed_files),
            "run_ios": self.run_ios,
            "run_macos": self.run_macos,
            "ios_reasons": list(self.ios_reasons),
            "macos_reasons": list(self.macos_reasons),
        }


def is_shared_app_harness_root(rel_path: str) -> bool:
    """Return True when rel_path is an ADR-0079 Decision 2 shared app/harness root trigger."""
    norm = normalize_rel_path(rel_path)
    if norm in SHARED_APP_HARNESS_ROOT_FILES:
        return True
    return any(match_glob(norm, pat) for pat in SHARED_APP_HARNESS_ROOT_GLOBS)


def _resolve_default_base(root: Path, base: str | None) -> str | None:
    if base is not None and base.strip():
        return base.strip()
    for candidate in ("origin/main", "main"):
        if run_git(root, ["rev-parse", "--verify", f"{candidate}^{{commit}}"], check=False).returncode == 0:
            return candidate
    return None


def _collect_changed_paths(
    root: Path,
    *,
    changed_files: list[str] | None,
    base: str | None,
    head: str,
    include_worktree: bool,
) -> tuple[list[str], str | None]:
    if changed_files is not None:
        return sorted(set(normalize_rel_path(p) for p in changed_files if p.strip())), None
    effective_base = _resolve_default_base(root, base)
    committed, _, git_err = list_changed_files_strict(
        root,
        staged=False,
        base=effective_base,
        head=head,
        include_deleted=True,
        include_worktree=include_worktree,
    )
    if git_err is not None:
        return [], git_err
    if include_worktree and effective_base is not None:
        wt_paths, _, wt_err = list_changed_files_strict(
            root,
            staged=False,
            base=None,
            head=head,
            include_deleted=True,
            include_worktree=True,
        )
        if wt_err is not None:
            return [], wt_err
        return sorted(set(committed) | set(wt_paths)), None
    return committed, None


def select_e2e_platforms(
    root: Path,
    *,
    changed_files: list[str] | None = None,
    base: str | None = None,
    head: str = "HEAD",
    include_worktree: bool = False,
) -> tuple[E2ESelection | None, list[str]]:
    """Select iOS and/or macOS E2E suites per ADR-0079 Decision 2."""
    registry, reg_errs = load_module_registry(root)
    if reg_errs or registry is None:
        return None, reg_errs

    raw_paths, git_err = _collect_changed_paths(
        root,
        changed_files=changed_files,
        base=base,
        head=head,
        include_worktree=include_worktree,
    )
    if git_err is not None:
        return None, [git_err]

    ios_reasons: list[str] = []
    macos_reasons: list[str] = []
    non_root_files: list[str] = []

    for norm in raw_paths:
        if is_shared_app_harness_root(norm):
            reason = f"shared app/harness root trigger: {norm}"
            ios_reasons.append(reason)
            macos_reasons.append(reason)
            continue
        if norm.startswith(E2E_HELPERS_PREFIX):
            reason = f"shared e2e helper: {norm}"
            ios_reasons.append(reason)
            macos_reasons.append(reason)
            continue
        if norm.startswith(E2E_IOS_PREFIX):
            ios_reasons.append(f"ios e2e spec: {norm}")
            continue
        if norm.startswith(E2E_MACOS_PREFIX):
            macos_reasons.append(f"macos e2e spec: {norm}")
            continue

        classification, cls_err = classify_path(norm, registry)
        if cls_err is not None or classification is None:
            return None, [cls_err or f"OWN-01: {norm}: unowned file"]
        if not classification.is_root_set and classification.module_id is not None:
            non_root_files.append(norm)

    if non_root_files:
        affected, aff_errs = select_affected(non_root_files, registry)
        if aff_errs or affected is None:
            return None, aff_errs or ["SMK-02: failed to resolve affected modules"]
        reasons_map = affected.reasons_by_module()
        ios_reasons.extend(f"affected platform-apple-ios: {r}" for r in reasons_map.get("platform-apple-ios", []))
        macos_reasons.extend(f"affected platform-apple-macos: {r}" for r in reasons_map.get("platform-apple-macos", []))

    return (
        E2ESelection(
            changed_files=tuple(raw_paths),
            run_ios=bool(ios_reasons),
            run_macos=bool(macos_reasons),
            ios_reasons=tuple(dict.fromkeys(ios_reasons)),
            macos_reasons=tuple(dict.fromkeys(macos_reasons)),
        ),
        [],
    )


def select_pre_push_apple_checks(
    root: Path,
    *,
    changed_files: list[str] | None = None,
    base: str | None = None,
    head: str = "HEAD",
    include_worktree: bool = False,
) -> tuple[PrePushAppleSelection | None, list[str]]:
    """Select macOS Swift, Xcode/Simulator, and model checks strictly for affected pushes."""
    registry, reg_errs = load_module_registry(root)
    if reg_errs or registry is None:
        return None, reg_errs

    raw_paths, git_err = _collect_changed_paths(
        root,
        changed_files=changed_files,
        base=base,
        head=head,
        include_worktree=include_worktree,
    )
    if git_err is not None:
        return None, [git_err]

    swift_reasons: list[str] = []
    apple_reasons: list[str] = []
    model_reasons: list[str] = []
    non_root_files: list[str] = []

    for norm in raw_paths:
        if norm in SWIFT_ROOT_TRIGGERS or norm.endswith(".swift"):
            swift_reasons.append(f"swift trigger: {norm}")
        if norm in APPLE_XCODE_ROOT_TRIGGERS or any(match_glob(norm, pat) for pat in SHARED_APP_HARNESS_ROOT_GLOBS):
            apple_reasons.append(f"apple project trigger: {norm}")
            swift_reasons.append(f"apple project trigger: {norm}")
        if norm in MODEL_ROOT_TRIGGERS:
            model_reasons.append(f"model trigger: {norm}")

        classification, cls_err = classify_path(norm, registry)
        if cls_err is not None or classification is None:
            return None, [cls_err or f"OWN-01: {norm}: unowned file"]
        if not classification.is_root_set and classification.module_id is not None:
            non_root_files.append(norm)

    if non_root_files:
        affected, aff_errs = select_affected(non_root_files, registry)
        if aff_errs or affected is None:
            return None, aff_errs or ["PRE-PUSH-APPLE: failed to resolve affected modules"]
        reasons_map = affected.reasons_by_module()
        for mod in affected.selected_modules:
            mod_reasons = reasons_map.get(mod.module_id, [])
            if "swift" in mod.languages:
                swift_reasons.extend(f"affected swift module {mod.module_id}: {r}" for r in mod_reasons)
            if mod.module_id in APPLE_XCODE_MODULE_IDS:
                apple_reasons.extend(f"affected apple module {mod.module_id}: {r}" for r in mod_reasons)
            if mod.module_id in MODEL_MODULE_IDS:
                model_reasons.extend(f"affected model module {mod.module_id}: {r}" for r in mod_reasons)

    return (
        PrePushAppleSelection(
            changed_files=tuple(raw_paths),
            run_swift=bool(swift_reasons),
            run_apple=bool(apple_reasons),
            run_models=bool(model_reasons),
            swift_reasons=tuple(dict.fromkeys(swift_reasons)),
            apple_reasons=tuple(dict.fromkeys(apple_reasons)),
            model_reasons=tuple(dict.fromkeys(model_reasons)),
        ),
        [],
    )


def _resolve_e2e_cmd(root: Path) -> tuple[list[str] | None, str | None]:
    local_bin = root / "node_modules" / ".bin" / "e2e"
    if local_bin.is_file() and os.access(local_bin, os.X_OK):
        return [str(local_bin)], None
    npx_bin = shutil.which("npx")
    if npx_bin is not None:
        return [npx_bin, "--no-install", "e2e"], None
    return None, "SMK-02: missing local e2e CLI (run 'pnpm install --frozen-lockfile' first)"


def _run_subprocess(
    cmd: list[str],
    *,
    cwd: Path,
    env: dict[str, str],
    timeout: int,
    stream: bool = False,
) -> subprocess.CompletedProcess[str]:
    try:
        if stream:
            return subprocess.run(cmd, cwd=cwd, env=env, text=True, timeout=timeout, check=False)
        return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout, check=False)
    except FileNotFoundError as exc:
        return subprocess.CompletedProcess(cmd, 127, stdout="", stderr=f"executable not found: {exc}")
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout if isinstance(exc.stdout, str) else (exc.stdout or b"").decode("utf-8", errors="replace")
        err = exc.stderr if isinstance(exc.stderr, str) else (exc.stderr or b"").decode("utf-8", errors="replace")
        return subprocess.CompletedProcess(cmd, 124, stdout=out, stderr=f"{err}\ntimed out after {timeout}s".strip())


def _build_e2e_app(
    root: Path,
    *,
    scheme: str,
    destination: str,
    product_subdir: str,
    app_label: str,
    derived_data: Path | None = None,
) -> tuple[Path | None, list[str]]:
    if (root / "package.json").is_file():
        web_res = build_and_check_web_extension(root)
        if not web_res.ok:
            return None, list(web_res.errors)

    _, model_errs = prepare_bundled_models_for_apple(root)
    if model_errs:
        return None, list(model_errs)

    dd = derived_data or resolve_apple_build_root(root)
    dd.mkdir(parents=True, exist_ok=True)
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
        str(dd),
        "build",
    ]
    proc = _run_subprocess(cmd, cwd=root, env=dict(os.environ), timeout=XCODEBUILD_TIMEOUT_SECS)
    if proc.returncode != 0:
        tail = "\n".join(f"{proc.stdout}\n{proc.stderr}".strip().splitlines()[-30:])
        return None, [f"SMK-02: xcodebuild {scheme} Debug build failed (exit {proc.returncode}):\n{tail}"]

    app_path = dd / "Build" / "Products" / product_subdir / "Unpolar.app"
    if not app_path.is_dir():
        return None, [f"SMK-02: expected built {app_label} missing at '{app_path}'"]
    return app_path, []


def _build_ios_simulator_app(
    root: Path,
    *,
    derived_data: Path | None = None,
) -> tuple[Path | None, list[str]]:
    return _build_e2e_app(
        root,
        scheme="UnpolarIOS",
        destination="generic/platform=iOS Simulator",
        product_subdir="Debug-iphonesimulator",
        app_label="Unpolar.app",
        derived_data=derived_data,
    )


def _is_known_simctl_simulator(root: Path, identifier: str) -> bool:
    proc = _run_subprocess(
        ["xcrun", "simctl", "list", "devices", "available", "-j"], cwd=root, env=dict(os.environ), timeout=30
    )
    if proc.returncode != 0:
        return True
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return True
    needle = identifier.strip().lower()
    for devices in payload.get("devices", {}).values():
        if not isinstance(devices, list):
            continue
        for item in devices:
            if not isinstance(item, dict) or not item.get("isAvailable", False):
                continue
            udid = str(item.get("udid", "")).strip().lower()
            name = str(item.get("name", "")).strip().lower()
            if needle in {udid, name}:
                return True
    return False


def _resolve_ios_device_and_app(
    root: Path,
    *,
    device_override: str | None,
    app_path_override: str | None,
    skip_build: bool,
    derived_data: Path | None,
    allow_ambient_app_override: bool = True,
) -> tuple[str | None, str, Path | None, list[str]]:
    explicit_device = (device_override or os.environ.get("UNPOLAR_E2E_IOS_DEVICE") or "").strip()
    is_explicit_non_simulator = False
    if explicit_device:
        device_id, device_label = explicit_device, explicit_device
        is_explicit_non_simulator = not _is_known_simctl_simulator(root, explicit_device)
    else:
        sim_udid, sim_label = _select_ios_simulator_from_simctl(root, prefer_ipad=True)
        sim_err: str | None = None
        if sim_udid is None:
            sim_udid, sim_label, sim_err = _select_ios_simulator_udid(root, prefer_ipad=True)
        if sim_err is not None or sim_udid is None:
            return (
                None,
                "",
                None,
                [
                    "SMK-02: no eligible iOS 26+ Simulator found for npx e2e "
                    f"(install iOS 26.5 Simulator runtime or set E2E_IOS_DEVICE): {sim_err or 'none available'}"
                ],
            )
        device_id, device_label = sim_udid, sim_label

    ambient_app = (os.environ.get("UNPOLAR_E2E_IOS_APP_PATH") or "").strip()
    if not allow_ambient_app_override and not (app_path_override or "").strip() and ambient_app:
        return (
            None,
            device_label,
            None,
            [
                "SMK-02: ambient UNPOLAR_E2E_IOS_APP_PATH is rejected in pre-push auto mode so pre-push "
                "always builds the current revision (unset UNPOLAR_E2E_IOS_APP_PATH or run make check-e2e-ios)"
            ],
        )
    explicit_app = (app_path_override or (ambient_app if allow_ambient_app_override else "")).strip()
    if explicit_app:
        resolved_app = Path(explicit_app) if Path(explicit_app).is_absolute() else (root / explicit_app)
        if not resolved_app.exists():
            return None, device_label, None, [f"SMK-02: UNPOLAR_E2E_IOS_APP_PATH '{resolved_app}' does not exist"]
        return device_id, device_label, resolved_app, []

    if is_explicit_non_simulator:
        return (
            None,
            device_label,
            None,
            [
                f"SMK-02: explicit device '{device_label}' is not an available iOS Simulator; "
                "physical-device runs require a signed iphoneos Unpolar.app via IOS_APP / UNPOLAR_E2E_IOS_APP_PATH"
            ],
        )

    if skip_build:
        dd = derived_data or resolve_apple_build_root(root)
        existing = dd / "Build" / "Products" / "Debug-iphonesimulator" / "Unpolar.app"
        if not existing.is_dir():
            return (
                None,
                device_label,
                None,
                [f"SMK-02: --skip-build set but built Unpolar.app not found at '{existing}'"],
            )
        return device_id, device_label, existing, []

    built_app, build_errs = _build_ios_simulator_app(root, derived_data=derived_data)
    if build_errs or built_app is None:
        return None, device_label, None, build_errs
    return device_id, device_label, built_app, []


def run_e2e_ios(
    root: Path,
    *,
    device_override: str | None = None,
    app_path_override: str | None = None,
    cache_dir: str | None = None,
    skip_build: bool = False,
    doctor_only: bool = False,
    derived_data: Path | None = None,
    spec_paths: list[str] | None = None,
    e2e_cmd_override: list[str] | None = None,
    allow_ambient_app_override: bool = True,
) -> tuple[int, str]:
    """Run npx e2e doctor preflight, build UnpolarIOS, and execute tests/e2e/ios/*.e2e.ts."""
    if sys.platform != "darwin":
        return 1, "SMK-02: make check-e2e-ios requires macOS (Darwin) with Xcode and iOS Simulator"
    if not (root / E2E_CONFIG_REL).is_file():
        return 1, f"SMK-02: missing '{E2E_CONFIG_REL}' at repository root"

    e2e_cmd = e2e_cmd_override
    if e2e_cmd is None:
        rex_offload = root / "tools" / "rex-offload"
        if rex_offload.is_file():
            preflight = _run_subprocess(
                [sys.executable, str(rex_offload), "--mac-preflight"],
                cwd=root,
                env=dict(os.environ),
                timeout=60,
            )
            if preflight.returncode != 0:
                detail = "\n".join(part.strip() for part in (preflight.stdout, preflight.stderr) if part.strip())
                return preflight.returncode, f"SMK-02: mac-preflight failed:\n{detail}"
        e2e_cmd, bin_err = _resolve_e2e_cmd(root)
        if bin_err is not None or e2e_cmd is None:
            return 1, bin_err or "SMK-02: missing e2e CLI"

    specs = spec_paths or sorted(
        p.relative_to(root).as_posix() for p in (root / "tests" / "e2e" / "ios").glob("*.e2e.ts")
    )
    if not specs:
        return 1, "SMK-02: no iOS E2E specs found under tests/e2e/ios/*.e2e.ts"

    device_id, device_label, app_path, prep_errs = _resolve_ios_device_and_app(
        root,
        device_override=device_override,
        app_path_override=app_path_override,
        skip_build=skip_build,
        derived_data=derived_data,
        allow_ambient_app_override=allow_ambient_app_override,
    )
    if prep_errs or device_id is None or app_path is None:
        return 1, "\n".join(prep_errs or ["SMK-02: failed to prepare iOS target"])

    effective_cache = (cache_dir or os.environ.get("E2E_CACHE_DIR") or DEFAULT_CACHE_DIR).strip() or DEFAULT_CACHE_DIR
    apple_root = (derived_data or resolve_apple_build_root(root)).parent
    env = dict(os.environ)
    env["E2E_TELEMETRY_DISABLED"] = "1"
    env["UNPOLAR_E2E_IOS_DEVICE"] = device_id
    env["UNPOLAR_E2E_IOS_APP_PATH"] = str(app_path)
    env["E2E_CACHE_DIR"] = effective_cache
    env.setdefault("AGENT_DEVICE_IOS_RUNNER_DERIVED_PATH", str(apple_root / "agent-device-ios-runner"))
    env.setdefault("AGENT_DEVICE_STATE_DIR", str(apple_root / "agent-device-state"))

    doctor_cmd = [*e2e_cmd, "doctor", "--target", "ios"]
    doctor_proc = _run_subprocess(doctor_cmd, cwd=root, env=env, timeout=E2E_DOCTOR_TIMEOUT_SECS)
    if doctor_proc.returncode != 0:
        detail = "\n".join(part.strip() for part in (doctor_proc.stdout, doctor_proc.stderr) if part.strip())
        return (
            doctor_proc.returncode or 2,
            f"SMK-02: npx e2e doctor preflight failed for iOS target '{device_label}' "
            f"(exit {doctor_proc.returncode}):\n{detail}\n"
            "Action: install Xcode + iOS 26.5 Simulator runtime, run 'pnpm install --frozen-lockfile', "
            "and re-run 'make check-e2e-ios'.",
        )
    if doctor_only:
        return 0, f"SMK-02: npx e2e doctor OK (target=ios, device={device_label}, app={app_path.name})"

    print(f"SMK-02: running iOS npx e2e suite on '{device_label}' ({len(specs)} spec file(s), cache={effective_cache})")
    run_cmd = [*e2e_cmd, "run", "--target", "ios", "--cache-dir", effective_cache, *specs]
    run_proc = _run_subprocess(run_cmd, cwd=root, env=env, timeout=E2E_RUN_TIMEOUT_SECS, stream=True)
    if run_proc.returncode != 0:
        return (
            run_proc.returncode,
            f"SMK-02: iOS npx e2e suite failed on '{device_label}' (exit {run_proc.returncode})",
        )
    return 0, f"SMK-02: iOS npx e2e suite OK (device={device_label}, specs={len(specs)})"


def _build_macos_app(
    root: Path,
    *,
    derived_data: Path | None = None,
) -> tuple[Path | None, list[str]]:
    return _build_e2e_app(
        root,
        scheme="UnpolarMacOS",
        destination="platform=macOS,arch=arm64",
        product_subdir="Debug",
        app_label="UnpolarMacOS Unpolar.app",
        derived_data=derived_data,
    )


def _resolve_macos_app(
    root: Path,
    *,
    app_path_override: str | None,
    skip_build: bool,
    derived_data: Path | None,
    allow_ambient_app_override: bool = True,
) -> tuple[Path | None, list[str]]:
    ambient_app = (os.environ.get("UNPOLAR_E2E_MACOS_APP_PATH") or "").strip()
    if not allow_ambient_app_override and not (app_path_override or "").strip() and ambient_app:
        return (
            None,
            [
                "SMK-02: ambient UNPOLAR_E2E_MACOS_APP_PATH is rejected in pre-push auto mode so pre-push "
                "always builds the current revision (unset UNPOLAR_E2E_MACOS_APP_PATH or run make check-e2e-macos)"
            ],
        )
    explicit_app = (app_path_override or (ambient_app if allow_ambient_app_override else "")).strip()
    if explicit_app:
        resolved_app = Path(explicit_app) if Path(explicit_app).is_absolute() else (root / explicit_app)
        if not resolved_app.exists():
            return None, [f"SMK-02: UNPOLAR_E2E_MACOS_APP_PATH '{resolved_app}' does not exist"]
        return resolved_app, []

    if skip_build:
        dd = derived_data or resolve_apple_build_root(root)
        existing = dd / "Build" / "Products" / "Debug" / "Unpolar.app"
        if not existing.is_dir():
            return (
                None,
                [f"SMK-02: --skip-build set but built UnpolarMacOS Unpolar.app not found at '{existing}'"],
            )
        return existing, []

    return _build_macos_app(root, derived_data=derived_data)


MACOS_CONTAINER_TMP_REL = Path("Library/Containers/app.unpolar.macos/Data/tmp")
MACOS_SANDBOX_PREFIX = "unpolar-e2e-macos-"


def _cleanup_macos_sandbox_subdir(sandbox_subdir: str, *, container_tmp: Path | None = None) -> None:
    if not sandbox_subdir.startswith(MACOS_SANDBOX_PREFIX) or "/" in sandbox_subdir or ".." in sandbox_subdir:
        return
    base_tmp = container_tmp if container_tmp is not None else (Path.home() / MACOS_CONTAINER_TMP_REL)
    target = base_tmp / sandbox_subdir
    if target.is_dir() and not target.is_symlink():
        shutil.rmtree(target, ignore_errors=True)


def _macos_spec_env(spec_rel: str, base_env: dict[str, str]) -> dict[str, str]:
    env = dict(base_env)
    suffix = uuid.uuid4().hex[:8]
    if "live-catalog" in Path(spec_rel).name:
        env["UNPOLAR_E2E_MACOS_CATALOG_MODE"] = "live"
        env["UNPOLAR_E2E_MACOS_ACCEPT_CONSENT"] = "1"
        env["UNPOLAR_E2E_MACOS_SAFARI_ACCESS"] = "x:granted,instagram:granted"
        env["UNPOLAR_E2E_MACOS_CLEANUP_ON_DONE"] = "1"
        env["UNPOLAR_E2E_MACOS_SANDBOX_SUBDIR"] = f"{MACOS_SANDBOX_PREFIX}live-{suffix}"
    else:
        env["UNPOLAR_E2E_MACOS_CATALOG_MODE"] = "fixture"
        env["UNPOLAR_E2E_MACOS_ACCEPT_CONSENT"] = "0"
        env.pop("UNPOLAR_E2E_MACOS_SAFARI_ACCESS", None)
        env["UNPOLAR_E2E_MACOS_CLEANUP_ON_DONE"] = "0"
        env["UNPOLAR_E2E_MACOS_SANDBOX_SUBDIR"] = f"{MACOS_SANDBOX_PREFIX}shell-{suffix}"
    return env


def run_e2e_macos(
    root: Path,
    *,
    app_path_override: str | None = None,
    cache_dir: str | None = None,
    skip_build: bool = False,
    doctor_only: bool = False,
    derived_data: Path | None = None,
    spec_paths: list[str] | None = None,
    e2e_cmd_override: list[str] | None = None,
    allow_ambient_app_override: bool = True,
    screen_locked_check: Callable[[Path], bool] | None = None,
) -> tuple[int, str]:
    """Run unlocked-GUI + Accessibility doctor preflight, build UnpolarMacOS, and execute tests/e2e/macos/*.e2e.ts."""
    if sys.platform != "darwin":
        return 1, "SMK-02: make check-e2e-macos requires macOS (Darwin) with Xcode and Accessibility permission"
    if not (root / E2E_CONFIG_REL).is_file():
        return 1, f"SMK-02: missing '{E2E_CONFIG_REL}' at repository root"

    e2e_cmd = e2e_cmd_override
    if e2e_cmd is None:
        rex_offload = root / "tools" / "rex-offload"
        if rex_offload.is_file():
            preflight = _run_subprocess(
                [sys.executable, str(rex_offload), "--mac-preflight"],
                cwd=root,
                env=dict(os.environ),
                timeout=60,
            )
            if preflight.returncode != 0:
                detail = "\n".join(part.strip() for part in (preflight.stdout, preflight.stderr) if part.strip())
                return preflight.returncode, f"SMK-02: mac-preflight failed:\n{detail}"
        e2e_cmd, bin_err = _resolve_e2e_cmd(root)
        if bin_err is not None or e2e_cmd is None:
            return 1, bin_err or "SMK-02: missing e2e CLI"

    is_locked = screen_locked_check or _macos_screen_is_locked
    if is_locked(root):
        return (
            2,
            "SMK-02: macOS GUI session is screen-locked; @e2e-dev/desktop cannot read windows through "
            "the macOS Accessibility API while locked.\n"
            "Action: unlock the Mac display, confirm System Settings > Privacy & Security > Accessibility "
            "allows the host app starting e2e, and re-run 'make check-e2e-macos'.",
        )

    specs = spec_paths or sorted(
        p.relative_to(root).as_posix() for p in (root / "tests" / "e2e" / "macos").glob("*.e2e.ts")
    )
    if not specs:
        return 1, "SMK-02: no macOS E2E specs found under tests/e2e/macos/*.e2e.ts"

    app_path, prep_errs = _resolve_macos_app(
        root,
        app_path_override=app_path_override,
        skip_build=skip_build,
        derived_data=derived_data,
        allow_ambient_app_override=allow_ambient_app_override,
    )
    if prep_errs or app_path is None:
        return 1, "\n".join(prep_errs or ["SMK-02: failed to prepare UnpolarMacOS target"])

    effective_cache = (cache_dir or os.environ.get("E2E_CACHE_DIR") or DEFAULT_CACHE_DIR).strip() or DEFAULT_CACHE_DIR
    env = dict(os.environ)
    env["E2E_TELEMETRY_DISABLED"] = "1"
    env["UNPOLAR_E2E_MACOS_APP_PATH"] = str(app_path)
    env["E2E_CACHE_DIR"] = effective_cache

    doctor_cmd = [*e2e_cmd, "doctor", "--target", "macos"]
    doctor_proc = _run_subprocess(doctor_cmd, cwd=root, env=env, timeout=E2E_DOCTOR_TIMEOUT_SECS)
    if doctor_proc.returncode != 0:
        detail = "\n".join(part.strip() for part in (doctor_proc.stdout, doctor_proc.stderr) if part.strip())
        return (
            doctor_proc.returncode or 2,
            f"SMK-02: npx e2e doctor preflight failed for macOS target (exit {doctor_proc.returncode}):\n{detail}\n"
            "Action: unlock the Mac GUI session, allow the host app in System Settings > Privacy & Security > "
            "Accessibility, run 'pnpm install --frozen-lockfile', and re-run 'make check-e2e-macos'.",
        )
    if doctor_only:
        return 0, f"SMK-02: npx e2e doctor OK (target=macos, app={app_path.name})"

    print(f"SMK-02: running macOS npx e2e suite ({len(specs)} spec file(s), cache={effective_cache})")
    for spec in specs:
        spec_env = _macos_spec_env(spec, env)
        sandbox_subdir = spec_env["UNPOLAR_E2E_MACOS_SANDBOX_SUBDIR"]
        run_cmd = [*e2e_cmd, "run", "--target", "macos", "--cache-dir", effective_cache, spec]
        try:
            run_proc = _run_subprocess(run_cmd, cwd=root, env=spec_env, timeout=E2E_RUN_TIMEOUT_SECS, stream=True)
        finally:
            _cleanup_macos_sandbox_subdir(sandbox_subdir)
        if run_proc.returncode != 0:
            return (
                run_proc.returncode,
                f"SMK-02: macOS npx e2e suite failed on '{spec}' (exit {run_proc.returncode})",
            )
    return 0, f"SMK-02: macOS npx e2e suite OK (app={app_path.name}, specs={len(specs)})"


def configure_check_e2e_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI flags for `tools/repo check-e2e` (SMK-02)."""
    parser.add_argument(
        "--platform",
        choices=("auto", "ios", "macos"),
        default="auto",
        help="Run affected platforms ('auto', ADR-0079 Decision 2) or force 'ios' / 'macos'",
    )
    parser.add_argument("--base", default=None, help="Base git ref for changed-file diff (default: origin/main)")
    parser.add_argument("--head", default="HEAD", help="Head git ref (default: HEAD)")
    parser.add_argument(
        "--include-worktree",
        action="store_true",
        help="Include uncommitted worktree edits when selecting affected suites",
    )
    parser.add_argument("--changed-file", action="append", default=None, help="Explicit changed path (testing)")
    parser.add_argument("--device", default=None, help="Explicit iOS simulator name/UDID or paired device override")
    parser.add_argument("--app-path", default=None, help="Explicit built Unpolar.app path override")
    parser.add_argument("--cache-dir", default=None, help="Replay cache directory (default: .e2e/cache)")
    parser.add_argument("--derived-data", type=Path, default=None, help="Optional xcodebuild DerivedData path")
    parser.add_argument("--skip-build", action="store_true", help="Reuse existing built Unpolar.app without rebuilding")
    parser.add_argument(
        "--doctor-only", action="store_true", help="Run npx e2e doctor preflight without executing specs"
    )
    parser.add_argument("--dry-run", action="store_true", help="Print selection plan as JSON without running e2e")
    parser.add_argument("--spec", action="append", default=None, help="Optional spec path filter (repeatable)")


def _execute_ios_from_args(root: Path, args: argparse.Namespace, *, allow_ambient_app_override: bool) -> int:
    code, message = run_e2e_ios(
        root,
        device_override=args.device,
        app_path_override=args.app_path,
        cache_dir=args.cache_dir,
        skip_build=args.skip_build,
        doctor_only=args.doctor_only,
        derived_data=args.derived_data,
        spec_paths=args.spec,
        allow_ambient_app_override=allow_ambient_app_override,
    )
    print(message, file=sys.stderr if code != 0 else sys.stdout)
    return code


def _execute_macos_from_args(root: Path, args: argparse.Namespace, *, allow_ambient_app_override: bool) -> int:
    code, message = run_e2e_macos(
        root,
        app_path_override=args.app_path,
        cache_dir=args.cache_dir,
        skip_build=args.skip_build,
        doctor_only=args.doctor_only,
        derived_data=args.derived_data,
        spec_paths=args.spec,
        allow_ambient_app_override=allow_ambient_app_override,
    )
    print(message, file=sys.stderr if code != 0 else sys.stdout)
    return code


def run_check_e2e_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo check-e2e` for local pre-push SMK-02 verification."""
    if args.platform == "ios":
        if args.dry_run:
            print(json.dumps({"platform": "ios", "run_ios": True}, indent=2))
            return 0
        return _execute_ios_from_args(root, args, allow_ambient_app_override=True)

    if args.platform == "macos":
        if args.dry_run:
            print(json.dumps({"platform": "macos", "run_macos": True}, indent=2))
            return 0
        return _execute_macos_from_args(root, args, allow_ambient_app_override=True)

    selection, errors = select_e2e_platforms(
        root,
        changed_files=args.changed_file,
        base=args.base,
        head=args.head,
        include_worktree=args.include_worktree,
    )
    if errors or selection is None:
        for err in errors:
            print(err, file=sys.stderr)
        return 1

    if args.dry_run:
        print(json.dumps(selection.to_dict(), indent=2))
        return 0

    if not selection.run_ios and not selection.run_macos:
        print("SMK-02: skipped (no iOS/macOS app-affecting or harness changes in push)")
        return 0

    if selection.run_ios:
        code = _execute_ios_from_args(root, args, allow_ambient_app_override=False)
        if code != 0:
            return code
    else:
        print("SMK-02: skipped iOS suite (no iOS app-affecting or harness changes)")

    if selection.run_macos:
        code = _execute_macos_from_args(root, args, allow_ambient_app_override=False)
        if code != 0:
            return code
    else:
        print("SMK-02: skipped macOS suite (no macOS app-affecting or harness changes)")

    return 0


def check_staged_apple_project(root: Path, staged_paths: list[str]) -> list[str]:
    """Verify staged project.yml / Unpolar.xcodeproj have no unstaged or untracked project edits or drift."""
    project_spec = PROJECT_SPEC_REL.as_posix()
    xcodeproj_prefix = f"{XCODEPROJ_REL.as_posix()}/"
    if not any(p == project_spec or p.startswith(xcodeproj_prefix) for p in staged_paths):
        return []
    status = run_git(
        root,
        ["status", "--porcelain", "--untracked-files=all", "--", project_spec, XCODEPROJ_REL.as_posix()],
        check=False,
    )
    if status.returncode == 0:
        decoded = status.stdout.decode("utf-8", errors="replace") if isinstance(status.stdout, bytes) else status.stdout
        dirty = [line for line in decoded.splitlines() if len(line) >= 2 and (line.startswith("??") or line[1] != " ")]
        if dirty:
            return [
                "APPLE-01: unstaged or untracked changes exist in project.yml or Unpolar.xcodeproj; "
                "stage the regenerated project and schemes before committing"
            ]
    return check_xcodeproj_drift(root, require_tool=True, allow_download=False)


def configure_check_pre_push_apple_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI flags for `tools/repo check-pre-push-apple`."""
    parser.add_argument("--base", default=None, help="Base git ref for changed-file diff (default: origin/main)")
    parser.add_argument("--head", default="HEAD", help="Head git ref (default: HEAD)")
    parser.add_argument("--include-worktree", action="store_true", help="Include uncommitted worktree edits")
    parser.add_argument("--changed-file", action="append", default=None, help="Explicit changed path (testing)")
    parser.add_argument("--prop-budget", default=None, help="Optional PROP_BUDGET forwarded to make check-swift")
    parser.add_argument("--dry-run", action="store_true", help="Print selection plan as JSON without executing")


def run_check_pre_push_apple_cli(root: Path, args: argparse.Namespace) -> int:
    """Run macOS Swift, Xcode/Simulator, and model checks only when push changes affect them."""
    selection, errors = select_pre_push_apple_checks(
        root,
        changed_files=args.changed_file,
        base=args.base,
        head=args.head,
        include_worktree=args.include_worktree,
    )
    if errors or selection is None:
        for err in errors:
            print(err, file=sys.stderr)
        return 1

    if args.dry_run:
        print(json.dumps(selection.to_dict(), indent=2))
        return 0

    if sys.platform != "darwin":
        print("PRE-PUSH-APPLE: skipped on non-macOS host")
        return 0

    ran: list[str] = []
    skipped: list[str] = []
    make_steps: list[tuple[str, list[str]]] = []

    if selection.run_swift and ((root / "project.yml").is_file() or (root / "Package.swift").is_file()):
        make_steps.append(("check-fast-swift", ["make", "check-fast-swift"]))
        if (root / "Package.swift").is_file():
            swift_cmd = ["make", "check-swift"]
            if args.prop_budget:
                swift_cmd.append(f"PROP_BUDGET={args.prop_budget}")
            make_steps.append(("check-swift", swift_cmd))
    else:
        skipped.append("check-fast-swift/check-swift")

    if selection.run_apple and (root / "project.yml").is_file():
        make_steps.append(("check-apple", ["make", "check-apple"]))
    else:
        skipped.append("check-apple")

    if selection.run_models and (root / "perf/bundled-models.lock.json").is_file():
        make_steps.append(("check-models", ["make", "check-models"]))
    else:
        skipped.append("check-models")

    if not make_steps:
        print(f"PRE-PUSH-APPLE: skipped {', '.join(skipped)} (no Apple/Swift/model changes in push)")
        return 0

    for label, cmd in make_steps:
        print(f"PRE-PUSH-APPLE: running make {label}")
        proc = _run_subprocess(cmd, cwd=root, env=dict(os.environ), timeout=E2E_RUN_TIMEOUT_SECS, stream=True)
        if proc.returncode != 0:
            print(f"PRE-PUSH-APPLE: {label} failed (exit {proc.returncode})", file=sys.stderr)
            return proc.returncode
        ran.append(label)

    skip_note = f"; skipped {', '.join(skipped)}" if skipped else ""
    print(f"PRE-PUSH-APPLE: OK (ran {', '.join(ran)}{skip_note})")
    return 0
